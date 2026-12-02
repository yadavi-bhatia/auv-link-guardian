"""Stage 5: train static + time-sensitive models, tune on validation missions, report on unseen test missions."""
import json
import time

import joblib
import numpy as np
import pandas as pd

from auvcomms import budget, config
from auvcomms.evaluate import class_metrics, event_metrics, load_missions, sample_train, tune_threshold
from auvcomms.features import ALL
from auvcomms.models import GBM, Blocks, RFFSVM, SparkLR, WeightedKNN

COLS = ALL + ["mission_id", "t", "label", "time_to_loss", "outage", "is_onset"]
PER_CLASS = 200_000  # stratified training sample: ~200k rows of each class


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def evaluate(model, df, theta, cfg):
    s = model.scores(df)
    return {**event_metrics(df, s[:, 2], theta, cfg), **class_metrics(df, s, theta), "theta": theta}


def tune(model, val, cfg):
    s = model.scores(val)
    th = tune_threshold(val, s[:, 2], cfg)
    return th, event_metrics(val, s[:, 2], th, cfg)


def add_spark_lr(cfg):
    """Score the Spark MLlib model after the fact and append it to results.json."""
    m = cfg["model"]
    val = load_missions("val", m["val_missions"], COLS)
    test = load_missions("test", m["test_missions"], COLS)
    z = np.load(config.MODELS / "spark_lr.npz")
    lr = SparkLR(z["coef"], z["intercept"])
    th = tune(lr, val, cfg)[0]
    path = config.REPORTS / "results.json"
    out = json.loads(path.read_text())
    out["results"]["spark_lr_full_data"] = evaluate(lr, test, th, cfg)
    path.write_text(json.dumps(out, indent=2))
    log("spark_lr_full_data", out["results"]["spark_lr_full_data"])


if __name__ == "__main__":
    import sys

    cfg = config.load()
    if "--add-spark-lr" in sys.argv:
        add_spark_lr(cfg)
        raise SystemExit
    m = cfg["model"]
    stats = json.loads((config.REPORTS / "dataset_stats.json").read_text())
    train_frac = cfg["data"]["split"]["train"]
    frac = {int(k): min(1.0, PER_CLASS / (v * train_frac)) for k, v in stats["labels"].items() if int(k) >= 0}

    log("sampling training rows", frac)
    train = sample_train(frac, COLS)
    log(f"train sample {len(train):,} rows", train.label.value_counts().to_dict())
    val = load_missions("val", m["val_missions"], COLS)
    test = load_missions("test", m["test_missions"], COLS)
    log(f"val {val.mission_id.nunique()} missions / {len(val):,} rows; test {test.mission_id.nunique()} / {len(test):,}")
    blocks = Blocks().fit(train)
    knn_train = train.sample(n=min(300_000, len(train)), random_state=0)

    # ---------- model selection on validation missions (also serves as the ablation study) ----------
    grid = []
    candidates = [("knn", WeightedKNN(alpha=1.0, name="knn_static"))]
    for a in (0.4, 0.6):
        for g in (0.0, 3.0):
            candidates.append(("knn", WeightedKNN(alpha=a, tau=60, gamma=g, name=f"knn_ts_a{a}_g{g}")))
    candidates.append(("svm", RFFSVM(alpha=1.0, name="svm_static")))
    for a in (0.4, 0.6):
        candidates.append(("svm", RFFSVM(alpha=a, name=f"svm_ts_a{a}")))

    fitted = {}
    for fam, mdl in candidates:
        t0 = time.time()
        mdl.fit(knn_train if fam == "knn" else train, blocks)
        th, vm = tune(mdl, val, cfg)
        fitted[mdl.name] = (mdl, th)
        grid.append({"model": mdl.name, "family": fam, "alpha": mdl.alpha, "gamma": getattr(mdl, "gamma", None),
                     "theta": th, **vm, "fit_eval_s": round(time.time() - t0)})
        log(mdl.name, {k: round(v, 2) if isinstance(v, float) else v for k, v in grid[-1].items()})
    pd.DataFrame(grid).to_csv(config.REPORTS / "validation_grid.csv", index=False)

    def best(prefix):
        rows = [g for g in grid if g["model"].startswith(prefix)]
        return max(rows, key=lambda g: (g["mean_lead_s"], -g["false_alarms_per_h"]))["model"]

    chosen = {"knn_static": "knn_static", "knn_time_sensitive": best("knn_ts"),
              "svm_static": "svm_static", "svm_time_sensitive": best("svm_ts")}
    final = {k: fitted[v] for k, v in chosen.items()}

    t0 = time.time()
    gbm = GBM().fit(train)
    final["gbm_all_features"] = (gbm, tune(gbm, val, cfg)[0])
    log(f"gbm trained in {time.time()-t0:.0f}s")
    lr_path = config.MODELS / "spark_lr.npz"
    if lr_path.exists():
        z = np.load(lr_path)
        lr = SparkLR(z["coef"], z["intercept"])
        final["spark_lr_full_data"] = (lr, tune(lr, val, cfg)[0])

    # ---------- unseen test missions ----------
    results = {}
    for name, (mdl, th) in final.items():
        results[name] = evaluate(mdl, test, th, cfg)
        r = results[name]
        log(f"TEST {name:22s} lead mean {r['mean_lead_s']:.0f}s median {r['median_lead_s']:.0f}s "
            f"warned>=30s {r['warned_30s_pct']:.0f}% FA/h {r['false_alarms_per_h']:.2f} macroF1 {r['macro_f1']:.3f}")
    out = {"chosen_configs": chosen, "test_missions": int(test.mission_id.nunique()),
           "test_rows": len(test), "train_sample_rows": len(train), "results": results}
    (config.REPORTS / "results.json").write_text(json.dumps(out, indent=2))

    # ---------- persist what the demo needs ----------
    joblib.dump({"blocks": blocks, "models": {k: final[k] for k in ("knn_time_sensitive", "knn_static",
                                                                       "svm_time_sensitive", "svm_static")}},
                config.MODELS / "models.joblib", compress=3)
    budget.check(cfg, 0, "after training")
