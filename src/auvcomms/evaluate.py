"""Mission-level evaluation.

Headline metric = warning lead time at a matched false-alarm rate: every model's HIGH_LOSS_RISK threshold is
tuned on validation missions so it raises at most `target_false_alarms_per_hour`; then on unseen test missions
we measure how many seconds before each real loss the alert came on.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from .config import DATA


def load_missions(split: str, n_missions: int, columns: list[str] | None = None) -> pd.DataFrame:
    d = ds.dataset(DATA / "features", format="parquet", partitioning="hive")
    f = ds.field("split") == split
    ids = np.unique(d.to_table(columns=["mission_id"], filter=f & (ds.field("t") == 0))["mission_id"].to_numpy())
    ids = ids[:n_missions]
    tab = d.to_table(columns=columns, filter=f & ds.field("mission_id").isin(ids.tolist()))
    return tab.to_pandas().sort_values(["mission_id", "t"]).reset_index(drop=True)


def sample_train(fractions: dict[int, float], columns: list[str], seed=0) -> pd.DataFrame:
    """Stream the training split once; keep each row with a per-class probability (stratified sample)."""
    d = ds.dataset(DATA / "features", format="parquet", partitioning="hive")
    rng = np.random.default_rng(seed)
    parts = []
    for b in d.to_batches(columns=columns, filter=(ds.field("split") == "train") & (ds.field("label") >= 0),
                          batch_size=500_000):
        pdf = b.to_pandas()
        p = pdf["label"].map(fractions).to_numpy()
        parts.append(pdf[rng.random(len(pdf)) < p])
    return pd.concat(parts, ignore_index=True)


def _persistent(x: np.ndarray, p: int) -> np.ndarray:
    if p <= 1:
        return x
    c = np.concatenate([[0], np.cumsum(x.astype(np.int32))])
    i = np.arange(1, len(x) + 1)
    return (c[i] - c[np.maximum(i - p, 0)]) >= p  # last p samples all positive


def event_metrics(df: pd.DataFrame, s2: np.ndarray, theta: float, cfg: dict) -> dict:
    m = cfg["model"]
    p, fa_h = m["alert_persistence_s"], m["false_alarm_horizon_s"]
    mids = df["mission_id"].to_numpy()
    bounds = np.flatnonzero(np.diff(mids)) + 1
    starts, ends = np.r_[0, bounds], np.r_[bounds, len(df)]
    out, ttl_all, ons_all = df["outage"].to_numpy() == 1, df["time_to_loss"].to_numpy(), df["is_onset"].to_numpy()
    leads, n_fa, hours = [], 0, 0.0
    for a0, a1 in zip(starts, ends):
        outage, ttl = out[a0:a1], ttl_all[a0:a1]
        alert = _persistent(s2[a0:a1] >= theta, p) & ~outage
        rise = alert & ~np.r_[False, alert[:-1]]
        quiet = ~outage & (ttl > fa_h)
        n_fa += int((rise & quiet).sum())
        hours += quiet.sum() / 3600
        for o in np.flatnonzero(ons_all[a0:a1]):
            if o < 120 or outage[o - 120:o].any():
                continue  # need 2 min of working link before the loss to judge a warning
            w0 = max(0, o - 300)
            on = np.flatnonzero(alert[w0:o])
            leads.append(o - (w0 + on[0]) if len(on) else 0)
    leads = np.asarray(leads, dtype=float)
    return {
        "events": int(len(leads)),
        "warned_pct": float((leads > 0).mean() * 100) if len(leads) else float("nan"),
        "warned_30s_pct": float((leads >= 30).mean() * 100) if len(leads) else float("nan"),
        "median_lead_s": float(np.median(leads)) if len(leads) else float("nan"),
        "mean_lead_s": float(leads.mean()) if len(leads) else float("nan"),
        "false_alarms_per_h": float(n_fa / max(hours, 1e-9)),
    }


def tune_threshold(df: pd.DataFrame, s2: np.ndarray, cfg: dict) -> float:
    target = cfg["model"]["target_false_alarms_per_hour"]
    cands = np.unique(np.quantile(s2, np.linspace(0.5, 0.9999, 90)))
    best = cands[-1]
    for th in cands[::-1]:  # from strict to lenient; stop when false alarms exceed the target
        if event_metrics(df, s2, th, cfg)["false_alarms_per_h"] <= target:
            best = th
        else:
            break
    return float(best)


def classify(s: np.ndarray, theta: float) -> np.ndarray:
    return np.where(s[:, 2] >= theta, 2, np.argmax(s[:, :2], axis=1))


def class_metrics(df: pd.DataFrame, s: np.ndarray, theta: float) -> dict:
    keep = df["label"].to_numpy() >= 0
    y, pred = df["label"].to_numpy()[keep], classify(s[keep], theta)
    return {
        "macro_f1": float(f1_score(y, pred, average="macro")),
        "recall_high_risk": float(recall_score(y, pred, labels=[2], average="macro", zero_division=0)),
        "precision_high_risk": float(precision_score(y, pred, labels=[2], average="macro", zero_division=0)),
        "confusion": confusion_matrix(y, pred, labels=[0, 1, 2]).tolist(),
    }
