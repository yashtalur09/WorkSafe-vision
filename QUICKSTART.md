# 🚀 WorkSafe Vision - Quick Start Guide

Get up and running with WorkSafe Vision in less than 5 minutes!

## ⚡ Fast Setup

### 1. Activate Virtual Environment
```bash
cd /path/to/WorkSafe-vision
source .venv/bin/activate
```

### 2. Run the Application

**✅ Recommended command:**
```bash
python -m Worksafe-vision
```

**Alternative:**
```bash
python app.py
```

### 3. Access the Dashboard

Open your browser:
- **Image Detection**: http://localhost:5000/image
- **Video Detection**: http://localhost:5000/video  
- **Live Camera**: http://localhost:5000/live

## 📌 First Time Setup

If this is your first time:

```bash
# 1. Create virtual environment
python3 -m venv .venv

# 2. Activate it
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Verify models exist
ls models/best.pt  # Should exist

# 5. Run the app
python -m Worksafe-vision
```

## ✅ Verify Everything Works

### Test Image Detection
1. Go to http://localhost:5000/image
2. Upload a construction site image
3. Click "Run Detection"
4. View results in the dashboard layout

### Test Video Detection
1. Go to http://localhost:5000/video
2. Upload a short video (MP4/AVI/MOV)
3. Wait for processing
4. View processed video with detections

### Test Live Camera
1. Go to http://localhost:5000/live
2. Click "Start Camera"
3. Allow browser camera permissions
4. View real-time PPE detection

## 🐛 Common Issues

### Issue: "Module not found" error
**Solution:** Make sure virtual environment is activated
```bash
source .venv/bin/activate  # Then retry
```

### Issue: "models/best.pt not found"
**Solution:** Verify the PPE model exists
```bash
ls models/best.pt
```

### Issue: Video processing fails
**Solution:** Install ffmpeg
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

### Issue: Live camera won't start
**Solution:** 
- Close other apps using the camera (Zoom, Skype, etc.)
- Refresh the browser and allow camera permissions

## 📊 Dashboard Features

Once running, you'll have access to:

- ✅ **Left Panel**: Detection output, status badges, AI explanations
- ✅ **Right Sidebar**: Per-worker summaries, risk timeline
- ✅ **Analytics**: 5 interactive charts (3-column grid on wide screens)
- ✅ **Voice Instructions**: 🔊 Play safety guidance (English/Hindi)
- ✅ **PDF Reports**: Download comprehensive reports

## 🎯 Next Steps

After basic setup works:

1. **Configure Voice TTS** (Optional)
   - See `models/piper/README.md`
   - Place voice model files
   - Configure in `.env`

2. **Enable Hindi Translation** (Optional)
   ```bash
   pip install argostranslate
   # Place translation models in models/translate/
   ```

3. **Review Full README**
   - See [README.md](README.md) for complete documentation
   - Environment variables configuration
   - Advanced features and troubleshooting

## 💡 Tips

- **Performance**: For faster video processing, ensure ffmpeg is installed
- **Layout**: Dashboard works best on screens ≥1280px wide
- **Mobile**: All features work on mobile but in single-column layout
- **Camera**: Close other camera apps before using Live mode
- **Reports**: PDF reports include all analytics + risk timeline

## 🆘 Need Help?

Check terminal output for detailed error messages:
- Video processing errors show detailed logs
- Detection issues display in browser console (F12)
- Model loading problems appear at startup

For detailed troubleshooting, see the **Troubleshooting** section in [README.md](README.md).

---

**Ready to go!** 🎉 Your WorkSafe Vision dashboard is now running at http://localhost:5000
