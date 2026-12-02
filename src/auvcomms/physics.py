"""Underwater acoustic link physics (all vectorised over numpy arrays).

References
- Mackenzie (1981) nine-term sound speed equation.
- Ainslie & McColm (1998) absorption: depends on frequency, temperature, salinity, depth, pH.
- Coates (1990) / Stojanovic (2007) ambient noise: turbulence, shipping, wind (waves), thermal.
- Passive sonar equation: SNR = SL - TL - NL (+DI, taken as 0).
"""
from __future__ import annotations

import numpy as np


def sound_speed(t_c, s_psu, depth_m):
    """Mackenzie (1981), m/s. Valid 2-30 C, 25-40 psu, 0-8000 m."""
    t, s, d = np.asarray(t_c), np.asarray(s_psu), np.asarray(depth_m)
    return (
        1448.96 + 4.591 * t - 5.304e-2 * t**2 + 2.374e-4 * t**3
        + 1.340 * (s - 35) + 1.630e-2 * d + 1.675e-7 * d**2
        - 1.025e-2 * t * (s - 35) - 7.139e-13 * t * d**3
    )


def absorption_db_per_km(f_khz, t_c, s_psu, depth_m, ph=8.0):
    """Ainslie & McColm (1998), dB/km."""
    f2 = np.asarray(f_khz, dtype=float) ** 2
    t, s = np.asarray(t_c), np.asarray(s_psu)
    z = np.asarray(depth_m) / 1000.0
    f_boric = 0.78 * np.sqrt(np.clip(s, 0, None) / 35) * np.exp(t / 26)
    f_mg = 42 * np.exp(t / 17)
    boric = 0.106 * f_boric * f2 / (f_boric**2 + f2) * np.exp((ph - 8) / 0.56)
    mgso4 = 0.52 * (1 + t / 43) * (s / 35) * f_mg * f2 / (f_mg**2 + f2) * np.exp(-z / 6)
    water = 0.00049 * f2 * np.exp(-(t / 27 + z / 17))
    return boric + mgso4 + water


def transmission_loss_db(range_km, alpha_db_km, k=1.5):
    r_m = np.maximum(np.asarray(range_km) * 1000.0, 1.0)
    return k * 10 * np.log10(r_m) + alpha_db_km * r_m / 1000.0


def ambient_noise_psd_db(f_khz, wind_mps, shipping=0.5):
    """Noise power spectral density, dB re 1 uPa^2/Hz."""
    f = float(f_khz)
    lf = np.log10(f)
    turb = 17 - 30 * lf
    ship = 40 + 20 * (np.asarray(shipping) - 0.5) + 26 * lf - 60 * np.log10(f + 0.03)
    wind = 50 + 7.5 * np.sqrt(np.clip(wind_mps, 0, None)) + 20 * lf - 40 * np.log10(f + 0.4)
    therm = -15 + 20 * lf
    lin = 10 ** (turb / 10) + 10 ** (ship / 10) + 10 ** (wind / 10) + 10 ** (therm / 10)
    return 10 * np.log10(lin)


def noise_level_db(f_khz, bandwidth_hz, wind_mps, shipping=0.5, extra_db=None):
    """In-band noise level. `extra_db` = transient sources (passing ship), power-added."""
    nl = ambient_noise_psd_db(f_khz, wind_mps, shipping) + 10 * np.log10(bandwidth_hz)
    if extra_db is not None:
        nl = 10 * np.log10(10 ** (nl / 10) + 10 ** (np.asarray(extra_db) / 10))
    return nl


def shadow_penalty_db(c_station, c_vehicle, range_km, max_db=12.0):
    """Heuristic refraction/multipath loss: grows with the sound-speed contrast between the two ends
    of the path (i.e. when a thermocline separates them) and with range. Documented as a simplification
    of ray-traced propagation (e.g. Bellhop)."""
    contrast = np.clip(np.abs(np.asarray(c_station) - np.asarray(c_vehicle)) / 30.0, 0, 1)
    return max_db * contrast * (1 - np.exp(-np.asarray(range_km) / 2.0))


def battery_sag_db(battery_frac):
    """Transmit power drops once the pack is below 30 %: up to -12 dB at empty."""
    b = np.asarray(battery_frac)
    return np.where(b < 0.3, (0.3 - b) / 0.3 * 12.0, 0.0)
