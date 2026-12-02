"""One AUV mission = 1 Hz telemetry for `mission_seconds`, driven by a real WOA ocean profile.

Columns prefixed `gt_` are hidden ground truth (used for labels / analysis, never as model inputs).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import lfilter

from . import physics as ph

RAW_COLUMNS = [
    "mission_id", "t", "x_km", "y_km", "distance_km", "depth_m", "temp_c", "salinity_psu",
    "signal_db", "noise_db", "snr_db", "battery_pct", "profile_lat", "profile_lon",
    "gt_snr", "gt_wind_mps", "gt_ship_db", "gt_shadow_db",
]


def _segments(rng, n, lo, hi):
    edges = [0]
    while edges[-1] < n:
        edges.append(edges[-1] + int(rng.uniform(lo, hi)))
    edges[-1] = n
    return list(zip(edges[:-1], edges[1:]))


def simulate_mission(mission_id: int, profiles: dict, cfg: dict, overrides: dict | None = None) -> pd.DataFrame:
    o = overrides or {}
    a = cfg["acoustics"]
    n = int(o.get("seconds", cfg["data"]["mission_seconds"]))
    rng = np.random.default_rng([cfg["data"]["seed"], int(mission_id)])
    t = np.arange(n, dtype=np.float64)

    # ---- ocean: one real WOA column -------------------------------------------------------------
    p = int(o.get("profile", rng.integers(len(profiles["bottom"]))))
    zg, tg, sg = profiles["depth"], profiles["temp"][p], profiles["salt"][p]
    max_depth = float(min(profiles["bottom"][p] - 20.0, 1000.0))

    # ---- horizontal track -----------------------------------------------------------------------
    speed = rng.uniform(1.2, 2.5) / 1000.0  # km/s
    style = o.get("style", rng.choice(["outbound", "patrol", "out_and_back"], p=[0.55, 0.30, 0.15]))
    r0, th0 = rng.uniform(0.2, 2.0), rng.uniform(0, 2 * np.pi)
    x, y = np.empty(n), np.empty(n)
    cx, cy = r0 * np.cos(th0), r0 * np.sin(th0)
    for s0, s1 in _segments(rng, n, 120, 600):
        bearing = np.arctan2(cy, cx)
        if style == "outbound" or (style == "out_and_back" and s0 < n / 2):
            delta = rng.normal(0, np.radians(50))
        elif style == "out_and_back":
            delta = rng.normal(np.pi, np.radians(30))
        else:
            delta = rng.uniform(-np.pi, np.pi)
        k = np.arange(s1 - s0)
        x[s0:s1] = cx + speed * np.cos(bearing + delta) * k
        y[s0:s1] = cy + speed * np.sin(bearing + delta) * k
        cx, cy = x[s1 - 1] + speed * np.cos(bearing + delta), y[s1 - 1] + speed * np.sin(bearing + delta)
    dist = np.maximum(np.hypot(x, y), 0.05)

    # ---- depth: dive between random target depths at 0.4 m/s ----------------------------------
    depth = np.empty(n)
    d = rng.uniform(5, 40)
    targets = np.empty(n)
    for s0, s1 in _segments(rng, n, 200, 900):
        targets[s0:s1] = rng.uniform(15, max(max_depth, 30))
    if "dive_to" in o:  # demo: force a dive through the thermocline at a given time
        when, to = o["dive_to"]
        targets[int(when):] = min(to, max_depth)
    for i in range(n):
        d += np.clip(targets[i] - d, -0.4, 0.4)
        depth[i] = d
    wave = rng.uniform(2, 15) * np.sin(2 * np.pi * t / rng.uniform(600, 1800) + rng.uniform(0, 6.3))
    z_eff = np.clip(depth + wave, 0, None)  # internal waves heave the water column past the vehicle

    temp = np.interp(z_eff, zg, tg)
    salt = np.interp(z_eff, zg, sg)
    zs = a["station_depth_m"]
    t_st, s_st = np.interp(zs, zg, tg), np.interp(zs, zg, sg)
    c_station = ph.sound_speed(t_st, s_st, zs)
    c_vehicle = ph.sound_speed(temp, salt, depth)

    # ---- weather & traffic ------------------------------------------------------------------------
    wind = rng.uniform(1, 9) + np.cumsum(rng.normal(0, 0.02, n))
    storm_start = o.get("storm_start", rng.uniform(0, n) if rng.random() < 0.35 else None)
    if storm_start is not None:
        ramp, amp = rng.uniform(600, 1500), o.get("storm_strength", rng.uniform(6, 15))
        wind = wind + amp * np.clip((t - storm_start) / ramp, 0, 1)
    wind = np.clip(wind, 0, 30)
    shipping = rng.uniform(0.1, 0.9)

    base_nl = ph.noise_level_db(a["freq_khz"], a["bandwidth_hz"], wind, shipping)
    ships = o.get("ship_times", list(rng.uniform(-300, n + 300, rng.poisson(0.8))))
    ship_lin = np.zeros(n)
    for tc in ships:
        sigma, peak = rng.uniform(60, 300), base_nl.mean() + rng.uniform(5, 22)
        ship_lin += 10 ** (peak / 10) * np.exp(-(((t - tc) / sigma) ** 2))
    nl = 10 * np.log10(10 ** (base_nl / 10) + ship_lin)

    # ---- battery ----------------------------------------------------------------------------------
    b0 = o.get("battery0", rng.uniform(0.12, 1.0))
    drain_per_h = rng.uniform(0.04, 0.25) * (speed * 1000 / 1.8)
    batt = np.clip(b0 - drain_per_h * t / 3600, 0, 1)

    # ---- link budget ------------------------------------------------------------------------------
    alpha = ph.absorption_db_per_km(a["freq_khz"], (t_st + temp) / 2, (s_st + salt) / 2, (zs + depth) / 2, a["ph"])
    shadow = ph.shadow_penalty_db(c_station, c_vehicle, dist, a["shadow_max_db"])
    tl = ph.transmission_loss_db(dist, alpha, a["spreading_k"]) + shadow
    rho, sd = a["fading_rho"], a["fading_std_db"]
    fading = lfilter([1.0], [1.0, -rho], rng.normal(0, sd * np.sqrt(1 - rho**2), n))
    sl = a["source_level_db"] - ph.battery_sag_db(batt)
    rl = sl - tl + fading
    snr_true = rl - nl

    # ---- sensor readings (noisy) -----------------------------------------------------------------
    signal_m = rl + rng.normal(0, 1.0, n)
    noise_m = nl + rng.normal(0, 1.0, n)
    f32 = np.float32
    return pd.DataFrame({
        "mission_id": np.full(n, mission_id, np.int32),
        "t": t.astype(np.int32),
        "x_km": x.astype(f32), "y_km": y.astype(f32),
        "distance_km": (dist + rng.normal(0, 0.01, n)).astype(f32),
        "depth_m": (depth + rng.normal(0, 0.5, n)).astype(f32),
        "temp_c": (temp + rng.normal(0, 0.02, n)).astype(f32),
        "salinity_psu": (salt + rng.normal(0, 0.01, n)).astype(f32),
        "signal_db": signal_m.astype(f32),
        "noise_db": noise_m.astype(f32),
        "snr_db": (signal_m - noise_m).astype(f32),
        "battery_pct": np.round(batt * 100, 1).astype(f32),
        "profile_lat": np.full(n, profiles["lat"][p], f32),
        "profile_lon": np.full(n, profiles["lon"][p], f32),
        "gt_snr": snr_true.astype(f32),
        "gt_wind_mps": wind.astype(f32),
        "gt_ship_db": (nl - base_nl).astype(f32),
        "gt_shadow_db": shadow.astype(f32),
    })
