import numpy as np
import pandas as pd
import pytest

from auvcomms import config, physics as ph
from auvcomms.evaluate import _persistent
from auvcomms.features import ALL, make_features, make_labels, rolling_slope

CFG = config.load()


def test_mackenzie_reference_value():
    assert ph.sound_speed(10, 35, 0) == pytest.approx(1489.80, abs=0.05)


def test_absorption_12khz_is_about_1_3_db_per_km():
    assert 1.1 < ph.absorption_db_per_km(12, 10, 35, 100) < 1.6


def test_noise_rises_with_wind_and_loss_with_range():
    assert ph.noise_level_db(12, 4000, 20) > ph.noise_level_db(12, 4000, 3) + 10
    tl = ph.transmission_loss_db(np.array([1, 2, 5, 10]), 1.3)
    assert np.all(np.diff(tl) > 0)


def test_rolling_slope_recovers_a_line():
    y = 3.0 * np.arange(200) + 5
    assert np.allclose(rolling_slope(y, 30)[30:], 3.0)


def _fake_mission(snr):
    n = len(snr)
    return pd.DataFrame({
        "mission_id": 1, "t": np.arange(n), "snr_db": snr, "signal_db": snr + 80.0, "noise_db": np.full(n, 80.0),
        "distance_km": np.linspace(1, 5, n), "depth_m": np.full(n, 50.0), "temp_c": np.full(n, 15.0),
        "salinity_psu": np.full(n, 35.0), "battery_pct": np.linspace(80, 70, n), "gt_snr": snr,
    })


def test_features_are_causal():
    rng = np.random.default_rng(0)
    snr = 20 + rng.normal(0, 1, 600)
    a = make_features(_fake_mission(snr), CFG)
    snr2 = snr.copy()
    snr2[400:] -= 30  # change only the future
    b = make_features(_fake_mission(snr2), CFG)
    assert np.allclose(a[ALL].iloc[:400], b[ALL].iloc[:400])


def test_labels_and_time_to_loss():
    snr = np.full(1000, 20.0)
    snr[500:560] = 0.0  # one 60 s outage starting at t=500
    lab = make_labels(_fake_mission(snr), CFG)
    assert lab.is_onset.sum() == 1 and lab.is_onset.iloc[500] == 1
    assert lab.time_to_loss.iloc[450] == 50
    assert lab.label.iloc[450] == 2          # within 60 s -> high risk
    assert lab.label.iloc[400] == 1          # within 180 s -> degraded
    assert lab.label.iloc[100] == 0
    assert (lab.label.iloc[500:560] == -1).all()


def test_short_dips_are_not_losses_and_close_outages_merge():
    snr = np.full(1000, 20.0)
    snr[100:105] = 0.0                       # 5 s dip: not a loss
    snr[300:320] = 0.0
    snr[340:360] = 0.0                       # 20 s recovery -> same outage
    lab = make_labels(_fake_mission(snr), CFG)
    assert lab.is_onset.sum() == 1 and lab.outage.iloc[100] == 0 and lab.outage.iloc[330] == 1


def test_alert_persistence():
    x = np.array([1, 1, 0, 1, 1, 1, 1], bool)
    assert _persistent(x, 3).tolist() == [False, False, False, False, False, True, True]


def test_clean_data_is_unchanged_by_sensor_cleaning():
    from auvcomms.features import clean_sensors
    d = _fake_mission(20 + np.random.default_rng(1).normal(0, 1, 300))
    c = clean_sensors(d)
    for col in ("depth_m", "distance_km", "temp_c", "battery_pct", "snr_db"):
        assert np.allclose(c[col], d[col].astype(np.float32))


def test_dropouts_and_glitches_do_not_break_features():
    d = _fake_mission(20 + np.random.default_rng(2).normal(0, 1, 600))
    d.loc[100:130, ["signal_db", "noise_db", "snr_db"]] = np.nan   # modem dropout
    d.loc[200, "depth_m"] = -999.0                                  # impossible reading
    d.loc[300, "temp_c"] = np.inf
    d.loc[0:20, "battery_pct"] = np.nan                             # sensor not reporting yet
    f = make_features(d, CFG)
    assert np.isfinite(f[ALL].to_numpy()).all()
    assert f.depth_m.iloc[200] == pytest.approx(50.0)


def test_decision_rules():
    from auvcomms.decision import recommend
    row = {"distance_km": 6.0, "battery_pct": 12.0, "batt_rate_300": -0.2}
    assert recommend(0, row).action == "RETURN_TO_STATION"          # battery first, even when stable
    assert recommend(2, {**row, "battery_pct": 90}).action == "DEPLOY_RELAY"
    assert recommend(2, row, link_lost=True).action == "AUTONOMOUS_RETURN"
    assert recommend(1, {"distance_km": 1, "battery_pct": 90}).action == "MONITOR"
    assert recommend(0, {"distance_km": float("nan"), "battery_pct": None}).action == "CONTINUE"
