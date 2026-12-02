# Presenter guide: AUV Link Guardian

Everything you need to present, demo and defend the project.
Backup video: `docs/demo_backup.mp4` (4 min 24 s, spoken narration + captions, recorded from the real app).

---

## 0. Before you present (5 minutes earlier)

```bash
cd ~/auv-comms-ml
make web                      # leave this terminal open
```
1. Open **http://localhost:8000** and press **Launch mission** once. This warms up the models; the first run
   takes about 3 s, later runs about 1 s.
2. Keep `docs/demo_backup.mp4` open in QuickTime in another window. If anything fails, switch to it and keep talking.
3. Browser zoom 100 %, full screen (Ctrl+Cmd+F). Close other tabs.
4. Defaults to use: **North Atlantic · storm at 12 min · battery 70 % · seed 1 · Weighted KNN**.

If port 8000 is busy: `pkill -f "uvicorn app.server"` and run `make web` again.

---

## 1. The 30-second pitch (say this first)

> "An underwater vehicle can't use radio or GPS. It talks to its control station with sound. That acoustic
> link drops when a storm builds, a ship passes, the vehicle crosses a thermocline, goes too far, or its battery
> sags. Today operators find out **after** the link is gone. We predict the loss **before** it happens and
> recommend what to do: deploy a relay or return to the station.
>
> Our ML idea: a normal SVM or KNN looks at one moment. We made **time-sensitive** versions that also look
> at **how fast the signal is getting worse**. On 600 unseen missions they warn up to **31 seconds earlier**
> at the same false-alarm rate."

---

## 2. Live demo click-path (about 4 minutes)

| Step | Do | Say |
|---|---|---|
| 1 | Scroll to **Mission control**. Click **North Atlantic**. | "Every mission sits in a real piece of ocean. This temperature and salinity profile comes from NOAA's World Ocean Atlas." |
| 2 | Point at the canvas. | "Station buoy on the left, the vehicle, the dashed orange line is the real thermocline at this location. The pulses are the acoustic link; they fade as the signal weakens." |
| 3 | Point at the right panel. | "Our time-sensitive model's verdict, the recommended action, battery versus what's needed to get home, and the seven sensor inputs." |
| 4 | Make sure **Storm builds up** is ticked (12 min). Press **Launch mission**, set speed **60×**. | "We inject a storm at minute 12. The real simulator and trained models run on the backend." |
| 5 | Around **minute 12–25**: point at wind in the top-right overlay and the SNR chart. | "Wind noise is rising, and SNR (signal-to-noise ratio) is sliding. Still green or amber." |
| 6 | Around **minute 28**: it turns **red, HIGH LOSS RISK, DEPLOY RELAY**, with a countdown. **Pause (▶ button).** | "Here's the key moment. Our model says the link will drop in about 90 seconds, and recommends a relay because battery is fine. Look at the static model at the bottom: it still says DEGRADED, because it only sees this instant." |
| 7 | Play to **minute 30–31**. | "The static model reacts only now, about 100 seconds later." |
| 8 | Link lost: **AUTONOMOUS RETURN**. | "Once the link is gone, the station can't send commands, so the vehicle falls back to its onboard return behaviour." |
| 9 | Scroll to **Warning race**. | "For this loss: 139 seconds of warning versus 40 seconds. That's the whole point of the project in one picture." |
| 10 | Set battery to **20 %**, launch again, drag the timeline to about minute 10. | "Same storm, low battery: now it says RETURN TO STATION, even before the link is in trouble, because the battery can't cover a relay detour. Battery is always checked first." |
| 11 | Optional: tick **Ship passes overhead** or **Sensor dropout**. | Ship: "Noise rises as it approaches, so trend models catch it early." Dropout: "Missing readings are held at the last good value; nothing crashes." |
| 12 | Scroll to **How it works**, then **Results**. | Use sections 3 and 4 below. |

**Shortcut URL** (opens straight into the mission at minute 28): `http://localhost:8000/?autorun&t=1700`

---

## 3. Explaining how it works (plain language)

### 3.1 The inputs (your seven, all used)
| Input | Why it affects the link |
|---|---|
| Water depth | Changes sound speed and absorption; deep vs shallow paths bend differently |
| Distance from station | Sound spreads out and gets absorbed; more distance means weaker signal |
| Water temperature | Main driver of sound speed; a sharp temperature drop (thermocline) bends sound away |
| Salinity | Changes sound speed and absorption |
| Acoustic signal strength | What the modem actually receives |
| Background noise | Wind, waves, rain, ships; noise drowns the signal |
| Battery level | Below 30 %, transmit power sags; it also decides whether the vehicle can make it home |

From these we derive **sound speed** (Mackenzie equation) and **absorption** (Ainslie–McColm equation).

### 3.2 The physics: the sonar equation
**SNR = Source level − Transmission loss − Noise level**
- **Source level**: how loud the modem transmits (165 dB, drops when battery is low).
- **Transmission loss**: spreading (15·log₁₀ distance) + absorption × distance + a refraction penalty when a
  thermocline sits between station and vehicle.
- **Noise level**: standard ocean noise curves (Wenz/Coates) driven by wind speed and shipping; passing ships add a bump.
- If SNR stays below **5 dB** for **10 s**, the modem can't decode, which counts as a **loss**.

### 3.3 Big data, and why Spark
- **38,143** real ocean columns from NOAA WOA23; **7,185** different locations used.
- **8,000 missions × 3,600 seconds = 28.8 million rows** of 1 Hz telemetry.
- **Spark** generates missions in parallel (`mapInPandas`), then computes features per mission
  (`groupBy(...).applyInPandas`) and writes Parquet (4.9 GB).
- **Spark MLlib** trains a logistic regression on **all 18 million** labelled training rows. That model is the
  "big-data scale" proof.
- Hard **10 GB disk cap**, checked by the code before each stage.

### 3.4 Labels: we forecast, not detect
- **HIGH LOSS RISK**: a loss will start within **60 s**.
- **DEGRADED**: a loss within **180 s**, or SNR already below 12 dB.
- **STABLE**: otherwise.
Seconds when the link is already down are not used for training (nothing left to predict).

### 3.5 Features: snapshot vs trend
- **State block (snapshot)**: SNR, signal, noise, distance, depth, temperature, salinity, battery, sound speed, absorption.
- **Trend block (time-sensitive)**: SNR slope over 10/30/60/120 s, acceleration, volatility, drop from the
  last minute's max, fast-vs-slow average gap, noise/signal slopes, range rate, depth rate, temperature rate,
  battery drain, and **time-to-threshold** (at the current slope, how many seconds until SNR hits 5 dB).

### 3.6 The ML innovation (the part examiners care about)
- **Time-sensitive SVM**: kernel **K = α·K_state + (1−α)·K_trend**. A sum of two RBF kernels is still a valid
  kernel. With α = 1 it is a normal (static) SVM. We approximate it with **random Fourier features**, so a linear
  SVM can train on 600,000 rows.
- **Time-sensitive weighted KNN**: neighbours are matched on **both** the current state and the trend
  (the same α trade-off), searched with a **FAISS HNSW** index. Votes are weighted by similarity; optional
  **urgency weighting** (γ) lets past situations that were close to a loss vote louder. The neighbours'
  recorded "seconds until loss" gives the **countdown** on screen.
- **α was tuned**: α = 0.6 (60 % state, 40 % trend) won for both models.

### 3.7 Why our evaluation is fair
1. **Split by mission**, never by row. Seconds next to each other are almost identical, so a row split would leak.
2. **Same false-alarm budget for every model** (≤ 0.5 false alarms per hour, tuned on validation missions).
   Otherwise a model could "warn earlier" just by shouting all the time.
3. Measured on **600 unseen test missions**, 416 loss events.
4. **Unit tests** prove features never use future data.

### 3.8 The decision layer (return or relay)
Checked in this order:
1. Link already lost → **AUTONOMOUS RETURN** (the station can't command it).
2. Battery ≤ energy needed to get home (+30 % margin + 10 % reserve) → **RETURN TO STATION**.
3. High loss risk → **RETURN** if battery is marginal, else **DEPLOY RELAY**.
4. Degraded → **MONITOR**. Stable → **CONTINUE**.

---

## 4. Results (say these numbers)

| Model | Mean warning | Warned ≥ 30 s ahead |
|---|---|---|
| KNN static | 38 s | 25 % |
| **KNN time-sensitive** | **53 s** | **40 %** |
| SVM static | 24 s | 16 % |
| **SVM time-sensitive** | **55 s** | **46 %** |
| Gradient-boosted trees (all features) | 66 s | 56 % |
| Spark MLlib, 18 M rows | 35 s | 31 % |

- Extra warning, time-sensitive vs static: **KNN +15 s (95 % CI 5–24)**, **SVM +31 s (95 % CI 24–38)**.
  The intervals don't include 0, so the gain is real.
- Biggest gains: **approaching ships** (17 s → 55 s) and **building storms**.
- **Real time**: about 12 ms for features + about 1 ms per prediction, far below the 1 s sampling interval.

---

## 5. Likely viva questions and good answers

**Q: Your data is simulated. Why should we trust it?**
A: There is no large public dataset of real AUV modem logs. Our ocean conditions are real (NOAA WOA23), and
every acoustic formula is a published standard (Mackenzie, Ainslie–McColm, Wenz). The method is general:
plug in real logs and retrain. Validating on sea-trial data is the next step.

**Q: Gradient-boosted trees beat your models. So what's new?**
A: The trees use our trend features too. Without them they lose 44 s of warning (CI 36–52 s). Our finding is
that the **rate of deterioration** is what matters, across all model families. The time-sensitive SVM and KNN
show how to put that into kernel- and distance-based methods, which the brief asked for.

**Q: Did the urgency weighting (γ) help?**
A: Only at α = 0.4. At the best α (0.6) it didn't, so we report that honestly and the final KNN uses γ = 0.
Almost all the gain comes from the trend block.

**Q: Why is the median warning still low for some models?**
A: About half of losses are sudden: random deep fades at long range. No model gets much warning there. Our
by-cause table shows which losses are predictable.

**Q: How did you avoid data leakage?**
A: Mission-level split; features only use past data (unit-tested); thresholds tuned on validation, reported on test.

**Q: Why the false-alarm budget?**
A: Without it, the model that alarms most often "wins". Matching false alarms makes the lead-time comparison fair.

**Q: Where is the big data?**
A: 28.8 M rows, 4.9 GB of Parquet, generated and featurised with Spark. Spark MLlib trains on all 18 M
labelled training rows. Change one config number and it scales to Databricks or Colab.

**Q: What happens with missing sensor data?**
A: Missing or impossible readings are replaced by the last good value. This is unit-tested, and the demo can inject a 40 s dropout.

**Q: Limitations?**
A: Simulated telemetry; refraction is a heuristic, not full ray tracing (Bellhop); annual-average ocean data (no seasons);
deep water only (seafloor > 300 m).

**Q: Why does the dashboard stay red for a while?**
A: The display holds an alert for 45 s so operators don't see it flicker. All reported metrics use the raw alerts.

---

## 6. Glossary
- **AUV**: autonomous underwater vehicle.
- **SNR**: signal-to-noise ratio in dB. Below about 5 dB the modem can't decode.
- **Thermocline**: layer where temperature drops fast with depth; it bends sound.
- **Lead time**: seconds between the first alert and the actual loss.
- **Kernel (SVM)**: a similarity function. Ours adds a state similarity and a trend similarity.
- **Random Fourier features**: a trick that turns an RBF kernel into ordinary features so a linear SVM can scale.
- **FAISS HNSW**: a fast approximate nearest-neighbour index for KNN on hundreds of thousands of points.
- **Bootstrap CI**: resample missions 2,000 times to get a 95 % range for the improvement.
