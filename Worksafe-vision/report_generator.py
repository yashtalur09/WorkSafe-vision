from __future__ import annotations

import html
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from .report_pdf import generate_pdf_bytes
from .risk_timeline import TimelinePoint, summarize


def _escape(text: Any) -> str:
    return html.escape(str(text))


def _svg_pie(labels: List[str], values: List[int], *, width: int = 380, height: int = 220) -> str:
    """Tiny deterministic pie chart as inline SVG (no external JS)."""

    total = sum(max(0, int(v)) for v in values) or 1
    # Palette matches existing theme tokens roughly; no new colors introduced.
    colors = ["#22c55e", "#60a5fa", "#ef4444", "#aab3c5", "#e5e7eb"]

    cx = 120
    cy = height // 2
    r = 80

    def polar(angle: float) -> Tuple[float, float]:
        import math

        return (cx + r * math.cos(angle), cy + r * math.sin(angle))

    import math

    angle = -math.pi / 2
    paths = []
    legend = []

    for i, (lab, val) in enumerate(zip(labels, values)):
        v = max(0, int(val))
        frac = v / total
        sweep = frac * 2 * math.pi
        if sweep <= 0:
            continue

        x1, y1 = polar(angle)
        x2, y2 = polar(angle + sweep)
        large = 1 if sweep > math.pi else 0
        color = colors[i % len(colors)]

        d = f"M {cx} {cy} L {x1:.2f} {y1:.2f} A {r} {r} 0 {large} 1 {x2:.2f} {y2:.2f} Z"
        paths.append(f'<path d="{d}" fill="{color}" opacity="0.95" />')

        legend_y = 28 + i * 18
        legend.append(
            f'<rect x="240" y="{legend_y-10}" width="10" height="10" fill="{color}" />'
            f'<text x="256" y="{legend_y}" fill="#e5e7eb" font-size="12">{_escape(lab)}: {v}</text>'
        )

        angle += sweep

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="rgba(17, 28, 51, 0.25)" />'
        + "".join(paths)
        + "".join(legend)
        + "</svg>"
    )


def _svg_bar(labels: List[str], values: List[int], *, width: int = 520, height: int = 240) -> str:
    """Tiny deterministic bar chart as inline SVG (no external JS)."""

    vals = [max(0, int(v)) for v in values]
    max_v = max(vals) if vals else 1
    max_v = max(1, max_v)

    padding_left = 34
    padding_bottom = 30
    padding_top = 18
    padding_right = 16

    chart_w = width - padding_left - padding_right
    chart_h = height - padding_top - padding_bottom

    n = max(1, len(labels))
    bar_w = chart_w / n

    bars = []
    ticks = []
    for i, (lab, v) in enumerate(zip(labels, vals)):
        x = padding_left + i * bar_w + 10
        bw = max(8, bar_w - 20)
        h = (v / max_v) * chart_h
        y = padding_top + (chart_h - h)
        bars.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{bw:.2f}" height="{h:.2f}" rx="6" fill="#60a5fa" opacity="0.85" />'
            f'<text x="{x + bw/2:.2f}" y="{y - 6:.2f}" text-anchor="middle" fill="#e5e7eb" font-size="11">{v}</text>'
        )
        ticks.append(
            f'<text x="{x + bw/2:.2f}" y="{height - 10}" text-anchor="middle" fill="#aab3c5" font-size="11">{_escape(lab)}</text>'
        )

    # axis
    axis = (
        f'<line x1="{padding_left}" y1="{padding_top + chart_h}" x2="{width - padding_right}" y2="{padding_top + chart_h}" '
        f'stroke="rgba(229,231,235,0.16)" />'
    )

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" xmlns="http://www.w3.org/2000/svg">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="rgba(17, 28, 51, 0.25)" />'
        + axis
        + "".join(bars)
        + "".join(ticks)
        + "</svg>"
    )


def _svg_risk_timeline(points: List[TimelinePoint], *, width: int = 560, height: int = 200) -> str:
    """Tiny deterministic timeline chart as inline SVG."""

    if not points:
        return (
            f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="rgba(17, 28, 51, 0.25)" />'
            f'<text x="18" y="30" fill="#e5e7eb" font-size="12">No timeline data.</text>'
            f'</svg>'
        )

    pts = sorted(points, key=lambda p: float(p.t))
    max_t = max(0.001, float(pts[-1].t))

    pad_l, pad_r, pad_t, pad_b = 44, 16, 18, 34
    chart_w = width - pad_l - pad_r
    chart_h = height - pad_t - pad_b

    def x(t: float) -> float:
        return pad_l + (float(t) / max_t) * chart_w

    def y(level: int) -> float:
        # 0 at bottom, 2 at top
        return pad_t + (chart_h - (level / 2.0) * chart_h)

    def color(status: str) -> str:
        if status == "Critical":
            return "#ef4444"
        if status == "Warning":
            return "#facc15"
        return "#22c55e"

    axis = (
        f'<line x1="{pad_l}" y1="{pad_t + chart_h}" x2="{width - pad_r}" y2="{pad_t + chart_h}" stroke="rgba(229,231,235,0.16)" />'
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + chart_h}" stroke="rgba(229,231,235,0.16)" />'
    )

    ticks = (
        f'<text x="{pad_l-8}" y="{y(0)+4:.2f}" text-anchor="end" fill="#aab3c5" font-size="11">0</text>'
        f'<text x="{pad_l-8}" y="{y(1)+4:.2f}" text-anchor="end" fill="#aab3c5" font-size="11">1</text>'
        f'<text x="{pad_l-8}" y="{y(2)+4:.2f}" text-anchor="end" fill="#aab3c5" font-size="11">2</text>'
        f'<text x="{pad_l}" y="{height-10}" text-anchor="start" fill="#aab3c5" font-size="11">0s</text>'
        f'<text x="{width-pad_r}" y="{height-10}" text-anchor="end" fill="#aab3c5" font-size="11">{max_t:.0f}s</text>'
    )

    segs = []
    for i in range(1, len(pts)):
        a = pts[i - 1]
        b = pts[i]
        segs.append(
            f'<line x1="{x(a.t):.2f}" y1="{y(a.level):.2f}" x2="{x(b.t):.2f}" y2="{y(b.level):.2f}" '
            f'stroke="{color(b.overall_status)}" stroke-width="3" />'
        )

    markers = []
    for p in pts:
        markers.append(
            f'<circle cx="{x(p.t):.2f}" cy="{y(p.level):.2f}" r="5" fill="{color(p.overall_status)}" stroke="#111827" stroke-width="1" />'
        )

    legend = (
        f'<rect x="{pad_l}" y="{pad_t + chart_h + 10}" width="10" height="10" fill="#22c55e" /><text x="{pad_l+16}" y="{pad_t + chart_h + 19}" fill="#e5e7eb" font-size="11">Safe</text>'
        f'<rect x="{pad_l+90}" y="{pad_t + chart_h + 10}" width="10" height="10" fill="#facc15" /><text x="{pad_l+106}" y="{pad_t + chart_h + 19}" fill="#e5e7eb" font-size="11">Warning</text>'
        f'<rect x="{pad_l+200}" y="{pad_t + chart_h + 10}" width="10" height="10" fill="#ef4444" /><text x="{pad_l+216}" y="{pad_t + chart_h + 19}" fill="#e5e7eb" font-size="11">Critical</text>'
    )

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" xmlns="http://www.w3.org/2000/svg">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="rgba(17, 28, 51, 0.25)" />'
        + axis
        + ticks
        + "".join(segs)
        + "".join(markers)
        + legend
        + "</svg>"
    )


def build_report_payload(
    *,
    project_title: str,
    safety_result: Dict[str, Any],
    analytics: Dict[str, Any],
    incident_explanation: str,
    artifact_path: str | None = None,
    artifact_label: str | None = None,
    risk_timeline: List[TimelinePoint] | None = None,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).astimezone()

    rd = analytics.get("risk_distribution") or {}
    ppe = analytics.get("ppe_breakdown") or {}
    posture = analytics.get("posture_breakdown") or {}

    risk_svg = _svg_pie(
        labels=["Safe", "Warning", "Critical"],
        values=[int(rd.get("Safe", 0)), int(rd.get("Warning", 0)), int(rd.get("Critical", 0))],
    )

    ppe_items = list(ppe.items())
    ppe_svg = _svg_bar([k for k, _ in ppe_items] or ["None"], [int(v) for _, v in ppe_items] or [0])

    posture_items = list(posture.items())
    posture_svg = _svg_bar(
        [k.replace(" ", "\n") for k, _ in posture_items] or ["Unknown"],
        [int(v) for _, v in posture_items] or [0],
        width=560,
    )

    injury = analytics.get("injury_risk") or {}
    activity = analytics.get("work_activity") or {}

    timeline = risk_timeline or []
    timeline_summary = summarize(timeline)
    timeline_svg = _svg_risk_timeline(timeline)

    return {
        "project_title": project_title,
        "generated_at": ts.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "overall_status": safety_result.get("overall_status", "Safe"),
        "workers": safety_result.get("workers", []),
        "analytics": analytics,
        "risk_svg": risk_svg,
        "ppe_svg": ppe_svg,
        "posture_svg": posture_svg,
        "injury_risk": injury,
        "work_activity": activity,
        "incident_explanation": incident_explanation or "",
        "recommended_actions": analytics.get("recommended_actions") or [],
        "artifact_path": artifact_path,
        "artifact_label": artifact_label,

        # Risk timeline (for UI + report)
        "risk_timeline": [{"t": float(p.t), "overall_status": p.overall_status, "level": int(p.level)} for p in timeline],
        "risk_timeline_summary": timeline_summary,
        "risk_timeline_svg": timeline_svg,
    }
