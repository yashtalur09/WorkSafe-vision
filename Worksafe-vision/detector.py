import glob
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import cv2
import torch

# Fix for PyTorch 2.6+ weights_only default change.
# YOLO checkpoints saved by Ultralytics require weights_only=False to load.
# Only do this if you trust the checkpoint file (models/best.pt).
_original_torch_load = torch.load


def _patched_torch_load(*args, **kwargs):
    kwargs.setdefault("weights_only", False)
    return _original_torch_load(*args, **kwargs)


torch.load = _patched_torch_load

# NOTE: This module intentionally reuses the existing YOLO logic style from
# backend_api.py (lazy load + ultralytics.YOLO.predict + results folder lookup).

# Lazy load model to avoid startup issues
_model = None
_pose_model = None


def get_model():
    """Lazy load YOLO model."""
    global _model
    if _model is None:
        from ultralytics import YOLO

        _model = YOLO("models/best.pt")
    return _model


def get_pose_model():
    """Lazy load a YOLOv8 pose model for posture/activity detection.

    By default this uses `yolov8n-pose.pt` (CPU-friendly). Ultralytics will try
    to download it if not present. You can override the model path via env var
    `VISIONARMOR_POSE_MODEL`.
    """
    global _pose_model
    if _pose_model is None:
        from ultralytics import YOLO

        pose_path = os.environ.get("VISIONARMOR_POSE_MODEL", "yolov8n-pose.pt")
        try:
            _pose_model = YOLO(pose_path)
        except Exception:
            _pose_model = None
    return _pose_model


ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "avi", "mov"}


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def process_image_detection(image_path: str) -> Tuple[Optional[str], Optional[Dict[str, int]]]:
    """Process image and return (processed_image_path, detections)."""
    try:
        print(f"\n{'='*60}")
        print(f"IMAGE DETECTION START: {image_path}")
        print(f"{'='*60}")
        
        model = get_model()
        unique_name = f"predict_{int(time.time() * 1000)}"
        
        # Get absolute path to project root
        base_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(base_dir)
        runs_dir = os.path.join(parent_dir, "runs", "detect")
        os.makedirs(runs_dir, exist_ok=True)
        
        print(f"Output directory: {runs_dir}")
        print(f"Prediction folder: {unique_name}")

        results = model.predict(
            source=image_path,
            show=False,
            save=True,
            project=runs_dir,
            name=unique_name,
            exist_ok=True,
        )

        time.sleep(1)

        output_folder = os.path.join(runs_dir, unique_name)
        if not os.path.exists(output_folder):
            print(f"WARNING: Output folder not found: {output_folder}")
            all_folders = glob.glob(os.path.join(runs_dir, "predict_*"))
            if all_folders:
                output_folder = max(all_folders, key=os.path.getmtime)
                print(f"Using latest folder: {output_folder}")
            elif results and hasattr(results[0], "save_dir"):
                output_folder = str(results[0].save_dir)
                print(f"Using save_dir from results: {output_folder}")

        if not os.path.exists(output_folder):
            print(f"ERROR: Output folder still doesn't exist: {output_folder}")
            return None, None

        image_files = glob.glob(os.path.join(output_folder, "*.jpg"))
        if not image_files:
            image_files = glob.glob(os.path.join(output_folder, "*.jpeg"))
        if not image_files:
            image_files = glob.glob(os.path.join(output_folder, "*.png"))

        if not image_files:
            print(f"ERROR: No processed images found in {output_folder}")
            print(f"Files in folder: {os.listdir(output_folder) if os.path.exists(output_folder) else 'N/A'}")
            return None, None

        processed_image_path = image_files[0]
        print(f"SUCCESS: Processed image at {processed_image_path}")

        detection_info = {
            "hardhat": 0,
            "mask": 0,
            "no-hardhat": 0,
            "no-mask": 0,
            "no-safety vest": 0,
            "person": 0,
            "safety cone": 0,
            "safety vest": 0,
            "machinery": 0,
            "vehicle": 0,
        }

        if results and len(results) > 0 and results[0].boxes is not None:
            boxes = results[0].boxes
            if boxes.cls is not None:
                detected_classes = [results[0].names[int(cls)].lower() for cls in boxes.cls.cpu().numpy()]
                for cls_name in detected_classes:
                    if cls_name in detection_info:
                        detection_info[cls_name] += 1
        
        print(f"Detections: {detection_info}")
        print(f"{'='*60}\n")
        return processed_image_path, detection_info

    except Exception as e:
        print(f"\n{'!'*60}")
        print(f"ERROR in process_image_detection: {e}")
        print(f"Image path: {image_path}")
        import traceback
        traceback.print_exc()
        print(f"{'!'*60}\n")
        return None, None


def process_video_detection(video_path: str) -> Optional[str]:
    """Process video and return processed video file path.
    
    Uses manual processing with explicit codec to avoid Windows VideoWriter issues.
    """
    try:
        print(f"\n{'='*60}")
        print(f"VIDEO DETECTION START: {video_path}")
        print(f"{'='*60}")
        
        model = get_model()
        unique_name = f"predict_{int(time.time() * 1000)}"
        
        # Get absolute path to WorkSafe-vision directory
        base_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(base_dir)
        runs_dir = os.path.join(parent_dir, "runs", "detect")
        output_folder = os.path.join(runs_dir, unique_name)
        os.makedirs(output_folder, exist_ok=True)

        # Open input video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"ERROR: Cannot open video file: {video_path}")
            return None

        # Get video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"Video info: {width}x{height} @ {fps}fps, {total_frames} frames")

        # Output video path
        output_video_path = os.path.join(output_folder, "output.mp4")
        
        # Try to use ffmpeg-based processing if available (more reliable for browser playback)
        try:
            import subprocess
            subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True, timeout=5)
            print("ffmpeg detected - using ffmpeg-based processing for better compatibility")
            cap.release()
            return _process_video_with_ffmpeg(video_path, output_folder, model)
        except (subprocess.CalledProcessError, FileNotFoundError, Exception):
            print("ffmpeg not available or failed - using OpenCV VideoWriter")
        
        # Try multiple codecs for Windows compatibility
        fourcc_options = [
            ('mp4v', '.mp4'),  # MPEG-4
            ('XVID', '.avi'),  # Xvid (fallback)
            ('MJPG', '.avi'),  # Motion JPEG (most compatible)
        ]
        
        writer = None
        for codec, ext in fourcc_options:
            try:
                test_path = os.path.join(output_folder, f"output{ext}")
                fourcc = cv2.VideoWriter_fourcc(*codec)
                test_writer = cv2.VideoWriter(test_path, fourcc, fps, (width, height))
                if test_writer.isOpened():
                    writer = test_writer
                    output_video_path = test_path
                    print(f"Using codec: {codec} -> {test_path}")
                    break
                else:
                    test_writer.release()
            except Exception as e:
                print(f"Codec {codec} failed: {e}")
                continue
        
        if writer is None or not writer.isOpened():
            cap.release()
            print("ERROR: Could not initialize VideoWriter with any codec")
            print("Attempting ffmpeg fallback...")
            return _process_video_with_ffmpeg(video_path, output_folder, model)

        # Process frames
        frame_count = 0
        print("Processing frames...")
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Run YOLO detection on frame
                results = model.predict(source=frame, show=False, save=False, verbose=False)
                if results and len(results) > 0:
                    annotated_frame = results[0].plot()  # Get annotated frame
                else:
                    annotated_frame = frame
                
                writer.write(annotated_frame)
                frame_count += 1
                
                # Progress indicator
                if frame_count % 30 == 0:
                    progress = (frame_count / total_frames * 100) if total_frames > 0 else 0
                    print(f"Processed {frame_count}/{total_frames} frames ({progress:.1f}%)")
        
        finally:
            cap.release()
            writer.release()
        
        print(f"Processed {frame_count} frames total")
        
        if not os.path.exists(output_video_path) or os.path.getsize(output_video_path) == 0:
            print(f"ERROR: Output video not created or empty: {output_video_path}")
            return None

        print(f"SUCCESS: Video processed at {output_video_path}")
        print(f"{'='*60}\n")
        return output_video_path

    except Exception as e:
        print(f"\n{'!'*60}")
        print(f"ERROR in process_video_detection: {e}")
        import traceback
        traceback.print_exc()
        print(f"{'!'*60}\n")
        return None


def _process_video_with_ffmpeg(video_path: str, output_folder: str, model) -> Optional[str]:
    """Fallback: Process video by extracting frames, running detection, then reassembling with ffmpeg."""
    try:
        print("Using ffmpeg fallback method...")
        import subprocess
        import shutil
        
        # Create temp directories
        frames_dir = os.path.join(output_folder, "frames")
        annotated_dir = os.path.join(output_folder, "annotated")
        os.makedirs(frames_dir, exist_ok=True)
        os.makedirs(annotated_dir, exist_ok=True)
        
        # Extract frames using ffmpeg
        print("Extracting frames...")
        subprocess.run([
            "ffmpeg", "-i", video_path,
            "-qscale:v", "2",
            os.path.join(frames_dir, "frame_%04d.jpg")
        ], check=True, capture_output=True)
        
        # Get frame files
        frame_files = sorted(glob.glob(os.path.join(frames_dir, "*.jpg")))
        if not frame_files:
            print("ERROR: No frames extracted")
            return None
        
        print(f"Processing {len(frame_files)} frames...")
        
        # Process each frame
        for i, frame_path in enumerate(frame_files, 1):
            frame = cv2.imread(frame_path)
            if frame is None:
                continue
            
            results = model.predict(source=frame, show=False, save=False, verbose=False)
            if results and len(results) > 0:
                annotated_frame = results[0].plot()
            else:
                annotated_frame = frame
            
            output_frame_path = os.path.join(annotated_dir, os.path.basename(frame_path))
            cv2.imwrite(output_frame_path, annotated_frame)
            
            if i % 30 == 0:
                print(f"Processed {i}/{len(frame_files)} frames")
        
        # Reassemble video with ffmpeg (browser-compatible settings)
        print("Reassembling video...")
        output_video_path = os.path.join(output_folder, "output.mp4")
        subprocess.run([
            "ffmpeg", "-y",
            "-framerate", "30",
            "-i", os.path.join(annotated_dir, "frame_%04d.jpg"),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            output_video_path
        ], check=True, capture_output=True, timeout=300)
        
        # Cleanup temp directories
        shutil.rmtree(frames_dir, ignore_errors=True)
        shutil.rmtree(annotated_dir, ignore_errors=True)
        
        if os.path.exists(output_video_path):
            print(f"SUCCESS: Video created with ffmpeg: {output_video_path}")
            return output_video_path
        else:
            print("ERROR: ffmpeg failed to create output video")
            return None
            
    except subprocess.CalledProcessError as e:
        print(f"ERROR: ffmpeg command failed: {e}")
        print(f"stderr: {e.stderr.decode() if e.stderr else 'N/A'}")
        return None
    except Exception as e:
        print(f"ERROR in ffmpeg fallback: {e}")
        import traceback
        traceback.print_exc()
        return None


def annotate_frame_bgr(frame_bgr):
    """Run PPE + posture analysis and return an annotated frame plus summary.

    Returns:
      annotated_bgr: frame with YOLO boxes + posture label overlays
      overall: one of {"Safe","Warning","Critical"}
      workers: list[dict] with per-worker posture + missing PPE
      meta: dict with model-support info
    """
    analysis = analyze_frame_bgr(frame_bgr)
    return analysis["annotated_bgr"], analysis["overall"], analysis["workers"], analysis["meta"]


@dataclass
class Det:
    label: str
    conf: float
    xyxy: Tuple[float, float, float, float]


def _xyxy_iou(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    a_area = max(0.0, (ax2 - ax1)) * max(0.0, (ay2 - ay1))
    b_area = max(0.0, (bx2 - bx1)) * max(0.0, (by2 - by1))
    denom = a_area + b_area - inter
    return float(inter / denom) if denom > 0 else 0.0


def _center_in(person: Tuple[float, float, float, float], box: Tuple[float, float, float, float]) -> bool:
    px1, py1, px2, py2 = person
    x1, y1, x2, y2 = box
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    return (px1 <= cx <= px2) and (py1 <= cy <= py2)


def _extract_dets(result: Any) -> List[Det]:
    dets: List[Det] = []
    boxes = getattr(result, "boxes", None)
    names = getattr(result, "names", {})
    if boxes is None or boxes.cls is None or boxes.xyxy is None:
        return dets

    cls_arr = boxes.cls.cpu().numpy()
    conf_arr = boxes.conf.cpu().numpy() if boxes.conf is not None else None
    xyxy_arr = boxes.xyxy.cpu().numpy()
    for i in range(len(cls_arr)):
        cls_id = int(cls_arr[i])
        label = str(names.get(cls_id, cls_id)).lower()
        conf = float(conf_arr[i]) if conf_arr is not None else 0.0
        x1, y1, x2, y2 = [float(v) for v in xyxy_arr[i]]
        dets.append(Det(label=label, conf=conf, xyxy=(x1, y1, x2, y2)))
    return dets


def analyze_frame_bgr(frame_bgr) -> Dict[str, Any]:
    """Analyze a single BGR frame for PPE + posture and produce overlays."""
    from .posture import classify_posture
    from .utils.ppe_rules import DEFAULT_PPE_POLICY, normalize_label, supported_policy
    from .utils.posture_rules import posture_severity

    ppe_model = get_model()
    ppe_results = ppe_model.predict(source=frame_bgr, show=False, save=False, verbose=False)
    ppe_result0 = ppe_results[0]
    # Draw our own color-coded boxes/labels for PPE compliance.
    annotated_bgr = frame_bgr.copy()

    model_names = {normalize_label(str(n).lower()) for n in getattr(ppe_result0, "names", {}).values()}
    policy = supported_policy(model_names, DEFAULT_PPE_POLICY)

    dets = _extract_dets(ppe_result0)

    def _color_for(label: str) -> Tuple[int, int, int]:
        l = label.lower()
        if l.startswith("no-"):
            return (60, 60, 255)  # red-ish (BGR)
        norm = normalize_label(l)
        if norm == "person":
            return (250, 180, 80)  # accent
        if norm in {"hardhat", "mask", "safety vest", "gloves", "boots", "goggles", "harness", "ear protection"}:
            return (80, 200, 120)  # green-ish
        return (200, 200, 200)  # neutral

    for d in dets:
        x1, y1, x2, y2 = d.xyxy
        c = _color_for(d.label)
        cv2.rectangle(annotated_bgr, (int(x1), int(y1)), (int(x2), int(y2)), c, 2)
        txt = f"{d.label} {d.conf:.2f}" if d.conf else d.label
        cv2.putText(
            annotated_bgr,
            txt,
            (int(x1), max(0, int(y1) - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            c,
            2,
            cv2.LINE_AA,
        )

    persons = [d for d in dets if normalize_label(d.label) == "person"]
    ppe_items = [d for d in dets if normalize_label(d.label) != "person"]

    # Posture detections via pose model
    pose_model = get_pose_model()
    pose_matches: List[Tuple[Tuple[float, float, float, float], Any]] = []
    pose_available = pose_model is not None
    if pose_model is not None:
        try:
            pose_results = pose_model.predict(source=frame_bgr, show=False, save=False, verbose=False)
            pose_r0 = pose_results[0]
            pose_boxes = getattr(pose_r0, "boxes", None)
            pose_kpts = getattr(pose_r0, "keypoints", None)
            if pose_boxes is not None and pose_boxes.xyxy is not None and pose_kpts is not None:
                pose_xyxy = pose_boxes.xyxy.cpu().numpy()
                pose_xy = pose_kpts.xy.cpu().numpy()  # (N,17,2)
                for i in range(len(pose_xyxy)):
                    x1, y1, x2, y2 = [float(v) for v in pose_xyxy[i]]
                    pose_matches.append(((x1, y1, x2, y2), pose_xy[i]))
        except Exception as e:
            print(f"[LIVE/POSTURE WARNING] Pose detection failed: {e}")
            pose_available = False

    no_to_required = {
        "no-hardhat": "hardhat",
        "no-mask": "mask",
        "no-safety vest": "safety vest",
    }

    workers: List[Dict[str, Any]] = []
    overall = "Safe"

    for idx, person in enumerate(persons, start=1):
        px1, py1, px2, py2 = person.xyxy
        present: set[str] = set()
        missing: set[str] = set(policy.required)
        missing_by_no: set[str] = set()

        # Assign PPE boxes to this person
        for item in ppe_items:
            if not _center_in(person.xyxy, item.xyxy):
                continue
            norm = normalize_label(item.label)
            if norm in no_to_required:
                missing_by_no.add(no_to_required[norm])
            else:
                present.add(norm)

        # Missing PPE = required - present, but no-* overrides to missing
        missing = set([m for m in missing if m not in present])
        missing |= missing_by_no

        posture_label = "Unknown"
        posture_sev = "safe"
        if pose_available and pose_matches:
            # Match closest pose bbox by IoU
            best_iou = 0.0
            best_kps = None
            for pose_box, kps_xy in pose_matches:
                iou = _xyxy_iou(person.xyxy, pose_box)
                if iou > best_iou:
                    best_iou = iou
                    best_kps = kps_xy
            if best_kps is not None and best_iou > 0.05:
                posture_label = classify_posture(best_kps, 
                                                person_xyxy=_np_xyxy(person.xyxy))
                posture_sev = posture_severity(posture_label)
        elif not pose_available:
            posture_label = "Unavailable"
            posture_sev = "warning"

        # Combine PPE + posture to severity
        worker_level = "Safe"
        if posture_sev == "critical":
            worker_level = "Critical"
        elif missing:
            worker_level = "Warning"
        elif posture_sev == "warning":
            worker_level = "Warning"

        # Escalate overall
        if worker_level == "Critical":
            overall = "Critical"
        elif worker_level == "Warning" and overall != "Critical":
            overall = "Warning"

        # Draw posture label near worker
        label_color = (34, 197, 94)  # green-ish in BGR-ish range is fine for OpenCV
        if worker_level == "Warning":
            label_color = (250, 204, 21)  # amber
        if worker_level == "Critical":
            label_color = (239, 68, 68)  # red

        text = f"W{idx}: {posture_label} | {worker_level}"
        org = (int(px1), max(0, int(py1) - 8))
        cv2.putText(annotated_bgr, text, org, cv2.FONT_HERSHEY_SIMPLEX, 0.55, label_color, 2, cv2.LINE_AA)

        workers.append(
            {
                "id": idx,
                "bbox": [px1, py1, px2, py2],
                "present": sorted([p for p in present if p in set(policy.required) or p in set(policy.optional)]),
                "missing": sorted(list(missing)),
                "posture": posture_label,
                "status": worker_level,
            }
        )

    meta = {
        "supported_required_ppe": list(policy.required),
        "supported_optional_ppe": list(policy.optional),
        "pose_available": bool(pose_available),
    }

    return {
        "annotated_bgr": annotated_bgr,
        "overall": overall,
        "workers": workers,
        "meta": meta,
    }


def _np_xyxy(xyxy: Tuple[float, float, float, float]):
    import numpy as np

    return np.array([xyxy[0], xyxy[1], xyxy[2], xyxy[3]], dtype=float)


def analyze_image_path(image_path: str) -> Dict[str, Any]:
    img = cv2.imread(image_path)
    if img is None:
        return {"overall": "Warning", "workers": [], "meta": {"pose_available": False}, "annotated_bgr": None}
    return analyze_frame_bgr(img)


def analyze_video_first_frame(video_path: str) -> Dict[str, Any]:
    cap = cv2.VideoCapture(video_path)
    try:
        ok, frame = cap.read()
        if not ok or frame is None:
            return {"overall": "Warning", "workers": [], "meta": {"pose_available": False}, "annotated_bgr": None}
        return analyze_frame_bgr(frame)
    finally:
        cap.release()


def convert_to_browser_mp4(input_path: str, output_path: str) -> bool:
    """Convert a video to H.264/AAC MP4 for browser playback. Returns True if created."""
    import subprocess

    try:
        # Use ffmpeg with settings optimized for web playback
        cmd = [
            "ffmpeg",
            "-y",  # Overwrite output
            "-i", input_path,
            "-c:v", "libx264",  # H.264 video codec
            "-preset", "medium",  # Balance between speed and quality
            "-crf", "23",  # Quality (lower = better, 18-28 is good)
            "-c:a", "aac",  # AAC audio codec
            "-b:a", "128k",  # Audio bitrate
            "-movflags", "+faststart",  # Enable progressive streaming
            "-pix_fmt", "yuv420p",  # Pixel format for compatibility
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",  # Ensure even dimensions
            output_path,
        ]
        
        print(f"Converting to browser-compatible MP4...")
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        success = os.path.exists(output_path) and os.path.getsize(output_path) > 0
        if success:
            print(f"SUCCESS: Video converted to browser-compatible format: {output_path}")
            print(f"  File size: {os.path.getsize(output_path) / (1024*1024):.2f} MB")
        else:
            print(f"ERROR: ffmpeg ran but output file not created or empty: {output_path}")
        return success
    except subprocess.TimeoutExpired:
        print(f"ERROR: ffmpeg conversion timed out after 5 minutes")
        return False
    except subprocess.CalledProcessError as e:
        print(f"ERROR: ffmpeg conversion failed: {e}")
        if e.stderr:
            print(f"  stderr: {e.stderr}")
        return False
    except FileNotFoundError:
        print(f"ERROR: ffmpeg not found. Install with: winget install ffmpeg")
        return False
    except Exception as e:
        print(f"ERROR in convert_to_browser_mp4: {e}")
        import traceback
        traceback.print_exc()
        return False
