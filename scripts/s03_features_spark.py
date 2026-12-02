"""Stage 3 (Spark): per-mission causal features + forecast labels + mission-level split -> data/features.

Also writes dataset statistics computed with Spark SQL to reports/dataset_stats.json.
"""
import json
import time

import pandas as pd

from auvcomms import budget, config
from auvcomms.features import make_features, make_labels, split_of
from auvcomms.ocean import load_profiles
from auvcomms.simulate import simulate_mission
from auvcomms.sparkutil import ddl, parquet_bytes_per_row

DROP = ["x_km", "y_km"]


def process(pdf: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    pdf = pdf.sort_values("t").reset_index(drop=True)
    out = make_labels(make_features(pdf, cfg), cfg).drop(columns=DROP)
    out["split"] = split_of(int(pdf["mission_id"].iloc[0]), cfg["data"]["split"])
    return out


if __name__ == "__main__":
    cfg = config.load()
    P = load_profiles()
    pilot = pd.concat([process(simulate_mission(m, P, cfg), cfg) for m in range(5)])
    rows = cfg["data"]["n_missions"] * cfg["data"]["mission_seconds"]
    shuffle = budget.du(config.DATA / "raw")  # groupBy spills about one copy of the raw data
    budget.check(cfg, int(parquet_bytes_per_row(pilot) * rows * 1.1) + shuffle, "features")

    spark = config.spark_session(cfg, "auv-features")
    t0 = time.time()
    raw = spark.read.parquet(str(config.DATA / "raw"))
    feats = raw.groupBy("mission_id").applyInPandas(lambda p: process(p, cfg), ddl(pilot))
    feats.write.mode("overwrite").partitionBy("split").parquet(str(config.DATA / "features"))
    print(f"features written in {time.time()-t0:.0f} s")

    f = spark.read.parquet(str(config.DATA / "features"))
    f.createOrReplaceTempView("f")
    by_split = spark.sql("""
        SELECT split, COUNT(*) rows, COUNT(DISTINCT mission_id) missions, SUM(is_onset) loss_events,
               AVG(CASE WHEN outage=1 THEN 1.0 ELSE 0 END) outage_share
        FROM f GROUP BY split ORDER BY split""").toPandas()
    labels = spark.sql("SELECT label, COUNT(*) n FROM f GROUP BY label ORDER BY label").toPandas()
    per_mission = spark.sql("""
        SELECT AVG(has_loss) frac_missions_with_loss, AVG(max_km) mean_max_range_km, AVG(min_batt) mean_end_battery
        FROM (SELECT mission_id, MAX(is_onset) has_loss, MAX(distance_km) max_km, MIN(battery_pct) min_batt
              FROM f GROUP BY mission_id)""").toPandas()
    locs = spark.sql("SELECT COUNT(DISTINCT profile_lat, profile_lon) n FROM f").first()["n"]
    stats = {
        "rows": int(by_split.rows.sum()),
        "by_split": by_split.to_dict("records"),
        "labels": {int(r.label): int(r.n) for r in labels.itertuples()},
        "per_mission": per_mission.iloc[0].to_dict(),
        "distinct_ocean_locations": int(locs),
        "parquet_gb": {d: round(budget.du(config.DATA / d) / budget.GB, 3) for d in ("raw", "features")},
    }
    (config.REPORTS / "dataset_stats.json").write_text(json.dumps(stats, indent=2, default=float))
    print(json.dumps(stats, indent=2, default=float))
    budget.check(cfg, 0, "after features")
    config.stop_spark(spark)
