import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Optional

import cv2
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from . import detector
from .ai_explainer import generate_incident_explanation
from .analytics import build_safety_result, compute_analytics
from .report_generator import build_report_payload, generate_pdf_bytes
from .risk_timeline import (
    RollingRiskTimeline,
    build_image_timeline,
    build_video_timeline,
    escalation_phrase,
    summarize,
)
from .voice_instructor import VoiceInstructorError, build_spoken_text, get_voice_instructor
from .translator import TranslationError, translate_text


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


@dataclass
class LiveState:
    running: bool = False
    clients: int = 0
    last_overall: str = "Safe"  # Safe | Warning | Critical
    last_workers: list = None
    last_meta: dict = None
    last_explanation: str = ""


class CameraManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._cap: Optional[cv2.VideoCapture] = None
        self.state = LiveState(last_workers=[], last_meta={})

    def start(self) -> bool:
        with self._lock:
            if self.state.running and self._cap is not None:
                return True

            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                self._cap = None
                self.state.running = False
                return False

            self._cap = cap
            self.state.running = True
            return True

    def stop(self) -> None:
        with self._lock:
            self.state.running = False
            if self._cap is not None:
                try:
                    self._cap.release()
                finally:
                    self._cap = None
            self.state.last_overall = "Safe"
            self.state.last_workers = []
            self.state.last_meta = {}
            self.state.last_explanation = ""

    def inc_clients(self) -> None:
        with self._lock:
            self.state.clients += 1

    def dec_clients(self) -> None:
        with self._lock:
            self.state.clients = max(0, self.state.clients - 1)
            # Auto-stop when no viewers are connected.
            if self.state.clients == 0:
                self.state.running = False
                if self._cap is not None:
                    try:
                        self._cap.release()
                    finally:
                        self._cap = None
                self.state.last_overall = "Safe"
                self.state.last_workers = []
                self.state.last_meta = {}
                self.state.last_explanation = ""

    def read_frame(self):
        with self._lock:
            if not self.state.running or self._cap is None:
                return None
            ok, frame = self._cap.read()
            if not ok:
                return None
            return frame


camera_manager = CameraManager()

# Rolling timeline for live camera mode (bounded, deterministic).
LIVE_RISK_TIMELINE = RollingRiskTimeline(max_seconds=60.0, sample_interval_seconds=1.0)


def _get_plotly_js() -> str:
    try:
        from plotly.offline import get_plotlyjs

        return get_plotlyjs()
    except Exception:
        return ""


# Store per-request results for report download (no reprocessing).
# In-memory is sufficient for a single-process demo; it is deterministic and avoids disk DB.
REPORT_STORE = {}

# Store per-request voice payloads (avoid long query strings; no reprocessing).
VOICE_STORE = {}


def _store_report_data(*, payload: dict) -> str:
    token = uuid.uuid4().hex
    REPORT_STORE[token] = {"payload": payload, "ts": time.time()}
    return token


def _get_report_payload(token: str) -> Optional[dict]:
    item = REPORT_STORE.get(token)
    if not item:
        return None
    return item.get("payload")


def _store_voice_payload(*, payload: dict) -> str:
    token = uuid.uuid4().hex
    VOICE_STORE[token] = {"payload": payload, "ts": time.time()}
    return token


def _get_voice_payload(token: str) -> Optional[dict]:
    item = VOICE_STORE.get(token)
    if not item:
        return None
    return item.get("payload")


def create_app() -> Flask:
    # Optional: load environment variables from a project-root `.env` file.
    # This keeps secrets out of source files while still being convenient locally.
    try:
        from dotenv import load_dotenv

        project_root = os.path.dirname(BASE_DIR)
        load_dotenv(os.path.join(project_root, ".env"), override=False)
    except Exception:
        # If python-dotenv isn't installed (or anything goes wrong), continue.
        # The app still works; env vars can be provided via the shell/system.
        pass

    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static"),
        static_url_path="/static",
    )

    app.secret_key = os.environ.get("VISIONARMOR_SECRET_KEY", "visionarmor-dev")

    _SUPPORTED_VOICE_LANGS = {"en", "hi"}
    _STATIC_VERSION = (os.environ.get("VISIONARMOR_STATIC_VERSION") or str(int(time.time()))).strip() or str(int(time.time()))

    @app.context_processor
    def inject_voice_defaults():
        # Default voice language for UI (can be overridden per request with ?lang=...)
        default_lang = (os.environ.get("VISIONARMOR_VOICE_LANG", "en") or "en").strip().lower()
        if default_lang not in _SUPPORTED_VOICE_LANGS:
            default_lang = "en"
        return {"default_voice_lang": default_lang, "static_version": _STATIC_VERSION}

    @app.get("/plotly.js")
    def plotly_js():
        js = _get_plotly_js()
        if not js:
            return Response("// Plotly not installed. Run: pip install plotly\n", mimetype="application/javascript", status=404)
        return Response(js, mimetype="application/javascript")

    @app.get("/voice/instruction")
    def voice_instruction():
        """Return a WAV file containing the spoken safety instruction.

        Sources:
          - token=<uuid>: image/video result payload stored server-side
          - mode=live: derive from current live camera state

        Only speaks when overall_status is Warning or Critical.
        """

        mode = (request.args.get("mode") or "").strip().lower()
        token = (request.args.get("token") or "").strip()
        lang = (request.args.get("lang") or os.environ.get("VISIONARMOR_VOICE_LANG", "en") or "en").strip().lower()
        if lang not in _SUPPORTED_VOICE_LANGS:
            return Response("Unsupported language. Use lang=en or lang=hi.", status=400)

        overall_status = "Safe"
        explanation = ""
        training_feedback = ""

        if token:
            payload = _get_voice_payload(token)
            if not payload:
                return Response("Voice payload not found.", status=404)
            overall_status = str(payload.get("overall_status") or "Safe")
            explanation = str(payload.get("explanation") or "")
            training_feedback = str(payload.get("training_feedback") or "")
        elif mode == "live":
            overall_status = str(camera_manager.state.last_overall or "Safe")
            explanation = str(camera_manager.state.last_explanation or "")

            # Risk-escalation voice phrase (only on upward transitions).
            prev_status = LIVE_RISK_TIMELINE.previous_status()

            # Derive coaching text from the current canonical safety_result.
            safety_result = build_safety_result(
                overall_status=overall_status,
                workers=camera_manager.state.last_workers or [],
                raw_counts=(camera_manager.state.last_meta or {}).get("raw_counts")
                or (camera_manager.state.last_meta or {}).get("detections")
                or {},
            )
            training_feedback = " ".join(
                [str(x).strip() for x in (compute_analytics(safety_result).get("recommended_actions") or []) if str(x).strip()]
            )
        else:
            return Response("Missing token or mode=live.", status=400)

        spoken = build_spoken_text(
            overall_status=overall_status,
            explanation=explanation,
            training_feedback=training_feedback,
        )
        if not spoken:
            return Response(status=204)

        if mode == "live":
            # Auto-escalation voice guidance only for Critical onset.
            if str(overall_status) == "Critical":
                spoken = escalation_phrase(prev_status, overall_status) + spoken

        # Optional offline translation before TTS.
        # Note: translation requires local .argosmodel packages under models/translate/.
        if lang and lang != "en":
            try:
                spoken = translate_text(spoken, target_lang=lang, source_lang="en")
            except TranslationError as e:
                return Response(str(e), status=503)
            except Exception:
                return Response("Failed to translate instruction text.", status=500)

        try:
            wav_bytes = get_voice_instructor().text_to_wav_bytes(spoken)
        except VoiceInstructorError as e:
            return Response(str(e), status=503)
        except Exception:
            return Response("Failed to synthesize voice instruction.", status=500)

        return Response(
            wav_bytes,
            mimetype="audio/wav",
            headers={
                # avoid caching dynamic audio across different incidents
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    def _video_duration_seconds(path: str) -> float:
        try:
            cap = cv2.VideoCapture(path)
            try:
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
                frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
                if fps > 0 and frames > 0:
                    return float(frames / fps)
            finally:
                cap.release()
        except Exception:
            pass
        return 0.0

    @app.get("/risk/timeline")
    def risk_timeline():
        """Return risk escalation timeline points.

        - token=<report_token>: image/video timeline from stored report payload
        - mode=live: rolling buffer from live camera
        """

        mode = (request.args.get("mode") or "").strip().lower()
        token = (request.args.get("token") or "").strip()

        if mode == "live":
            pts = LIVE_RISK_TIMELINE.export()
            summ = summarize(pts)
            return jsonify(
                {
                    "points": [{"t": p.t, "overall_status": p.overall_status, "level": p.level} for p in pts],
                    "summary": summ,
                }
            )

        if not token:
            return Response("Missing token or mode=live.", status=400)

        payload = _get_report_payload(token)
        if not payload:
            return Response("Timeline not found (session expired).", status=404)

        return jsonify(
            {
                "points": payload.get("risk_timeline") or [],
                "summary": payload.get("risk_timeline_summary") or {},
            }
        )

    @app.get("/")
    def index():
        return redirect(url_for("image_page"))

    @app.get("/image")
    def image_page():
        return render_template("image.html")

    @app.post("/detect/image")
    def detect_image():
        if "image" not in request.files:
            flash("No image file provided.")
            return redirect(url_for("image_page"))

        file = request.files["image"]
        if not file or file.filename == "":
            flash("No file selected.")
            return redirect(url_for("image_page"))

        if not detector.allowed_file(file.filename, detector.ALLOWED_IMAGE_EXTENSIONS):
            flash("Invalid file type. Use JPG/PNG/JPEG.")
            return redirect(url_for("image_page"))

        filename = secure_filename(file.filename)
        ts = int(time.time() * 1000)
        upload_path = os.path.join(UPLOAD_DIR, f"{ts}_{filename}")
        file.save(upload_path)

        processed_path, detections = detector.process_image_detection(upload_path)
        if not processed_path or not os.path.exists(processed_path):
            error_msg = f"Failed to process image. Check terminal for details."
            print(f"\n[IMAGE DETECTION FAILED]")
            print(f"Upload path: {upload_path}")
            print(f"Processed path: {processed_path}")
            print(f"Path exists: {os.path.exists(processed_path) if processed_path else 'N/A'}")
            flash(error_msg)
            return redirect(url_for("image_page"))

        analysis = detector.analyze_image_path(upload_path)

        out_name = f"processed_{ts}.jpg"
        out_path = os.path.join(OUTPUT_DIR, out_name)
        # Prefer our enhanced overlay output if available.
        annotated = analysis.get("annotated_bgr")
        if annotated is None:
            annotated = cv2.imread(processed_path)
        cv2.imwrite(out_path, annotated)

        # Keep legacy class counts, but show richer per-worker status.
        status = analysis.get("overall", "Safe")
        workers = analysis.get("workers", [])
        meta = analysis.get("meta", {})

        expl_input_workers = [
            {
                "worker_id": w.get("id"),
                "posture": w.get("posture"),
                "missing_ppe": w.get("missing", []),
                "severity": w.get("status"),
            }
            for w in (workers or [])
        ]
        explanation = generate_incident_explanation(overall_status=status, workers=expl_input_workers).get(
            "incident_explanation", ""
        )

        safety_result = build_safety_result(overall_status=status, workers=workers, raw_counts=detections)
        analytics = compute_analytics(safety_result)

        training_feedback = " ".join(
            [str(x).strip() for x in (analytics.get("recommended_actions") or []) if str(x).strip()]
        )

        voice_token = None
        if status in {"Warning", "Critical"}:
            voice_token = _store_voice_payload(
                payload={
                    "overall_status": status,
                    "explanation": explanation,
                    "training_feedback": training_feedback,
                }
            )

        risk_timeline_points = build_image_timeline(status)

        report_payload = build_report_payload(
            project_title="WorkSafe Vision Safety Report",
            safety_result=safety_result,
            analytics=analytics,
            incident_explanation=explanation,
            artifact_path=out_path,
            artifact_label="Processed output (image)",
            risk_timeline=risk_timeline_points,
        )
        report_token = _store_report_data(payload=report_payload)

        return render_template(
            "image.html",
            result_url=url_for("outputs_file", filename=out_name),
            detections=detections,
            status=status,
            workers=workers,
            meta=meta,
            incident_explanation=explanation,
            training_feedback=training_feedback,
            voice_token=voice_token,
            analytics=analytics,
            report_token=report_token,
        )

    @app.get("/video")
    def video_page():
        return render_template("video.html")

    @app.post("/detect/video")
    def detect_video():
        if "video" not in request.files:
            flash("No video file provided.")
            return redirect(url_for("video_page"))

        file = request.files["video"]
        if not file or file.filename == "":
            flash("No file selected.")
            return redirect(url_for("video_page"))

        if not detector.allowed_file(file.filename, detector.ALLOWED_VIDEO_EXTENSIONS):
            flash("Invalid file type. Use MP4/AVI/MOV.")
            return redirect(url_for("video_page"))

        filename = secure_filename(file.filename)
        ts = int(time.time() * 1000)
        upload_path = os.path.join(UPLOAD_DIR, f"{ts}_{filename}")
        file.save(upload_path)

        processed_path = detector.process_video_detection(upload_path)
        if not processed_path or not os.path.exists(processed_path):
            error_msg = f"Failed to process video. Check terminal for details."
            print(f"\n[VIDEO DETECTION FAILED]")
            print(f"Upload path: {upload_path}")
            print(f"Processed path: {processed_path}")
            print(f"Path exists: {os.path.exists(processed_path) if processed_path else 'N/A'}")
            flash(error_msg)
            return redirect(url_for("video_page"))

        snapshot = detector.analyze_video_first_frame(upload_path)

        out_name = f"processed_{ts}.mp4"
        out_path = os.path.join(OUTPUT_DIR, out_name)

        # Convert to browser-playable MP4 (H.264/AAC).
        detector.convert_to_browser_mp4(processed_path, out_path)

        if not os.path.exists(out_path):
            # If conversion fails, copy the raw output into OUTPUT_DIR and serve that.
            raw_ext = os.path.splitext(processed_path)[1].lower() or ".avi"
            out_name = f"processed_{ts}{raw_ext}"
            out_path = os.path.join(OUTPUT_DIR, out_name)
            try:
                with open(processed_path, "rb") as src, open(out_path, "wb") as dst:
                    dst.write(src.read())
            except Exception:
                flash("Failed to prepare processed video for download.")
                return redirect(url_for("video_page"))

        overall = snapshot.get("overall", "Safe")
        workers = snapshot.get("workers", [])
        raw_counts = snapshot.get("detections", {})
        safety_result = build_safety_result(overall_status=overall, workers=workers, raw_counts=raw_counts)
        analytics = compute_analytics(safety_result)

        training_feedback = " ".join(
            [str(x).strip() for x in (analytics.get("recommended_actions") or []) if str(x).strip()]
        )

        incident_explanation = generate_incident_explanation(
            overall_status=overall,
            workers=[
                {
                    "worker_id": w.get("id"),
                    "posture": w.get("posture"),
                    "missing_ppe": w.get("missing", []),
                    "severity": w.get("status"),
                }
                for w in (workers or [])
            ],
        ).get("incident_explanation", "")

        # Timeline for video mode: use existing snapshot overall status only (no extra inference).
        video_dur = _video_duration_seconds(upload_path)
        risk_timeline_points = build_video_timeline(overall, duration_seconds=video_dur)

        voice_token = None
        if overall in {"Warning", "Critical"}:
            voice_token = _store_voice_payload(
                payload={
                    "overall_status": overall,
                    "explanation": incident_explanation,
                    "training_feedback": training_feedback,
                }
            )

        snapshot_artifact_path = None
        try:
            annotated_bgr = snapshot.get("annotated_bgr")
            if annotated_bgr is not None:
                snap_name = f"snapshot_{ts}.jpg"
                snapshot_artifact_path = os.path.join(OUTPUT_DIR, snap_name)
                cv2.imwrite(snapshot_artifact_path, annotated_bgr)
        except Exception:
            snapshot_artifact_path = None

        report_payload = build_report_payload(
            project_title="WorkSafe Vision Safety Report",
            safety_result=safety_result,
            analytics=analytics,
            incident_explanation=incident_explanation,
            artifact_path=snapshot_artifact_path,
            artifact_label="Snapshot (first frame)",
            risk_timeline=risk_timeline_points,
        )
        report_token = _store_report_data(payload=report_payload)

        return render_template(
            "video.html",
            result_url=url_for("outputs_file", filename=out_name),
            download_url=url_for("outputs_file", filename=out_name),
            status=overall,
            workers=workers,
            meta=snapshot.get("meta", {}),
            incident_explanation=incident_explanation,
            training_feedback=training_feedback,
            voice_token=voice_token,
            analytics=analytics,
            report_token=report_token,
        )

    @app.get("/live")
    def live_page():
        return render_template("live.html")

    @app.post("/live/start")
    def live_start():
        ok = camera_manager.start()
        return jsonify({"running": ok})

    @app.post("/live/stop")
    def live_stop():
        camera_manager.stop()
        return jsonify({"running": False})

    @app.get("/live/status")
    def live_status():
        return jsonify(
            {
                "running": camera_manager.state.running,
                "clients": camera_manager.state.clients,
                "label": camera_manager.state.last_overall,
                "workers": camera_manager.state.last_workers or [],
                "meta": camera_manager.state.last_meta or {},
                "incident_explanation": camera_manager.state.last_explanation or "",
            }
        )

    @app.get("/analytics/live.json")
    def analytics_live():
        # Derived strictly from the current live state.
        safety_result = build_safety_result(
            overall_status=camera_manager.state.last_overall,
            workers=camera_manager.state.last_workers or [],
            raw_counts=(camera_manager.state.last_meta or {}).get("raw_counts")
            or (camera_manager.state.last_meta or {}).get("detections")
            or {},
        )
        return jsonify({"safety_result": safety_result, "analytics": compute_analytics(safety_result)})

    @app.get("/report/<token>.pdf")
    def download_report_pdf(token: str):
        payload = _get_report_payload(token)
        if not payload:
            return Response("Report not found (session expired).", status=404)
        try:
            pdf_bytes = generate_pdf_bytes(payload)
        except Exception as e:
            import traceback

            print("[WorkSafe Vision] PDF report generation failed:", repr(e))
            traceback.print_exc()
            return Response("Failed to generate PDF report.", status=500)
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=worksafe_vision_report_{token}.pdf"},
        )

    @app.get("/report/<token>.html")
    def download_report_html(token: str):
        payload = _get_report_payload(token)
        if not payload:
            return Response("Report not found (session expired).", status=404)
        html = render_template("report.html", **payload)
        return Response(html, mimetype="text/html")

    @app.get("/report/live.pdf")
    def download_report_live_pdf():
        safety_result = build_safety_result(
            overall_status=camera_manager.state.last_overall,
            workers=camera_manager.state.last_workers or [],
            raw_counts=(camera_manager.state.last_meta or {}).get("raw_counts")
            or (camera_manager.state.last_meta or {}).get("detections")
            or {},
        )
        analytics = compute_analytics(safety_result)
        live_pts = LIVE_RISK_TIMELINE.export()
        payload = build_report_payload(
            project_title="WorkSafe Vision Safety Report (Live)",
            safety_result=safety_result,
            analytics=analytics,
            incident_explanation=camera_manager.state.last_explanation or "",
            risk_timeline=live_pts,
        )
        try:
            pdf_bytes = generate_pdf_bytes(payload)
        except Exception as e:
            import traceback

            print("[WorkSafe Vision] Live PDF report generation failed:", repr(e))
            traceback.print_exc()
            return Response("Failed to generate PDF report.", status=500)
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment; filename=worksafe_vision_report_live.pdf"},
        )

    @app.get("/live/stream")
    def live_stream():
        if not camera_manager.state.running:
            return Response("Camera is not running", status=409)

        def generate_frames():
            camera_manager.inc_clients()
            try:
                while camera_manager.state.running:
                    frame = camera_manager.read_frame()
                    if frame is None:
                        time.sleep(0.02)
                        continue

                    annotated_bgr, overall, workers, meta = detector.annotate_frame_bgr(frame)
                    overall = str(overall)

                    # Update live risk timeline from existing computed overall status.
                    LIVE_RISK_TIMELINE.append(overall)

                    # Only regenerate explanation on status changes (Warning <-> Critical),
                    # and never for Safe.
                    prev = camera_manager.state.last_overall
                    camera_manager.state.last_overall = overall
                    camera_manager.state.last_workers = workers
                    camera_manager.state.last_meta = meta
                    if overall == "Safe":
                        camera_manager.state.last_explanation = ""
                    elif overall != prev:
                        expl_input_workers = [
                            {
                                "worker_id": w.get("id"),
                                "posture": w.get("posture"),
                                "missing_ppe": w.get("missing", []),
                                "severity": w.get("status"),
                            }
                            for w in (workers or [])
                        ]
                        camera_manager.state.last_explanation = generate_incident_explanation(
                            overall_status=overall, workers=expl_input_workers
                        ).get("incident_explanation", "")

                    ok, buffer = cv2.imencode(".jpg", annotated_bgr)
                    if not ok:
                        continue

                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
                    )
            finally:
                camera_manager.dec_clients()

        return Response(generate_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.get("/outputs/<path:filename>")
    def outputs_file(filename: str):
        # Serve processed outputs from visionarmor/outputs
        return send_from_directory(OUTPUT_DIR, filename, as_attachment=False)

    return app
