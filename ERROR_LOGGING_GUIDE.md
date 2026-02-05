# Error Logging Guide - WorkSafe Vision

## Overview
Enhanced error logging has been implemented across all detection modes (Image, Video, Live) to help debug issues quickly. Errors now display detailed information in the terminal.

## What Changed

### 1. **Image Detection** ([detector.py](Worksafe-vision/detector.py))
- ✅ Fixed relative path issue (was: `"runs/detect"`, now: absolute paths)
- ✅ Added detailed terminal output for each processing step
- ✅ Shows full error traces with file paths and exceptions
- ✅ Validates output folder and file existence with clear messages

**Example Terminal Output:**
```
============================================================
IMAGE DETECTION START: /home/.../uploads/image.jpg
============================================================
Output directory: /home/.../WorkSafe-vision/runs/detect
Prediction folder: predict_1770292829841
SUCCESS: Processed image at /home/.../runs/detect/predict_1770292829841/image.jpg
Detections: {'hardhat': 0, 'no-hardhat': 1, 'person': 2, ...}
============================================================
```

**On Error:**
```
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
ERROR in process_image_detection: [Errno 2] No such file or directory: 'runs/detect/predict_1770292829841'
Image path: /home/.../uploads/test.jpg
Traceback (most recent call last):
  File "/home/.../detector.py", line 95, in process_image_detection
    image_files = glob.glob(os.path.join(output_folder, "*.jpg"))
FileNotFoundError: [Errno 2] No such file or directory
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
```

### 2. **Video Detection** ([detector.py](Worksafe-vision/detector.py))
- ✅ Already had detailed logging from previous fix
- ✅ Enhanced error messages for ffmpeg conversion issues
- ✅ Shows command output (stdout/stderr) when conversion fails

**Example Terminal Output:**
```
============================================================
VIDEO DETECTION START: /home/.../uploads/video.mp4
============================================================
Output directory: /home/.../WorkSafe-vision/runs/detect
Prediction folder: predict_1770293456789
YOLO processing complete
Video saved to: /home/.../runs/detect/predict_1770293456789/video.avi
Converting to browser-compatible MP4...
SUCCESS: Processed video at /home/.../runs/detect/predict_1770293456789/video.mp4
============================================================
```

### 3. **Live Camera Detection** ([detector.py](Worksafe-vision/detector.py))
- ✅ Added warning messages for posture detection failures
- ✅ Non-critical errors don't break live stream
- ✅ Continues processing even if pose model fails

**Example Terminal Output:**
```
[LIVE/POSTURE WARNING] Pose detection failed: CUDA out of memory
```

### 4. **Flask Routes** ([app.py](Worksafe-vision/app.py))
- ✅ Enhanced flash messages: "Failed to process image. Check terminal for details."
- ✅ Added route-level logging showing upload path, processed path, and existence checks
- ✅ Both image and video routes now log failures

**Example Terminal Output:**
```
[IMAGE DETECTION FAILED]
Upload path: /home/.../uploads/construction_site.jpg
Processed path: None
Path exists: N/A
```

## How to Debug Issues

### Step 1: Check Terminal Output
When you get "Failed to process image/video" in the browser, **immediately check the terminal** running the Flask server. You'll see:

1. **Start marker** with `===` showing detection began
2. **Processing steps** with paths and folder names
3. **Success or error** with detailed information
4. **Detections** showing what objects were found

### Step 2: Common Errors and Solutions

#### "Output folder not found"
```
WARNING: Output folder not found: /home/.../runs/detect/predict_123456
```
**Solution**: YOLO might be saving to a different location. Check if `runs/` folder has correct permissions.

#### "No processed images found"
```
ERROR: No processed images found in /home/.../runs/detect/predict_123456
Files in folder: ['labels.txt', 'log.txt']
```
**Solution**: YOLO ran but didn't save images. Check if the input image is valid (not corrupted).

#### "FileNotFoundError"
```
ERROR in process_image_detection: [Errno 2] No such file or directory
```
**Solution**: Path issue. The traceback will show which path is problematic.

#### ffmpeg Conversion Failed
```
ERROR: ffmpeg conversion failed
Command: ffmpeg -i input.avi -c:v libx264 output.mp4
stderr: Unknown encoder 'libx264'
```
**Solution**: Install ffmpeg with h264 support: `sudo apt install ffmpeg`

### Step 3: Enable Python Debug Mode (Advanced)
For even more detailed logging, edit [\_\_main\_\_.py](Worksafe-vision/__main__.py):

```python
if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)  # Add debug=True
```

⚠️ **Warning**: Only use `debug=True` for development, never in production!

## Testing Error Logging

### Test 1: Upload Invalid Image
1. Create a corrupted image: `echo "not an image" > test.jpg`
2. Upload to Image Detection page
3. Check terminal for detailed error trace

### Test 2: Simulate Path Issue
1. Remove write permissions: `chmod 444 runs/detect/`
2. Upload valid image
3. Terminal will show "Permission denied" error with full path

### Test 3: Test Live Detection
1. Start live camera (may need to accept browser permissions)
2. If posture detection fails, you'll see non-critical warnings
3. PPE detection continues working

## Error Log Format

All errors follow this pattern:

```
=== or !!! (border)
[MODE] ERROR TYPE: Brief description
Detailed information:
  - File paths
  - Variable values
  - Traceback (if exception)
=== or !!! (border)
```

- `===` = Normal processing information
- `!!!` = Critical errors requiring attention

## Tips for Better Debugging

1. **Keep terminal visible** while using the web interface
2. **Scroll to latest output** after each upload/action
3. **Copy error traces** when reporting issues
4. **Check folder permissions** if file I/O errors occur
5. **Verify model files exist**: `models/best.pt` and `yolov8n-pose.pt`

## Summary of Changes

| Mode | Before | After |
|------|--------|-------|
| Image | Silent failures, no logs | Full trace with paths & detections |
| Video | Some logging | Enhanced with ffmpeg stderr |
| Live | Silent posture errors | Warning messages (non-breaking) |
| Flask | Generic error messages | Specific messages + terminal logs |

All detection modes now provide **actionable debugging information** directly in the terminal where the server is running.
