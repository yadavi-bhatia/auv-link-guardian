"""Turns the model's risk class into an operator action using battery and geometry.

Actions: CONTINUE, MONITOR, DEPLOY_RELAY, RETURN_TO_STATION, AUTONOMOUS_RETURN.

Order of rules (first match wins):
1. Link already lost      -> the station can no longer command the vehicle, so the onboard fallback applies:
                             AUTONOMOUS_RETURN (pre-programmed behaviour), whatever the battery.
2. Battery too low to get home safely -> RETURN_TO_STATION, even if the link is fine.
3. HIGH_LOSS_RISK          -> RETURN_TO_STATION if battery is marginal, else DEPLOY_RELAY.
4. DEGRADED                -> MONITOR.
5. STABLE                  -> CONTINUE.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

CRUISE_KM_PER_MIN = 1.8 * 60 / 1000  # 1.8 m/s
RESERVE_PCT = 10.0
MARGIN_PCT = 5.0
MIN_DRAIN_PCT_PER_MIN = 0.05


@dataclass
class Advice:
    action: str
    reason: str
    battery_needed_pct: float


def _num(row: dict, key: str, default: float = 0.0) -> float:
    v = row.get(key, default)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def battery_to_return(distance_km: float, drain_pct_per_min: float) -> float:
    minutes = max(distance_km, 0.0) / CRUISE_KM_PER_MIN
    return minutes * max(drain_pct_per_min, MIN_DRAIN_PCT_PER_MIN) * 1.3 + RESERVE_PCT  # 30 % margin + reserve


def recommend(risk: int, row: dict, ttl_s: float | None = None, link_lost: bool = False) -> Advice:
    dist = _num(row, "distance_km")
    batt = _num(row, "battery_pct", 100.0)
    need = battery_to_return(dist, -_num(row, "batt_rate_300"))

    if link_lost:
        return Advice("AUTONOMOUS_RETURN",
                      "Link lost: the vehicle cannot hear commands, so its onboard fallback steers back toward the "
                      "station until contact is regained.", need)
    if batt <= need:
        return Advice("RETURN_TO_STATION",
                      f"Battery {batt:.0f}% is at or below the {need:.0f}% needed to get home from {dist:.1f} km.", need)
    if risk == 2:
        eta = f" in ~{ttl_s:.0f} s" if ttl_s is not None and math.isfinite(ttl_s) and ttl_s < 900 else ""
        if batt <= need + MARGIN_PCT:
            return Advice("RETURN_TO_STATION",
                          f"Link loss expected{eta} and battery {batt:.0f}% is close to the {need:.0f}% needed to get home.",
                          need)
        cause = "rising background noise" if _num(row, "noise_slope_120") > 1.0 else (
            "thermocline / refraction" if abs(_num(row, "temp_slope_60")) > 0.3 else "range")
        return Advice("DEPLOY_RELAY",
                      f"Link loss expected{eta} ({cause}); battery {batt:.0f}% is enough to continue with a relay node.",
                      need)
    if risk == 1:
        why = "SNR trending down" if _num(row, "snr_slope_60") < -0.5 else "SNR margin is thin"
        return Advice("MONITOR", f"{why}; avoid moving further out or deeper.", need)
    return Advice("CONTINUE", "Link stable.", need)
