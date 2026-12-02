"""Backend contract for the web demo (skipped until models are trained)."""
import pytest

from auvcomms import config

pytestmark = pytest.mark.skipif(not (config.MODELS / "models.joblib").exists(), reason="train models first")


def test_scenario_endpoint_returns_aligned_series():
    from fastapi.testclient import TestClient

    from app.server import app

    c = TestClient(app)
    assert c.get("/").status_code == 200
    meta = c.get("/api/meta").json()
    assert "arabian" in meta["locations"]
    r = c.post("/api/scenario", json={"location": "arabian", "minutes": 15, "storm_min": 2, "family": "knn"})
    assert r.status_code == 200
    d = r.json()
    n = len(d["t"])
    assert n == 900
    for k in ("snr", "depth", "distance", "battery", "action", "reason"):
        assert len(d[k]) == n
    assert len(d["ts"]["pred"]) == n and len(d["static"]["alert"]) == n
    assert set(d["action"]) <= {"CONTINUE", "MONITOR", "DEPLOY_RELAY", "RETURN_TO_STATION"}
