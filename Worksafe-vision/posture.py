from __future__ import annotations

import math
from typing import Optional

import numpy as np

from .utils.posture_rules import DEFAULT_THRESHOLDS


# YOLOv8-Pose uses COCO-17 keypoints ordering.
KP = {
    "nose": 0,
    "left_eye": 1,
    "right_eye": 2,
    "left_ear": 3,
    "right_ear": 4,
    "left_shoulder": 5,
    "right_shoulder": 6,
    "left_elbow": 7,
    "right_elbow": 8,
    "left_wrist": 9,
    "right_wrist": 10,
    "left_hip": 11,
    "right_hip": 12,
    "left_knee": 13,
    "right_knee": 14,
    "left_ankle": 15,
    "right_ankle": 16,
}


def _pt(kps_xy: np.ndarray, idx: int) -> Optional[np.ndarray]:
    if kps_xy is None:
        return None
    if idx < 0 or idx >= len(kps_xy):
        return None
    p = kps_xy[idx]
    if p is None or len(p) < 2:
        return None
    if np.any(np.isnan(p[:2])):
        return None
    return p[:2].astype(float)


def _angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Angle ABC in degrees."""
    ba = a - b
    bc = c - b
    denom = (np.linalg.norm(ba) * np.linalg.norm(bc))
    if denom <= 1e-6:
        return 180.0
    cosang = float(np.clip(np.dot(ba, bc) / denom, -1.0, 1.0))
    return float(np.degrees(np.arccos(cosang)))


def classify_posture(kps_xy: np.ndarray, person_xyxy: np.ndarray) -> str:
    """Classify posture from keypoints.

    kps_xy: (17,2) in pixel coords.
    person_xyxy: [x1,y1,x2,y2] for the matched person.
    """
    t = DEFAULT_THRESHOLDS

    ls = _pt(kps_xy, KP["left_shoulder"])
    rs = _pt(kps_xy, KP["right_shoulder"])
    lh = _pt(kps_xy, KP["left_hip"])
    rh = _pt(kps_xy, KP["right_hip"])
    lk = _pt(kps_xy, KP["left_knee"])
    rk = _pt(kps_xy, KP["right_knee"])
    la = _pt(kps_xy, KP["left_ankle"])
    ra = _pt(kps_xy, KP["right_ankle"])
    lw = _pt(kps_xy, KP["left_wrist"])
    rw = _pt(kps_xy, KP["right_wrist"])

    # Centers
    shoulder = None
    hip = None
    if ls is not None and rs is not None:
        shoulder = (ls + rs) / 2.0
    elif ls is not None:
        shoulder = ls
    elif rs is not None:
        shoulder = rs

    if lh is not None and rh is not None:
        hip = (lh + rh) / 2.0
    elif lh is not None:
        hip = lh
    elif rh is not None:
        hip = rh

    x1, y1, x2, y2 = person_xyxy.astype(float)
    w = max(1.0, x2 - x1)
    h = max(1.0, y2 - y1)

    def _angle_from_vertical_deg(vec: np.ndarray) -> float:
        """Return angle from vertical axis in degrees (0=vertical, 90=horizontal).

        Uses absolute components so image coordinate direction (y-down) does not
        flip a near-vertical vector to ~180 degrees.
        """
        dx = float(abs(vec[0]))
        dy = float(abs(vec[1]))
        return float(math.degrees(math.atan2(dx, dy if dy > 1e-6 else 1e-6)))

    # Fallen / lying: body is much wider than tall OR torso roughly horizontal.
    if w / h > 1.35:
        return "Lying/Fallen"
    if shoulder is not None and hip is not None:
        v = shoulder - hip
        ang_from_vertical = _angle_from_vertical_deg(v)
        if ang_from_vertical > 65.0:
            return "Lying/Fallen"

    # Overhead work: wrists above shoulders.
    if shoulder is not None and (lw is not None or rw is not None):
        wrists_above = 0
        if lw is not None and lw[1] < shoulder[1] - t.overhead_wrist_above_shoulder_px:
            wrists_above += 1
        if rw is not None and rw[1] < shoulder[1] - t.overhead_wrist_above_shoulder_px:
            wrists_above += 1
        if wrists_above >= 1:
            return "Overhead Work"

    # Knee bend angles
    knee_angles = []
    if lh is not None and lk is not None and la is not None:
        knee_angles.append(_angle(lh, lk, la))
    if rh is not None and rk is not None and ra is not None:
        knee_angles.append(_angle(rh, rk, ra))

    # Torso forward lean
    if shoulder is not None and hip is not None:
        v = shoulder - hip
        ang_from_vertical = _angle_from_vertical_deg(v)
        if ang_from_vertical > t.bent_torso_deg:
            return "Bending"

    # Squat / sit heuristic via knee angles
    if knee_angles:
        avg_knee = float(np.mean(knee_angles))
        if avg_knee < t.squat_knee_deg:
            return "Squatting"

    return "Standing"
