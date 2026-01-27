from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple


STATUS_TO_LEVEL: Dict[str, int] = {"Safe": 0, "Warning": 1, "Critical": 2}
LEVEL_TO_STATUS: Dict[int, str] = {0: "Safe", 1: "Warning", 2: "Critical"}


def level_for(status: str) -> int:
    return STATUS_TO_LEVEL.get(str(status or "Safe"), 0)


def normalize_status(status: str) -> str:
    s = str(status or "Safe").strip()
    return s if s in STATUS_TO_LEVEL else "Safe"


@dataclass(frozen=True)
class TimelinePoint:
    t: float  # seconds since timeline start
    overall_status: str

    @property
    def level(self) -> int:
        return level_for(self.overall_status)


def summarize(points: List[TimelinePoint]) -> Dict[str, object]:
    """Summarize durations and escalation facts.

    Deterministic: derived only from the provided points.
    """

    if not points:
        return {
            "durations": {"Safe": 0.0, "Warning": 0.0, "Critical": 0.0},
            "escalations": [],
            "text": "No timeline data available.",
        }

    pts = sorted(points, key=lambda p: float(p.t))
    end_t = float(pts[-1].t)
    durations = {"Safe": 0.0, "Warning": 0.0, "Critical": 0.0}
    escalations: List[Dict[str, object]] = []

    for i in range(len(pts)):
        cur = pts[i]
        nxt_t = float(pts[i + 1].t) if i + 1 < len(pts) else end_t
        dt = max(0.0, nxt_t - float(cur.t))
        durations[cur.overall_status] = float(durations.get(cur.overall_status, 0.0)) + dt

        if i > 0:
            prev = pts[i - 1]
            if prev.level < cur.level:
                escalations.append(
                    {
                        "t": float(cur.t),
                        "from": prev.overall_status,
                        "to": cur.overall_status,
                    }
                )

    # Generate a short narrative.
    narrative_parts: List[str] = []
    for st in ("Safe", "Warning", "Critical"):
        sec = durations.get(st, 0.0) or 0.0
        if sec > 0:
            narrative_parts.append(f"{st}: {sec:.0f}s")

    text = "Risk durations — " + (" | ".join(narrative_parts) if narrative_parts else "No duration data.")

    # Example-style sentence if we have Warning->Critical.
    warn_to_crit = None
    for e in escalations:
        if e.get("from") == "Warning" and e.get("to") == "Critical":
            warn_to_crit = float(e.get("t") or 0.0)
            break
    if warn_to_crit is not None:
        # How long warning persisted before this critical onset?
        # Find last time we entered Warning before this.
        entered_warning_t = None
        for i in range(1, len(pts)):
            if pts[i].overall_status == "Warning" and pts[i - 1].overall_status != "Warning" and float(pts[i].t) <= warn_to_crit:
                entered_warning_t = float(pts[i].t)
        if entered_warning_t is not None:
            persist = max(0.0, warn_to_crit - entered_warning_t)
            text += f". Warning state persisted for {persist:.0f}s before escalating to Critical."

    return {"durations": durations, "escalations": escalations, "text": text}


class RollingRiskTimeline:
    """Bounded rolling timeline for live mode.

    - Appends a point on status change.
    - Also samples every sample_interval_seconds while status is stable.
    - Prunes points older than max_seconds.

    Time is stored as monotonic seconds and converted to relative seconds on export.
    """

    def __init__(self, *, max_seconds: float = 60.0, sample_interval_seconds: float = 1.0):
        self._max_seconds = float(max(1.0, max_seconds))
        self._sample_interval = float(max(0.2, sample_interval_seconds))
        self._points: Deque[Tuple[float, str]] = deque()
        self._last_status: Optional[str] = None
        self._last_sample_t: Optional[float] = None

    def append(self, overall_status: str, *, now: Optional[float] = None) -> None:
        now_mono = float(time.monotonic() if now is None else now)
        status = normalize_status(overall_status)

        should_add = False
        if self._last_status is None:
            should_add = True
        elif status != self._last_status:
            should_add = True
        elif self._last_sample_t is None:
            should_add = True
        elif (now_mono - self._last_sample_t) >= self._sample_interval:
            should_add = True

        if not should_add:
            return

        self._points.append((now_mono, status))
        self._last_status = status
        self._last_sample_t = now_mono

        self._prune(now_mono)

    def _prune(self, now_mono: float) -> None:
        cutoff = now_mono - self._max_seconds
        while self._points and self._points[0][0] < cutoff:
            self._points.popleft()

    def previous_status(self) -> Optional[str]:
        if len(self._points) < 2:
            return None
        return self._points[-2][1]

    def current_status(self) -> Optional[str]:
        if not self._points:
            return None
        return self._points[-1][1]

    def export(self) -> List[TimelinePoint]:
        if not self._points:
            return []
        first_t = self._points[0][0]
        pts: List[TimelinePoint] = []
        for t_mono, status in self._points:
            pts.append(TimelinePoint(t=float(t_mono - first_t), overall_status=status))
        return pts


def build_image_timeline(overall_status: str) -> List[TimelinePoint]:
    return [TimelinePoint(t=0.0, overall_status=normalize_status(overall_status))]


def build_video_timeline(overall_status: str, *, duration_seconds: float) -> List[TimelinePoint]:
    dur = max(0.0, float(duration_seconds or 0.0))
    st = normalize_status(overall_status)
    if dur <= 0.01:
        return [TimelinePoint(t=0.0, overall_status=st)]
    return [
        TimelinePoint(t=0.0, overall_status=st),
        TimelinePoint(t=dur / 2.0, overall_status=st),
        TimelinePoint(t=dur, overall_status=st),
    ]


def escalation_phrase(prev_status: Optional[str], current_status: str) -> str:
    prev = normalize_status(prev_status or "Safe")
    cur = normalize_status(current_status)
    if level_for(cur) > level_for(prev):
        return "Attention: Risk level is increasing. Please check worker safety immediately. "
    return ""
