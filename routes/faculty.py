"""
Faculty Dashboard Routes & Functionalities
Includes:
- Multi-dimensional filters: Department, Semester, Class, Subject, Risk Level
- Class-wise comparison & Subject-wise performance analytics
- Input validation, RBAC protection, and parent alert propagation
- Student profile inspection modal & downloadable PDF reports
"""

from datetime import datetime, date
from collections import defaultdict
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify
from models import (
    db, Faculty, FacultySubject, Subject, Department, Semester, Student,
    Attendance, Mark, Assignment, Activity,
    FacultyFeedback, Notification, ParentStudent
)
from routes.helpers import login_required, role_required, get_current_user
from services.insights import build_student_analytics
from services.audit import log_activity, create_notification_safe
from services.students import create_student_record, update_student_record, delete_student_record

faculty_bp = Blueprint("faculty", __name__, url_prefix="/faculty")


def _notify_linked_parents(student, title, message, notif_type):
    links = ParentStudent.query.filter_by(student_id=student.id, is_verified=True).all()
    for link in links:
        if link.parent and link.parent.user_id:
            create_notification_safe(link.parent.user_id, title, message, notif_type)


def _faculty_can_access_student(faculty, student):
    """Enforces that faculty only access students assigned to them or added by them."""
    if student.added_by_faculty_id and student.added_by_faculty_id == faculty.id:
        return True
    assigned_classes = {a.class_grade for a in FacultySubject.query.filter_by(faculty_id=faculty.id).all()}
    if not assigned_classes:
        return False
    return student.class_grade in assigned_classes


@faculty_bp.route("/dashboard")
@login_required
@role_required("faculty")
def dashboard():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    if not faculty:
        flash("Faculty profile not found.", "danger")
        return redirect(url_for("auth.login"))

    assignments = FacultySubject.query.filter_by(faculty_id=faculty.id).all()
    assigned_classes = sorted({a.class_grade for a in assignments})
    assigned_subjects = []
    seen_sub_ids = set()
    for a in assignments:
        if a.subject and a.subject.id not in seen_sub_ids:
            seen_sub_ids.add(a.subject.id)
            assigned_subjects.append(a.subject)

    all_departments = Department.query.order_by(Department.name.asc()).all()
    all_semesters = Semester.query.order_by(Semester.name.asc()).all()

    # Read filter params
    selected_dept = request.args.get("department_id", "all")
    selected_sem = request.args.get("semester_id", "all")
    selected_class = request.args.get("class_grade", "all")
    selected_subject = request.args.get("subject_id", "all")
    search_query = request.args.get("q", "").strip().lower()
    risk_filter = request.args.get("risk", "all")

    # Scope strictly to assigned classes or students created by this faculty
    query = Student.query
    if assigned_classes:
        query = query.filter(db.or_(Student.class_grade.in_(assigned_classes), Student.added_by_faculty_id == faculty.id))
    else:
        query = query.filter_by(added_by_faculty_id=faculty.id)
    if selected_class != "all":
        query = query.filter_by(class_grade=selected_class)
    if selected_dept != "all" and selected_dept.isdigit():
        query = query.filter_by(department_id=int(selected_dept))
    if selected_sem != "all" and selected_sem.isdigit():
        query = query.filter_by(semester_id=int(selected_sem))

    students = query.order_by(Student.full_name.asc()).all()

    student_data = []
    low_attendance_count = 0
    at_risk_count = 0
    total_class_score = 0.0
    total_class_att = 0.0

    # Chart arrays
    class_chart_names = []
    class_chart_internals = []
    class_chart_predicted = []
    subject_score_buckets = defaultdict(list)

    for s in students:
        analytics = build_student_analytics(s, persist_prediction=True)
        if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
            low_attendance_count += 1
        if analytics["risk_level"] in ("Medium", "High"):
            at_risk_count += 1
        total_class_score += analytics["predicted_score"]
        total_class_att += analytics["attendance_pct"]

        # Optional subject filter for table & KPI focus
        subject_focus_pct = None
        for ss in analytics["subjects_summary"]:
            subject_score_buckets[ss["code"]].append(ss["avg_pct"])
            if selected_subject != "all" and str(ss["subject_id"]) == str(selected_subject):
                subject_focus_pct = ss["avg_pct"]

        matches_search = (search_query in s.full_name.lower() or search_query in s.student_id.lower()) if search_query else True
        matches_risk = (risk_filter == "all" or analytics["risk_level"].lower() == risk_filter.lower())

        if matches_search and matches_risk:
            student_data.append({
                "student": s,
                "analytics": analytics,
                "subject_focus_pct": subject_focus_pct
            })
            class_chart_names.append(s.full_name.split()[0] + " (" + s.student_id[-3:] + ")")
            class_chart_internals.append(analytics["avg_internal_pct"])
            class_chart_predicted.append(analytics["predicted_score"])

    avg_class_perf = round(total_class_score / len(students), 1) if students else 0.0
    avg_class_att = round(total_class_att / len(students), 1) if students else 0.0

    subject_chart_labels = sorted(subject_score_buckets.keys())
    subject_chart_avgs = [round(sum(subject_score_buckets[k]) / len(subject_score_buckets[k]), 1) for k in subject_chart_labels]

    faculty_assignments = Assignment.query.filter_by(faculty_id=faculty.id).order_by(Assignment.due_date.asc()).all()
    if assigned_classes:
        all_assigned_students = Student.query.filter(
            db.or_(Student.class_grade.in_(assigned_classes), Student.added_by_faculty_id == faculty.id)
        ).order_by(Student.full_name.asc()).all()
    else:
        all_assigned_students = Student.query.filter_by(added_by_faculty_id=faculty.id).order_by(Student.full_name.asc()).all()

    return render_template(
        "faculty_dashboard.html",
        faculty=faculty,
        assigned_classes=assigned_classes,
        selected_class=selected_class,
        selected_dept=selected_dept,
        selected_sem=selected_sem,
        selected_subject=selected_subject,
        all_departments=all_departments,
        all_semesters=all_semesters,
        assigned_subjects=assigned_subjects,
        all_assigned_students=all_assigned_students,
        student_data=student_data,
        total_students=len(students),
        total_subjects=len(assigned_subjects),
        avg_class_perf=avg_class_perf,
        avg_class_att=avg_class_att,
        low_attendance_count=low_attendance_count,
        at_risk_count=at_risk_count,
        faculty_assignments=faculty_assignments,
        search_query=search_query,
        risk_filter=risk_filter,
        class_chart_names=class_chart_names,
        class_chart_internals=class_chart_internals,
        class_chart_predicted=class_chart_predicted,
        subject_chart_labels=subject_chart_labels,
        subject_chart_avgs=subject_chart_avgs
    )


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
        return redirect(request.referrer or url_for("faculty.dashboard"))

    if max_marks <= 0 or marks_obtained < 0 or marks_obtained > max_marks:
        flash(f"Marks must be between 0 and max marks ({max_marks}).", "danger")
        return redirect(request.referrer or url_for("faculty.dashboard"))

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return redirect(url_for("faculty.dashboard"))

    exam_type = request.form.get("exam_type", "Internal Examination").strip()
    remarks = request.form.get("remarks", "").strip()[:255]

    new_mark = Mark(
        student_id=stu.id,
        subject_id=subject_id,
        exam_type=exam_type,
        marks_obtained=marks_obtained,
        max_marks=max_marks,
        exam_date=date.today(),
        recorded_by=faculty.id,
        remarks=remarks
    )
    db.session.add(new_mark)
    db.session.commit()

    # Recalculate while PRESERVING prediction history!
    analytics = build_student_analytics(stu, persist_prediction=True)
    pct = round((marks_obtained / max_marks) * 100, 1)

    if pct < 55.0:
        msg = f"Recent {exam_type} score is {marks_obtained}/{max_marks} ({pct}%). Consider attending doubt-clearing sessions."
        create_notification_safe(stu.user_id, "Declining Exam Performance", msg, "Marks")
        _notify_linked_parents(stu, f"Exam Alert: {stu.full_name}", msg, "Marks")

    log_activity("ADD_MARKS", f"{stu.student_id}: {marks_obtained}/{max_marks} ({exam_type})", user)
    db.session.commit()
    flash("Academic mark recorded and Prediction History updated.", "success")
    return redirect(request.referrer or url_for("faculty.dashboard"))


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
        return redirect(request.referrer or url_for("faculty.dashboard"))

    stu = db.session.get(Student, student_id)
    if not stu or not _faculty_can_access_student(faculty, stu):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return redirect(url_for("faculty.dashboard"))

    status = request.form.get("status", "Present")
    if status not in ("Present", "Absent", "Late", "Excused"):
        status = "Present"

    att = Attendance(
        student_id=stu.id,
        subject_id=subject_id,
        date=date.today(),
        status=status,
        total_sessions=1,
        attended_sessions=1 if status in ("Present", "Late") else 0,
        recorded_by=faculty.id
    )
    db.session.add(att)
    db.session.commit()

    analytics = build_student_analytics(stu, persist_prediction=True)
    if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
        msg = f"Overall attendance is {analytics['attendance_pct']}%, below the 75% institutional requirement."
        create_notification_safe(stu.user_id, "Low Attendance Warning", msg, "Attendance")
        _notify_linked_parents(stu, f"Low Attendance Alert: {stu.full_name}", msg, "Attendance")

    log_activity("LOG_ATTENDANCE", f"{stu.student_id}: marked {status}", user)
    db.session.commit()
    flash(f"Attendance logged ({status}) for {stu.full_name}.", "success")
    return redirect(request.referrer or url_for("faculty.dashboard"))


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
        return redirect(request.referrer or url_for("faculty.dashboard"))

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    due_date_str = request.form.get("due_date")
    class_grade = request.form.get("class_grade", "").strip()

    if not title or not class_grade:
        flash("Assignment title and target class are required.", "danger")
        return redirect(request.referrer or url_for("faculty.dashboard"))

    try:
        due_date = datetime.strptime(due_date_str, "%Y-%m-%d") if due_date_str else datetime.now()
    except ValueError:
        due_date = datetime.now()

    asg = Assignment(
        subject_id=subject_id,
        faculty_id=faculty.id,
        title=title[:200],
        description=description,
        max_marks=max_marks,
        due_date=due_date,
        class_grade=class_grade
    )
    db.session.add(asg)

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
    return redirect(request.referrer or url_for("faculty.dashboard"))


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

    fb = FacultyFeedback(
        student_id=stu.id,
        faculty_id=faculty.id,
        feedback_text=feedback_text,
        category=category
    )
    db.session.add(fb)

    msg = f"{faculty.full_name} ({category}): '{feedback_text}'"
    create_notification_safe(stu.user_id, "New Faculty Feedback", msg, "Feedback", dedupe_hours=0)
    _notify_linked_parents(stu, f"Faculty Note for {stu.full_name}", msg, "Feedback")

    log_activity("FACULTY_FEEDBACK", f"Shared feedback with {stu.student_id}", user)
    db.session.commit()
    flash(f"Personalized feedback shared with {stu.full_name} and linked parents.", "success")
    return redirect(request.referrer or url_for("faculty.dashboard"))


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
    except Exception:
        db.session.rollback()
        flash("Could not save student record. Please verify all inputs and try again.", "danger")
    return redirect(url_for("faculty.dashboard") + "#students-roster")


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
        return redirect(url_for("faculty.dashboard"))

    try:
        updated = update_student_record(student, request.form, user)
        flash(f"Updated information for '{updated.full_name}' ({updated.student_id}).", "success")
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    except Exception:
        db.session.rollback()
        flash("Failed to update student record.", "danger")
    return redirect(request.referrer or (url_for("faculty.dashboard") + "#students-roster"))


@faculty_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
@role_required("faculty")
def delete_student(student_id):
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized: you can only delete students assigned to you.", "danger")
        return redirect(url_for("faculty.dashboard"))

    try:
        name = student.full_name
        delete_student_record(student, user)
        flash(f"Student '{name}' removed successfully.", "info")
    except Exception:
        db.session.rollback()
        flash("Failed to delete student record.", "danger")
    return redirect(url_for("faculty.dashboard") + "#students-roster")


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
    is_modal = request.args.get("modal") == "1"

    return render_template(
        "student_profile_fragment.html" if is_modal else "student_profile_modal.html",
        student=student,
        analytics=analytics,
        marks_list=marks_list,
        attendance_list=attendance_list,
        activities=activities,
        feedback_list=feedback_list,
        parent=student.primary_parent(),
        is_modal=is_modal
    )


@faculty_bp.route("/download-report/<int:student_id>")
@login_required
@role_required("faculty")
def download_student_report(student_id):
    """Allows faculty to download PDF reports for students in their assigned classes."""
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    student = db.session.get(Student, student_id)
    if not student or not _faculty_can_access_student(faculty, student):
        flash("Unauthorized to download reports for this student.", "danger")
        return redirect(url_for("faculty.dashboard"))

    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()

    from routes.report_generator import generate_student_pdf_report
    pdf_buffer = generate_student_pdf_report(student, analytics, marks_list, feedback_list)

    log_activity("FACULTY_DOWNLOAD_REPORT", f"Downloaded report for {student.student_id}", user)
    db.session.commit()

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"EduPredict_Report_{student.student_id}.pdf",
        mimetype="application/pdf"
    )
