"""Stage 2 (Spark): simulate N missions in parallel -> data/raw (Parquet).

spark.range(N) is split into partitions; each Python worker simulates its missions with the physics
model and streams them back as Arrow batches (mapInPandas). No data is collected on the driver.
"""
import time

import pandas as pd

from auvcomms import budget, config
from auvcomms.ocean import load_profiles
from auvcomms.simulate import simulate_mission
from auvcomms.sparkutil import ddl, parquet_bytes_per_row

if __name__ == "__main__":
    cfg = config.load()
    n = cfg["data"]["n_missions"]
    P = load_profiles()
    pilot = pd.concat([simulate_mission(m, P, cfg) for m in range(10)])
    bpr = parquet_bytes_per_row(pilot)
    budget.check(cfg, int(bpr * n * cfg["data"]["mission_seconds"] * 1.1), "generate")
    schema = ddl(pilot)

    def gen(batches):
        profiles = load_profiles()
        for b in batches:
            for mid in b["id"]:
                yield simulate_mission(int(mid), profiles, cfg)

    spark = config.spark_session(cfg, "auv-generate")
    t0 = time.time()
    (spark.range(0, n, numPartitions=cfg["spark"]["generate_partitions"])
        .mapInPandas(gen, schema)
        .write.mode("overwrite").parquet(str(config.DATA / "raw")))
    rows = spark.read.parquet(str(config.DATA / "raw")).count()
    print(f"generated {rows:,} rows from {n:,} missions in {time.time()-t0:.0f} s")
    budget.check(cfg, 0, "after generate")
    config.stop_spark(spark)
