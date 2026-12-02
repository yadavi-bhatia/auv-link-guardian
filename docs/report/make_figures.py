"""Figures for the project report (print-friendly, white background).   python docs/report/make_figures.py"""
import csv
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
R = ROOT / "reports"
OUT = pathlib.Path(__file__).parent / "fig"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times"], "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.axisbelow": True, "savefig.dpi": 200, "savefig.bbox": "tight"})
TEAL, GREY, DARK, BLUE, RED, AMBER, GREEN = "#1A9E93", "#9AA7B8", "#4A5A70", "#3C7DD9", "#D64545", "#E39B2D", "#2E9E6A"

res = json.loads((R / "results.json").read_text())["results"]
ana = json.loads((R / "analysis.json").read_text())
stats = json.loads((R / "dataset_stats.json").read_text())


def label_bars(ax, bars, fmt="{:.0f}"):
    for b in bars:
        ax.annotate(fmt.format(b.get_height()), (b.get_x() + b.get_width() / 2, b.get_height()),
                    ha="center", va="bottom", fontsize=9, xytext=(0, 2), textcoords="offset points")


# ---------------------------------------------------------------- 1. architecture
def architecture():
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.set_xlim(0, 11); ax.set_ylim(0, 5.2); ax.axis("off")

    def box(x, y, w, h, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=color + "22", ec=color, lw=1.6))
        ax.text(x + w / 2, y + h - 0.25, title, ha="center", va="top", fontsize=11.5, weight="bold")
        ax.text(x + w / 2, y + h - 0.62, body, ha="center", va="top", fontsize=9.2, linespacing=1.35)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", lw=1.4, color="#333"))

    ax.text(5.5, 5.05, "Offline: big-data training pipeline (Apache Spark)", ha="center", fontsize=12, weight="bold")
    top = [("NOAA WOA 2023", "Temperature + salinity\n38,143 ocean columns\n(1°, annual)", BLUE),
           ("Spark simulation", "mapInPandas\n8,000 missions × 3,600 s\nsonar-equation physics", BLUE),
           ("Spark features", "groupBy.applyInPandas\n28 causal features\n+ forecast labels", BLUE),
           ("Parquet store", "28.8 M rows · 4.9 GB\nsplit by mission\n70 / 15 / 15", BLUE),
           ("Model training", "TS-SVM, TS-KNN, static\nbaselines, GBM,\nSpark MLlib LR (18 M)", TEAL)]
    for i, (t, b, c) in enumerate(top):
        box(0.1 + i * 2.2, 2.95, 1.95, 1.85, t, b, c)
        if i < 4:
            arrow(0.1 + i * 2.2 + 1.97, 3.85, 0.1 + (i + 1) * 2.2 - 0.02, 3.85)
    ax.text(3.3, 2.55, "Online: live inference at 1 Hz (FastAPI web application)", ha="center", fontsize=12, weight="bold")
    bot = [("AUV sensors", "depth, distance, temp,\nsalinity, signal, noise,\nbattery", GREY),
           ("Sensor cleaning", "range checks,\nforward-fill of\nmissing readings", GREY),
           ("Same feature code", "state block (10)\ntrend block (18)\n≈ 12 ms / sample", GREY),
           ("Risk model", "STABLE / DEGRADED /\nHIGH LOSS RISK\n+ time-to-loss", TEAL),
           ("Decision layer", "CONTINUE, MONITOR,\nDEPLOY RELAY,\nRETURN", RED)]
    for i, (t, b, c) in enumerate(bot):
        box(0.1 + i * 2.2, 0.15, 1.95, 1.95, t, b, c)
        if i < 4:
            arrow(0.1 + i * 2.2 + 1.97, 1.1, 0.1 + (i + 1) * 2.2 - 0.02, 1.1)
    arrow(0.1 + 4 * 2.2 + 0.97, 2.93, 0.1 + 3 * 2.2 + 0.97, 2.12)
    ax.text(9.05, 2.3, "trained models", fontsize=9.5, style="italic", ha="left")
    fig.savefig(OUT / "fig_architecture.png")
    plt.close(fig)


# ---------------------------------------------------------------- 2. class balance
def class_balance():
    lab = stats["labels"]
    names = ["STABLE", "DEGRADED", "HIGH LOSS RISK", "In outage\n(excluded)"]
    vals = [lab["0"] / 1e6, lab["1"] / 1e6, lab["2"] / 1e6, lab["-1"] / 1e6]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    bars = ax.bar(names, vals, color=[GREEN, AMBER, RED, GREY])
    label_bars(ax, bars, "{:.2f} M")
    ax.set_ylabel("rows (millions)")
    ax.set_title("Class distribution over 28.8 M telemetry rows")
    fig.savefig(OUT / "fig_class_balance.png")
    plt.close(fig)


# ---------------------------------------------------------------- 3. same SNR, different future
def same_snr():
    t = np.arange(-120, 1)
    steady = 15 + 0.7 * np.sin(t / 9)
    steady[-1] = 15
    falling = 15 - t * 0.05
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(t, steady, color=GREEN, lw=2, label="steady link")
    ax.plot(t, falling, color=RED, lw=2, label="falling at 3 dB/min")
    ax.scatter([0], [15], color="black", zorder=5, label="now: both 15 dB")
    ax.axhline(5, ls="--", color=GREY, lw=1)
    ax.text(-118, 5.4, "loss threshold (5 dB)", fontsize=9, color=DARK)
    ax.set_xlabel("seconds before now"); ax.set_ylabel("SNR (dB)"); ax.set_ylim(3, 24)
    ax.legend(frameon=False, loc="upper right")
    ax.set_title("Same SNR now, different future")
    fig.savefig(OUT / "fig_same_snr.png")
    plt.close(fig)


# ---------------------------------------------------------------- 4. validation ablation
def ablation():
    rows = list(csv.DictReader(open(R / "validation_grid.csv")))
    lut = {r["model"]: float(r["mean_lead_s"]) for r in rows}
    groups = ["α = 1 (static)", "α = 0.6", "α = 0.4"]
    knn0 = [lut["knn_static"], lut["knn_ts_a0.6_g0.0"], lut["knn_ts_a0.4_g0.0"]]
    knn3 = [np.nan, lut["knn_ts_a0.6_g3.0"], lut["knn_ts_a0.4_g3.0"]]
    svm = [lut["svm_static"], lut["svm_ts_a0.6"], lut["svm_ts_a0.4"]]
    x = np.arange(3); w = 0.26
    fig, ax = plt.subplots(figsize=(7, 3.4))
    label_bars(ax, ax.bar(x - w, knn0, w, color=BLUE, label="KNN, γ = 0"))
    b = ax.bar(x, knn3, w, color="#8DB6EE", label="KNN, γ = 3 (urgency)")
    label_bars(ax, [bb for bb in b if not np.isnan(bb.get_height())])
    label_bars(ax, ax.bar(x + w, svm, w, color=TEAL, label="SVM"))
    ax.set_xticks(x, groups); ax.set_ylabel("mean lead time (s)"); ax.set_ylim(0, 55)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_title("Validation missions: effect of α (state vs trend) and γ (urgency)")
    fig.savefig(OUT / "fig_ablation.png")
    plt.close(fig)


# ---------------------------------------------------------------- 5. main test results
MODELS = [("knn_static", "KNN\nstatic"), ("knn_time_sensitive", "KNN\ntime-sens."), ("svm_static", "SVM\nstatic"),
          ("svm_time_sensitive", "SVM\ntime-sens."), ("gbm_all_features", "GBM\n(all feat.)"),
          ("spark_lr_full_data", "Spark LR\n(18 M rows)")]
COLS = [GREY, TEAL, GREY, TEAL, DARK, DARK]


def main_results():
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, key, title in [(axs[0], "mean_lead_s", "Mean warning before a loss (s)"),
                           (axs[1], "warned_30s_pct", "Losses warned ≥ 30 s ahead (%)")]:
        bars = ax.bar([m[1] for m in MODELS], [res[m[0]][key] for m in MODELS], color=COLS)
        label_bars(ax, bars)
        ax.set_title(title); ax.tick_params(axis="x", labelsize=9.5)
        ax.set_ylim(0, max(res[m[0]][key] for m in MODELS) * 1.18)
    fig.suptitle("600 unseen test missions, 416 loss events, thresholds at ≤ 0.5 false alarms / hour", y=1.02, fontsize=11)
    fig.savefig(OUT / "fig_results.png")
    plt.close(fig)


# ---------------------------------------------------------------- 6. confusion matrices
def confusion():
    names = [("knn_static", "KNN static"), ("knn_time_sensitive", "KNN time-sensitive"),
             ("svm_static", "SVM static"), ("svm_time_sensitive", "SVM time-sensitive")]
    cls = ["STABLE", "DEGRADED", "HIGH"]
    fig, axs = plt.subplots(1, 4, figsize=(14, 3.7), gridspec_kw={"wspace": 0.08})
    for ax, (k, t) in zip(axs, names):
        m = np.array(res[k]["confusion"], float)
        p = m / m.sum(1, keepdims=True) * 100
        ax.imshow(p, cmap="GnBu", vmin=0, vmax=100)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, f"{p[i, j]:.1f}%", ha="center", va="center", fontsize=10,
                        color="white" if p[i, j] > 55 else "black", weight="bold" if i == j else "normal")
        ax.set_xticks(range(3), cls, fontsize=9); ax.set_yticks(range(3), cls if k == "knn_static" else [], fontsize=9)
        ax.set_xlabel("predicted"); ax.grid(False)
        ax.set_title(t, fontsize=11.5)
    axs[0].set_ylabel("true")
    fig.savefig(OUT / "fig_confusion.png")
    plt.close(fig)


# ---------------------------------------------------------------- 7. by cause
def by_cause():
    rows = ana["by_cause"]
    lab = {"ship": "Ship\npassing", "storm": "Storm\nbuilding", "thermocline": "Thermo-\ncline",
           "low_battery": "Low\nbattery", "range_fading": "Range /\nfading"}
    x = np.arange(len(rows)); w = 0.2
    fig, ax = plt.subplots(figsize=(9, 3.6))
    spec = [("knn_static", "KNN static", "#B7C7DD"), ("knn_time_sensitive", "KNN time-sens.", BLUE),
            ("svm_static", "SVM static", "#A6D8D2"), ("svm_time_sensitive", "SVM time-sens.", TEAL)]
    for i, (k, n, c) in enumerate(spec):
        label_bars(ax, ax.bar(x + (i - 1.5) * w, [r[f"{k}_mean_lead"] for r in rows], w, color=c, label=n))
    ax.set_xticks(x, [f"{lab[r['cause']]}\n(n = {r['events']})" for r in rows], fontsize=9.5)
    ax.set_ylabel("mean lead time (s)"); ax.set_ylim(0, 75)
    ax.legend(frameon=False, ncol=4, loc="upper center", fontsize=9.5)
    ax.set_title("Test missions: warning time by the dominant cause of each loss", pad=22)
    fig.savefig(OUT / "fig_by_cause.png")
    plt.close(fig)


# ---------------------------------------------------------------- 8. bootstrap CIs
def bootstrap():
    b = ana["bootstrap_time_sensitive_minus_static"]
    keys = [("knn", "KNN"), ("svm", "SVM"), ("gbm", "GBM (trend vs\nsnapshot features)")]
    fig, ax = plt.subplots(figsize=(7, 2.6))
    for i, (k, n) in enumerate(keys):
        m, (lo, hi) = b[k]["mean_diff_s"], b[k]["ci95"]
        ax.errorbar(m, i, xerr=[[m - lo], [hi - m]], fmt="o", color=TEAL, ecolor=DARK, capsize=5, ms=8)
        ax.text(hi + 1.5, i, f"+{m:.0f} s  [{lo:.0f}, {hi:.0f}]", va="center", fontsize=10)
    ax.axvline(0, color=RED, ls="--", lw=1)
    ax.set_yticks(range(3), [k[1] for k in keys]); ax.set_xlim(-5, 70); ax.invert_yaxis()
    ax.set_xlabel("extra warning time vs static version (s), 95 % bootstrap CI")
    fig.savefig(OUT / "fig_bootstrap.png")
    plt.close(fig)


# ---------------------------------------------------------------- 9. terminal snapshots
def terminal(name, title, lines):
    font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 26)
    W = 2000; lh = 36; pad = 34
    H = pad * 2 + 50 + lh * len(lines)
    im = Image.new("RGB", (W, H), "#1E1E1E")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 50], fill="#323232")
    for i, c in enumerate(["#FF5F57", "#FEBC2E", "#28C840"]):
        d.ellipse([20 + i * 34, 15, 40 + i * 34, 35], fill=c)
    d.text((W / 2, 25), title, fill="#BBBBBB", font=font, anchor="mm")
    for i, ln in enumerate(lines):
        col = "#7EE787" if ln.startswith("$") else ("#FFD580" if "budget" in ln else "#E6E6E6")
        d.text((pad, 50 + pad + i * lh), ln[:118], fill=col, font=font)
    im.save(OUT / name)


def terminals():
    tl = [ln.strip() for ln in (R / "train_run.log").read_text().splitlines() if " TEST " in ln or "[budget]" in ln]
    terminal("snap_train.png", "make train  (scripts/s05_train_evaluate.py)", ["$ make train"] + [ln[9:] if ln[:2].isdigit() else ln for ln in tl])
    sl = [ln.rstrip() for ln in (R / "spark_lr_run.log").read_text().splitlines() if "spark_lr_full_data" in ln]
    sp = [ln.rstrip() for ln in (R / "spark_run.log").read_text().splitlines() if "[budget]" in ln]
    sp.insert(1, f"rows {stats['rows']:,}  missions 8,000  ocean locations {stats['distinct_ocean_locations']:,}  parquet {sum(stats['parquet_gb'].values()):.1f} GB")
    r = res["spark_lr_full_data"]
    lr = json.loads((R / "spark_lr.json").read_text())
    terminal("snap_spark.png", "make data  &&  python scripts/s04_spark_lr.py",
             ["$ make data"] + sp + ["$ .venv/bin/python scripts/s04_spark_lr.py",
              f"Spark MLlib LogisticRegression: {lr['train_rows']:,} training rows, {lr['iterations']} iterations, {lr['seconds']} s"]
             + [f"spark_lr_full_data  lead mean {r['mean_lead_s']:.0f}s  warned>=30s {r['warned_30s_pct']:.0f}%  FA/h {r['false_alarms_per_h']:.2f}  macroF1 {r['macro_f1']:.3f}"])
    import subprocess
    out = subprocess.run([str(ROOT / ".venv/bin/pytest"), "-v", "-p", "no:warnings"], cwd=ROOT, capture_output=True, text=True).stdout
    keep = [ln for ln in out.splitlines() if "PASSED" in ln or "FAILED" in ln or " passed" in ln]
    terminal("snap_tests.png", "make test", ["$ make test"] + keep)


if __name__ == "__main__":
    architecture(); class_balance(); same_snr(); ablation(); main_results(); confusion(); by_cause(); bootstrap(); terminals()
    print(sorted(p.name for p in OUT.iterdir()))
