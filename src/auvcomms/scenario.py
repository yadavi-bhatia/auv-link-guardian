"""Run one interactive mission end-to-end (simulate -> features -> both models -> decisions) for the demo UI."""
from __future__ import annotations

from functools import lru_cache

import joblib
import numpy as np

from . import config
from .decision import recommend
from .evaluate import _persistent
from .features import make_features, make_labels
from .ocean import load_profiles

LOCATIONS = {
    "arabian": ("Arabian Sea", "Warm surface, sharp thermocline", 15.5, 65.5),
    "bengal": ("Bay of Bengal", "Fresh river-fed surface layer", 14.5, 88.5),
    "atlantic": ("North Atlantic", "Temperate, moderate layering", 45.5, -30.5),
    "southern": ("Southern Ocean", "Cold and well mixed", -55.5, 60.5),
    "med": ("Mediterranean", "Salty and warm at depth", 35.5, 18.5),
}
CFG = config.load()
HOLD_S = 45  # alert hold on the dashboard (bursts of the raw alert are ~15-40 s apart)


@lru_cache(maxsize=1)
def resources():
    return load_profiles(), joblib.load(config.MODELS / "models.joblib")


def nearest_profile(lat: float, lon: float) -> int:
    p = resources()[0]
    d = (p["lat"] - lat) ** 2 + ((p["lon"] - lon) * np.cos(np.radians(lat))) ** 2
    return int(np.argmin(d))


def _r(a, nd=2):
    a = np.asarray(a, dtype=float)
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


def run(location="arabian", seed=3, minutes=45, battery=70, storm_min=15, ship_min=None,
        dive_min=None, dive_depth=400, family="knn", dropout_min=None) -> dict:
    from .simulate import simulate_mission

    profiles, bundle = resources()
    _, _, lat, lon = LOCATIONS[location]
    pidx = nearest_profile(lat, lon)
    ov = {"profile": pidx, "seconds": int(minutes * 60), "style": "outbound", "battery0": battery / 100,
          "storm_start": storm_min * 60 if storm_min is not None else None,
          "ship_times": [ship_min * 60] if ship_min is not None else []}
    if dive_min is not None:
        ov["dive_to"] = (dive_min * 60, dive_depth)
    raw = simulate_mission(10_000_000 + int(seed), profiles, CFG, ov)
    if dropout_min is not None:  # 40 s modem/sensor blackout: readings arrive as NaN
        a = int(dropout_min * 60)
        raw.loc[a:a + 39, ["signal_db", "noise_db", "snr_db", "temp_c", "salinity_psu"]] = np.nan
    df = make_labels(make_features(raw, CFG), CFG)

    out = {}
    for role, name in (("ts", f"{family}_time_sensitive"), ("static", f"{family}_static")):
        mdl, th = bundle["models"][name]
        if hasattr(mdl, "index"):
            s, ttl = mdl.scores(df, return_ttl=True)
        else:
            s, ttl = mdl.scores(df), np.full(len(df), np.inf)
        alert = _persistent(s[:, 2] >= th, CFG["model"]["alert_persistence_s"])
        # dashboard shows HIGH LOSS RISK while an alert fired within the last HOLD_S seconds (no red/amber flicker);
        # metrics in reports/ use the raw alerts, so this changes only what the operator sees
        held = np.convolve(alert.astype(int), np.ones(HOLD_S, int), "full")[: len(alert)] > 0
        pred = np.where(held, 2, np.argmax(s[:, :2], 1))
        out[role] = {"name": name, "pred": pred.tolist(), "alert": alert.astype(int).tolist(), "ttl": _r(ttl, 0)}

    rows = df.to_dict("records")
    snr = df.snr_db.to_numpy()
    below = (snr < CFG["labels"]["loss_snr_db"]).astype(int)
    lost = np.convolve(below, np.ones(10, int), "full")[: len(snr)] >= 10  # 10 s in a row below threshold
    acts, reasons, need = [], [], []
    for i, r in enumerate(rows):
        risk = out["ts"]["pred"][i]
        tt = out["ts"]["ttl"][i]
        a = recommend(risk, r, tt if (risk == 2 and tt is not None) else None, link_lost=bool(lost[i]))
        acts.append(a.action), reasons.append(a.reason), need.append(round(a.battery_needed_pct, 1))

    # lead-time race for each real loss event
    race = []
    for o in np.flatnonzero(df.is_onset.to_numpy()):
        entry = {"t": int(o)}
        for role in ("ts", "static"):
            al = np.asarray(out[role]["alert"][max(0, o - 300):o])
            on = np.flatnonzero(al)
            entry[role] = int(len(al) - on[0]) if len(on) else None
        race.append(entry)

    return {
        "meta": {"location": LOCATIONS[location][0], "lat": float(profiles["lat"][pidx]), "lon": float(profiles["lon"][pidx]),
                 "bottom_m": float(profiles["bottom"][pidx]), "loss_db": CFG["labels"]["loss_snr_db"],
                 "degraded_db": CFG["labels"]["degraded_snr_db"], "family": family},
        "profile": {"depth": _r(profiles["depth"], 0), "temp": _r(profiles["temp"][pidx]), "salt": _r(profiles["salt"][pidx])},
        "t": df.t.tolist(),
        "x": _r(df.x_km, 3), "y": _r(df.y_km, 3), "distance": _r(df.distance_km, 3), "depth": _r(df.depth_m, 1),
        "snr": _r(df.snr_db, 1), "signal": _r(df.signal_db, 1), "noise": _r(df.noise_db, 1),
        "temp": _r(df.temp_c, 2), "salinity": _r(df.salinity_psu, 2), "battery": _r(df.battery_pct, 1),
        "sound_speed": _r(df.sound_speed, 1), "slope60": _r(df.snr_slope_60, 2),
        "wind": _r(df.gt_wind_mps, 1), "ship_db": _r(df.gt_ship_db, 1), "shadow_db": _r(df.gt_shadow_db, 1),
        "outage": df.outage.astype(int).tolist(), "onsets": np.flatnonzero(df.is_onset.to_numpy()).tolist(),
        "ts": out["ts"], "static": out["static"], "action": acts, "reason": reasons, "battery_need": need,
        "race": race, "lost": lost.astype(int).tolist(),
        "dropout": [int(dropout_min * 60), int(dropout_min * 60) + 40] if dropout_min is not None else None,
    }
