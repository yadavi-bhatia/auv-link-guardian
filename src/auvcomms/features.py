"""Causal features (only past/present samples) + forecast labels (use the future, training only).

The same `make_features` runs inside Spark (groupBy mission -> applyInPandas) and in the live demo,
so batch and streaming features can never drift apart.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import physics as ph

STATE = [
    "snr_db", "signal_db", "noise_db", "distance_km", "depth_m", "temp_c", "salinity_psu",
    "battery_pct", "sound_speed", "absorption_db_km",
]
TREND = [
    "snr_slope_10", "snr_slope_30", "snr_slope_60", "snr_slope_120", "snr_accel", "snr_std_30",
    "snr_drop_60", "ewma_gap", "noise_slope_30", "noise_slope_120", "signal_slope_30",
    "signal_slope_120", "range_rate_60", "depth_rate_60", "temp_slope_60", "sound_speed_slope_60",
    "batt_rate_300", "time_to_threshold",
]
ALL = STATE + TREND
CLASS_NAMES = ["STABLE", "DEGRADED", "HIGH_LOSS_RISK"]


def _trailing_sum(y: np.ndarray, w: int) -> np.ndarray:
    c = np.concatenate([[0.0], np.cumsum(y)])
    i = np.arange(1, len(y) + 1)
    return c[i] - c[np.maximum(i - w, 0)]


def rolling_slope(y: np.ndarray, w: int) -> np.ndarray:
    """Least-squares slope of the last `w` samples (per sample). Partial windows at the start."""
    y = np.asarray(y, dtype=np.float64)
    x = np.arange(len(y), dtype=np.float64)
    cnt = np.minimum(np.arange(1, len(y) + 1), w).astype(np.float64)
    sx, sy = _trailing_sum(x, w), _trailing_sum(y, w)
    sxx, sxy = _trailing_sum(x * x, w), _trailing_sum(x * y, w)
    den = cnt * sxx - sx * sx
    with np.errstate(invalid="ignore", divide="ignore"):
        slope = np.where(den > 0, (cnt * sxy - sx * sy) / den, 0.0)
    return slope


def rolling_std(y: np.ndarray, w: int) -> np.ndarray:
    y = np.asarray(y, dtype=np.float64)
    cnt = np.minimum(np.arange(1, len(y) + 1), w)
    m = _trailing_sum(y, w) / cnt
    v = _trailing_sum(y * y, w) / cnt - m * m
    return np.sqrt(np.clip(v, 0, None))


SENSOR_LIMITS = {  # physically possible ranges; readings outside are treated as sensor faults
    "depth_m": (0, 11000), "distance_km": (0, 500), "temp_c": (-3, 40), "salinity_psu": (0, 45),
    "signal_db": (0, 250), "noise_db": (0, 200), "battery_pct": (0, 100),
}
DEFAULTS = {"depth_m": 0.0, "distance_km": 0.0, "temp_c": 10.0, "salinity_psu": 35.0,
            "signal_db": 0.0, "noise_db": 80.0, "battery_pct": 0.0}


def clean_sensors(df: pd.DataFrame) -> pd.DataFrame:
    """Missing / impossible readings (dropouts, NaN, inf, glitches) -> last good value (hold), and a
    conservative default if a sensor never reported. Clean data passes through unchanged."""
    out = df.copy()
    for c, (lo, hi) in SENSOR_LIMITS.items():
        v = pd.to_numeric(out[c], errors="coerce").astype(np.float64)
        v = v.where(np.isfinite(v) & (v >= lo) & (v <= hi))
        out[c] = v.ffill().bfill().fillna(DEFAULTS[c]).astype(np.float32)
    snr = pd.to_numeric(out["snr_db"], errors="coerce").astype(np.float64)
    out["snr_db"] = snr.where(np.isfinite(snr)).fillna(out["signal_db"] - out["noise_db"]).astype(np.float32)
    return out


def make_features(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """df: one mission, sorted by t, with the raw sensor columns. Returns df + feature columns."""
    a, thr = cfg["acoustics"], cfg["labels"]["loss_snr_db"]
    out = clean_sensors(df)
    df = out
    snr, sig, noi = (df[c].to_numpy(np.float64) for c in ("snr_db", "signal_db", "noise_db"))
    out["sound_speed"] = ph.sound_speed(df.temp_c, df.salinity_psu, df.depth_m)
    out["absorption_db_km"] = ph.absorption_db_per_km(a["freq_khz"], df.temp_c, df.salinity_psu, df.depth_m, a["ph"])

    per_min = 60.0
    for w in cfg["features"]["slope_windows"]:
        out[f"snr_slope_{w}"] = rolling_slope(snr, w) * per_min
    out["snr_accel"] = out["snr_slope_10"] - out["snr_slope_60"]
    out["snr_std_30"] = rolling_std(snr, 30)
    out["snr_drop_60"] = pd.Series(snr).rolling(60, min_periods=1).max().to_numpy() - snr
    ew10 = pd.Series(snr).ewm(span=10, adjust=False).mean().to_numpy()
    ew60 = pd.Series(snr).ewm(span=60, adjust=False).mean().to_numpy()
    out["ewma_gap"] = ew10 - ew60
    for w in (30, 120):
        out[f"noise_slope_{w}"] = rolling_slope(noi, w) * per_min
        out[f"signal_slope_{w}"] = rolling_slope(sig, w) * per_min
    out["range_rate_60"] = rolling_slope(df.distance_km.to_numpy(np.float64), 60) * per_min
    out["depth_rate_60"] = rolling_slope(df.depth_m.to_numpy(np.float64), 60) * per_min
    out["temp_slope_60"] = rolling_slope(df.temp_c.to_numpy(np.float64), 60) * per_min
    out["sound_speed_slope_60"] = rolling_slope(out["sound_speed"].to_numpy(np.float64), 60) * per_min
    out["batt_rate_300"] = rolling_slope(df.battery_pct.to_numpy(np.float64), 300) * per_min

    # extrapolated seconds until the smoothed SNR crosses the loss threshold at the current 60 s trend
    fall = -out["snr_slope_60"].to_numpy() / per_min  # dB/s, positive when falling
    margin = ew10 - thr
    with np.errstate(divide="ignore", invalid="ignore"):
        tts = np.where(fall > 1e-3, margin / fall, 600.0)
    out["time_to_threshold"] = np.clip(np.where(margin <= 0, 0.0, tts), 0, 600)

    out[ALL] = out[ALL].astype(np.float32)
    return out


def make_labels(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Adds: outage (in a >=N s loss), is_onset, time_to_loss (s, 1e5 if none ahead), label (-1/0/1/2)."""
    lc = cfg["labels"]
    snr = df["gt_snr"].to_numpy()
    n = len(snr)
    below = snr < lc["loss_snr_db"]
    outage = np.zeros(n, bool)
    onsets = []
    i = 0
    while i < n:
        if below[i]:
            j = i
            while j < n and below[j]:
                j += 1
            if j - i >= lc["loss_min_seconds"]:
                outage[i:j] = True
                onsets.append(i)
            i = j
        else:
            i += 1
    # merge outages separated by a brief recovery (link never really came back)
    gap = lc.get("loss_merge_gap_s", 0)
    merged = []
    for st in onsets:
        if merged and gap:
            prev_end = np.flatnonzero(outage[:st])[-1]
            if st - prev_end <= gap:
                outage[prev_end:st] = True
                continue
        merged.append(st)
    onsets = np.asarray(merged, dtype=np.int64)
    idx = np.arange(n)
    nxt = np.searchsorted(onsets, idx, side="left")
    if len(onsets):
        ttl = np.where(nxt < len(onsets), onsets[np.minimum(nxt, len(onsets) - 1)] - idx, 1e5).astype(np.float64)
    else:
        ttl = np.full(n, 1e5)
    smooth = pd.Series(snr).rolling(10, min_periods=1).mean().to_numpy()

    label = np.zeros(n, np.int8)
    label[(ttl <= lc["degraded_horizon_s"]) | (smooth < lc["degraded_snr_db"])] = 1
    label[ttl <= lc["high_risk_horizon_s"]] = 2
    label[outage] = -1

    out = df.copy()
    out["outage"] = outage.astype(np.int8)
    out["is_onset"] = np.isin(idx, onsets).astype(np.int8)
    out["time_to_loss"] = ttl.astype(np.float32)
    out["label"] = label
    return out


def split_of(mission_id: int, split: dict) -> str:
    u = ((int(mission_id) * 2654435761) % 2**32) / 2**32
    if u < split["train"]:
        return "train"
    return "val" if u < split["train"] + split["val"] else "test"
