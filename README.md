# AUV Link Guardian

Predicting when an autonomous underwater vehicle (AUV) is about to lose acoustic contact with its control
station, early enough to act on it: send the vehicle home, or deploy a communication relay.

**The idea.** Two links can both read 15 dB SNR. One is steady; the other is falling 3 dB per minute.
Classical SVM and KNN only see the snapshot, so they treat both the same. This project gives both
algorithms a sense of *how fast* the link is deteriorating:

- **Time-sensitive SVM**: a composite kernel `K = α·K_state + (1−α)·K_trend`, scaled with random
  Fourier features.
- **Time-sensitive weighted KNN**: a composite metric plus urgency-weighted votes, searched with a FAISS
  HNSW index. The neighbours' recorded time-to-loss also gives a countdown.

## Results (600 unseen test missions, 416 loss events)
Every model's alert threshold is tuned on validation missions to the **same false-alarm budget**
(≤ 0.5 alarms/hour). Lead time is how early the alert came before a real loss; a missed loss counts as 0 s.

| Model | Mean lead | Warned ≥ 30 s ahead | False alarms/h | Macro F1 |
|---|---|---|---|---|
| KNN, static (snapshot only) | 38 s | 25 % | 0.71 | 0.615 |
| **KNN, time-sensitive** | **53 s** | **40 %** | 0.51 | 0.606 |
| SVM, static (snapshot only) | 24 s | 16 % | 0.53 | 0.624 |
| **SVM, time-sensitive** | **55 s** | **46 %** | 0.46 | 0.696 |
| Gradient-boosted trees, all features | 66 s | 56 % | 0.56 | 0.742 |
| Spark MLlib logistic regression, all 18M training rows | 35 s | 31 % | 0.31 | 0.673 |

**Is the gain real?** Paired bootstrap over whole missions, time-sensitive minus static:
KNN **+15 s** (95 % CI 5 … 24), SVM **+31 s** (24 … 38), gradient-boosted trees with vs without trend
features **+44 s** (36 … 52).

**What drives it?** In the ablation, all the gain comes from the trend block (α < 1). Urgency weighting (γ)
helped at α = 0.4 but not at α = 0.6, so the selected KNN uses γ = 0. The trees model is the strongest
overall, and it gets that strength from the same trend features (+44 s over its snapshot-only version).
So the core finding is **"rate of deterioration matters"**, not one algorithm.

**Which losses are predictable?** Approaching ships (17 s → 55 s with KNN) and building storms are where trend
awareness pays off. Random deep fades at long range stay hard for every model.

**Real-time?** About 12 ms to update the features plus about 1 ms of inference per 1 Hz sample on an M1 laptop.


## Big data
| | |
|---|---|
| Ocean data | NOAA **World Ocean Atlas 2023**, 1° annual temperature and salinity, **7,185 distinct real ocean locations** used |
| Telemetry | **8,000 missions × 3,600 s = 28.8 M rows** at 1 Hz, generated in parallel with **Spark** (`mapInPandas`) |
| Features and labels | Spark `groupBy(mission).applyInPandas`, 28 causal features, Parquet partitioned by split (3.5 GB) |
| Full-data training | Spark MLlib multinomial logistic regression on **all 18 M labelled training rows** (30 iterations, 8.4 min) |
| Disk cap | Every stage checks a **10 GB** budget (`config.yaml → disk_budget_gb`) before writing |

## Inputs and outputs
**Inputs (1 Hz):** water depth, distance from station, water temperature, salinity, acoustic signal
strength, background noise, battery level. Derived inputs: sound speed and absorption.

**Outputs:** `STABLE` · `DEGRADED` · `HIGH_LOSS_RISK` (loss expected within 60 s), plus a decision layer:
`CONTINUE` · `MONITOR` · `DEPLOY_RELAY` · `RETURN_TO_STATION`. The decision layer compares battery
level with the energy needed to get home.

## Run it
```bash
brew install openjdk@17          # Spark needs Java 17
make setup                       # .venv + libraries (Python 3.12)
make ocean                       # download WOA23 (~160 MB) and extract profiles
make data                        # Spark: 28.8M rows, then features and labels (~10 min on an M1)
make train                       # Spark MLlib, then the static and time-sensitive models (~1 h)
make web                         # web demo → http://localhost:8000
make test                        # unit tests: physics, causality, labels
```
Lower `data.n_missions` in `config.yaml` for a faster run. `AUV_N_MISSIONS=64 make data` gives a smoke test.

## Demo script (5 minutes)
Full presenter guide with talk track, viva Q&A and glossary: **[docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md)**.
Backup video: `docs/demo_backup.mp4`, re-recorded with `.venv/bin/python scripts/record_demo.py` while `make web` is running.

1. Run `make web` and open http://localhost:8000. In **Mission control**, pick *Arabian Sea*, leave *Storm builds up* on and press **Launch mission**.
2. Watch the SNR fall as the wind noise rises. The time-sensitive model turns **red**, shows a
   countdown and recommends **DEPLOY RELAY**, while the static model is still amber or green.
3. Set the starting battery to 20%. The action switches to **RETURN TO STATION**.
4. Add *Dive through thermocline*. The SNR drops as the vehicle crosses the sound-speed layer.
5. **Results section:** test-set lead times at a matched false-alarm rate, plus the α/γ ablation.

## Project layout
```
src/auvcomms/  physics.py   sound speed, absorption, noise, sonar equation
               ocean.py     WOA23 → real T/S profiles
               simulate.py  one mission at 1 Hz (track, dives, storms, ships, battery)
               features.py  causal features (shared by Spark and the live demo) + labels
               models.py    static and time-sensitive KNN/SVM, GBM, Spark LR wrapper
               evaluate.py  mission-level lead time, false alarms/hour, F1
               decision.py  return vs relay logic
               budget.py    10 GB disk guard
scripts/       s01..s05 pipeline stages
app/           FastAPI backend + web frontend (app/static/index.html)
docs/          how_it_works.md (physics, labels, evaluation design)
```

## Robustness and edge cases handled
- Missing or impossible sensor readings (NaN, inf, negative depth) are held at the last good value (unit-tested; the demo can inject a 40 s dropout).
- Battery is checked first: if it is too low to get home, the action is RETURN even while the link is fine.
- Once the link is lost, the station can't command the vehicle, so the action becomes AUTONOMOUS_RETURN (onboard fallback).
- Dips under 10 s are not losses; recoveries under 60 s are merged into one outage; seconds inside an outage are not used for training.
- Train, validation and test are split by mission. A unit test proves features never use future data.

## Honest limitations
- The telemetry is **simulated**. Ocean conditions are real (WOA23), and the acoustics use published
  empirical formulas, but refraction is a heuristic penalty, not full ray tracing (Bellhop).
- There is no public large dataset of real AUV modem logs. Validating on real sea-trial logs is the
  natural next step.
- WOA23 is an annual climatology, so seasonal variation is not modelled.
- Shallow coastal water (seafloor under 300 m) is excluded; multipath near the seabed would need its own model.
- The demo's default scenario (North Atlantic, seed 1) was chosen as a clear example. The Results section reports all test missions.
