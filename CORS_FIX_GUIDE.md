# 🔧 CORS FIX - STARTUP CHECKLIST

## ✅ What Was Fixed

### Backend Changes (backend_api.py)
1. **Removed conflicting CORS headers** - Deleted manual `@app.after_request` that was overriding flask-cors
2. **Properly configured flask-cors** - Using `resources` parameter for better control
3. **Added OPTIONS handling** - All endpoints now properly handle preflight requests
4. **Enhanced logging** - Better debugging output for incoming requests
5. **Fixed health endpoint** - Returns proper JSON with `status: "ok"`

### Key Changes:
- ✅ CORS now allows: `http://localhost:3000`, `http://127.0.0.1:3000`
- ✅ All endpoints handle OPTIONS method (preflight)
- ✅ Proper multipart/form-data support
- ✅ Backend listens on `0.0.0.0:5000` (accessible from frontend)

---

## 🚀 How to Start the Application

### Step 1: Verify flask-cors is installed
```bash
cd /home/suprth_05/Desktop/VisionArmor-AI_Based_Worksite_Protection
pip install flask-cors
```

### Step 2: Start the Backend
```bash
python backend_api.py
```

**Expected output:**
```
🚀 WorkSafe Vision Backend API Server
📍 Server running at: http://localhost:5000
📊 Model loaded: models/best.pt
✅ Ready to receive requests from React frontend
```

### Step 3: Test Backend (Optional but Recommended)
In a **new terminal**:
```bash
python test_cors.py
```

**Expected:** All 3 tests should PASS ✅

### Step 4: Start the Frontend
In a **new terminal**:
```bash
cd visionarmor-frontend
npm run dev
```

**Expected output:**
```
VITE v5.x.x  ready in xxx ms
➜  Local:   http://localhost:3000/
```

### Step 5: Test in Browser
1. Open: `http://localhost:3000`
2. Try uploading an image
3. Check browser console (F12) - should see NO CORS errors

---

## 🧪 Verification Tests

### Test 1: Health Check
Open browser console (F12) and run:
```javascript
fetch('http://localhost:5000/health')
  .then(r => r.json())
  .then(console.log)
```

**Expected result:**
```json
{
  "status": "ok",
  "message": "Backend is running",
  "model_loaded": true,
  "timestamp": 1706227200.123
}
```

### Test 2: CORS Preflight
This happens automatically when React sends requests. Check Network tab:
- Should see OPTIONS request with Status 200
- Should see POST request with Status 200 (not null or CORS error)

---

## ❌ Common Issues & Solutions

### Issue 1: "Status code: (null)" or "CORS request did not succeed"
**Cause:** Backend not running or wrong port

**Solution:**
```bash
# Check if backend is running
curl http://localhost:5000/health

# If no response, restart backend
python backend_api.py
```

### Issue 2: "No 'Access-Control-Allow-Origin' header"
**Cause:** flask-cors not installed

**Solution:**
```bash
pip install flask-cors
```

### Issue 3: "Port 5000 already in use"
**Solution:**
```bash
# Find and kill process on port 5000
lsof -ti:5000 | xargs kill -9

# Or change port in backend_api.py (line 285):
app.run(host='0.0.0.0', port=5001, debug=True)

# Then update frontend api.js to use port 5001
```

### Issue 4: OPTIONS request returns 404
**Cause:** Endpoint missing OPTIONS method

**Solution:** Already fixed - all endpoints now have `methods=['POST', 'OPTIONS']`

### Issue 5: Frontend shows "Network Error"
**Solutions:**
1. Check backend terminal for errors
2. Verify both servers are running
3. Check browser console for actual error message
4. Try: `curl -X POST http://localhost:5000/detect/image` (should return 400 but not crash)

---

## 📋 Technical Details

### CORS Configuration
```python
CORS(app, 
     resources={r"/*": {
         "origins": ["http://localhost:3000", "http://localhost:3001", ...],
         "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
         "allow_headers": ["Content-Type", "Authorization", "Accept"],
         "supports_credentials": True
     }})
```

### Endpoints Fixed
- ✅ `GET /health` - Health check
- ✅ `POST /detect/image` - Image detection
- ✅ `POST /detect/video` - Video detection  
- ✅ `POST /detect/live/start` - Start live detection
- ✅ `POST /detect/live/stop` - Stop live detection
- ✅ `GET /outputs/<filename>` - Serve processed files

### Frontend Configuration (Already Correct)
```javascript
// visionarmor-frontend/src/services/api.js
const API_BASE_URL = 'http://localhost:5000';
```

---

## 🎯 Success Criteria

After following this guide, you should be able to:
1. ✅ Upload images without CORS errors
2. ✅ Upload videos without CORS errors
3. ✅ See processed results in the UI
4. ✅ No "(null)" status codes in browser console
5. ✅ Backend logs show incoming requests

---

## 🔍 Debugging Commands

### Check if backend is accessible:
```bash
curl http://localhost:5000/health
```

### Check CORS headers:
```bash
curl -I -X OPTIONS http://localhost:5000/detect/image \
  -H "Origin: http://localhost:3000" \
  -H "Access-Control-Request-Method: POST"
```

### Test image upload (requires test image):
```bash
curl -X POST http://localhost:5000/detect/image \
  -F "image=@path/to/test/image.jpg"
```

---

## 📞 Still Having Issues?

If you still see CORS errors after following this guide:

1. **Restart both servers** (Ctrl+C then restart)
2. **Clear browser cache** (Ctrl+Shift+Del)
3. **Check browser console** for exact error message
4. **Run test script:** `python test_cors.py`
5. **Verify both terminals** show the servers are running
6. **Check firewall settings** (shouldn't block localhost)

---

**Last Updated:** January 26, 2026
**Status:** ✅ CORS Configuration Fixed
