"""
Centralized Notification Center & Secure APIs
Covers:
- Real-time notification bell JSON API (strictly scoped to authenticated user)
- Mark single notification read / mark all read
- Dedicated role-aware /notifications center
- Faculty intervention notes & follow-up status updates (class-scoped RBAC)
- Admin institution-wide risk alert sync & oversight
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from models import (
    db, Notification, RiskAlert, RiskIntervention, Student, Faculty,
    FacultySubject, Department
)
from routes.helpers import login_required, role_required, get_current_user
from services.audit import log_activity
from services.notifications import sync_all_student_risk_alerts

notifications_bp = Blueprint("notifications", __name__)


def _faculty_assigned_classes(faculty):
    return {a.class_grade for a in FacultySubject.query.filter_by(faculty_id=faculty.id).all()}


@notifications_bp.route("/api/notifications", methods=["GET"])
def api_list_notifications():
    """Returns notifications strictly for the currently signed-in user."""
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "unread_count": 0, "notifications": []}), 200

    limit = min(50, max(5, int(request.args.get("limit", 12))))
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    rows = (
        Notification.query
        .filter_by(user_id=user.id)
        .order_by(Notification.is_read.asc(), Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
        .all()
    )
    return jsonify({
        "authenticated": True,
        "role": user.role,
        "user_name": user.full_name,
        "unread_count": unread_count,
        "notifications": [n.to_dict() for n in rows]
    })


@notifications_bp.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
def api_mark_read(notif_id):
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "error": "Authentication required"}), 401

    notif = Notification.query.filter_by(id=notif_id, user_id=user.id).first()
    if not notif:
        return jsonify({"success": False, "error": "Notification not found"}), 404

    notif.is_read = True
    db.session.commit()
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    return jsonify({"success": True, "unread_count": unread_count})


@notifications_bp.route("/api/notifications/read-all", methods=["POST"])
def api_mark_all_read():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "error": "Authentication required"}), 401

    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"success": True, "unread_count": 0})


@notifications_bp.route("/notifications", methods=["GET"])
@login_required
def center():
    user = get_current_user()
    filter_mode = request.args.get("filter", "all")
    risk_filter = request.args.get("risk", "all")

    q = Notification.query.filter_by(user_id=user.id)
    if filter_mode == "unread":
        q = q.filter_by(is_read=False)
    elif filter_mode == "risk":
        q = q.filter_by(is_risk_alert=True)

    if risk_filter in ("Low", "Medium", "High"):
        q = q.filter_by(risk_level=risk_filter)

    notifications = q.order_by(Notification.created_at.desc(), Notification.id.desc()).all()
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()

    # Role-specific context panels
    at_risk_alerts = []
    interventions = []
    dept_risk_summary = []
    assigned_students = []

    if user.role == "faculty":
        faculty = Faculty.query.filter_by(user_id=user.id).first()
        if faculty:
            classes = _faculty_assigned_classes(faculty)
            if classes:
                assigned_students = Student.query.filter(Student.class_grade.in_(classes)).order_by(Student.full_name.asc()).all()
                stu_ids = [s.id for s in assigned_students]
                if stu_ids:
                    at_risk_alerts = (
                        RiskAlert.query
                        .filter(RiskAlert.student_id.in_(stu_ids), RiskAlert.risk_level.in_(["Medium", "High"]))
                        .order_by(RiskAlert.created_at.desc())
                        .limit(20)
                        .all()
                    )
                    interventions = (
                        RiskIntervention.query
                        .filter(RiskIntervention.student_id.in_(stu_ids))
                        .order_by(RiskIntervention.updated_at.desc())
                        .limit(30)
                        .all()
                    )

    elif user.role == "admin":
        at_risk_alerts = (
            RiskAlert.query
            .order_by(RiskAlert.created_at.desc())
            .limit(40)
            .all()
        )
        interventions = (
            RiskIntervention.query
            .order_by(RiskIntervention.updated_at.desc())
            .limit(40)
            .all()
        )
        for d in Department.query.all():
            stu_ids = [s.id for s in d.students.all()]
            if stu_ids:
                high_c = RiskAlert.query.filter(RiskAlert.student_id.in_(stu_ids), RiskAlert.risk_level == "High").count()
                med_c = RiskAlert.query.filter(RiskAlert.student_id.in_(stu_ids), RiskAlert.risk_level == "Medium").count()
            else:
                high_c = med_c = 0
            dept_risk_summary.append({
                "code": d.code,
                "name": d.name,
                "students": len(stu_ids),
                "medium_alerts": med_c,
                "high_alerts": high_c
            })

    return render_template(
        "notifications.html",
        notifications=notifications,
        unread_count=unread_count,
        filter_mode=filter_mode,
        risk_filter=risk_filter,
        at_risk_alerts=at_risk_alerts,
        interventions=interventions,
        dept_risk_summary=dept_risk_summary,
        assigned_students=assigned_students
    )


@notifications_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read_form(notif_id):
    user = get_current_user()
    notif = Notification.query.filter_by(id=notif_id, user_id=user.id).first_or_404()
    notif.is_read = True
    db.session.commit()
    return redirect(request.referrer or url_for("notifications.center"))


@notifications_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_read_form():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(request.referrer or url_for("notifications.center"))


@notifications_bp.route("/faculty/interventions/add", methods=["POST"])
@login_required
@role_required("faculty")
def add_intervention():
    user = get_current_user()
    faculty = Faculty.query.filter_by(user_id=user.id).first()
    if not faculty:
        flash("Faculty profile not found.", "danger")
        return redirect(url_for("notifications.center"))

    try:
        student_id = int(request.form.get("student_id"))
    except (TypeError, ValueError):
        flash("Please select a valid student.", "danger")
        return redirect(request.referrer or url_for("notifications.center"))

    stu = db.session.get(Student, student_id)
    if not stu or (stu.class_grade not in _faculty_assigned_classes(faculty) and stu.added_by_faculty_id != faculty.id):
        flash("Unauthorized: student is not in your assigned classes.", "danger")
        return redirect(url_for("notifications.center"))

    status = request.form.get("status", "Pending")
    if status not in ("Pending", "In Progress", "Resolved", "Escalated"):
        status = "Pending"
    notes = request.form.get("notes", "").strip()
    if not notes:
        flash("Please enter intervention notes.", "warning")
        return redirect(request.referrer or url_for("notifications.center"))

    alert_id = request.form.get("alert_id")
    intervention = RiskIntervention(
        student_id=stu.id,
        faculty_id=faculty.id,
        alert_id=int(alert_id) if (alert_id and str(alert_id).isdigit()) else None,
        status=status,
        notes=notes
    )
    db.session.add(intervention)
    log_activity("FACULTY_INTERVENTION", f"{stu.student_id}: {status} - {notes[:60]}", user)
    db.session.commit()
    flash(f"Intervention note saved for {stu.full_name} ({status}).", "success")
    return redirect(request.referrer or url_for("notifications.center"))


@notifications_bp.route("/admin/notifications/sync-risks", methods=["POST"])
@login_required
@role_required("admin")
def admin_sync_risks():
    user = get_current_user()
    summary = sync_all_student_risk_alerts()
    log_activity(
        "ADMIN_SYNC_RISK_ALERTS",
        f"Checked {summary['students_checked']} students, created {summary['alerts_created']} new alert(s)",
        user
    )
    db.session.commit()
    flash(
        f"ML risk check complete: {summary['students_checked']} student(s) evaluated, "
        f"{summary['alerts_created']} new alert(s) distributed ({summary['notifications_created']} notifications).",
        "success"
    )
    return redirect(request.referrer or url_for("notifications.center"))
