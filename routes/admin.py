"""
Administrator Console Routes & Management
Includes:
- Department-wise & institutional performance analytics
- User management, role updates & account activation
- System Activity Logs & real System Health Monitoring
- ML Model Health & live retraining (with cache reload)
- Announcements & PDF report access
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify
from models import (
    db, User, Student, Parent, Faculty, Department, Semester, Subject,
    FacultySubject, ParentStudent, Mark, Attendance, Activity, FacultyFeedback, Notification, ActivityLog
)
from routes.helpers import login_required, role_required, get_current_user
from ml.train_model import train_and_save_models
from ml.predict import reload_models
from services.insights import get_admin_analytics, build_student_analytics
from services.audit import log_activity, create_notification_safe
from services.students import delete_student_record, update_student_record

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    total_users = User.query.count()
    total_students = Student.query.count()
    total_faculty = Faculty.query.count()
    total_parents = Parent.query.count()
    total_departments = Department.query.count()
    total_subjects = Subject.query.count()

    users = User.query.order_by(User.created_at.desc()).all()
    departments = Department.query.all()
    semesters = Semester.query.all()
    subjects = Subject.query.all()
    faculty_list = Faculty.query.all()
    student_list = Student.query.all()
    parent_list = Parent.query.all()
    faculty_assignments = FacultySubject.query.all()
    parent_links = ParentStudent.query.all()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(25).all()

    admin_analytics = get_admin_analytics()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_students=total_students,
        total_faculty=total_faculty,
        total_parents=total_parents,
        total_departments=total_departments,
        total_subjects=total_subjects,
        users=users,
        departments=departments,
        semesters=semesters,
        subjects=subjects,
        faculty_list=faculty_list,
        student_list=student_list,
        parent_list=parent_list,
        faculty_assignments=faculty_assignments,
        parent_links=parent_links,
        recent_logs=recent_logs,
        ml_meta=admin_analytics["ml_meta"],
        overall=admin_analytics["overall"],
        dept_stats=admin_analytics["dept_stats"],
        health=admin_analytics["health"]
    )


@admin_bp.route("/toggle-user/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user(user_id):
    current = get_current_user()
    user = User.query.get_or_404(user_id)
    if user.username == "admin":
        flash("Root administrator cannot be deactivated.", "danger")
        return redirect(url_for("admin.dashboard"))
    user.is_active = not user.is_active
    status_str = "activated" if user.is_active else "deactivated"
    log_activity("TOGGLE_USER", f"{user.username} {status_str}", current)
    db.session.commit()
    flash(f"User account '{user.username}' has been {status_str}.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/change-role/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def change_role(user_id):
    current = get_current_user()
    user = User.query.get_or_404(user_id)
    if user.username == "admin":
        flash("Root administrator role cannot be altered.", "danger")
        return redirect(url_for("admin.dashboard"))

    new_role = request.form.get("role", "").lower().strip()
    if new_role not in ("student", "parent", "faculty", "admin"):
        flash("Invalid role selected.", "danger")
        return redirect(url_for("admin.dashboard"))

    old_role = user.role
    user.role = new_role
    log_activity("CHANGE_ROLE", f"{user.username}: {old_role} -> {new_role}", current)
    db.session.commit()
    flash(f"Updated role for '{user.username}' from {old_role} to {new_role}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/add-department", methods=["POST"])
@login_required
@role_required("admin")
def add_department():
    current = get_current_user()
    code = request.form.get("code", "").strip().upper()
    name = request.form.get("name", "").strip()
    if code and name:
        if Department.query.filter_by(code=code).first():
            flash(f"Department code '{code}' already exists.", "danger")
        else:
            db.session.add(Department(code=code, name=name))
            log_activity("ADD_DEPARTMENT", f"{code} - {name}", current)
            db.session.commit()
            flash(f"Department '{name}' added successfully.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/add-subject", methods=["POST"])
@login_required
@role_required("admin")
def add_subject():
    current = get_current_user()
    code = request.form.get("code", "").strip().upper()
    name = request.form.get("name", "").strip()
    dept_id = request.form.get("department_id")
    sem_id = request.form.get("semester_id")
    try:
        credits = max(1, min(10, int(request.form.get("credits", 3))))
    except ValueError:
        credits = 3

    if code and name and dept_id and sem_id:
        if Subject.query.filter_by(code=code).first():
            flash(f"Subject code '{code}' already exists.", "danger")
        else:
            db.session.add(Subject(code=code, name=name, department_id=int(dept_id), semester_id=int(sem_id), credits=credits))
            log_activity("ADD_SUBJECT", f"{code} - {name}", current)
            db.session.commit()
            flash(f"Subject '{name}' added successfully.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/assign-faculty", methods=["POST"])
@login_required
@role_required("admin")
def assign_faculty():
    current = get_current_user()
    faculty_id = request.form.get("faculty_id")
    subject_id = request.form.get("subject_id")
    semester_id = request.form.get("semester_id")
    class_grade = request.form.get("class_grade", "").strip()
    academic_year = request.form.get("academic_year", "2026-2027").strip()
    is_class_advisor = request.form.get("is_class_advisor") in ("1", "true", "on", "yes")

    if faculty_id and subject_id and class_grade:
        existing = FacultySubject.query.filter_by(
            faculty_id=int(faculty_id),
            subject_id=int(subject_id),
            class_grade=class_grade,
            academic_year=academic_year
        ).first()
        sem_int = int(semester_id) if (semester_id and str(semester_id).isdigit()) else None
        if not existing:
            db.session.add(FacultySubject(
                faculty_id=int(faculty_id),
                subject_id=int(subject_id),
                semester_id=sem_int,
                class_grade=class_grade,
                academic_year=academic_year,
                is_class_advisor=is_class_advisor
            ))
            adv_note = " [Class Advisor]" if is_class_advisor else ""
            log_activity("ASSIGN_FACULTY", f"Faculty #{faculty_id} -> Subject #{subject_id} ({class_grade}){adv_note}", current)
            db.session.commit()
            flash("Faculty assignment established successfully.", "success")
        else:
            existing.semester_id = sem_int or existing.semester_id
            existing.is_class_advisor = is_class_advisor
            log_activity("UPDATE_FACULTY_ASSIGN", f"Faculty #{faculty_id} -> {class_grade} advisor={is_class_advisor}", current)
            db.session.commit()
            flash("Existing faculty assignment updated.", "info")
    return redirect(url_for("admin.dashboard") + "#faculty-assign")


@admin_bp.route("/link-parent", methods=["POST"])
@login_required
@role_required("admin")
def link_parent():
    current = get_current_user()
    parent_id = request.form.get("parent_id")
    student_id = request.form.get("student_id")
    relationship = request.form.get("relationship", "Parent/Guardian").strip()

    if parent_id and student_id:
        link = ParentStudent.query.filter_by(parent_id=int(parent_id), student_id=int(student_id)).first()
        if not link:
            db.session.add(ParentStudent(
                parent_id=int(parent_id),
                student_id=int(student_id),
                relationship_type=relationship,
                is_verified=True
            ))
            log_activity("LINK_PARENT", f"Parent #{parent_id} <-> Student #{student_id}", current)
            db.session.commit()
            flash("Parent-Student verified link established.", "success")
        else:
            flash("Parent and Student are already linked.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/retrain-model", methods=["POST"])
@login_required
@role_required("admin")
def retrain_model():
    """Triggers ML model retraining and refreshes in-memory model cache."""
    current = get_current_user()
    try:
        meta = train_and_save_models()
        reload_models()
        log_activity("RETRAIN_ML", f"Retrained {meta['version']} (R2={meta['metrics']['regression']['r2_score']})", current)
        db.session.commit()
        flash(f"ML models retrained successfully! R²: {meta['metrics']['regression']['r2_score']}, MAE: {meta['metrics']['regression']['mae']}%", "success")
    except Exception as e:
        flash(f"Re-training failed: {str(e)}", "danger")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/broadcast-announcement", methods=["POST"])
@login_required
@role_required("admin")
def broadcast_announcement():
    current = get_current_user()
    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()
    target_role = request.form.get("target_role", "all")

    if title and message:
        if target_role == "all":
            users = User.query.filter_by(is_active=True).all()
        else:
            users = User.query.filter_by(role=target_role, is_active=True).all()

        for u in users:
            create_notification_safe(u.id, title, message, "Announcement", dedupe_hours=1)
        log_activity("BROADCAST", f"Sent '{title[:50]}' to {len(users)} ({target_role})", current)
        db.session.commit()
        flash(f"Announcement sent to {len(users)} active user(s).", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_student(student_id):
    current = get_current_user()
    student = Student.query.get_or_404(student_id)
    name = student.full_name
    delete_student_record(student, current)
    flash(f"Student '{name}' removed from the system.", "info")
    return redirect(url_for("admin.dashboard") + "#students-management")


@admin_bp.route("/students/<int:student_id>/profile")
@login_required
@role_required("admin")
def student_profile(student_id):
    student = Student.query.get_or_404(student_id)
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


@admin_bp.route("/download-report/<int:student_id>")
@login_required
@role_required("admin")
def download_student_report(student_id):
    current = get_current_user()
    student = Student.query.get_or_404(student_id)
    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()

    from routes.report_generator import generate_student_pdf_report
    pdf_buffer = generate_student_pdf_report(student, analytics, marks_list, feedback_list)

    log_activity("ADMIN_DOWNLOAD_REPORT", f"Downloaded report for {student.student_id}", current)
    db.session.commit()

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"EduPredict_Report_{student.student_id}.pdf",
        mimetype="application/pdf"
    )
