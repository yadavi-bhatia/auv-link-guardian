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

<!-- RESULTS -->

## Big data
| | |
|---|---|
| Ocean data | NOAA **World Ocean Atlas 2023**, 1° annual temperature and salinity, **7,185 distinct real ocean locations** used |
| Telemetry | **8,000 missions × 3,600 s = 28.8 M rows** at 1 Hz, generated in parallel with **Spark** (`mapInPandas`) |
| Features and labels | Spark `groupBy(mission).applyInPandas`, 28 causal features, Parquet partitioned by split (3.5 GB) |
| Full-data training | Spark MLlib multinomial logistic regression on the **entire ~20 M-row training split** |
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

## Honest limitations
- The telemetry is **simulated**. Ocean conditions are real (WOA23), and the acoustics use published
  empirical formulas, but refraction is a heuristic penalty, not full ray tracing (Bellhop).
- There is no public large dataset of real AUV modem logs. Validating on real sea-trial logs is the
  natural next step.
- WOA23 is an annual climatology, so seasonal variation is not modelled.
