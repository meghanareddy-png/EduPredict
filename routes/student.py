"""
Student Dashboard Routes & APIs
Includes:
- Real academic analytics, EduPredict AI Insights & Prediction History
- Study Planner CRUD & personalized auto-schedule generation
- Future Score Simulator API (clearly separated from saved ML predictions)
- Notification read tracking
- PDF report download
"""

from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify, send_file
from models import (
    db, Student, StudentSubject, Subject, Attendance, Mark, Assignment,
    AssignmentSubmission, Activity, Prediction, FacultyFeedback, Notification, StudyTask
)
from routes.helpers import login_required, role_required, get_current_user
from ml.predict import simulate_future_score
from services.insights import build_student_analytics
from services.audit import log_activity

student_bp = Blueprint("student", __name__, url_prefix="/student")


def _compute_student_analytics(student):
    """Backwards-compatible helper used across blueprints."""
    return build_student_analytics(student, persist_prediction=True)


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    if not student:
        flash("Student profile not found. Please contact administration.", "danger")
        session.clear()
        return redirect(url_for("auth.login"))

    analytics = _compute_student_analytics(student)

    # Detailed collections
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc(), Mark.id.desc()).all()
    assignments = Assignment.query.filter_by(class_grade=student.class_grade).order_by(Assignment.due_date.asc()).all()
    submissions = {s.assignment_id: s for s in AssignmentSubmission.query.filter_by(student_id=student.id).all()}
    activities = Activity.query.filter_by(student_id=student.id).order_by(Activity.event_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()
    notifications = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(12).all()
    study_tasks = StudyTask.query.filter_by(student_id=student.id).order_by(StudyTask.is_completed.asc(), StudyTask.due_date.asc(), StudyTask.id.desc()).all()

    enrolled_subjects = [es.subject for es in StudentSubject.query.filter_by(student_id=student.id).all() if es.subject]

    # Chart data: Subject-wise marks (real DB records)
    chart_subjects = [s["code"] for s in analytics["subjects_summary"]]
    chart_subject_scores = [s["avg_pct"] for s in analytics["subjects_summary"]]

    return render_template(
        "student_dashboard.html",
        student=student,
        analytics=analytics,
        marks_list=marks_list,
        assignments=assignments,
        submissions=submissions,
        activities=activities,
        feedback_list=feedback_list,
        notifications=notifications,
        study_tasks=study_tasks,
        enrolled_subjects=enrolled_subjects,
        chart_subjects=chart_subjects,
        chart_subject_scores=chart_subject_scores
    )


@student_bp.route("/simulate", methods=["POST"])
@login_required
@role_required("student")
def simulate():
    """Future Score Simulator API (hypothetical only — never overwrites DB predictions)."""
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    if not student:
        return jsonify({"success": False, "error": "Student profile not found"}), 404

    analytics = _compute_student_analytics(student)
    baseline = analytics["input_features"]

    data = request.get_json() or {}
    try:
        hypothetical = {
            "internal_examination_marks": float(data.get("internal_marks", baseline["internal_examination_marks"])),
            "attendance_percentage": float(data.get("attendance", baseline["attendance_percentage"])),
            "assignment_completion_pct": float(data.get("assignment_pct", baseline["assignment_completion_pct"])),
            "practical_examination_marks": float(data.get("practical_marks", baseline["practical_examination_marks"])),
            "study_hours_per_day": float(data.get("study_hours", baseline["study_hours_per_day"]))
        }
        result = simulate_future_score(baseline, hypothetical)
        return jsonify(result)
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@student_bp.route("/study-tasks/add", methods=["POST"])
@login_required
@role_required("student")
def add_study_task():
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("student.dashboard"))

    title = request.form.get("title", "").strip()
    if not title:
        flash("Please enter a study task title.", "warning")
        return redirect(url_for("student.dashboard") + "#study-planner")

    subject_id = request.form.get("subject_id") or None
    task_type = request.form.get("task_type", "Study")
    priority = request.form.get("priority", "Medium")
    try:
        target_hours = max(0.5, min(12.0, float(request.form.get("target_hours", 1.0))))
    except ValueError:
        target_hours = 1.0

    due_date_str = request.form.get("due_date")
    try:
        due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date() if due_date_str else date.today() + timedelta(days=2)
    except ValueError:
        due_date = date.today() + timedelta(days=2)

    task = StudyTask(
        student_id=student.id,
        subject_id=int(subject_id) if subject_id else None,
        title=title[:180],
        task_type=task_type,
        target_hours=target_hours,
        due_date=due_date,
        priority=priority
    )
    db.session.add(task)
    log_activity("ADD_STUDY_TASK", f"Added task '{title[:60]}'", user)
    db.session.commit()
    flash("Study task added to your planner.", "success")
    return redirect(url_for("student.dashboard") + "#study-planner")


@student_bp.route("/study-tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
@role_required("student")
def toggle_study_task(task_id):
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    task = StudyTask.query.filter_by(id=task_id, student_id=student.id).first_or_404()

    task.is_completed = not task.is_completed
    task.completed_at = datetime.utcnow() if task.is_completed else None
    db.session.commit()
    status_label = "completed" if task.is_completed else "reopened"
    flash(f"Study task '{task.title}' {status_label}.", "info")
    return redirect(url_for("student.dashboard") + "#study-planner")


@student_bp.route("/study-tasks/<int:task_id>/delete", methods=["POST"])
@login_required
@role_required("student")
def delete_study_task(task_id):
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    task = StudyTask.query.filter_by(id=task_id, student_id=student.id).first_or_404()

    db.session.delete(task)
    db.session.commit()
    flash("Study task removed.", "info")
    return redirect(url_for("student.dashboard") + "#study-planner")


@student_bp.route("/study-tasks/auto-generate", methods=["POST"])
@login_required
@role_required("student")
def auto_generate_study_plan():
    """Creates personalized study targets directly from weak subjects, pending assignments, and attendance."""
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    analytics = _compute_student_analytics(student)

    existing_titles = {t.title for t in StudyTask.query.filter_by(student_id=student.id, is_completed=False).all()}
    created = 0

    for sub in analytics["weak_subjects"][:3]:
        title = f"Revise core concepts in {sub['name']}"
        if title not in existing_titles:
            db.session.add(StudyTask(
                student_id=student.id,
                subject_id=sub["subject_id"],
                title=title,
                task_type="Revision",
                target_hours=2.0,
                due_date=date.today() + timedelta(days=3),
                priority="High"
            ))
            created += 1

    if analytics["pending_assignments"] > 0:
        title = f"Complete {analytics['pending_assignments']} pending coursework assignment(s)"
        if title not in existing_titles:
            db.session.add(StudyTask(
                student_id=student.id,
                title=title,
                task_type="Assignment",
                target_hours=1.5,
                due_date=date.today() + timedelta(days=2),
                priority="High"
            ))
            created += 1

    if analytics["has_attendance"] and analytics["attendance_pct"] < 75.0:
        title = "Attend all scheduled lectures this week to raise attendance"
        if title not in existing_titles:
            db.session.add(StudyTask(
                student_id=student.id,
                title=title,
                task_type="Study",
                target_hours=1.0,
                due_date=date.today() + timedelta(days=5),
                priority="High"
            ))
            created += 1

    if created == 0:
        title = "Weekly self-review & past exam paper practice"
        if title not in existing_titles:
            db.session.add(StudyTask(
                student_id=student.id,
                title=title,
                task_type="Practice",
                target_hours=1.5,
                due_date=date.today() + timedelta(days=4),
                priority="Medium"
            ))
            created += 1

    log_activity("AUTO_STUDY_PLAN", f"Generated {created} personalized task(s)", user)
    db.session.commit()
    flash(f"Generated {created} personalized study task(s) from your academic records.", "success")
    return redirect(url_for("student.dashboard") + "#study-planner")


@student_bp.route("/notifications/read-all", methods=["POST"])
@login_required
@role_required("student")
def read_all_notifications():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("student.dashboard") + "#notifications")


@student_bp.route("/download-report")
@login_required
@role_required("student")
def download_report():
    user = get_current_user()
    student = Student.query.filter_by(user_id=user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("student.dashboard"))

    analytics = _compute_student_analytics(student)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()

    from routes.report_generator import generate_student_pdf_report
    pdf_buffer = generate_student_pdf_report(student, analytics, marks_list, feedback_list)

    log_activity("DOWNLOAD_REPORT", f"Student downloaded PDF report for {student.student_id}", user)
    db.session.commit()

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"EduPredict_Report_{student.student_id}.pdf",
        mimetype="application/pdf"
    )
