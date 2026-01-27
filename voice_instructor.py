"""Compatibility shim.

The WorkSafe Vision Flask UI uses the implementation in `visionarmor.voice_instructor`.
This top-level module exists to satisfy integrations that import `voice_instructor`.
"""

from visionarmor.voice_instructor import (  # noqa: F401
    VoiceInstructor,
    VoiceInstructorError,
    build_spoken_text,
    get_voice_instructor,
    load_voice_config,
)
