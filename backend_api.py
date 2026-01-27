from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import cv2
import os
import glob
import time
from werkzeug.utils import secure_filename
import shutil

app = Flask(__name__)

# ✅ CORS Configuration - Allow frontend access
CORS(app, 
     resources={r"/*": {
         "origins": ["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000", "http://127.0.0.1:3001"],
         "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
         "allow_headers": ["Content-Type", "Authorization", "Accept"],
         "expose_headers": ["Content-Type"],
         "supports_credentials": True,
         "max_age": 3600
     }})

# Configuration
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Lazy load model to avoid startup issues
model = None

def get_model():
    """Lazy load YOLO model"""
    global model
    if model is None:
        try:
            from ultralytics import YOLO
            model = YOLO("models/best.pt")
            print("✅ Model loaded successfully!")
        except Exception as e:
            print(f"❌ Error loading model: {e}")
            raise
    return model

# Allowed extensions
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'avi', 'mov'}

def allowed_file(filename, allowed_extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions

def process_image_detection(image_path):
    """Process image and return detection results"""
    try:
        model = get_model()
        # Create unique output folder
        unique_name = f"predict_{int(time.time() * 1000)}"
        
        print(f"   🔍 Running detection with folder: {unique_name}")
        results = model.predict(
            source=image_path, 
            show=False, 
            save=True, 
            project="runs/detect", 
            name=unique_name, 
            exist_ok=True
        )
        
        # Wait for file to be written
        time.sleep(1)
        
        # Get output folder - try multiple approaches
        output_folder = os.path.join("runs/detect", unique_name)
        
        if not os.path.exists(output_folder):
            print(f"   ⚠️  Expected folder not found: {output_folder}")
            # Try to find the most recent folder
            all_folders = glob.glob("runs/detect/predict_*")
            if all_folders:
                output_folder = max(all_folders, key=os.path.getmtime)
                print(f"   📁 Using most recent folder: {output_folder}")
            elif results and hasattr(results[0], 'save_dir'):
                output_folder = str(results[0].save_dir)
                print(f"   📁 Using results save_dir: {output_folder}")
        
        print(f"   📂 Looking for processed image in: {output_folder}")
        
        # Find processed image - try multiple extensions
        image_files = glob.glob(os.path.join(output_folder, "*.jpg"))
        if not image_files:
            image_files = glob.glob(os.path.join(output_folder, "*.jpeg"))
        if not image_files:
            image_files = glob.glob(os.path.join(output_folder, "*.png"))
        
        if not image_files:
            print(f"   ❌ No processed image found in {output_folder}")
            print(f"   📋 Folder contents: {os.listdir(output_folder) if os.path.exists(output_folder) else 'Folder does not exist'}")
            return None, None
        
        processed_image_path = image_files[0]
        print(f"   ✅ Found processed image: {processed_image_path}")
        
        # Extract detection info - match your model classes
        detection_info = {
            'hardhat': 0, 'mask': 0, 'no-hardhat': 0, 'no-mask': 0, 
            'no-safety vest': 0, 'person': 0, 'safety cone': 0, 
            'safety vest': 0, 'machinery': 0, 'vehicle': 0
        }
        
        if results and len(results) > 0 and results[0].boxes is not None:
            boxes = results[0].boxes
            if boxes.cls is not None:
                detected_classes = [results[0].names[int(cls)].lower() for cls in boxes.cls.cpu().numpy()]
                print(f"   🎯 Detected classes: {detected_classes}")
                for d in detected_classes:
                    if d in detection_info:
                        detection_info[d] += 1
        
        return processed_image_path, detection_info
        
    except Exception as e:
        print(f"   ❌ Error in process_image_detection: {str(e)}")
        import traceback
        traceback.print_exc()
        return None, None

def process_video_detection(video_path):
    """Process video and return detection results"""
    try:
        model = get_model()
        unique_name = f"predict_{int(time.time() * 1000)}"
        
        print(f"   🎬 Processing video with folder: {unique_name}")
        results = model.predict(
            source=video_path, 
            show=False, 
            save=True, 
            project="runs/detect", 
            name=unique_name, 
            exist_ok=True
        )
        
        time.sleep(3)
        
        output_folder = os.path.join("runs/detect", unique_name)
        
        if not os.path.exists(output_folder):
            all_folders = glob.glob("runs/detect/predict_*")
            if all_folders:
                output_folder = max(all_folders, key=os.path.getmtime)
        
        # Find processed video
        video_files = glob.glob(os.path.join(output_folder, "*.mp4"))
        if not video_files:
            video_files = glob.glob(os.path.join(output_folder, "*.avi"))
        
        if not video_files:
            print(f"   ❌ No processed video found in {output_folder}")
            return None
        
        print(f"   ✅ Found processed video: {video_files[0]}")
        return video_files[0]
        
    except Exception as e:
        print(f"   ❌ Error in process_video_detection: {str(e)}")
        return None

@app.route('/health', methods=['GET', 'OPTIONS'])
def health_check():
    """Health check endpoint"""
    if request.method == 'OPTIONS':
        return '', 200
    
    print("✅ Health check requested from:", request.remote_addr)
    return jsonify({
        'status': 'ok',
        'message': 'Backend is running',
        'model_loaded': model is not None,
        'timestamp': time.time()
    }), 200

@app.route('/detect/image', methods=['POST', 'OPTIONS'])
def detect_image():
    """Image detection endpoint"""
    if request.method == 'OPTIONS':
        return '', 200
    
    print(f"\n{'='*60}")
    print(f"📸 Image detection request received from: {request.remote_addr}")
    print(f"   Content-Type: {request.content_type}")
    print(f"   Files in request: {list(request.files.keys())}")
    
    if 'image' not in request.files:
        print("❌ No image file in request")
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        print("❌ No file selected")
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
        print(f"❌ Invalid file type: {file.filename}")
        return jsonify({'error': 'Invalid file type. Use JPG or PNG'}), 400
    
    try:
        # Save uploaded file
        filename = secure_filename(file.filename)
        timestamp = int(time.time() * 1000)
        temp_path = os.path.join(UPLOAD_FOLDER, f"{timestamp}_{filename}")
        file.save(temp_path)
        print(f"   💾 Saved uploaded file to: {temp_path}")
        
        # Process image
        processed_path, detections = process_image_detection(temp_path)
        
        if not processed_path or not os.path.exists(processed_path):
            print("❌ Failed to process image or find processed file")
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return jsonify({'error': 'Failed to process image'}), 500
        
        # Copy processed image to output folder for serving
        output_filename = f"processed_{timestamp}.jpg"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        shutil.copy(processed_path, output_path)
        print(f"   📤 Copied processed image to: {output_path}")
        
        # Clean up temp file
        os.remove(temp_path)
        
        response_data = {
            'success': True,
            'processed_image_url': f'http://localhost:5000/outputs/{output_filename}',
            'detections': detections,
            'timestamp': time.time()
        }
        
        print(f"   ✅ Success! Returning detection results")
        print(f"   🎯 Detections: {detections}")
        print(f"{'='*60}\n")
        
        return jsonify(response_data), 200
        
    except Exception as e:
        print(f"❌ Error processing image: {str(e)}")
        import traceback
        traceback.print_exc()
        # Clean up temp file if it exists
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        return jsonify({'error': str(e)}), 500

@app.route('/detect/video', methods=['POST', 'OPTIONS'])
def detect_video():
    """Video detection endpoint"""
    if request.method == 'OPTIONS':
        return '', 200
    
    print(f"\n{'='*60}")
    print(f"🎥 Video detection request received from: {request.remote_addr}")
    
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400
    
    file = request.files['video']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename, ALLOWED_VIDEO_EXTENSIONS):
        return jsonify({'error': 'Invalid file type. Use MP4 or AVI'}), 400
    
    try:
        # Save uploaded file
        filename = secure_filename(file.filename)
        timestamp = int(time.time() * 1000)
        temp_path = os.path.join(UPLOAD_FOLDER, f"{timestamp}_{filename}")
        file.save(temp_path)
        print(f"   💾 Saved uploaded video to: {temp_path}")
        
        # Process video
        processed_path = process_video_detection(temp_path)
        
        if not processed_path or not os.path.exists(processed_path):
            print("❌ Failed to process video")
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return jsonify({'error': 'Failed to process video'}), 500
        
        # Copy processed video to output folder
        output_filename = f"processed_{timestamp}.mp4"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        shutil.copy(processed_path, output_path)
        print(f"   📤 Copied processed video to: {output_path}")
        
        # Clean up temp file
        os.remove(temp_path)
        
        # Get video info
        cap = cv2.VideoCapture(output_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        
        response_data = {
            'success': True,
            'processed_video_url': f'http://localhost:5000/outputs/{output_filename}',
            'total_frames': total_frames,
            'persons_detected': 0,
            'violations': 0,
            'timestamp': time.time()
        }
        
        print(f"   ✅ Success! Video processed")
        print(f"{'='*60}\n")
        
        return jsonify(response_data), 200
        
    except Exception as e:
        print(f"❌ Error processing video: {str(e)}")
        import traceback
        traceback.print_exc()
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        return jsonify({'error': str(e)}), 500

@app.route('/detect/live/start', methods=['POST', 'OPTIONS'])
def start_live_detection():
    """Start live camera detection"""
    if request.method == 'OPTIONS':
        return '', 200
    
    print(f"📹 Live detection start requested from: {request.remote_addr}")
    return jsonify({
        'success': True,
        'stream_url': 'http://localhost:5000/live/stream',
        'session_id': f"session_{int(time.time())}"
    }), 200

@app.route('/detect/live/stop', methods=['POST', 'OPTIONS'])
def stop_live_detection():
    """Stop live camera detection"""
    if request.method == 'OPTIONS':
        return '', 200
    
    print(f"🛑 Live detection stop requested from: {request.remote_addr}")
    return jsonify({
        'success': True,
        'message': 'Live detection stopped'
    }), 200

@app.route('/outputs/<filename>', methods=['GET'])
def serve_output(filename):
    """Serve processed files"""
    file_path = os.path.join(OUTPUT_FOLDER, filename)
    if os.path.exists(file_path):
        print(f"📥 Serving file: {filename}")
        return send_file(file_path)
    print(f"❌ File not found: {filename}")
    return jsonify({'error': 'File not found'}), 404

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 WorkSafe Vision Backend API Server")
    print("="*60)
    print("📍 Server running at: http://localhost:5000")
    print("📊 Model: models/best.pt")
    print("✅ Ready to receive requests from React frontend")
    print("="*60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=True)
