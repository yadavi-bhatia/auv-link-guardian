"""Demo backend: serves the web UI and runs scenarios with the real simulator + trained models.

Run:  make web     (or)  .venv/bin/uvicorn app.server:app --port 8000
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auvcomms import config, scenario

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="AUV Link Guardian")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Scenario(BaseModel):
    location: str = "arabian"
    seed: int = Field(3, ge=0, le=99999)
    minutes: int = Field(45, ge=10, le=60)
    battery: int = Field(70, ge=5, le=100)
    storm_min: float | None = 15
    ship_min: float | None = None
    dive_min: float | None = None
    dive_depth: float = Field(400, ge=50, le=1000)
    family: str = Field("knn", pattern="^(knn|svm)$")
    dropout_min: float | None = None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    rep = config.REPORTS
    read = lambda p: json.loads(p.read_text()) if p.exists() else None  # noqa: E731
    grid = rep / "validation_grid.csv"
    return {
        "locations": {k: {"name": v[0], "blurb": v[1]} for k, v in scenario.LOCATIONS.items()},
        "stats": read(rep / "dataset_stats.json"),
        "results": read(rep / "results.json"),
        "spark_lr": read(rep / "spark_lr.json"),
        "grid": pd.read_csv(grid).astype(object).where(lambda d: d.notna(), None).to_dict("records") if grid.exists() else None,
        "analysis": read(rep / "analysis.json"),
        "config": {"loss_db": scenario.CFG["labels"]["loss_snr_db"],
                   "fa_target": scenario.CFG["model"]["target_false_alarms_per_hour"]},
    }


@app.post("/api/scenario")
def run(s: Scenario):
    if s.location not in scenario.LOCATIONS:
        s.location = "arabian"
    return scenario.run(**s.model_dump())
