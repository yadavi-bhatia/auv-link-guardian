### Pipeline

```
NOAA World Ocean Atlas 2023 (real T/S profiles, 38k ocean columns)
        │  s01  netCDF → profiles.npz
        ▼
Spark  s02  spark.range(8000) → mapInPandas(simulate_mission)        → data/raw       (28.8M rows, 1 Hz)
Spark  s03  groupBy(mission).applyInPandas(features + labels)        → data/features  (partitioned by split)
Spark  s04  MLlib multinomial logistic regression on the full ~20M-row training split
       s05  stratified sample → static vs time-sensitive KNN / SVM, GBM → tune on val → test
       app  Streamlit: live mission replay with injected storm / ship / thermocline events
```

### Physics of the simulator
| Quantity | Model | Inputs it uses |
|---|---|---|
| Sound speed | Mackenzie (1981) | temperature, salinity, depth |
| Absorption | Ainslie & McColm (1998) | frequency, temperature, salinity, depth, pH |
| Transmission loss | practical spreading 15·log10(r) + α·r + refraction penalty | distance, sound-speed contrast |
| Ambient noise | Coates / Wenz curves: turbulence, shipping, wind, thermal | wind (storms), shipping density, passing ships |
| Source level | 165 dB, drops up to 12 dB when the battery is below 30 % | battery |
| SNR | sonar equation SL − TL − NL + correlated fading | — |

The refraction penalty is a deliberate simplification of ray tracing: it grows with the sound-speed
difference between the station and the vehicle (i.e. when a thermocline separates them) and with range.

### Labels (forecasting, not detection)
- **Loss event**: true SNR below 5 dB for at least 10 s (recoveries shorter than 60 s are merged).
- **HIGH_LOSS_RISK**: a loss starts within the next 60 s.
- **DEGRADED**: a loss starts within 180 s, or smoothed SNR is below 12 dB.
- **STABLE**: otherwise. Seconds already inside an outage are excluded from training.

### Why "time-sensitive"
Two links can both read 15 dB. One is flat, the other is falling 3 dB/min. A static model sees the same
point; the time-sensitive models also see the *trend block* (slopes over 10–120 s, acceleration, volatility,
noise/range/temperature rates, extrapolated time-to-threshold).

- **Time-sensitive SVM**: kernel `K = α·K_state + (1−α)·K_trend`, approximated with random Fourier features
  and trained with a linear SVM (hinge loss, SGD), so it scales to hundreds of thousands of rows.
- **Time-sensitive weighted KNN**: neighbours are found in the same composite metric (FAISS HNSW index);
  each neighbour's vote is weighted by kernel similarity × urgency `1 + γ·exp(−time_to_loss/τ)`.
  The neighbours' recorded time-to-loss also gives the countdown shown in the demo.

### Evaluation that cannot cheat
- Train / validation / test are split **by mission**, never by row (neighbouring seconds are nearly identical).
- Each model's alert threshold is tuned on validation missions to the **same false-alarm budget**;
  then lead time is measured on unseen test missions. A model cannot "win" by simply alerting more.
