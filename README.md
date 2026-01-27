\# WorkSafe Vision — AI-Based Worksite Protection (Flask)

WorkSafe Vision is an AI safety monitoring system for worksites. It detects PPE compliance and unsafe posture, computes structured safety results, and presents actionable guidance through a web UI, downloadable PDF reports, and an offline voice instructor.

\*\*Important\*\*: Detection logic is already correct and should not be modified. All features here consume the existing safety outputs.

## Features

- PPE + posture detection (per worker)
- Structured safety output:
  - `overall_status`: Safe / Warning / Critical
  - per-worker details (missing PPE, posture, severity)
- AI Safety Incident Explainer + Training Feedback (recommended actions)
- Analytics dashboard
- Downloadable PDF reports
- Offline Voice-Based Safety Instructor (`/voice/instruction`) with optional offline Hindi translation
- \*\*Risk Escalation Timeline\*\* (Safe→Warning→Critical over time):
  - Web chart on Image / Video / Live pages
  - Embedded into PDF report + duration summary text

## Project Layout (high level)

This repo contains two ways to run WorkSafe Vision:

1) **Integrated Flask UI** (recommended for this repo’s “full feature” experience)
- Entry: `app.py`
- App package: `visionarmor/`

2) **React frontend + API backend** (CORS-enabled)
- Backend entry: `backend_api.py`
- Frontend: `visionarmor-frontend/`

The integrated Flask UI contains the newest features (voice + risk timeline + PDF embedding).

## Prerequisites

### System

- Linux / macOS / Windows (Linux recommended)
- Python **3.12** recommended (this repo is already working on 3.12)
- A webcam (for Live mode)

### Optional system dependencies

- `ffmpeg` (recommended): enables MP4 conversion for best browser playback in Video mode
- Node.js (only if using the React frontend)

## Quick Start (Integrated Flask UI)

From the repository root:

1) Create and activate a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

2) Install dependencies
```bash
pip install -r requirements.txt
```

3) Ensure your detection model exists
- Required: `models/best.pt`

4) Run the server
```bash
python app.py
```

5) Open the UI
- http://localhost:5000/image
- http://localhost:5000/video
- http://localhost:5000/live

## Quick Start (React frontend + API backend)

This path is useful if you’re using the separate React UI.

Terminal 1 (backend):
```bash
python3 backend_api.py
```

Terminal 2 (frontend):
```bash
cd visionarmor-frontend
npm install
npm run dev
```

Open:
- http://localhost:3000

Optional CORS test:
```bash
python3 test_cors.py
```

## Models & Assets

### PPE model (required)

- `models/best.pt` — YOLO PPE model

### Posture model (optional)

The posture/activity features use a YOLOv8 pose model.

- Default: `yolov8n-pose.pt`
- Override with env var: `VISIONARMOR_POSE_MODEL=/path/to/pose.pt`

If the pose model is missing/unavailable, the UI continues to work but posture is marked as unavailable.

## Voice Instructor (Offline TTS)

The Flask UI exposes `GET /voice/instruction` which streams `audio/wav`.

### Piper (recommended on Python 3.12)

1) Place Piper voice files (offline):
- See `models/piper/README.md`
- Expected files:
  - `models/piper/voice.onnx`
  - `models/piper/voice.onnx.json`

2) Configure in `.env` (examples):
```dotenv
VISIONARMOR_TTS_BACKEND=piper
VISIONARMOR_PIPER_MODEL_PATH=models/piper/voice.onnx
VISIONARMOR_PIPER_CONFIG_PATH=models/piper/voice.onnx.json
```

### Hindi voice (offline translation + TTS)

WorkSafe Vision can translate the English instruction text **offline** and then synthesize it.

1) Install dependency:
```bash
pip install argostranslate
```

2) Put your Argos model package into `models/translate/`:
- See `models/translate/README.md`
- You need **English → Hindi** (`en` → `hi`) (not the reverse)

3) Use the UI dropdown next to the 🔊 player, or set a default:
```dotenv
VISIONARMOR_VOICE_LANG=hi
```

## Risk Escalation Timeline

The timeline represents how overall risk changes over time:

- X-axis: time (seconds)
- Y-axis: risk level
  - Safe = 0
  - Warning = 1
  - Critical = 2

### Mode behavior

- **Image**: single point (t=0)
- **Video**: three timestamps (start/middle/end) using the existing snapshot `overall_status` only
- **Live**: rolling buffer (~60s) derived from the existing live `overall_status` output

### API route

- `GET /risk/timeline?mode=live`
- `GET /risk/timeline?token=<report_token>`

## Reports

The integrated Flask UI generates downloadable PDF reports that include:

- AI summary
- Analytics charts
- \*\*Risk Escalation Timeline\*\* chart + duration narrative

Report links are shown in the UI after processing.

## Environment Variables (.env)

Common settings:

- `VISIONARMOR_SECRET_KEY` — Flask secret key
- `VISIONARMOR_POSE_MODEL` — optional pose model path

Voice:

- `VISIONARMOR_TTS_BACKEND` = `piper` (recommended)
- `VISIONARMOR_PIPER_MODEL_PATH`, `VISIONARMOR_PIPER_CONFIG_PATH`
- `VISIONARMOR_VOICE_LANG` = `en` or `hi`

Translation:

- `VISIONARMOR_TRANSLATION_ENABLED` = `1`
- `VISIONARMOR_TRANSLATE_MODELS_DIR` = `models/translate`

## Troubleshooting

### Model not found (`models/best.pt`)
- Ensure `models/best.pt` exists (required).

### Live camera not starting
- Close other apps using the webcam.
- Try restarting the server.

### Video playback issues
- Install `ffmpeg` and rerun video processing (Flask UI converts to browser-friendly MP4).

### Hindi audio still sounds English
- Ensure `argostranslate` is installed in the same venv you run the app with.
- Ensure the correct `.argosmodel` package is present under `models/translate/`.

## Dataset / Training

This repo includes a dataset folder and a training notebook.

- Dataset reference: Construction Site Safety Image Dataset (Roboflow export)
- Notebook: `visionarmor-ppe-prediction.ipynb`


