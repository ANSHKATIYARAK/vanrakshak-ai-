# VanRakshak-X

**Sensor-based detection of illegal logging for forest departments.**

Illegal felling is usually discovered days later on patrol. VanRakshak-X puts low-cost sensor nodes (ESP32, accelerometer and microphone) on trees, raises an alert as soon as a node hears a chainsaw or saw or feels the trunk being cut, and explains each alert to forest officials.

![Command center](docs/screenshots/command_center.png)

## What is real, and what is a prototype

| Part | Status |
|---|---|
| **AI logging-sound detector** (AI Acoustic tab, `/acoustic/*` API) | **Real.** A trained model is evaluated on real field recordings. It classifies laptop-microphone audio live and offers "Test with real recordings" buttons that play clips it never trained on. |
| Rule-based alerts (tilt, vibration, sound level, battery) | **Real rules** on node telemetry. Each alert states the rule that fired. |
| ESP32 firmware, MQTT and serial ingestion, dashboard | Working code. It needs the hardware (or the "Presentation assistant" buttons) to produce telemetry. |
| Map triangulation (TDOA) | **Placeholder.** `backend/app/localization.py` does not yet do real TDOA localisation. |

![AI acoustic tab](docs/screenshots/ai_acoustic.png)

## AI detector results (measured)

The model is gradient boosting on 1-second audio segments. Its features are 133 log-mel, spectral and saw-stroke-rhythm values. A clip is scored from its three most suspicious seconds.

It was evaluated with the **official 5-fold cross-validation of ESC-50**: 2,000 real 5-second recordings in 50 classes, including rain, wind, insects, birds, engines and helicopters. The alert threshold is chosen inside the training folds only.

| Metric | Value |
|---|---|
| **Chainsaws detected** | **82.5%** |
| Hand saws detected | 52.5% |
| False-alarm rate on the 48 other sound classes | **2.3%** |
| Precision / F1 (chainsaw + hand saw) | 0.55 / 0.61 |
| Detection with heavy forest noise added (rain, wind, insects, birds) | 65% at 10 dB SNR, 47.5% at 0 dB |

The most common false alarms are clapping, vacuum cleaners and footsteps. All results are in `ml/models/model_card.json` and are reproduced by `ml/train_esc50.py`.

**Limitations, stated plainly:**
- **ESC-50 has only 40 chainsaw and 40 hand-saw clips.** These are proof-of-concept numbers. A field deployment needs recordings from the actual forest and sensors, and the threshold should be tuned there.
- **Earlier README figures were design targets with no experiment behind them:** F1 0.94, 3.8% false-positive rate, ±4.5 m localisation, 37% fewer false positives. The docs that repeat them (`docs/ieee_paper_draft.md`, `docs/authority_artifacts.md`, the PRDs and the deck notes) now carry a note saying so.

## Run

```bash
# backend (Python 3.10+)
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt     # (Linux/macOS: .venv/bin/pip)
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# dashboard (Node 18+)
cd dashboard && npm install && npx next dev -p 3000
```

Open http://localhost:3000. Use `#acoustic` to go straight to the AI tab. Without an ESP32 the node shows "offline". Use the **Presentation assistant** buttons to inject test telemetry, and the AI tab's recordings or laptop microphone to try the real model. Windows users can also use `install.bat` and `start_vanrakshak.bat`.

**Tests:** `cd backend && python -m pytest tests`

**Retrain the detector** (needs ESC-50 from https://github.com/karolpiczak/ESC-50, about 600 MB):

```bash
pip install -r ml/requirements.txt
python ml/train_esc50.py --esc50 path/to/ESC-50-master
```

## Code

```
firmware/                ESP32 node (MPU6050 accelerometer, INMP441 mic, LoRa)
backend/app/main.py      FastAPI: telemetry, alerts, WebSocket, /acoustic/* endpoints
backend/app/acoustic.py  loads the trained detector, classifies audio
ml/acoustic_features.py  numpy/scipy feature extraction (no heavy audio libraries)
ml/train_esc50.py        training + 5-fold evaluation + model card
ml/models/               deployed model and model card
ml/demo_clips/           held-out ESC-50 fold-5 recordings for the demo (CC BY-NC 3.0)
dashboard/               Next.js command center
```

## Data credit

K. J. Piczak, *ESC: Dataset for Environmental Sound Classification*, ACM Multimedia 2015. Licensed CC BY-NC 3.0, so it is for non-commercial use.
