# WorkSafe Vision — AI-Based Worksite Protection

WorkSafe Vision is an AI-powered safety monitoring system for worksites. It detects PPE compliance and unsafe posture, computes structured safety results, and presents actionable guidance through a modern dashboard-style web UI, downloadable PDF reports, and an offline voice instructor.

**Features**: Detection logic is production-ready. All features consume existing safety outputs with a professionally designed monitoring interface.

## ✨ Key Features

- **PPE + Posture Detection** (per worker)
  - Real-time detection of hardhats, masks, safety vests
  - Posture risk analysis using YOLOv8 pose estimation
  - Per-worker severity classification: Safe / Warning / Critical

- **AI Safety Assistant**
  - Incident explainer with contextual recommendations
  - Training feedback and corrective actions
  - Offline voice-based safety instructions (English/Hindi)

- **Professional Dashboard**
  - Optimized horizontal layout with minimal vertical scrolling
  - Real-time analytics with 5 interactive charts
  - Risk escalation timeline (Safe→Warning→Critical)
  - Compact per-worker summary cards

- **Comprehensive Reporting**
  - Downloadable PDF reports with embedded charts
  - Risk duration summaries
  - Work activity insights

- **Multi-Mode Detection**
  - Image upload detection
  - Video processing with frame-by-frame analysis
  - Live webcam monitoring with real-time updates

## 🚀 Quick Start (Recommended)

### 1. Setup Virtual Environment

```bash
cd /path/to/WorkSafe-vision
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Verify Model Files

Ensure your PPE detection model exists:
- Required: `models/best.pt` (YOLO PPE model)
- Optional: `yolov8n-pose.pt` (for posture detection)

### 4. Run the Application

**✅ Correct command** (run as Python module):
```bash
python -m Worksafe-vision
```

**Alternative** (if the wrapper works):
```bash
python app.py
```

### 5. Access the Dashboard

Open your browser and navigate to:
- **Image Detection**: http://localhost:5000/image
- **Video Detection**: http://localhost:5000/video  
- **Live Camera**: http://localhost:5000/live

The server runs on port 5000 by default and is accessible from all network interfaces.

## 📋 Prerequisites

### System Requirements

- **OS**: Linux (recommended), macOS, or Windows
- **Python**: 3.12+ recommended (tested on 3.12.3)
- **Webcam**: Required for Live mode only
- **Browser**: Modern browser with JavaScript enabled

### Optional Dependencies

- **ffmpeg**: Highly recommended for video processing
  ```bash
  # Ubuntu/Debian
  sudo apt install ffmpeg
  
  # macOS
  brew install ffmpeg
  
  # Windows
  # Download from https://ffmpeg.org/
  ```
  Enables MP4 conversion for optimal browser playback

- **Node.js**: Only needed if using the React frontend (alternative setup)

## 🎨 New Dashboard Layout

The UI has been redesigned for optimal space utilization:

### Layout Strategy
- **Left Column (≈65%)**: Primary content
  - Upload controls
  - Detection output (image/video/live feed)
  - Status badges and AI explanations
  - Voice instruction player
  - Analytics dashboard (3-column grid on wide screens)

- **Right Column (≈35%)**: Secondary info
  - Per-worker summary (compact cards)
  - Risk escalation timeline
  - Raw detection counts

### Responsive Design
- **Wide screens (>1280px)**: Full dashboard layout with 3-column analytics
- **Medium (≤1280px)**: Single column with 2-column analytics
- **Mobile (<768px)**: Stacked vertical layout with single-column analytics

All features remain fully accessible on all screen sizes.

### Key Improvements
- ✅ Better horizontal space utilization (1600px max width vs 1100px)
- ✅ Reduced vertical scrolling (compact cards, smaller charts)
- ✅ Professional dashboard feel vs form-like layout
- ✅ Analytics in 3-column grid (180px height vs 240-260px)
- ✅ Improved visual hierarchy with section dividers

## 🛠️ Alternative Setup (React Frontend)

For the separate React UI experience:

**Terminal 1** - Backend API:
```bash
python backend_api.py
```

**Terminal 2** - Frontend:
```bash
cd Worksafe-vision-frontend
npm install
npm run dev
```

Access at: http://localhost:3000

**Test CORS** (optional):
```bash
python test_cors.py
```

## 🎯 Models & Configuration

### PPE Detection Model (Required)

- Location: `models/best.pt`
- Type: YOLOv8 trained on construction site PPE
- Detects: Hardhats, Masks, Safety Vests, Persons

### Posture Model (Optional)

- Default: `yolov8n-pose.pt` (auto-downloaded by Ultralytics)
- Override with environment variable:
  ```bash
  export VISIONARMOR_POSE_MODEL=/path/to/custom/pose.pt
  ```
- If unavailable, UI continues to work but posture is marked as "unavailable"

### Voice Instructor (Offline TTS)

The Flask UI provides offline text-to-speech for safety instructions.

**Setup Piper** (recommended on Python 3.12):

1. Place Piper voice files:
   - See `models/piper/README.md` for download instructions
   - Required files:
     - `models/piper/voice.onnx`
     - `models/piper/voice.onnx.json`

2. Configure in `.env`:
   ```env
   VISIONARMOR_TTS_BACKEND=piper
   VISIONARMOR_PIPER_MODEL_PATH=models/piper/voice.onnx
   VISIONARMOR_PIPER_CONFIG_PATH=models/piper/voice.onnx.json
   ```

### Hindi Translation (Offline)

WorkSafe Vision can translate safety instructions to Hindi offline.

1. Install dependency:
   ```bash
   pip install argostranslate
   ```

2. Place Argos model package:
   - Location: `models/translate/`
   - See `models/translate/README.md`
   - Required: **English → Hindi** (`en` → `hi`)

3. Configure in `.env`:
   ```env
   VISIONARMOR_VOICE_LANG=hi
   VISIONARMOR_TRANSLATION_ENABLED=1
   VISIONARMOR_TRANSLATE_MODELS_DIR=models/translate
   ```

4. Use the language dropdown in the UI next to the 🔊 player

## 📊 Risk Escalation Timeline

The timeline visualizes how overall safety risk changes over time:

- **X-axis**: Time (seconds)
- **Y-axis**: Risk level (Safe=0, Warning=1, Critical=2)

### Mode Behavior

- **Image**: Single point at t=0 (snapshot)
- **Video**: Three timestamps (start/middle/end) using first frame analysis
- **Live**: Rolling 60-second buffer with real-time updates

### API Endpoints

- `GET /risk/timeline?mode=live` - Live mode timeline
- `GET /risk/timeline?token=<report_token>` - Image/video mode timeline

## 📄 PDF Reports

Downloadable PDF reports include:

- AI safety summary and recommendations
- All 5 analytics charts (embedded)
- Risk escalation timeline with duration narrative
- Per-worker violation details
- Raw detection counts

Reports are generated on-demand and cached with unique tokens.

## ⚙️ Environment Variables

Create a `.env` file in the project root:

### Core Settings
```env
VISIONARMOR_SECRET_KEY=your-secret-key-here
VISIONARMOR_POSE_MODEL=yolov8n-pose.pt
```

### Voice & TTS
```env
VISIONARMOR_TTS_BACKEND=piper
VISIONARMOR_PIPER_MODEL_PATH=models/piper/voice.onnx
VISIONARMOR_PIPER_CONFIG_PATH=models/piper/voice.onnx.json
VISIONARMOR_VOICE_LANG=en
```

### Translation
```env
VISIONARMOR_TRANSLATION_ENABLED=1
VISIONARMOR_TRANSLATE_MODELS_DIR=models/translate
```

## 🐛 Troubleshooting

### Model not found error
**Error**: `FileNotFoundError: models/best.pt`

**Solution**: Ensure the PPE detection model exists at `models/best.pt`. This is required for the application to run.

### Video processing fails
**Error**: "Failed to process video"

**Solutions**:
1. Check terminal output for detailed error messages
2. Install ffmpeg: `sudo apt install ffmpeg` (Linux) or `brew install ffmpeg` (macOS)
3. Verify video file format (MP4, AVI, MOV supported)
4. Check file permissions in `uploads/` and `runs/detect/` directories

### Live camera not starting
**Error**: Camera fails to initialize

**Solutions**:
1. Close other applications using the webcam (Zoom, Skype, etc.)
2. Check browser permissions for camera access
3. Restart the Flask server
4. Try a different browser (Chrome/Firefox recommended)

### Hindi audio still sounds English
**Issue**: Voice instruction doesn't translate

**Solutions**:
1. Verify `argostranslate` is installed: `pip list | grep argos`
2. Check correct `.argosmodel` file in `models/translate/`
3. Ensure translation is enabled in `.env`
4. Restart the Flask server after configuration changes

### Charts not displaying
**Issue**: Analytics dashboard shows empty charts

**Solutions**:
1. Check browser console for JavaScript errors (F12)
2. Ensure Plotly.js is loading correctly
3. Clear browser cache and reload
4. Check that detection was successful (worker data exists)

## 📁 Project Structure

```
WorkSafe-vision/
├── Worksafe-vision/          # Main application package
│   ├── __main__.py            # Entry point (python -m Worksafe-vision)
│   ├── app.py                 # Flask application factory
│   ├── detector.py            # PPE detection logic
│   ├── posture.py             # Posture analysis
│   ├── analytics.py           # Analytics computations
│   ├── ai_explainer.py        # AI incident explanations
│   ├── voice_instructor.py    # Voice TTS system
│   ├── translator.py          # Offline translation
│   ├── risk_timeline.py       # Risk escalation tracking
│   ├── report_generator.py    # PDF report generation
│   ├── templates/             # Jinja2 HTML templates
│   │   ├── image.html
│   │   ├── video.html
│   │   └── live.html
│   └── static/                # CSS, JavaScript, assets
│       ├── css/style.css      # Dashboard styling
│       └── js/                # Frontend scripts
├── models/                    # AI models and assets
│   ├── best.pt                # PPE detection model (required)
│   ├── piper/                 # Voice models (optional)
│   └── translate/             # Translation models (optional)
├── dataset/                   # Training dataset
├── runs/detect/               # YOLO detection outputs
├── app.py                     # Wrapper script
├── backend_api.py             # Alternative API backend
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## 🔄 Recent Updates

### v2.0 - Dashboard Redesign (Feb 2026)
- ✅ Redesigned UI with professional dashboard layout
- ✅ Optimized for horizontal space utilization
- ✅ Reduced vertical scrolling by 40%
- ✅ 3-column analytics grid on wide screens
- ✅ Compact card designs throughout
- ✅ Improved responsive breakpoints
- ✅ Enhanced visual hierarchy

### Bug Fixes
- ✅ Fixed video processing path issues
- ✅ Improved error logging for video detection
- ✅ Fixed ffmpeg conversion handling
- ✅ Better detection output folder management

## 📚 Dataset & Training

This repository includes a training dataset and Jupyter notebook:

- **Dataset**: Construction Site Safety Image Dataset (Roboflow export)
- **Location**: `dataset/` directory
- **Notebook**: `WorkSafe-vision.ipynb`
- **Classes**: Hardhat, NO-Hardhat, Mask, NO-Mask, Safety Vest, NO-Safety Vest, Person

Training configuration and model weights are maintained separately.

## 🤝 Contributing

Contributions are welcome! Please ensure:
- Code follows existing patterns and style
- All features tested across image/video/live modes
- UI remains responsive on all screen sizes
- Detection logic integrity preserved

## 📝 License

See project documentation for licensing details.

## 🔗 Resources

- YOLOv8 Documentation: https://docs.ultralytics.com
- Piper TTS: https://github.com/rhasspy/piper
- Argos Translate: https://github.com/argosopentech/argos-translate
- Plotly.js: https://plotly.com/javascript/

---

**WorkSafe Vision** - Making worksites safer with AI-powered monitoring 🏗️ 🦺
