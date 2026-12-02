"""Stage 4 (Spark MLlib): multinomial logistic regression on the FULL training split (~20M rows).

Shows the pipeline trains at big-data scale; coefficients are exported so the model is scored in numpy.
"""
import json
import time

import numpy as np

from auvcomms import config
from auvcomms.features import ALL

if __name__ == "__main__":
    cfg = config.load()
    from pyspark.ml.classification import LogisticRegression
    from pyspark.ml.feature import VectorAssembler
    from pyspark.sql import functions as F

    cfg["spark"]["master"] = "local[4]"  # 8 concurrent tasks x 28-dim gradients overflowed a 3 GB heap
    spark = config.spark_session(cfg, "auv-spark-lr")
    f = spark.read.parquet(str(config.DATA / "features")).where("split = 'train' AND label >= 0")
    counts = {r["label"]: r["count"] for r in f.groupBy("label").count().collect()}
    n = sum(counts.values())
    wexpr = F.when(F.col("label") == 0, n / (3 * counts[0])).when(F.col("label") == 1, n / (3 * counts[1])) \
             .otherwise(n / (3 * counts[2]))
    data = VectorAssembler(inputCols=ALL, outputCol="features").transform(f.withColumn("w", wexpr)) \
        .select("features", F.col("label").cast("double").alias("label"), "w")
    t0 = time.time()
    lr = LogisticRegression(family="multinomial", weightCol="w", maxIter=30, regParam=1e-4,
                            standardization=True, aggregationDepth=3)
    m = lr.fit(data)
    np.savez(config.MODELS / "spark_lr.npz", coef=m.coefficientMatrix.toArray(), intercept=m.interceptVector.toArray())
    info = {"train_rows": n, "class_counts": counts, "seconds": round(time.time() - t0), "iterations": m.summary.totalIterations}
    (config.REPORTS / "spark_lr.json").write_text(json.dumps(info, indent=2))
    print(info)
    config.stop_spark(spark)
