from __future__ import annotations

from io import BytesIO
from typing import Any, Dict, List


def _timeline_color(status: str):
    s = str(status or "Safe")
    if s == "Critical":
        return (0.94, 0.27, 0.27)  # red
    if s == "Warning":
        return (0.98, 0.80, 0.08)  # yellow/amber
    return (0.13, 0.77, 0.37)  # green


def _timeline_drawing(points: List[Dict[str, Any]], *, width: int = 500, height: int = 160):
    """Deterministic risk timeline chart. points are {t, overall_status, level}."""

    from reportlab.graphics.shapes import Drawing, Line, Circle, String
    from reportlab.lib import colors

    d = Drawing(width, height)

    if not points:
        d.add(String(10, height - 18, "No timeline data.", fontSize=9, fillColor=colors.HexColor("#4b5563")))
        return d

    pts = sorted(points, key=lambda p: float(p.get("t", 0.0)))
    max_t = max(0.001, float(pts[-1].get("t", 0.0)))

    pad_l, pad_r, pad_t, pad_b = 42, 12, 12, 28
    chart_w = width - pad_l - pad_r
    chart_h = height - pad_t - pad_b

    def x(t: float) -> float:
        return pad_l + (float(t) / max_t) * chart_w

    def y(level: int) -> float:
        # 0 bottom, 2 top
        return pad_t + (chart_h - (int(level) / 2.0) * chart_h)

    # Axes
    d.add(Line(pad_l, pad_t, pad_l, pad_t + chart_h, strokeColor=colors.HexColor("#e5e7eb"), strokeWidth=0.5))
    d.add(Line(pad_l, pad_t, pad_l + chart_w, pad_t, strokeColor=colors.HexColor("#e5e7eb"), strokeWidth=0.5))

    # Y ticks
    d.add(String(pad_l - 10, y(0) - 3, "0", fontSize=8, fillColor=colors.HexColor("#4b5563")))
    d.add(String(pad_l - 10, y(1) - 3, "1", fontSize=8, fillColor=colors.HexColor("#4b5563")))
    d.add(String(pad_l - 10, y(2) - 3, "2", fontSize=8, fillColor=colors.HexColor("#4b5563")))

    # X labels
    d.add(String(pad_l, 4, "0s", fontSize=8, fillColor=colors.HexColor("#4b5563")))
    d.add(String(pad_l + chart_w - 18, 4, f"{max_t:.0f}s", fontSize=8, fillColor=colors.HexColor("#4b5563")))

    # Segments
    for i in range(1, len(pts)):
        a = pts[i - 1]
        b = pts[i]
        col = colors.Color(*_timeline_color(str(b.get("overall_status") or "Safe")))
        d.add(
            Line(
                x(float(a.get("t", 0.0))),
                y(int(a.get("level", 0))),
                x(float(b.get("t", 0.0))),
                y(int(b.get("level", 0))),
                strokeColor=col,
                strokeWidth=2.0,
            )
        )

    # Markers
    for p in pts:
        col = colors.Color(*_timeline_color(str(p.get("overall_status") or "Safe")))
        d.add(Circle(x(float(p.get("t", 0.0))), y(int(p.get("level", 0))), 3.2, fillColor=col, strokeColor=colors.HexColor("#111827")))

    # Legend
    legend_y = pad_t + chart_h + 10
    d.add(Circle(pad_l + 6, legend_y, 3, fillColor=colors.Color(*_timeline_color("Safe")), strokeColor=colors.white))
    d.add(String(pad_l + 14, legend_y - 3, "Safe", fontSize=8, fillColor=colors.HexColor("#4b5563")))
    d.add(Circle(pad_l + 70, legend_y, 3, fillColor=colors.Color(*_timeline_color("Warning")), strokeColor=colors.white))
    d.add(String(pad_l + 78, legend_y - 3, "Warning", fontSize=8, fillColor=colors.HexColor("#4b5563")))
    d.add(Circle(pad_l + 148, legend_y, 3, fillColor=colors.Color(*_timeline_color("Critical")), strokeColor=colors.white))
    d.add(String(pad_l + 156, legend_y - 3, "Critical", fontSize=8, fillColor=colors.HexColor("#4b5563")))

    return d


def _status_color(status: str):
    s = str(status or "Safe")
    if s == "Critical":
        return (0.94, 0.27, 0.27)  # red
    if s == "Warning":
        return (0.38, 0.65, 0.98)  # accent blue
    return (0.13, 0.77, 0.37)  # green


def generate_pdf_bytes(payload: Dict[str, Any]) -> bytes:
    """Generate a deterministic PDF report from an existing payload.

    No ML/inference; uses only the payload produced after processing.
    """

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.charts.piecharts import Pie
    from reportlab.graphics.charts.barcharts import VerticalBarChart

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=14, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11, spaceAfter=6)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=styles["BodyText"], fontSize=8, textColor=colors.HexColor("#4b5563"))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title="WorkSafe Vision Safety Report",
        author="WorkSafe Vision",
    )

    project_title = str(payload.get("project_title") or "WorkSafe Vision")
    generated_at = str(payload.get("generated_at") or "")
    overall = str(payload.get("overall_status") or "Safe")
    workers = payload.get("workers") or []

    analytics = payload.get("analytics") or {}
    rd = analytics.get("risk_distribution") or {}
    ppe = analytics.get("ppe_breakdown") or {}
    posture = analytics.get("posture_breakdown") or {}
    injury = analytics.get("injury_risk") or payload.get("injury_risk") or {}
    activity = analytics.get("work_activity") or payload.get("work_activity") or {}

    elements: List[Any] = []

    elements.append(Paragraph(f"{project_title} — Safety Report", h1))
    if generated_at:
        elements.append(Paragraph(f"Generated: {generated_at}", small))

    # Overall status pill (simple)
    r, g, b = _status_color(overall)
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"<b>Overall status:</b> <font color=\"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}\">{overall}</font>", body))

    elements.append(Spacer(1, 10))
    elements.append(Paragraph("AI Safety Summary", h2))
    summary = str(payload.get("incident_explanation") or "")
    if summary:
        elements.append(Paragraph(summary, body))
    else:
        elements.append(Paragraph("No explanation available (Safe state or explainer disabled).", small))

    # Optional embedded artifact image
    artifact_path = payload.get("artifact_path")
    artifact_label = payload.get("artifact_label")
    if artifact_path:
        try:
            elements.append(Spacer(1, 10))
            elements.append(Paragraph(str(artifact_label or "Output"), h2))
            # Scale image to fit the page frame (prevents LayoutError).
            from PIL import Image as PILImage

            with PILImage.open(artifact_path) as im:
                w_px, h_px = im.size

            max_w = 16.5 * cm
            # Leave room for headings/other content.
            max_h = 9.5 * cm
            if w_px <= 0 or h_px <= 0:
                raise ValueError("Invalid image size")

            scale = min(max_w / w_px, max_h / h_px)
            scale = max(0.05, min(1.0, scale))

            img = Image(artifact_path, width=w_px * scale, height=h_px * scale)
            elements.append(img)
        except Exception:
            pass

    # Charts
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Safety Analytics", h2))

    # Risk escalation timeline
    timeline_points = payload.get("risk_timeline") or []
    timeline_summary = payload.get("risk_timeline_summary") or {}
    if timeline_points:
        elements.append(Spacer(1, 6))
        elements.append(Paragraph("Risk Escalation Timeline", small))
        elements.append(_timeline_drawing(timeline_points, width=500, height=160))
        text = str(timeline_summary.get("text") or "").strip()
        if text:
            elements.append(Paragraph(text, small))

    def pie_drawing(title: str, values: List[int], labels: List[str]) -> Drawing:
        d = Drawing(400, 170)
        pie = Pie()
        pie.x = 0
        pie.y = 10
        pie.width = 160
        pie.height = 160
        pie.data = values
        pie.labels = labels
        pie.slices.strokeWidth = 0.5
        pie.slices.strokeColor = colors.white
        pie.slices[0].fillColor = colors.HexColor("#22c55e")
        pie.slices[1].fillColor = colors.HexColor("#60a5fa")
        pie.slices[2].fillColor = colors.HexColor("#ef4444")
        d.add(pie)
        return d

    def bar_drawing(values: List[int], labels: List[str], *, width: int = 380, height: int = 160) -> Drawing:
        d = Drawing(width, height)
        chart = VerticalBarChart()
        chart.x = 30
        chart.y = 20
        chart.height = height - 40
        chart.width = width - 50
        chart.data = [values]
        chart.valueAxis.valueMin = 0
        chart.valueAxis.valueMax = max(1, max(values) if values else 1)
        chart.valueAxis.valueStep = max(1, int(chart.valueAxis.valueMax / 4) or 1)
        chart.categoryAxis.categoryNames = labels
        chart.bars[0].fillColor = colors.HexColor("#60a5fa")
        chart.categoryAxis.labels.boxAnchor = 'n'
        chart.categoryAxis.labels.angle = 25
        chart.categoryAxis.labels.dy = -2
        d.add(chart)
        return d

    # Risk distribution
    risk_vals = [int(rd.get("Safe", 0)), int(rd.get("Warning", 0)), int(rd.get("Critical", 0))]
    elements.append(Paragraph("Risk distribution (workers)", small))
    elements.append(pie_drawing("Risk", risk_vals, ["Safe", "Warning", "Critical"]))

    # PPE breakdown
    ppe_items = list(ppe.items())
    ppe_labels = [str(k) for k, _ in ppe_items] or ["None"]
    ppe_vals = [int(v) for _, v in ppe_items] or [0]
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Missing PPE breakdown", small))
    elements.append(bar_drawing(ppe_vals, ppe_labels, width=480, height=170))

    # Posture
    posture_items = list(posture.items())
    posture_labels = [str(k) for k, _ in posture_items] or ["Unknown"]
    posture_vals = [int(v) for _, v in posture_items] or [0]
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Posture analysis", small))
    elements.append(bar_drawing(posture_vals, posture_labels, width=500, height=170))

    # Derived metrics
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Derived metrics", h2))

    injury_score = int(injury.get("score", 0) or 0)
    injury_level = str(injury.get("level", ""))
    active_pct = int(activity.get("active_pct", 0) or 0)
    low_pct = int(activity.get("low_pct", 0) or 0)

    metrics_table = Table(
        [
            ["Injury risk estimation", f"{injury_score}% ({injury_level})"],
            ["Work activity insight", f"Active: {active_pct}%  |  Low/Idle: {low_pct}%"],
        ],
        colWidths=[7.5 * cm, 9.0 * cm],
    )
    metrics_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e5e7eb")),
                ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(metrics_table)

    # Workers table
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Per-worker table", h2))

    rows = [["Worker ID", "Posture", "Missing PPE", "Severity"]]
    for w in workers:
        rows.append(
            [
                str(w.get("worker_id", "")),
                str(w.get("posture", "")),
                ", ".join(w.get("missing_ppe") or []) or "None",
                str(w.get("severity", "")),
            ]
        )
    if len(rows) == 1:
        rows.append(["—", "—", "—", "—"])

    t = Table(rows, colWidths=[2.3 * cm, 4.0 * cm, 7.0 * cm, 3.2 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e5e7eb")),
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t)

    # Recommended actions
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Recommended actions", h2))
    actions = payload.get("recommended_actions") or analytics.get("recommended_actions") or []
    if not actions:
        elements.append(Paragraph("No actions available.", small))
    else:
        for a in actions[:8]:
            elements.append(Paragraph(f"• {str(a)}", body))

    doc.build(elements)
    return buf.getvalue()
