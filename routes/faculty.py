"""
Faculty Dashboard Routes & Academic Monitoring System
Covers all 11 faculty modules:
1. Dashboard Analytics           7. Student Risk Monitoring & Interventions
2. My Students (CRUD + Status)   8. Assignments & Grading
3. Add Student                   9. Academic Reports (PDF & Excel)
4. Bulk Import (Excel / CSV)    10. Centralized Notifications
5. Attendance Management        11. Profile & Settings
6. Marks & Assessments
"""

from datetime import datetime, date
from collections import defaultdict
from werkzeug.security import check_password_hash, generate_password_hash
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify

from models import (
    db, User, Faculty, FacultySubject, Subject, Department, Semester, Student,
    Attendance, Mark, Assignment, AssignmentSubmission, Activity,
    FacultyFeedback, Notification, ParentStudent, RiskAlert, RiskIntervention
)
from routes.helpers import login_required, role_required, get_current_user
from services.insights import build_student_analytics
from services.audit import log_activity, create_notification_safe
from services.students import create_student_record, update_student_record, delete_student_record
from services.bulk_import import generate_import_template, parse_and_preview_upload, commit_bulk_import
from services.reports import (
    generate_student_excel_report,
    generate_cohort_excel_report,
    generate_attendance_report
)

faculty_bp = Blueprint("faculty", __name__, url_prefix="/faculty")


def _notify_linked_parents(student, title, message, notif_type):
    links = ParentStudent.query.filter_by(student_id=student.id, is_verified=True).all()
    for link in links:
        if link.parent and link.parent.user_id:
            create_notification_safe(link.parent.user_id, title, message, notif_type)


def _faculty_assignments(faculty):
    return FacultySubject.query.filter_by(faculty_id=faculty.id).all()


def _faculty_assigned_classes(faculty):
    return {a.class_grade for a in _faculty_assignments(faculty)}


def _faculty_advisor_classes(faculty):
    return {a.class_grade for a in _faculty_assignments(faculty) if a.is_class_advisor}


def _faculty_can_access_student(faculty, student):
    """Enforces faculty-student RBAC: creator, class advisor, or assigned subject/section."""
    if not faculty or not student:
        return False
    if student.added_by_faculty_id and student.added_by_faculty_id == faculty.id:
        return True
    assignments = _faculty_assignments(faculty)
    for a in assignments:
        if a.class_grade == student.class_grade:
            if a.is_class_advisor or not a.semester_id or a.semester_id == student.semester_id:
                return True
    return False


def _scoped_students_query(faculty):
    """Returns SQLAlchemy query scoped strictly to students managed by this faculty."""
    assignments = _faculty_assignments(faculty)
    clauses = [Student.added_by_faculty_id == faculty.id]
    for a in assignments:
        if a.is_class_advisor or not a.semester_id:
            clauses.append(Student.class_grade == a.class_grade)
        else:
            clauses.append(db.and_(Student.class_grade == a.class_grade, Student.semester_id == a.semester_id))
    return Student.query.filter(db.or_(*clauses))


def _redirect_section(anchor: str):
    return redirect(url_for("faculty.dashboard") + f"#{anchor}")


@faculty_bp.route("/dashboard")
@login_required
@role_required("faculty")
def dashboard():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    if not faculty:
        flash("Faculty profile not found.", "danger")
        return redirect(url_for("auth.login"))

    assignments = _faculty_assignments(faculty)
    assigned_classes = sorted({a.class_grade for a in assignments})
    advisor_classes = sorted({a.class_grade for a in assignments if a.is_class_advisor})
    assigned_subjects = []
    seen_sub_ids = set()
    for a in assignments:
        if a.subject and a.subject.id not in seen_sub_ids:
            seen_sub_ids.add(a.subject.id)
            assigned_subjects.append(a.subject)

    all_departments = Department.query.order_by(Department.name.asc()).all()
    all_semesters = Semester.query.order_by(Semester.name.asc()).all()
    all_subjects = Subject.query.order_by(Subject.code.asc()).all()

    # Fallback subject options if faculty has no explicit assignment yet
    usable_subjects = assigned_subjects if assigned_subjects else all_subjects

    # Read filter params
    selected_dept = request.args.get("department_id", "all")
    selected_sem = request.args.get("semester_id", "all")
    selected_class = request.args.get("class_grade", "all")
    selected_subject = request.args.get("subject_id", "all")
    search_query = request.args.get("q", "").strip().lower()
    risk_filter = request.args.get("risk", "all")
    status_filter = request.args.get("status", "all")
    att_date_str = request.args.get("att_date", date.today().strftime("%Y-%m-%d"))
    try:
        selected_att_date = datetime.strptime(att_date_str, "%Y-%m-%d").date()
    except ValueError:
        selected_att_date = date.today()
        att_date_str = selected_att_date.strftime("%Y-%m-%d")

    base_query = _scoped_students_query(faculty)
    all_assigned_students = base_query.order_by(Student.full_name.asc()).all()

    query = base_query
    if selected_class != "all":
        query = query.filter(Student.class_grade == selected_class)
    if selected_dept != "all" and selected_dept.isdigit():
        query = query.filter(Student.department_id == int(selected_dept))
    if selected_sem != "all" and selected_sem.isdigit():
        query = query.filter(Student.semester_id == int(selected_sem))

    students = query.order_by(Student.full_name.asc()).all()
    scoped_ids = [s.id for s in all_assigned_students]

    # Load interventions & recent marks/attendance in bulk for clean performance
    interventions_by_student = defaultdict(list)
    all_interventions = []
    if scoped_ids:
        all_interventions = (
            RiskIntervention.query
            .filter(RiskIntervention.student_id.in_(scoped_ids))
            .order_by(RiskIntervention.created_at.desc())
            .all()
        )
        for iv in all_interventions:
            interventions_by_student[iv.student_id].append(iv)

    student_data = []
    low_attendance_students = []
    at_risk_students = []
    total_class_score = 0.0
    total_class_att = 0.0
    dept_score_buckets = defaultdict(list)
    monthly_att_buckets = defaultdict(lambda: [0, 0])
    subject_score_buckets = defaultdict(list)

    class_chart_names = []
    class_chart_internals = []
    class_chart_predicted = []
    risk_counts = {"Low": 0, "Medium": 0, "High": 0}

    for s in students:
        analytics = build_student_analytics(s, persist_prediction=True)
        is_active = bool(s.user.is_active) if s.user else True

        risk_counts[analytics["risk_level"]] = risk_counts.get(analytics["risk_level"], 0) + 1
        if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
            low_attendance_students.append({"student": s, "analytics": analytics})
        if analytics["risk_level"] in ("Medium", "High"):
            at_risk_students.append({
                "student": s,
                "analytics": analytics,
                "interventions": interventions_by_student.get(s.id, []),
                "last_assessment": (
                    analytics["prediction_history"][-1]["date"]
                    if analytics["prediction_history"] else "Not Assessed"
                )
            })

        total_class_score += analytics["predicted_score"]
        total_class_att += analytics["attendance_pct"]
        dept_code = s.department.code if s.department else "N/A"
        dept_score_buckets[dept_code].append(analytics["predicted_score"])

        subject_focus_pct = None
        for ss in analytics["subjects_summary"]:
            subject_score_buckets[ss["code"]].append(ss["avg_pct"])
            if selected_subject != "all" and str(ss["subject_id"]) == str(selected_subject):
                subject_focus_pct = ss["avg_pct"]

        matches_search = (
            search_query in s.full_name.lower()
            or search_query in s.student_id.lower()
            or search_query in (s.email or "").lower()
            or search_query in (s.roll_number or "").lower()
        ) if search_query else True
        matches_risk = (risk_filter == "all" or analytics["risk_level"].lower() == risk_filter.lower())
        matches_status = (
            status_filter == "all"
            or (status_filter == "active" and is_active)
            or (status_filter == "inactive" and not is_active)
        )

        if matches_search and matches_risk and matches_status:
            student_data.append({
                "student": s,
                "analytics": analytics,
                "is_active": is_active,
                "subject_focus_pct": subject_focus_pct,
                "interventions": interventions_by_student.get(s.id, []),
                "last_assessment": (
                    analytics["prediction_history"][-1]["date"]
                    if analytics["prediction_history"] else "Not Assessed"
                )
            })
            class_chart_names.append(s.full_name.split()[0] + " (" + s.student_id[-3:] + ")")
            class_chart_internals.append(analytics["avg_internal_pct"])
            class_chart_predicted.append(analytics["predicted_score"])

    avg_class_perf = round(total_class_score / len(students), 1) if students else 0.0
    avg_class_att = round(total_class_att / len(students), 1) if students else 0.0

    subject_chart_labels = sorted(subject_score_buckets.keys())
    subject_chart_avgs = [round(sum(subject_score_buckets[k]) / len(subject_score_buckets[k]), 1) for k in subject_chart_labels]
    dept_chart_labels = sorted(dept_score_buckets.keys())
    dept_chart_avgs = [round(sum(dept_score_buckets[k]) / len(dept_score_buckets[k]), 1) for k in dept_chart_labels]

    # Attendance records & monthly cohort trend
    recent_attendance = []
    daily_att_map = {}
    if scoped_ids:
        all_att_rows = (
            Attendance.query
            .filter(Attendance.student_id.in_(scoped_ids))
            .order_by(Attendance.date.desc(), Attendance.id.desc())
            .all()
        )
        recent_attendance = all_att_rows[:40]
        for a in all_att_rows:
            if a.date:
                key = a.date.strftime("%Y-%m")
                monthly_att_buckets[key][0] += int(a.attended_sessions or 0)
                monthly_att_buckets[key][1] += int(a.total_sessions or 0)
                if a.date == selected_att_date:
                    daily_att_map[(a.student_id, a.subject_id)] = a.status

    att_month_labels = []
    att_month_pcts = []
    monthly_att_rows = []
    for k in sorted(monthly_att_buckets.keys()):
        att_c, tot_c = monthly_att_buckets[k]
        lbl = datetime.strptime(k, "%Y-%m").strftime("%b %Y")
        pct = round((att_c / tot_c) * 100.0, 1) if tot_c > 0 else 0.0
        att_month_labels.append(lbl)
        att_month_pcts.append(pct)
        monthly_att_rows.append({"month": lbl, "attended": att_c, "total": tot_c, "pct": pct})

    # Recent marks & semester-wise academic summary
    recent_marks = []
    semester_history = defaultdict(lambda: {"count": 0, "sum_pct": 0.0, "students": set()})
    if scoped_ids:
        all_marks = (
            Mark.query
            .filter(Mark.student_id.in_(scoped_ids))
            .order_by(Mark.exam_date.desc(), Mark.id.desc())
            .all()
        )
        recent_marks = all_marks[:60]
        for m in all_marks:
            sem_name = m.student.semester.name if (m.student and m.student.semester) else "Current"
            pct = (float(m.marks_obtained) / float(m.max_marks) * 100.0) if float(m.max_marks) > 0 else 0.0
            semester_history[sem_name]["count"] += 1
            semester_history[sem_name]["sum_pct"] += pct
            semester_history[sem_name]["students"].add(m.student_id)

    semester_summary_rows = [
        {
            "semester": k,
            "assessments": v["count"],
            "students": len(v["students"]),
            "avg_pct": round(v["sum_pct"] / v["count"], 1) if v["count"] else 0.0
        }
        for k, v in sorted(semester_history.items())
    ]

    # Assignments & submissions
    faculty_assignments = (
        Assignment.query
        .filter_by(faculty_id=faculty.id)
        .order_by(Assignment.due_date.asc())
        .all()
    )
    submissions_by_asg = {}
    for asg in faculty_assignments:
        submissions_by_asg[asg.id] = AssignmentSubmission.query.filter_by(assignment_id=asg.id).all()

    # Faculty notifications
    faculty_notifications = (
        Notification.query
        .filter_by(user_id=user.id)
        .order_by(Notification.is_read.asc(), Notification.created_at.desc(), Notification.id.desc())
        .limit(40)
        .all()
    )

    return render_template(
        "faculty_dashboard.html",
        faculty=faculty,
        faculty_user=user,
        faculty_assignments_meta=assignments,
        assigned_classes=assigned_classes,
        advisor_classes=advisor_classes,
        selected_class=selected_class,
        selected_dept=selected_dept,
        selected_sem=selected_sem,
        selected_subject=selected_subject,
        selected_att_date=att_date_str,
        all_departments=all_departments,
        all_semesters=all_semesters,
        assigned_subjects=usable_subjects,
        all_assigned_students=all_assigned_students,
        student_data=student_data,
        low_attendance_students=low_attendance_students,
        at_risk_students=at_risk_students,
        total_students=len(students),
        total_subjects=len(assigned_subjects),
        avg_class_perf=avg_class_perf,
        avg_class_att=avg_class_att,
        low_attendance_count=len(low_attendance_students),
        at_risk_count=len(at_risk_students),
        risk_counts=risk_counts,
        faculty_assignments=faculty_assignments,
        submissions_by_asg=submissions_by_asg,
        recent_attendance=recent_attendance,
        daily_att_map=daily_att_map,
        monthly_att_rows=monthly_att_rows,
        recent_marks=recent_marks,
        semester_summary_rows=semester_summary_rows,
        all_interventions=all_interventions[:30],
        faculty_notifications=faculty_notifications,
        search_query=search_query,
        risk_filter=risk_filter,
        status_filter=status_filter,
        class_chart_names=class_chart_names,
        class_chart_internals=class_chart_internals,
        class_chart_predicted=class_chart_predicted,
        subject_chart_labels=subject_chart_labels,
        subject_chart_avgs=subject_chart_avgs,
        dept_chart_labels=dept_chart_labels,
        dept_chart_avgs=dept_chart_avgs,
        att_month_labels=att_month_labels,
        att_month_pcts=att_month_pcts
    )


# ---------------------------------------------------------------------------
# 2 & 3. Student Management (Add, Edit, Delete, Toggle Active/Inactive)
# ---------------------------------------------------------------------------
@faculty_bp.route("/students/add", methods=["POST"])
@login_required
@role_required("faculty")
def add_student():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    if not faculty:
        flash("Faculty profile not found.", "danger")
        return redirect(url_for("faculty.dashboard"))

    try:
        student, parent_linked = create_student_record(request.form, user, faculty=faculty)
        parent_note = " Parent account linked." if parent_linked else ""
        flash(f"Student '{student.full_name}' ({student.student_id}) added successfully!{parent_note}", "success")
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
        return _redirect_section("add-student")
    except Exception:
        db.session.rollback()
        flash("Could not save student record. Please verify all inputs and try again.", "danger")
        return _redirect_section("add-student")
    return _redirect_section("students-roster")


@faculty_bp.route("/students/<int:student_id>/json", methods=["GET"])
@login_required
@role_required("faculty")
def get_student_json(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        return jsonify({"success": False, "error": "Unauthorized"}), 403
    return jsonify({"success": True, "student": student.to_dict()})


@faculty_bp.route("/students/<int:student_id>/edit", methods=["POST"])
@login_required
@role_required("faculty")
def edit_student(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized: you can only edit students assigned to you.", "danger")
        return _redirect_section("students-roster")

    try:
        updated = update_student_record(student, request.form, user)
        flash(f"Updated information for '{updated.full_name}' ({updated.student_id}).", "success")
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    except Exception:
        db.session.rollback()
        flash("Failed to update student record.", "danger")
    return _redirect_section("students-roster")


@faculty_bp.route("/students/<int:student_id>/toggle-status", methods=["POST"])
@login_required
@role_required("faculty")
def toggle_student_status(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized: you can only manage students assigned to you.", "danger")
        return _redirect_section("students-roster")

    stu_user = db.session.get(User, student.user_id)
    if not stu_user:
        flash("Student login account not found.", "danger")
        return _redirect_section("students-roster")

    stu_user.is_active = not stu_user.is_active
    status_word = "activated" if stu_user.is_active else "deactivated"
    log_activity("TOGGLE_STUDENT_STATUS", f"{student.student_id} {status_word}", user)
    db.session.commit()
    flash(f"Account for '{student.full_name}' ({student.student_id}) has been {status_word}.", "info")
    return _redirect_section("students-roster")


@faculty_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
@role_required("faculty")
def delete_student(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized: you can only delete students assigned to you.", "danger")
        return _redirect_section("students-roster")

    try:
        name = student.full_name
        delete_student_record(student, user)
        flash(f"Student '{name}' removed successfully.", "info")
    except Exception:
        db.session.rollback()
        flash("Failed to delete student record.", "danger")
    return _redirect_section("students-roster")


# ---------------------------------------------------------------------------
# 4. Bulk Student Import (Excel .xlsx & CSV)
# ---------------------------------------------------------------------------
@faculty_bp.route("/students/import/template", methods=["GET"])
@login_required
@role_required("faculty")
def download_import_template():
    fmt = request.args.get("format", "xlsx").lower()
    if fmt not in ("xlsx", "csv"):
        fmt = "xlsx"
    buf, filename, mimetype = generate_import_template(fmt)
    return send_file(buf, as_attachment=True, download_name=filename, mimetype=mimetype)


@faculty_bp.route("/students/import/preview", methods=["POST"])
@login_required
@role_required("faculty")
def bulk_import_preview():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"success": False, "error": "Please select an Excel (.xlsx) or CSV (.csv) file."}), 400
    try:
        raw_bytes = f.read()
        if len(raw_bytes) > 5 * 1024 * 1024:
            return jsonify({"success": False, "error": "File size exceeds 5 MB limit."}), 400
        result = parse_and_preview_upload(f.filename, raw_bytes)
        return jsonify({"success": True, **result})
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception:
        return jsonify({"success": False, "error": "Failed to parse uploaded file."}), 500


@faculty_bp.route("/students/import/commit", methods=["POST"])
@login_required
@role_required("faculty")
def bulk_import_commit():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    payload = request.get_json(silent=True) or {}
    rows = payload.get("rows", [])
    if not isinstance(rows, list) or not rows:
        return jsonify({"success": False, "error": "No student rows provided to import."}), 400

    result = commit_bulk_import(rows, user, faculty=faculty)
    return jsonify({"success": True, **result})


# ---------------------------------------------------------------------------
# 5. Attendance Management (Daily Single/Bulk, Edit, Report Export)
# ---------------------------------------------------------------------------
@faculty_bp.route("/update-attendance", methods=["POST"])
@login_required
@role_required("faculty")
def update_attendance():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()

    try:
        student_id = int(request.form.get("student_id"))
        subject_id = int(request.form.get("subject_id"))
    except (TypeError, ValueError):
        flash("Please select a valid student and subject.", "danger")
        return _redirect_section("attendance")

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return _redirect_section("attendance")

    att_date_str = request.form.get("att_date") or date.today().strftime("%Y-%m-%d")
    try:
        att_date = datetime.strptime(att_date_str, "%Y-%m-%d").date()
    except ValueError:
        att_date = date.today()

    status = request.form.get("status", "Present")
    if status not in ("Present", "Absent", "Late", "Excused"):
        status = "Present"

    existing = Attendance.query.filter_by(student_id=stu.id, subject_id=subject_id, date=att_date).first()
    if existing:
        existing.status = status
        existing.attended_sessions = 1 if status in ("Present", "Late") else 0
        existing.recorded_by = faculty.id
    else:
        db.session.add(Attendance(
            student_id=stu.id,
            subject_id=subject_id,
            date=att_date,
            status=status,
            total_sessions=1,
            attended_sessions=1 if status in ("Present", "Late") else 0,
            recorded_by=faculty.id
        ))
    db.session.commit()

    analytics = build_student_analytics(stu, persist_prediction=True)
    if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
        msg = f"Overall attendance is {analytics['attendance_pct']}%, below the 75% institutional requirement."
        create_notification_safe(stu.user_id, "Low Attendance Warning", msg, "Attendance")
        _notify_linked_parents(stu, f"Low Attendance Alert: {stu.full_name}", msg, "Attendance")

    log_activity("LOG_ATTENDANCE", f"{stu.student_id}: marked {status} on {att_date}", user)
    db.session.commit()
    flash(f"Attendance logged ({status}) for {stu.full_name} on {att_date}.", "success")
    return _redirect_section("attendance")


@faculty_bp.route("/attendance/bulk", methods=["POST"])
@login_required
@role_required("faculty")
def bulk_attendance():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()

    try:
        subject_id = int(request.form.get("subject_id"))
    except (TypeError, ValueError):
        flash("Please select a valid subject.", "danger")
        return _redirect_section("attendance")

    att_date_str = request.form.get("att_date") or date.today().strftime("%Y-%m-%d")
    try:
        att_date = datetime.strptime(att_date_str, "%Y-%m-%d").date()
    except ValueError:
        att_date = date.today()

    updated_count = 0
    touched_students = []
    for key, status in request.form.items():
        if not key.startswith("status_"):
            continue
        try:
            stu_id = int(key.replace("status_", ""))
        except ValueError:
            continue
        if status not in ("Present", "Absent", "Late", "Excused"):
            continue
        stu = db.session.get(Student, stu_id)
        if not stu or not _faculty_can_access_student(faculty, stu):
            continue

        existing = Attendance.query.filter_by(student_id=stu.id, subject_id=subject_id, date=att_date).first()
        if existing:
            existing.status = status
            existing.attended_sessions = 1 if status in ("Present", "Late") else 0
            existing.recorded_by = faculty.id
        else:
            db.session.add(Attendance(
                student_id=stu.id,
                subject_id=subject_id,
                date=att_date,
                status=status,
                total_sessions=1,
                attended_sessions=1 if status in ("Present", "Late") else 0,
                recorded_by=faculty.id
            ))
        touched_students.append(stu)
        updated_count += 1

    db.session.commit()

    # Re-evaluate ML risk & send low-attendance alerts
    for stu in touched_students:
        analytics = build_student_analytics(stu, persist_prediction=True)
        if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
            msg = f"Overall attendance is {analytics['attendance_pct']}%, below the 75% institutional requirement."
            create_notification_safe(stu.user_id, "Low Attendance Warning", msg, "Attendance")
            _notify_linked_parents(stu, f"Low Attendance Alert: {stu.full_name}", msg, "Attendance")

    log_activity("BULK_ATTENDANCE", f"Updated {updated_count} record(s) for {att_date}", user)
    db.session.commit()
    flash(f"Daily attendance saved for {updated_count} student(s) on {att_date}. ML predictions refreshed.", "success")
    return _redirect_section("attendance")


@faculty_bp.route("/attendance/<int:att_id>/edit", methods=["POST"])
@login_required
@role_required("faculty")
def edit_attendance(att_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    att = Attendance.query.get_or_404(att_id)
    stu = db.session.get(Student, att.student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized to update this attendance record.", "danger")
        return _redirect_section("attendance")

    status = request.form.get("status", att.status)
    if status not in ("Present", "Absent", "Late", "Excused"):
        flash("Invalid attendance status.", "danger")
        return _redirect_section("attendance")

    att.status = status
    att.attended_sessions = 1 if status in ("Present", "Late") else 0
    att.recorded_by = faculty.id
    db.session.commit()
    build_student_analytics(stu, persist_prediction=True)
    log_activity("EDIT_ATTENDANCE", f"{stu.student_id}: updated #{att.id} -> {status}", user)
    db.session.commit()
    flash(f"Attendance record updated to {status} for {stu.full_name}.", "success")
    return _redirect_section("attendance")


@faculty_bp.route("/reports/attendance", methods=["GET"])
@login_required
@role_required("faculty")
def export_attendance_report():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    fmt = request.args.get("format", "xlsx").lower()
    if fmt not in ("xlsx", "csv"):
        fmt = "xlsx"

    students = _scoped_students_query(faculty).order_by(Student.full_name.asc()).all()
    items = [{"student": s, "analytics": build_student_analytics(s, persist_prediction=False)} for s in students]
    stu_ids = [s.id for s in students]
    att_rows = Attendance.query.filter(Attendance.student_id.in_(stu_ids)).order_by(Attendance.date.desc()).all() if stu_ids else []
    buf, filename, mimetype = generate_attendance_report(items, att_rows, fmt=fmt)
    log_activity("EXPORT_ATTENDANCE_REPORT", f"Exported attendance report ({fmt})", user)
    db.session.commit()
    return send_file(buf, as_attachment=True, download_name=filename, mimetype=mimetype)


# ---------------------------------------------------------------------------
# 6. Marks & Assessments (Add, Edit, Delete)
# ---------------------------------------------------------------------------
@faculty_bp.route("/add-marks", methods=["POST"])
@login_required
@role_required("faculty")
def add_marks():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()

    try:
        student_id = int(request.form.get("student_id"))
        subject_id = int(request.form.get("subject_id"))
        marks_obtained = float(request.form.get("marks_obtained"))
        max_marks = float(request.form.get("max_marks", 100))
    except (TypeError, ValueError):
        flash("Invalid numeric values entered for marks.", "danger")
        return _redirect_section("marks")

    if max_marks <= 0 or marks_obtained < 0 or marks_obtained > max_marks:
        flash(f"Marks must be between 0 and max marks ({max_marks}).", "danger")
        return _redirect_section("marks")

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return _redirect_section("marks")

    exam_type = request.form.get("exam_type", "Internal 1").strip()
    remarks = request.form.get("remarks", "").strip()[:255]
    exam_date_str = request.form.get("exam_date")
    try:
        exam_dt = datetime.strptime(exam_date_str, "%Y-%m-%d").date() if exam_date_str else date.today()
    except ValueError:
        exam_dt = date.today()

    db.session.add(Mark(
        student_id=stu.id,
        subject_id=subject_id,
        exam_type=exam_type,
        marks_obtained=marks_obtained,
        max_marks=max_marks,
        exam_date=exam_dt,
        recorded_by=faculty.id,
        remarks=remarks
    ))
    db.session.commit()

    build_student_analytics(stu, persist_prediction=True)
    pct = round((marks_obtained / max_marks) * 100, 1)
    if pct < 55.0:
        msg = f"Recent {exam_type} score is {marks_obtained}/{max_marks} ({pct}%). Consider attending doubt-clearing sessions."
        create_notification_safe(stu.user_id, "Declining Exam Performance", msg, "Marks")
        _notify_linked_parents(stu, f"Exam Alert: {stu.full_name}", msg, "Marks")

    log_activity("ADD_MARKS", f"{stu.student_id}: {marks_obtained}/{max_marks} ({exam_type})", user)
    db.session.commit()
    flash("Academic mark recorded and Prediction History updated.", "success")
    return _redirect_section("marks")


@faculty_bp.route("/marks/<int:mark_id>/edit", methods=["POST"])
@login_required
@role_required("faculty")
def edit_mark(mark_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    mark = Mark.query.get_or_404(mark_id)
    stu = db.session.get(Student, mark.student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: cannot edit marks for this student.", "danger")
        return _redirect_section("marks")

    try:
        marks_obtained = float(request.form.get("marks_obtained"))
        max_marks = float(request.form.get("max_marks"))
    except (TypeError, ValueError):
        flash("Invalid marks values.", "danger")
        return _redirect_section("marks")

    if max_marks <= 0 or marks_obtained < 0 or marks_obtained > max_marks:
        flash(f"Marks must be between 0 and {max_marks}.", "danger")
        return _redirect_section("marks")

    mark.marks_obtained = marks_obtained
    mark.max_marks = max_marks
    mark.exam_type = request.form.get("exam_type", mark.exam_type).strip()
    mark.remarks = request.form.get("remarks", "").strip()[:255]
    db.session.commit()

    build_student_analytics(stu, persist_prediction=True)
    log_activity("EDIT_MARKS", f"{stu.student_id}: updated mark #{mark.id} -> {marks_obtained}/{max_marks}", user)
    db.session.commit()
    flash(f"Updated marks for {stu.full_name} and recalculated ML trajectory.", "success")
    return _redirect_section("marks")


@faculty_bp.route("/marks/<int:mark_id>/delete", methods=["POST"])
@login_required
@role_required("faculty")
def delete_mark(mark_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    mark = Mark.query.get_or_404(mark_id)
    stu = db.session.get(Student, mark.student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: cannot delete marks for this student.", "danger")
        return _redirect_section("marks")

    db.session.delete(mark)
    db.session.commit()
    build_student_analytics(stu, persist_prediction=True)
    log_activity("DELETE_MARKS", f"{stu.student_id}: deleted mark #{mark_id}", user)
    db.session.commit()
    flash("Mark entry deleted.", "info")
    return _redirect_section("marks")


# ---------------------------------------------------------------------------
# 8. Assignments & Grading
# ---------------------------------------------------------------------------
@faculty_bp.route("/add-assignment", methods=["POST"])
@login_required
@role_required("faculty")
def add_assignment():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()

    try:
        subject_id = int(request.form.get("subject_id"))
        max_marks = max(1.0, float(request.form.get("max_marks", 100)))
    except (TypeError, ValueError):
        flash("Invalid assignment parameters.", "danger")
        return _redirect_section("assignments")

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    due_date_str = request.form.get("due_date")
    class_grade = request.form.get("class_grade", "").strip()

    if not title or not class_grade:
        flash("Assignment title and target class are required.", "danger")
        return _redirect_section("assignments")

    try:
        due_date = datetime.strptime(due_date_str, "%Y-%m-%d") if due_date_str else datetime.now()
    except ValueError:
        due_date = datetime.now()

    db.session.add(Assignment(
        subject_id=subject_id,
        faculty_id=faculty.id,
        title=title[:200],
        description=description,
        max_marks=max_marks,
        due_date=due_date,
        class_grade=class_grade
    ))

    students = Student.query.filter_by(class_grade=class_grade).all()
    for s in students:
        create_notification_safe(
            s.user_id,
            f"New Assignment: {title}",
            f"Due on {due_date.strftime('%b %d, %Y')}. Max Marks: {max_marks}.",
            "Assignment",
            dedupe_hours=1
        )

    log_activity("POST_ASSIGNMENT", f"Posted '{title}' for {class_grade}", user)
    db.session.commit()
    flash(f"Assignment published and sent to {len(students)} student(s).", "success")
    return _redirect_section("assignments")


@faculty_bp.route("/assignments/<int:asg_id>/grade", methods=["POST"])
@login_required
@role_required("faculty")
def grade_assignment(asg_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    asg = Assignment.query.get_or_404(asg_id)
    if asg.faculty_id != faculty.id:
        flash("Unauthorized: you can only grade your own assignments.", "danger")
        return _redirect_section("assignments")

    try:
        student_id = int(request.form.get("student_id"))
        marks_obtained = float(request.form.get("marks_obtained"))
    except (TypeError, ValueError):
        flash("Invalid grading values.", "danger")
        return _redirect_section("assignments")

    max_m = float(asg.max_marks or 100)
    if marks_obtained < 0 or marks_obtained > max_m:
        flash(f"Score must be between 0 and {max_m}.", "danger")
        return _redirect_section("assignments")

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized student.", "danger")
        return _redirect_section("assignments")

    feedback_txt = request.form.get("feedback", "").strip()
    sub = AssignmentSubmission.query.filter_by(assignment_id=asg.id, student_id=stu.id).first()
    if sub:
        sub.marks_obtained = marks_obtained
        sub.is_completed = True
        sub.feedback = feedback_txt
    else:
        db.session.add(AssignmentSubmission(
            assignment_id=asg.id,
            student_id=stu.id,
            submission_text="Recorded by faculty",
            marks_obtained=marks_obtained,
            is_completed=True,
            feedback=feedback_txt
        ))
    log_activity("GRADE_ASSIGNMENT", f"{stu.student_id}: {asg.title[:30]} -> {marks_obtained}/{max_m}", user)
    db.session.commit()
    build_student_analytics(stu, persist_prediction=True)
    flash(f"Assignment grade saved for {stu.full_name}.", "success")
    return _redirect_section("assignments")


# ---------------------------------------------------------------------------
# Feedback, Student Profile & Reports (PDF & Excel)
# ---------------------------------------------------------------------------
@faculty_bp.route("/feedback", methods=["POST"])
@login_required
@role_required("faculty")
def give_feedback():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()

    try:
        student_id = int(request.form.get("student_id"))
    except (TypeError, ValueError):
        flash("Please select a valid student.", "danger")
        return redirect(request.referrer or url_for("faculty.dashboard"))

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return redirect(url_for("faculty.dashboard"))

    feedback_text = request.form.get("feedback_text", "").strip()
    if not feedback_text:
        flash("Feedback notes cannot be empty.", "warning")
        return redirect(request.referrer or url_for("faculty.dashboard"))

    category = request.form.get("category", "Academic Progress")
    db.session.add(FacultyFeedback(student_id=stu.id, faculty_id=faculty.id, feedback_text=feedback_text, category=category))

    msg = f"{faculty.full_name} ({category}): '{feedback_text}'"
    create_notification_safe(stu.user_id, "New Faculty Feedback", msg, "Feedback", dedupe_hours=0)
    _notify_linked_parents(stu, f"Faculty Note for {stu.full_name}", msg, "Feedback")

    log_activity("FACULTY_FEEDBACK", f"Shared feedback with {stu.student_id}", user)
    db.session.commit()
    flash(f"Personalized feedback shared with {stu.full_name} and linked parents.", "success")
    return redirect(request.referrer or url_for("faculty.dashboard"))


@faculty_bp.route("/student-profile/<int:student_id>")
@login_required
@role_required("faculty")
def student_profile(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        return "<div style='padding:1.5rem;color:#DC2626;'>Unauthorized to view this student profile.</div>", 403

    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    attendance_list = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date.desc()).limit(15).all()
    activities = Activity.query.filter_by(student_id=student.id).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()
    interventions_list = RiskIntervention.query.filter_by(student_id=student.id).order_by(RiskIntervention.created_at.desc()).all()
    is_modal = request.args.get("modal") == "1"

    return render_template(
        "student_profile_fragment.html" if is_modal else "student_profile_modal.html",
        student=student,
        analytics=analytics,
        marks_list=marks_list,
        attendance_list=attendance_list,
        activities=activities,
        feedback_list=feedback_list,
        interventions_list=interventions_list,
        parent=student.primary_parent(),
        is_modal=is_modal
    )


@faculty_bp.route("/download-report/<int:student_id>")
@login_required
@role_required("faculty")
def download_student_report(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized to download reports for this student.", "danger")
        return redirect(url_for("faculty.dashboard"))

    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()
    interventions_list = RiskIntervention.query.filter_by(student_id=student.id).order_by(RiskIntervention.created_at.desc()).all()

    from routes.report_generator import generate_student_pdf_report
    pdf_buffer = generate_student_pdf_report(student, analytics, marks_list, feedback_list, interventions_list=interventions_list)

    log_activity("FACULTY_DOWNLOAD_REPORT", f"Downloaded PDF report for {student.student_id}", user)
    db.session.commit()
    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"EduPredict_Report_{student.student_id}.pdf",
        mimetype="application/pdf"
    )


@faculty_bp.route("/download-report-excel/<int:student_id>")
@login_required
@role_required("faculty")
def download_student_excel(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized to download reports for this student.", "danger")
        return redirect(url_for("faculty.dashboard"))

    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    att_list = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date.desc()).all()
    interventions_list = RiskIntervention.query.filter_by(student_id=student.id).order_by(RiskIntervention.created_at.desc()).all()

    xlsx_buf = generate_student_excel_report(student, analytics, marks_list, att_list, interventions_list)
    log_activity("FACULTY_DOWNLOAD_EXCEL", f"Downloaded Excel report for {student.student_id}", user)
    db.session.commit()
    return send_file(
        xlsx_buf,
        as_attachment=True,
        download_name=f"EduPredict_Report_{student.student_id}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@faculty_bp.route("/reports/cohort-excel")
@login_required
@role_required("faculty")
def download_cohort_excel():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    students = _scoped_students_query(faculty).order_by(Student.full_name.asc()).all()
    items = [{"student": s, "analytics": build_student_analytics(s, persist_prediction=False)} for s in students]
    stu_ids = [s.id for s in students]
    interventions = (
        RiskIntervention.query
        .filter(RiskIntervention.student_id.in_(stu_ids))
        .order_by(RiskIntervention.created_at.desc())
        .all()
    ) if stu_ids else []

    xlsx_buf = generate_cohort_excel_report(items, interventions)
    log_activity("EXPORT_COHORT_EXCEL", f"Exported cohort report ({len(students)} students)", user)
    db.session.commit()
    return send_file(
        xlsx_buf,
        as_attachment=True,
        download_name="EduPredict_Cohort_Academic_Report.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ---------------------------------------------------------------------------
# 11. Faculty Profile & Settings
# ---------------------------------------------------------------------------
@faculty_bp.route("/profile/update", methods=["POST"])
@login_required
@role_required("faculty")
def update_profile():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    if not faculty:
        flash("Faculty profile not found.", "danger")
        return _redirect_section("settings")

    full_name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    if full_name:
        faculty.full_name = full_name
        user.full_name = full_name
    faculty.phone = phone or None

    # Optional password update
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")
    if current_pw or new_pw or confirm_pw:
        if not check_password_hash(user.password_hash, current_pw):
            flash("Current password is incorrect.", "danger")
            return _redirect_section("settings")
        if len(new_pw) < 8:
            flash("New password must be at least 8 characters long.", "danger")
            return _redirect_section("settings")
        if new_pw != confirm_pw:
            flash("New passwords do not match.", "danger")
            return _redirect_section("settings")
        user.password_hash = generate_password_hash(new_pw)
        flash("Profile and password updated successfully.", "success")
    else:
        flash("Profile settings updated successfully.", "success")

    log_activity("UPDATE_FACULTY_PROFILE", f"Updated profile for {faculty.faculty_id}", user)
    db.session.commit()
    return _redirect_section("settings")
