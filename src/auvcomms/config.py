from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"
JAVA_HOME = "/opt/homebrew/opt/openjdk@17"


def load(path: Path | None = None) -> dict:
    with open(path or ROOT / "config.yaml") as f:
        cfg = yaml.safe_load(f)
    if os.environ.get("AUV_N_MISSIONS"):  # quick smoke runs: AUV_N_MISSIONS=64 python scripts/...
        cfg["data"]["n_missions"] = int(os.environ["AUV_N_MISSIONS"])
    return cfg


def spark_session(cfg: dict, app: str):
    """Local Spark tuned for an 8 GB laptop; shuffle spill stays inside the project (counted by the budget)."""
    import sys

    os.environ.setdefault("JAVA_HOME", JAVA_HOME)
    os.environ["PYSPARK_PYTHON"] = sys.executable          # workers must match the driver's Python
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    from pyspark.sql import SparkSession

    tmp = ROOT / ".spark-tmp"
    tmp.mkdir(exist_ok=True)
    s = cfg["spark"]
    return (
        SparkSession.builder.master(s["master"])
        .appName(app)
        .config("spark.driver.memory", s["driver_memory"])
        .config("spark.sql.shuffle.partitions", s["shuffle_partitions"])
        .config("spark.local.dir", str(tmp))
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
        .config("spark.sql.execution.arrow.maxRecordsPerBatch", 20000)
        .config("spark.ui.showConsoleProgress", "true")
        .getOrCreate()
    )


def stop_spark(spark) -> None:
    """Stop Spark and delete its shuffle/spill folder so temp files never count against the disk budget."""
    import shutil

    spark.stop()
    shutil.rmtree(ROOT / ".spark-tmp", ignore_errors=True)
