from __future__ import annotations

import hashlib
import io
import os
import re
import wave
import tempfile
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
import sys


class VoiceInstructorError(RuntimeError):
    pass


@dataclass(frozen=True)
class VoiceConfig:
    backend: str = "auto"  # auto | piper | coqui | pyttsx3

    # Prefer explicit local paths to keep runtime fully offline.
    model_path: str = ""
    config_path: str = ""

    # Optional: model name (may require download if not already cached).
    model_name: str = ""

    # Piper (recommended for Python 3.12)
    piper_model_path: str = ""  # .onnx
    piper_config_path: str = ""  # .json (optional; defaults to model_path + .json)
    piper_length_scale: float = 1.05
    piper_noise_scale: float = 0.667
    piper_noise_w: float = 0.8
    piper_volume: float = 1.0

    # pyttsx3 (fallback)
    pyttsx3_rate_wpm: int = 175
    pyttsx3_volume: float = 1.0

    # Cache generated WAV bytes in-memory to avoid regenerating.
    cache_max_items: int = 16


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)) or str(default))
    except Exception:
        return int(default)


def _env_truthy(name: str, default: str = "") -> bool:
    val = _env(name, default).lower()
    return val not in {"", "0", "false", "no", "off"}


def load_voice_config() -> VoiceConfig:
    return VoiceConfig(
        backend=_env("VISIONARMOR_TTS_BACKEND", "auto") or "auto",
        model_path=_env("VISIONARMOR_TTS_MODEL_PATH", ""),
        config_path=_env("VISIONARMOR_TTS_CONFIG_PATH", ""),
        model_name=_env("VISIONARMOR_TTS_MODEL_NAME", ""),
        piper_model_path=_env("VISIONARMOR_PIPER_MODEL_PATH", ""),
        piper_config_path=_env("VISIONARMOR_PIPER_CONFIG_PATH", ""),
        piper_length_scale=float(_env("VISIONARMOR_PIPER_LENGTH_SCALE", "1.05") or 1.05),
        piper_noise_scale=float(_env("VISIONARMOR_PIPER_NOISE_SCALE", "0.667") or 0.667),
        piper_noise_w=float(_env("VISIONARMOR_PIPER_NOISE_W", "0.8") or 0.8),
        piper_volume=float(_env("VISIONARMOR_PIPER_VOLUME", "1.0") or 1.0),
        pyttsx3_rate_wpm=_env_int("VISIONARMOR_PYTTSX3_RATE_WPM", 175),
        pyttsx3_volume=float(_env("VISIONARMOR_PYTTSX3_VOLUME", "1.0") or 1.0),
        cache_max_items=max(0, _env_int("VISIONARMOR_TTS_CACHE_ITEMS", 16)),
    )


def build_spoken_text(
    *,
    overall_status: str,
    explanation: str,
    training_feedback: str,
) -> str:
    """Compose spoken text in a calm, supportive, instructional style.

    Priority:
      1) Safety Incident Explanation
      2) Worker Training Feedback

    Note: We keep the scaffolding short and avoid alarmist phrasing.
    """

    status = str(overall_status or "Safe")
    explanation = " ".join(str(explanation or "").split())
    training_feedback = " ".join(str(training_feedback or "").split())

    if status not in {"Warning", "Critical"}:
        return ""

    # Short headline; keep calm.
    headline = "Safety warning detected." if status == "Warning" else "Critical safety issue detected."

    parts = [headline]
    if explanation:
        parts.append(explanation)
    if training_feedback:
        parts.append(training_feedback)

    # Keep it one paragraph.
    return " ".join(parts).strip()


_SPACE_RE = re.compile(r"\s+")


def _clean_text(text: str) -> str:
    # Normalize whitespace and keep it short-ish for voice.
    return _SPACE_RE.sub(" ", str(text or "").strip())


class _BytesCache:
    def __init__(self, max_items: int):
        self._max = max(0, int(max_items))
        self._lock = threading.Lock()
        self._items: Dict[str, Tuple[float, bytes]] = {}

    def get(self, key: str) -> Optional[bytes]:
        with self._lock:
            item = self._items.get(key)
            if not item:
                return None
            ts, data = item
            # refresh recency
            self._items[key] = (time.time(), data)
            return data

    def put(self, key: str, data: bytes) -> None:
        if self._max <= 0:
            return
        with self._lock:
            self._items[key] = (time.time(), data)
            if len(self._items) <= self._max:
                return
            # evict least-recently "touched"
            oldest_key = min(self._items.items(), key=lambda kv: kv[1][0])[0]
            self._items.pop(oldest_key, None)


class VoiceInstructor:
    """Coqui TTS wrapper with lazy model load + small in-memory cache."""

    def __init__(self, config: VoiceConfig):
        self._config = config
        self._engine = None
        self._engine_lock = threading.Lock()
        self._cache = _BytesCache(max_items=config.cache_max_items)

    def _load_engine_coqui(self):
        # Import only when needed (TTS is a heavy dependency).
        try:
            from TTS.api import TTS  # type: ignore
        except Exception as e:
            if sys.version_info >= (3, 12):
                raise VoiceInstructorError(
                    "Coqui TTS is not available for Python 3.12 in many environments. "
                    "Use Python 3.11 for Coqui, or use Piper on Python 3.12."
                ) from e
            raise VoiceInstructorError("Coqui TTS is not installed. Install with: pip install TTS") from e

        cfg = self._config

        if cfg.model_path:
            if not cfg.config_path:
                raise VoiceInstructorError(
                    "VISIONARMOR_TTS_MODEL_PATH is set but VISIONARMOR_TTS_CONFIG_PATH is missing."
                )
            if not os.path.exists(cfg.model_path):
                raise VoiceInstructorError(f"TTS model_path not found: {cfg.model_path}")
            if not os.path.exists(cfg.config_path):
                raise VoiceInstructorError(f"TTS config_path not found: {cfg.config_path}")
            return ("coqui", TTS(model_path=cfg.model_path, config_path=cfg.config_path, progress_bar=False, gpu=False))

        model_name = cfg.model_name or "tts_models/en/ljspeech/tacotron2-DDC"
        try:
            return ("coqui", TTS(model_name=model_name, progress_bar=False, gpu=False))
        except Exception as e:
            raise VoiceInstructorError(
                "Failed to load a Coqui TTS model. For fully-offline operation, use a local Coqui model (Python 3.11) "
                "or switch to Piper (Python 3.12)."
            ) from e

    def _load_engine_piper(self):
        try:
            from piper.voice import PiperVoice  # type: ignore
            from piper.config import SynthesisConfig  # type: ignore
        except Exception as e:
            raise VoiceInstructorError("Piper TTS is not installed. Install with: pip install piper-tts") from e

        cfg = self._config
        model_path = cfg.piper_model_path
        config_path = cfg.piper_config_path or None

        if not model_path:
            raise VoiceInstructorError(
                "Piper backend is enabled but VISIONARMOR_PIPER_MODEL_PATH is not set. "
                "Point it to a local .onnx voice model (offline)."
            )
        if not os.path.exists(model_path):
            raise VoiceInstructorError(f"Piper model not found: {model_path}")
        if config_path and not os.path.exists(config_path):
            raise VoiceInstructorError(f"Piper config not found: {config_path}")

        voice = PiperVoice.load(model_path=model_path, config_path=config_path, use_cuda=False)
        syn = SynthesisConfig(
            speaker_id=None,
            length_scale=cfg.piper_length_scale,
            noise_scale=cfg.piper_noise_scale,
            noise_w_scale=cfg.piper_noise_w,
            normalize_audio=True,
            volume=cfg.piper_volume,
        )
        return ("piper", (voice, syn))

    def _load_engine_pyttsx3(self):
        try:
            import pyttsx3  # type: ignore
        except Exception as e:
            raise VoiceInstructorError("pyttsx3 is not installed. Install with: pip install pyttsx3") from e

        engine = pyttsx3.init()
        try:
            engine.setProperty("rate", int(self._config.pyttsx3_rate_wpm))
        except Exception:
            pass
        try:
            engine.setProperty("volume", float(self._config.pyttsx3_volume))
        except Exception:
            pass
        return ("pyttsx3", engine)

    def _choose_backend(self) -> str:
        backend = (self._config.backend or "auto").strip().lower()
        if backend and backend != "auto":
            return backend

        # Auto selection:
        # - Prefer Piper on Python 3.12 if configured
        if self._config.piper_model_path:
            return "piper"
        # - Prefer Coqui only on <3.12
        if sys.version_info < (3, 12):
            return "coqui"
        # - Fallback to pyttsx3 for maximum compatibility
        return "pyttsx3"

    def _load_engine(self):
        backend = self._choose_backend()
        if backend == "piper":
            return self._load_engine_piper()
        if backend == "coqui":
            return self._load_engine_coqui()
        if backend == "pyttsx3":
            return self._load_engine_pyttsx3()
        raise VoiceInstructorError(f"Unknown TTS backend: {backend}")

    def _get_engine(self):
        if self._engine is not None:
            return self._engine
        with self._engine_lock:
            if self._engine is None:
                self._engine = self._load_engine()
        return self._engine

    def text_to_wav_bytes(self, text: str) -> bytes:
        cleaned = _clean_text(text)
        if not cleaned:
            return b""

        key = hashlib.sha1(cleaned.encode("utf-8")).hexdigest()
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        engine_kind, engine_obj = self._get_engine()

        if engine_kind == "piper":
            voice, syn = engine_obj
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav:
                # Piper writes proper WAV headers + PCM samples.
                voice.synthesize_wav(cleaned, wav_file=wav, syn_config=syn, set_wav_format=True)
            data = buf.getvalue()
            self._cache.put(key, data)
            return data

        if engine_kind == "coqui":
            tts = engine_obj
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(prefix="visionarmor_tts_", suffix=".wav", delete=False) as f:
                    tmp_path = f.name
                tts.tts_to_file(text=cleaned, file_path=tmp_path)
                with open(tmp_path, "rb") as rf:
                    data = rf.read()
                self._cache.put(key, data)
                return data
            finally:
                if tmp_path:
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass

        if engine_kind == "pyttsx3":
            engine = engine_obj
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(prefix="visionarmor_tts_", suffix=".wav", delete=False) as f:
                    tmp_path = f.name
                engine.save_to_file(cleaned, tmp_path)
                engine.runAndWait()
                with open(tmp_path, "rb") as rf:
                    data = rf.read()
                self._cache.put(key, data)
                return data
            finally:
                if tmp_path:
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass

        raise VoiceInstructorError("TTS engine not initialized.")


# Global singleton for the Flask process.
_INSTRUCTOR: Optional[VoiceInstructor] = None
_INSTRUCTOR_LOCK = threading.Lock()


def get_voice_instructor() -> VoiceInstructor:
    global _INSTRUCTOR
    if _INSTRUCTOR is not None:
        return _INSTRUCTOR
    with _INSTRUCTOR_LOCK:
        if _INSTRUCTOR is None:
            _INSTRUCTOR = VoiceInstructor(load_voice_config())
    return _INSTRUCTOR
