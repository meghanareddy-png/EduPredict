"""
Excel (.xlsx) & CSV Academic Report Builders
Generates rich, multi-sheet EduPredict workbooks containing student profiles,
attendance summaries, subject-wise marks, AI predictions, risk classifications,
faculty intervention notes, and personalized recommendations.
"""

from services.excel_io import build_xlsx_bytes, build_csv_bytes


def generate_student_excel_report(student, analytics, marks_list, attendance_list, interventions_list):
    par = student.primary_parent()
    overview_rows = [
        ["Student Name", student.full_name],
        ["Student ID", student.student_id],
        ["Roll Number", student.roll_number or "—"],
        ["Email", student.email],
        ["Phone", student.phone or "—"],
        ["Department", student.department.name if student.department else "—"],
        ["Academic Year", student.academic_year or "—"],
        ["Semester", student.semester.name if student.semester else "—"],
        ["Section / Class", student.class_grade],
        ["Account Status", "Active" if (student.user and student.user.is_active) else "Inactive"],
        ["Parent Name", par.full_name if par else "Not Linked"],
        ["Parent Email", par.email if par else "—"],
        ["Parent Phone", par.phone if (par and par.phone) else "—"],
        ["Attendance %", f"{analytics.get('attendance_pct', 0)}% ({analytics.get('attended_sessions', 0)}/{analytics.get('total_sessions', 0)} sessions)"],
        ["Average Internal Marks %", f"{analytics.get('avg_internal_pct', 0)}%"],
        ["Assignment Completion %", f"{analytics.get('assignment_pct', 0)}% ({analytics.get('completed_assignments', 0)}/{analytics.get('total_assignments', 0)})"],
        ["Predicted Final Score %", analytics.get("predicted_score", 0)],
        ["Prediction Range", f"{analytics.get('prediction_interval_low', 0)}% - {analytics.get('prediction_interval_high', 0)}%"],
        ["Performance Category", analytics.get("performance_category", "—")],
        ["AI Risk Level", analytics.get("risk_level", "Low")],
        ["Model Version", analytics.get("model_version", "v2.0-scikit-ensemble")],
        ["Weak Areas", analytics.get("weak_areas", "—")],
        ["Recommendations", " | ".join(analytics.get("recommendations", []))],
    ]

    subject_rows = [
        [
            s["code"], s["name"], s["avg_pct"], s["latest_pct"],
            s["previous_pct"] if s["previous_pct"] is not None else "—",
            s["delta"] if s["delta"] is not None else "—",
            s["trend"].title(), s["exam_count"]
        ]
        for s in analytics.get("subjects_summary", [])
    ]

    marks_rows = [
        [
            m.exam_date.strftime("%Y-%m-%d") if m.exam_date else "—",
            m.subject.code if m.subject else "—",
            m.subject.name if m.subject else "—",
            m.exam_type,
            float(m.marks_obtained),
            float(m.max_marks),
            round((float(m.marks_obtained) / float(m.max_marks)) * 100, 1) if float(m.max_marks) > 0 else 0,
            m.remarks or ""
        ]
        for m in marks_list
    ]

    att_rows = [
        [
            a.date.strftime("%Y-%m-%d") if a.date else "—",
            a.subject.code if a.subject else "—",
            a.subject.name if a.subject else "—",
            a.status,
            int(a.attended_sessions or 0),
            int(a.total_sessions or 0)
        ]
        for a in attendance_list
    ]

    pred_rows = [
        [
            p["date"], p["predicted_percentage"], p["actual_percentage"] if p["actual_percentage"] is not None else "—",
            p["performance_category"], p["risk_level"], p["model_version"]
        ]
        for p in analytics.get("prediction_history", [])
    ]

    int_rows = [
        [
            iv.created_at.strftime("%Y-%m-%d %H:%M") if iv.created_at else "—",
            iv.faculty.full_name if iv.faculty else "—",
            iv.status,
            iv.notes
        ]
        for iv in interventions_list
    ]

    sheets = [
        ("Student Summary", ["Field", "Value"], overview_rows),
        ("Subject Averages", ["Code", "Subject", "Avg %", "Latest %", "Prev %", "Delta", "Trend", "Exams"], subject_rows or [["No subject marks recorded yet", "", "", "", "", "", "", ""]]),
        ("Exam Marks", ["Date", "Code", "Subject", "Exam Type", "Obtained", "Max", "Percent %", "Remarks"], marks_rows or [["No marks recorded yet", "", "", "", "", "", "", ""]]),
        ("Attendance Log", ["Date", "Code", "Subject", "Status", "Attended", "Total"], att_rows or [["No attendance records yet", "", "", "", "", ""]]),
        ("AI Predictions", ["Date", "Predicted %", "Actual Avg %", "Category", "Risk Level", "Model"], pred_rows or [["No prediction history yet", "", "", "", "", ""]]),
        ("Intervention Notes", ["Date", "Faculty", "Status", "Notes"], int_rows or [["No intervention notes recorded yet", "", "", ""]]),
    ]
    return build_xlsx_bytes(sheets)


def generate_cohort_excel_report(student_items, interventions_list):
    """Generates a comprehensive cohort summary workbook for Faculty."""
    roster_rows = []
    risk_rows = []
    for item in student_items:
        s = item["student"]
        an = item["analytics"]
        par = s.primary_parent()
        roster_rows.append([
            s.student_id, s.full_name, s.roll_number or "", s.email, s.phone or "",
            s.department.code if s.department else "", s.academic_year or "",
            s.semester.name if s.semester else "", s.class_grade,
            "Active" if (s.user and s.user.is_active) else "Inactive",
            an["attendance_pct"], an["avg_internal_pct"], an["assignment_pct"],
            an["predicted_score"], an["performance_category"], an["risk_level"],
            par.full_name if par else "", par.email if par else ""
        ])
        if an["risk_level"] in ("Medium", "High"):
            risk_rows.append([
                s.student_id, s.full_name, s.class_grade,
                an["attendance_pct"], an["avg_internal_pct"], an["predicted_score"],
                an["risk_level"], an["weak_areas"],
                " | ".join(an["recommendations"])
            ])

    int_rows = [
        [
            iv.created_at.strftime("%Y-%m-%d %H:%M") if iv.created_at else "—",
            iv.student.student_id if iv.student else "—",
            iv.student.full_name if iv.student else "—",
            iv.faculty.full_name if iv.faculty else "—",
            iv.status,
            iv.notes
        ]
        for iv in interventions_list
    ]

    sheets = [
        (
            "Student Roster",
            [
                "Student ID", "Student Name", "Roll No", "Email", "Phone", "Dept",
                "Academic Year", "Semester", "Section", "Status", "Attendance %",
                "Internal Avg %", "Assignment %", "Predicted %", "Category",
                "Risk Level", "Parent Name", "Parent Email"
            ],
            roster_rows
        ),
        (
            "At-Risk Students",
            [
                "Student ID", "Student Name", "Section", "Attendance %",
                "Internal Avg %", "Predicted %", "Risk Level", "Risk Factors", "Recommendations"
            ],
            risk_rows or [["No Medium/High risk students currently flagged", "", "", "", "", "", "", "", ""]]
        ),
        (
            "Interventions",
            ["Date", "Student ID", "Student Name", "Faculty", "Status", "Notes"],
            int_rows or [["No intervention notes logged yet", "", "", "", "", ""]]
        ),
    ]
    return build_xlsx_bytes(sheets)


def generate_attendance_report(student_items, attendance_records, fmt="xlsx"):
    summary_headers = ["Student ID", "Student Name", "Section", "Attended Sessions", "Missed Sessions", "Total Sessions", "Attendance %", "Status"]
    summary_rows = [
        [
            it["student"].student_id,
            it["student"].full_name,
            it["student"].class_grade,
            it["analytics"]["attended_sessions"],
            it["analytics"]["missed_sessions"],
            it["analytics"]["total_sessions"],
            it["analytics"]["attendance_pct"],
            "Low (<75%)" if (it["analytics"]["has_attendance"] and it["analytics"]["attendance_pct"] < 75) else ("Good" if it["analytics"]["has_attendance"] else "No Data")
        ]
        for it in student_items
    ]
    if fmt == "csv":
        return build_csv_bytes(summary_headers, summary_rows), "EduPredict_Attendance_Report.csv", "text/csv"

    detail_rows = [
        [
            a.date.strftime("%Y-%m-%d") if a.date else "—",
            a.student.student_id if a.student else "—",
            a.student.full_name if a.student else "—",
            a.subject.code if a.subject else "—",
            a.status,
            int(a.attended_sessions or 0),
            int(a.total_sessions or 0)
        ]
        for a in attendance_records
    ]
    buf = build_xlsx_bytes([
        ("Attendance Summary", summary_headers, summary_rows),
        ("Daily Log", ["Date", "Student ID", "Student Name", "Subject", "Status", "Attended", "Total"], detail_rows or [["No daily records logged yet", "", "", "", "", "", ""]]),
    ])
    return buf, "EduPredict_Attendance_Report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
