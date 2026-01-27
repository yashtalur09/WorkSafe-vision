from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


class TranslationError(RuntimeError):
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_truthy(name: str, default: str = "") -> bool:
    val = _env(name, default).lower()
    return val not in {"", "0", "false", "no", "off"}


@dataclass(frozen=True)
class TranslationConfig:
    enabled: bool = True
    models_dir: str = "models/translate"
    cache_max_items: int = 64


def load_translation_config() -> TranslationConfig:
    enabled = _env_truthy("VISIONARMOR_TRANSLATION_ENABLED", default="1")
    models_dir = _env("VISIONARMOR_TRANSLATE_MODELS_DIR", "models/translate")
    try:
        cache_max = int(_env("VISIONARMOR_TRANSLATION_CACHE_ITEMS", "64") or 64)
    except Exception:
        cache_max = 64
    return TranslationConfig(enabled=enabled, models_dir=models_dir, cache_max_items=max(0, cache_max))


class _LRU:
    def __init__(self, max_items: int):
        self._max = max(0, int(max_items))
        self._lock = threading.Lock()
        self._items: Dict[Tuple[str, str, str], Tuple[float, str]] = {}

    def get(self, key: Tuple[str, str, str]) -> Optional[str]:
        import time

        with self._lock:
            item = self._items.get(key)
            if not item:
                return None
            _, value = item
            self._items[key] = (time.time(), value)
            return value

    def put(self, key: Tuple[str, str, str], value: str) -> None:
        if self._max <= 0:
            return
        import time

        with self._lock:
            self._items[key] = (time.time(), value)
            if len(self._items) <= self._max:
                return
            oldest = min(self._items.items(), key=lambda kv: kv[1][0])[0]
            self._items.pop(oldest, None)


class OfflineTranslator:
    """Offline translation via Argos Translate.

    This intentionally does NOT download anything.
    It can install local `.argosmodel` packages from models_dir.
    """

    def __init__(self, cfg: TranslationConfig):
        self._cfg = cfg
        self._install_lock = threading.Lock()
        self._installed = False
        self._cache = _LRU(max_items=cfg.cache_max_items)

    def _ensure_installed(self) -> None:
        if self._installed:
            return
        with self._install_lock:
            if self._installed:
                return

            if not self._cfg.enabled:
                self._installed = True
                return

            try:
                import argostranslate.package  # type: ignore
            except Exception as e:
                raise TranslationError(
                    "Argos Translate is not installed. Install with: pip install argos-translate"
                ) from e

            models_dir = self._cfg.models_dir
            if not os.path.isdir(models_dir):
                # No models directory = nothing to install.
                self._installed = True
                return

            # Install any local `.argosmodel` packages found.
            for name in os.listdir(models_dir):
                if not name.endswith(".argosmodel"):
                    continue
                path = os.path.join(models_dir, name)
                try:
                    argostranslate.package.install_from_path(path)
                except Exception:
                    # Ignore install errors (duplicate, corrupt file, etc.)
                    pass

            self._installed = True

    def translate(self, *, text: str, source_lang: str, target_lang: str) -> str:
        src = (source_lang or "en").strip().lower()
        tgt = (target_lang or "en").strip().lower()
        normalized = " ".join(str(text or "").split())

        if not normalized or src == tgt:
            return normalized

        if not self._cfg.enabled:
            raise TranslationError("Translation is disabled (VISIONARMOR_TRANSLATION_ENABLED=0).")

        self._ensure_installed()

        cache_key = (src, tgt, normalized)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            import argostranslate.translate  # type: ignore
        except Exception as e:
            raise TranslationError(
                "Argos Translate is not installed. Install with: pip install argos-translate"
            ) from e

        try:
            translated = argostranslate.translate.translate(normalized, src, tgt)
        except Exception as e:
            hint = ""
            try:
                if os.path.isdir(self._cfg.models_dir):
                    files = [n for n in os.listdir(self._cfg.models_dir) if n.endswith(".argosmodel")]
                    # Common mistake: user downloads hi_en (Hindi→English) but requests en→hi.
                    if any(f"translate-{tgt}_{src}" in name.replace("-", "_") for name in files):
                        hint = f" (It looks like you may have the reverse model {tgt}→{src}. You need {src}→{tgt}.)"
            except Exception:
                pass
            raise TranslationError(
                f"No offline translation model found for {src} → {tgt}. "
                f"Place the appropriate .argosmodel file into {self._cfg.models_dir} and restart.{hint}"
            ) from e

        translated = " ".join(str(translated or "").split())
        self._cache.put(cache_key, translated)
        return translated


_TRANSLATOR: Optional[OfflineTranslator] = None
_TRANSLATOR_LOCK = threading.Lock()


def get_translator() -> OfflineTranslator:
    global _TRANSLATOR
    if _TRANSLATOR is not None:
        return _TRANSLATOR
    with _TRANSLATOR_LOCK:
        if _TRANSLATOR is None:
            _TRANSLATOR = OfflineTranslator(load_translation_config())
    return _TRANSLATOR


def translate_text(text: str, *, target_lang: str, source_lang: str = "en") -> str:
    return get_translator().translate(text=text, source_lang=source_lang, target_lang=target_lang)
