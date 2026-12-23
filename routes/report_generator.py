"""
EduPredict PDF Academic Report Generator
Generates clean, professional, vector-illustrated PDF reports using ReportLab
with purple brand identity styling, native performance charts, EduPredict AI Insights,
ML predictions (with ensemble range & demo notice), and improvement recommendations.
"""

import io
import os
from datetime import datetime
from xml.sax.saxutils import escape as _xml_esc
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart


def _build_subject_bar_drawing(subjects_summary):
    """Creates a crisp vector bar chart of subject-wise average scores."""
    d = Drawing(490, 155)
    labels = [s["code"] for s in subjects_summary][:8]
    values = [float(s["avg_pct"]) for s in subjects_summary][:8]
    if not labels:
        return None

    bc = VerticalBarChart()
    bc.x = 40
    bc.y = 32
    bc.height = 100
    bc.width = 430
    bc.data = [values]
    bc.strokeColor = colors.HexColor("#E2E8F0")
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = 100
    bc.valueAxis.valueStep = 25
    bc.valueAxis.labels.fontSize = 7
    bc.valueAxis.labels.fillColor = colors.HexColor("#64748B")
    bc.categoryAxis.labels.boxAnchor = "n"
    bc.categoryAxis.labels.fontSize = 7.5
    bc.categoryAxis.labels.fillColor = colors.HexColor("#1E1B4B")
    bc.categoryAxis.categoryNames = labels
    bc.bars[0].fillColor = colors.HexColor("#7C3AED")
    bc.bars[0].strokeColor = colors.HexColor("#4C1D95")
    bc.barSpacing = 4

    d.add(String(40, 140, "Subject-Wise Average Performance (%)", fontName="Helvetica-Bold", fontSize=9, fillColor=colors.HexColor("#4C1D95")))
    d.add(bc)
    return d


def _build_attendance_line_drawing(month_labels, month_pcts):
    """Creates a crisp vector line chart of real monthly attendance percentages."""
    if not month_labels or len(month_labels) < 1:
        return None
    d = Drawing(490, 145)
    # Show up to last 8 months cleanly
    lbls = [m.split()[0] for m in month_labels[-8:]]
    vals = [float(v) for v in month_pcts[-8:]]
    if len(vals) == 1:
        lbls = lbls * 2
        vals = vals * 2

    lc = HorizontalLineChart()
    lc.x = 40
    lc.y = 28
    lc.height = 95
    lc.width = 430
    lc.data = [vals, [75.0] * len(vals)]
    lc.categoryAxis.categoryNames = lbls
    lc.categoryAxis.labels.fontSize = 7.5
    lc.categoryAxis.labels.fillColor = colors.HexColor("#1E1B4B")
    lc.valueAxis.valueMin = 0
    lc.valueAxis.valueMax = 100
    lc.valueAxis.valueStep = 25
    lc.valueAxis.labels.fontSize = 7
    lc.valueAxis.labels.fillColor = colors.HexColor("#64748B")
    lc.lines[0].strokeColor = colors.HexColor("#7C3AED")
    lc.lines[0].strokeWidth = 2.2
    lc.lines[1].strokeColor = colors.HexColor("#DC2626")
    lc.lines[1].strokeWidth = 1.0
    lc.lines[1].strokeDashArray = [4, 3]

    d.add(String(40, 130, "Monthly Attendance Trend (%) vs 75% Threshold", fontName="Helvetica-Bold", fontSize=9, fillColor=colors.HexColor("#4C1D95")))
    d.add(lc)
    return d


def generate_student_pdf_report(student, analytics, marks_list, feedback_list, parent_name=None, interventions_list=None) -> io.BytesIO:
    """
    Builds a complete, formatted PDF progress report with graphs & AI insights.
    Returns an in-memory BytesIO buffer ready for send_file().
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    brand_primary = colors.HexColor("#7C3AED")
    brand_dark = colors.HexColor("#4C1D95")
    brand_bg = colors.HexColor("#F5F3FF")
    text_main = colors.HexColor("#1E1B4B")
    status_green = colors.HexColor("#16A34A")
    status_orange = colors.HexColor("#F59E0B")
    status_red = colors.HexColor("#DC2626")

    title_style = ParagraphStyle("DocTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=19, leading=22, textColor=brand_dark)
    heading_style = ParagraphStyle("SectionHeading", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=brand_dark, spaceAfter=5)
    normal_style = ParagraphStyle("BodyDark", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=12, textColor=text_main)
    bold_style = ParagraphStyle("BodyBold", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=12, textColor=text_main)
    small_muted = ParagraphStyle("SmallMuted", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=7.2, leading=10, textColor=colors.HexColor("#64748B"))

    elements = []

    # 1. Header with exact EduPredict logo
    logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "images", "edupredict-logo.png")
    if os.path.exists(logo_path):
        img = Image(logo_path, width=1.9 * inch, height=0.7 * inch, kind="proportional")
        header_data = [[
            img,
            Paragraph("<b>EduPredict</b><br/><font color='#7C3AED'>Predict. Perform. Progress.</font><br/><font size='7' color='#64748B'>Official Student Academic Performance, Analytics &amp; AI Insights Report</font>", normal_style)
        ]]
    else:
        header_data = [[
            Paragraph("<b>EduPredict</b>", title_style),
            Paragraph("<font color='#7C3AED'>Predict. Perform. Progress.</font><br/>Academic Performance Evaluation", normal_style)
        ]]

    header_table = Table(header_data, colWidths=[2.1 * inch, 5.1 * inch])
    header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    elements.append(header_table)
    elements.append(HRFlowable(width="100%", thickness=2, color=brand_primary, spaceBefore=2, spaceAfter=10))

    # 2. Student Particulars
    parent_line = f"<b>Parent / Guardian:</b> {_xml_esc(parent_name)}" if parent_name else f"<b>Overall Indicator:</b> {_xml_esc(analytics.get('overall_indicator', 'Active'))}"
    particulars_data = [
        [Paragraph(f"<b>Student Name:</b> {_xml_esc(student.full_name)}", normal_style), Paragraph(f"<b>Student ID:</b> {_xml_esc(student.student_id)}", normal_style)],
        [Paragraph(f"<b>Class / Section:</b> {_xml_esc(student.class_grade)}", normal_style), Paragraph(f"<b>Department:</b> {_xml_esc(student.department.name if student.department else 'N/A')}", normal_style)],
        [Paragraph(f"<b>Semester:</b> {_xml_esc(student.semester.name if student.semester else 'Current')}", normal_style), Paragraph(parent_line, normal_style)],
        [Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%B %d, %Y - %I:%M %p')}", normal_style), Paragraph(f"<b>Model Version:</b> {_xml_esc(analytics.get('model_version', 'v2.0'))}", normal_style)]
    ]
    part_table = Table(particulars_data, colWidths=[3.6 * inch, 3.6 * inch])
    part_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), brand_bg),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#DDD6FE")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#EDE9FE")),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(part_table)
    elements.append(Spacer(1, 10))

    # 3. AI Predictive Trajectory Box
    risk = analytics.get("risk_level", "Low")
    risk_color = status_green if risk == "Low" else (status_orange if risk == "Medium" else status_red)
    interval_txt = f"Range: {analytics.get('prediction_interval_low', 'N/A')}%–{analytics.get('prediction_interval_high', 'N/A')}%"

    ai_data = [
        [Paragraph("<b>Predicted Score</b>", bold_style), Paragraph("<b>Performance Category</b>", bold_style), Paragraph("<b>Risk Level</b>", bold_style)],
        [
            Paragraph(f"<font size='15' color='#7C3AED'><b>{analytics.get('predicted_score')}%</b></font><br/><font size='7' color='#64748B'>{interval_txt}</font>", normal_style),
            Paragraph(f"<font size='11'><b>{analytics.get('performance_category')}</b></font>", normal_style),
            Paragraph(f"<font size='11' color='{risk_color.hexval()}'><b>{risk.upper()}</b></font>", normal_style)
        ]
    ]
    ai_table = Table(ai_data, colWidths=[2.4 * inch, 2.4 * inch, 2.4 * inch])
    ai_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#EDE9FE")),
        ('BACKGROUND', (0, 1), (-1, 1), colors.white),
        ('BOX', (0, 0), (-1, -1), 1.2, brand_primary),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#DDD6FE")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(Paragraph("AI Academic Trajectory &amp; Early Risk Forecast", heading_style))
    elements.append(ai_table)
    if analytics.get("demo_mode"):
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(f"* Notice: {_xml_esc(analytics.get('dataset_notice', 'Development demo model forecast — not a guaranteed exam result.'))}", small_muted))
    elements.append(Spacer(1, 10))

    # 4. Attendance & Coursework Summary
    att_pct = analytics.get("attendance_pct", 0)
    att_status = "Meeting Benchmark (>=75%)" if att_pct >= 75.0 else "Warning: Below 75% Requirement"
    att_color = status_green if att_pct >= 75.0 else status_red
    att_summary_data = [
        [Paragraph("<b>Metric</b>", bold_style), Paragraph("<b>Value</b>", bold_style), Paragraph("<b>Status</b>", bold_style)],
        [Paragraph("Classroom Attendance", normal_style), Paragraph(f"<b>{att_pct}%</b> ({analytics.get('attended_sessions')}/{analytics.get('total_sessions')} sessions)", normal_style), Paragraph(f"<font color='{att_color.hexval()}'><b>{att_status}</b></font>", normal_style)],
        [Paragraph("Internal Marks Average", normal_style), Paragraph(f"<b>{analytics.get('avg_internal_pct')}%</b>", normal_style), Paragraph("Recorded examination average", normal_style)],
        [Paragraph("Assignment Completion", normal_style), Paragraph(f"<b>{analytics.get('assignment_pct')}%</b> ({analytics.get('completed_assignments')}/{analytics.get('total_assignments')})", normal_style), Paragraph("Coursework submissions", normal_style)],
    ]
    att_table = Table(att_summary_data, colWidths=[2.2 * inch, 2.2 * inch, 2.8 * inch])
    att_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#E5E7EB")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(Paragraph("Attendance &amp; Coursework Summary", heading_style))
    elements.append(att_table)
    elements.append(Spacer(1, 10))

    # 5. Embedded Vector Academic Performance Graphs
    subj_chart = _build_subject_bar_drawing(analytics.get("subjects_summary", []))
    att_chart = _build_attendance_line_drawing(analytics.get("att_month_labels", []), analytics.get("att_month_pcts", []))
    if subj_chart or att_chart:
        elements.append(Paragraph("Academic Performance &amp; Attendance Graphs", heading_style))
        if subj_chart:
            elements.append(KeepTogether([subj_chart]))
            elements.append(Spacer(1, 6))
        if att_chart:
            elements.append(KeepTogether([att_chart]))
            elements.append(Spacer(1, 8))

    # 6. Subject-Wise Marks Table
    elements.append(Paragraph("Subject-Wise Examination Marks", heading_style))
    if marks_list:
        marks_table_data = [[
            Paragraph("<b>Code</b>", bold_style),
            Paragraph("<b>Subject</b>", bold_style),
            Paragraph("<b>Exam Type</b>", bold_style),
            Paragraph("<b>Marks</b>", bold_style),
            Paragraph("<b>%</b>", bold_style)
        ]]
        for m in marks_list[:12]:
            pct = round((float(m.marks_obtained) / float(m.max_marks)) * 100, 1) if float(m.max_marks) > 0 else 0
            marks_table_data.append([
                Paragraph(_xml_esc(m.subject.code if m.subject else "GEN"), normal_style),
                Paragraph(_xml_esc(m.subject.name if m.subject else "General Subject"), normal_style),
                Paragraph(_xml_esc(m.exam_type), normal_style),
                Paragraph(f"{m.marks_obtained}/{m.max_marks}", normal_style),
                Paragraph(f"<b>{pct}%</b>", normal_style)
            ])
        m_table = Table(marks_table_data, colWidths=[0.9 * inch, 2.7 * inch, 1.6 * inch, 1.0 * inch, 1.0 * inch])
        m_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#E5E7EB")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ('TOPPADDING', (0, 0), (-1, -1), 3.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(m_table)
    else:
        elements.append(Paragraph("<i>No formal examination marks recorded yet.</i>", normal_style))
    elements.append(Spacer(1, 10))

    # 7. EduPredict AI Insights
    insights = analytics.get("ai_insights", [])
    if insights:
        elements.append(Paragraph("EduPredict AI Insights (Evidence-Based)", heading_style))
        ins_rows = [[Paragraph(f"<b>{_xml_esc(ins['title'])}</b> ({_xml_esc(ins['evidence'])}): {_xml_esc(ins['message'])}", normal_style)] for ins in insights[:6]]
        ins_table = Table(ins_rows, colWidths=[7.2 * inch])
        ins_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), brand_bg),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#DDD6FE")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#EDE9FE")),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 7),
        ]))
        elements.append(ins_table)
        elements.append(Spacer(1, 10))

    # 8. Improvement Recommendations
    recs = analytics.get("recommendations", [])
    if recs:
        elements.append(Paragraph("Personalized Improvement Recommendations", heading_style))
        rec_items = [[Paragraph(f"&bull; {_xml_esc(r)}", normal_style)] for r in recs]
        r_table = Table(rec_items, colWidths=[7.2 * inch])
        r_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.white),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#DDD6FE")),
            ('TOPPADDING', (0, 0), (-1, -1), 3.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(r_table)
        elements.append(Spacer(1, 10))

    # 9. Faculty Feedback Summary
    if feedback_list:
        elements.append(Paragraph("Recent Faculty Feedback", heading_style))
        fb_rows = [[Paragraph(f"<b>{_xml_esc(fb.faculty.full_name)}</b> ({_xml_esc(fb.category)}): \"{_xml_esc(fb.feedback_text)}\"", normal_style)] for fb in feedback_list[:4]]
        fb_table = Table(fb_rows, colWidths=[7.2 * inch])
        fb_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F9FAFB")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#E5E7EB")),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 7),
        ]))
        elements.append(fb_table)
        elements.append(Spacer(1, 8))

    # 10. Faculty Risk Intervention Notes
    if interventions_list:
        elements.append(Paragraph("Faculty Intervention Notes", heading_style))
        iv_rows = [[Paragraph(f"<b>{_xml_esc(iv.faculty.full_name if iv.faculty else 'Faculty')}</b> [{_xml_esc(iv.status)}] ({iv.created_at.strftime('%b %d, %Y') if iv.created_at else ''}): {_xml_esc(iv.notes)}", normal_style)] for iv in interventions_list[:5]]
        iv_table = Table(iv_rows, colWidths=[7.2 * inch])
        iv_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), brand_bg),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#DDD6FE")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#EDE9FE")),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 7),
        ]))
        elements.append(iv_table)

    elements.append(Spacer(1, 18))
    sign_table = Table([[
        Paragraph("<b>Faculty In-Charge Signature:</b> ____________________", normal_style),
        Paragraph("<b>Institutional Seal &amp; Verification:</b> ____________________", normal_style)
    ]], colWidths=[3.6 * inch, 3.6 * inch])
    elements.append(KeepTogether([sign_table]))

    doc.build(elements)
    buffer.seek(0)
    return buffer
