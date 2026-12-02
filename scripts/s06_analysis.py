"""Stage 6: deeper analysis on the unseen test missions.

1. Which losses are predictable?  Each loss is attributed to its dominant cause
   (ship / storm / thermocline / low battery / range-fading) and lead times are reported per cause.
2. Is the improvement real?  Paired bootstrap over missions -> 95 % CI of the extra warning time.
3. Is it real-time?  Latency of feature computation + model inference per telemetry sample.
"""
import json
import time

import joblib
import numpy as np
import pandas as pd

from auvcomms import config
from auvcomms.evaluate import _persistent, load_missions
from auvcomms.features import ALL, make_features

CAUSES = ["ship", "storm", "thermocline", "low_battery", "range_fading"]


def attribute(m: pd.DataFrame, o: int) -> str:
    before = max(0, o - 300)
    if m.gt_ship_db.iloc[o] > 6:
        return "ship"
    if m.gt_wind_mps.iloc[o] - m.gt_wind_mps.iloc[0] > 5:
        return "storm"
    if m.gt_shadow_db.iloc[o] - m.gt_shadow_db.iloc[before] > 3:
        return "thermocline"
    if m.battery_pct.iloc[o] < 30:
        return "low_battery"
    return "range_fading"


def per_event_leads(df, s2, theta, p):
    rows = []
    for mid, m in df.groupby("mission_id", sort=False):
        idx = m.index.to_numpy()
        outage = m.outage.to_numpy() == 1
        alert = _persistent(s2[idx] >= theta, p) & ~outage
        for o in np.flatnonzero(m.is_onset.to_numpy()):
            if o < 120 or outage[o - 120:o].any():
                continue
            w0 = max(0, o - 300)
            on = np.flatnonzero(alert[w0:o])
            rows.append({"mission_id": mid, "onset": o, "cause": attribute(m.reset_index(drop=True), o),
                         "lead": int(o - (w0 + on[0])) if len(on) else 0})
    return pd.DataFrame(rows)


def bootstrap_diff(a: pd.DataFrame, b: pd.DataFrame, n=2000, seed=0):
    """Paired over missions: mean lead of a minus b, resampling whole missions."""
    j = a.merge(b, on=["mission_id", "onset"], suffixes=("_a", "_b"))
    j["d"] = j.lead_a - j.lead_b
    g = j.groupby("mission_id").d.agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    ids = rng.integers(0, len(g), size=(n, len(g)))
    s, c = g["sum"].to_numpy()[ids].sum(1), g["count"].to_numpy()[ids].sum(1)
    boots = s / np.maximum(c, 1)
    return {"mean_diff_s": float(j.d.mean()), "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "events": int(len(j)), "p_diff_le_0": float((boots <= 0).mean())}


if __name__ == "__main__":
    cfg = config.load()
    p = cfg["model"]["alert_persistence_s"]
    bundle = joblib.load(config.MODELS / "models.joblib")
    cols = ALL + ["mission_id", "t", "label", "time_to_loss", "outage", "is_onset",
                  "gt_ship_db", "gt_wind_mps", "gt_shadow_db"]
    test = load_missions("test", cfg["model"]["test_missions"], cols)

    leads = {}
    for name, (mdl, th) in bundle["models"].items():
        s = mdl.scores(test)
        leads[name] = per_event_leads(test, s[:, 2], th, p)
        print(name, "done", flush=True)

    causes = []
    for c in CAUSES:
        row = {"cause": c, "events": int((leads["knn_static"].cause == c).sum())}
        for name, d in leads.items():
            dc = d[d.cause == c]
            row[f"{name}_warned_pct"] = float((dc.lead > 0).mean() * 100) if len(dc) else None
            row[f"{name}_mean_lead"] = float(dc.lead.mean()) if len(dc) else None
        causes.append(row)

    # ablation for the tree model: same GBM with the snapshot (state) block only
    from auvcomms.evaluate import sample_train, tune_threshold
    from auvcomms.features import STATE
    from auvcomms.models import GBM
    stats = json.loads((config.REPORTS / "dataset_stats.json").read_text())
    frac = {int(k): min(1.0, 200_000 / (v * 0.7)) for k, v in stats["labels"].items() if int(k) >= 0}
    tr = sample_train(frac, cols)
    val = load_missions("val", cfg["model"]["val_missions"], cols)
    for name, feats in (("gbm_time_aware", ALL), ("gbm_static", STATE)):
        g = GBM(name=name)
        g.feats = feats
        from sklearn.ensemble import HistGradientBoostingClassifier
        g.clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                                               class_weight="balanced", random_state=0).fit(tr[feats], tr.label)
        th = tune_threshold(val, g.clf.predict_proba(val[feats])[:, 2], cfg)
        leads[name] = per_event_leads(test, g.clf.predict_proba(test[feats])[:, 2], th, p)
        print(name, "done", flush=True)

    boot = {fam: bootstrap_diff(leads[f"{fam}_time_sensitive"], leads[f"{fam}_static"]) for fam in ("knn", "svm")}
    boot["gbm"] = bootstrap_diff(leads["gbm_time_aware"], leads["gbm_static"])

    # latency: one new telemetry sample = recompute features over the last 300 s window + score one row
    m0 = test[test.mission_id == test.mission_id.iloc[0]].reset_index(drop=True)
    raw_cols = ["mission_id", "t", "snr_db", "signal_db", "noise_db", "distance_km", "depth_m", "temp_c",
                "salinity_psu", "battery_pct"]
    window = m0[raw_cols].iloc[:300]
    lat = {}
    t0 = time.perf_counter()
    for _ in range(50):
        make_features(window, cfg)
    lat["features_ms"] = (time.perf_counter() - t0) / 50 * 1000
    one = m0.iloc[[299]]
    for name, (mdl, _) in bundle["models"].items():
        mdl.scores(one)  # warm-up
        t0 = time.perf_counter()
        for _ in range(50):
            mdl.scores(one)
        lat[f"{name}_ms"] = (time.perf_counter() - t0) / 50 * 1000

    out = {"by_cause": causes, "bootstrap_time_sensitive_minus_static": boot, "latency_ms_per_sample": lat}
    (config.REPORTS / "analysis.json").write_text(json.dumps(out, indent=2))
    print(pd.DataFrame(causes).round(1).to_string(index=False))
    print(json.dumps(boot, indent=2))
    print({k: round(v, 2) for k, v in lat.items()})
