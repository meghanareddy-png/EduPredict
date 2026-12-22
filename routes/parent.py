"""
Parent Dashboard Routes & APIs
Strictly enforces verified parent-child linkage so parents can only access their own children.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from models import (
    db, Parent, ParentStudent, Student, Mark, Assignment,
    AssignmentSubmission, FacultyFeedback, Notification
)
from routes.helpers import login_required, role_required, get_current_user
from services.insights import build_student_analytics
from services.audit import log_activity

parent_bp = Blueprint("parent", __name__, url_prefix="/parent")


@parent_bp.route("/dashboard")
@login_required
@role_required("parent")
def dashboard():
    user = get_current_user()
    parent = Parent.query.filter_by(user_id=user.id).first()
    if not parent:
        flash("Parent profile not found.", "danger")
        return redirect(url_for("auth.login"))

    linked_records = ParentStudent.query.filter_by(parent_id=parent.id, is_verified=True).all()
    if not linked_records:
        flash("No verified student is linked to your parent account. Please contact administration.", "warning")
        return render_template("parent_dashboard.html", parent=parent, children=[], active_child=None)

    children = [lr.student for lr in linked_records]

    child_id = request.args.get("child_id")
    active_child = None
    if child_id:
        active_child = next((c for c in children if str(c.id) == str(child_id)), None)
    if not active_child:
        active_child = children[0]

    analytics = build_student_analytics(active_child, persist_prediction=True)

    marks_list = Mark.query.filter_by(student_id=active_child.id).order_by(Mark.exam_date.desc(), Mark.id.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=active_child.id).order_by(FacultyFeedback.created_at.desc()).all()
    notifications = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(10).all()

    assignments = Assignment.query.filter_by(class_grade=active_child.class_grade).order_by(Assignment.due_date.asc()).all()
    submissions = {s.assignment_id: s for s in AssignmentSubmission.query.filter_by(student_id=active_child.id).all()}

    chart_subjects = [s["code"] for s in analytics["subjects_summary"]]
    chart_subject_scores = [s["avg_pct"] for s in analytics["subjects_summary"]]

    return render_template(
        "parent_dashboard.html",
        parent=parent,
        children=children,
        active_child=active_child,
        analytics=analytics,
        marks_list=marks_list,
        assignments=assignments,
        submissions=submissions,
        feedback_list=feedback_list,
        notifications=notifications,
        chart_subjects=chart_subjects,
        chart_subject_scores=chart_subject_scores
    )


@parent_bp.route("/notifications/read-all", methods=["POST"])
@login_required
@role_required("parent")
def read_all_notifications():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("parent.dashboard") + "#alerts")


@parent_bp.route("/download-report/<int:student_id>")
@login_required
@role_required("parent")
def download_report(student_id):
    user = get_current_user()
    parent = Parent.query.filter_by(user_id=user.id).first()

    link = ParentStudent.query.filter_by(parent_id=parent.id, student_id=student_id, is_verified=True).first()
    if not link:
        flash("Unauthorized to access reports for this student.", "danger")
        return redirect(url_for("parent.dashboard"))

    student = Student.query.get_or_404(student_id)
    analytics = build_student_analytics(student, persist_prediction=False)
    marks_list = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.desc()).all()
    feedback_list = FacultyFeedback.query.filter_by(student_id=student.id).order_by(FacultyFeedback.created_at.desc()).all()

    from routes.report_generator import generate_student_pdf_report
    pdf_buffer = generate_student_pdf_report(student, analytics, marks_list, feedback_list, parent_name=parent.full_name)

    log_activity("PARENT_DOWNLOAD_REPORT", f"Downloaded report for {student.student_id}", user)
    db.session.commit()

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"EduPredict_Progress_Report_{student.student_id}.pdf",
        mimetype="application/pdf"
    )
