from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PostureThresholds:
    # Angle thresholds in degrees
    bent_torso_deg: float = 35.0
    squat_knee_deg: float = 110.0
    overhead_wrist_above_shoulder_px: int = 10

    # Live risk thresholds
    prolonged_bending_seconds: float = 4.0


DEFAULT_THRESHOLDS = PostureThresholds()


def posture_severity(posture_label: str) -> str:
    """Map posture label to severity bucket."""
    p = (posture_label or "").lower()
    if p in {"fallen", "lying", "lying/fallen"}:
        return "critical"
    if p in {"bending", "squatting"}:
        return "warning"
    if p in {"overhead work"}:
        return "warning"
    return "safe"
