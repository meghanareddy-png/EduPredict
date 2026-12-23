"""
Centralized AI Academic Risk Notification Engine
Whenever the ML prediction model identifies a student as academically at risk
(Medium or High Risk) or detects a meaningful risk status change, this service
persists a RiskAlert record and distributes role-tailored Notifications to all
four relevant roles:
  1. Student (personal alert)
  2. Linked Parent(s) (verified ParentStudent links only)
  3. Assigned Faculty (via FacultySubject for the student's class_grade only)
  4. Admin(s) (institution-wide risk oversight)

Guarantees strict deduplication via deterministic event_key so repeated page
loads or unchanged evaluations never create duplicate alerts.
"""

from models import (
    db, User, Student, Faculty, FacultySubject, ParentStudent,
    Notification, RiskAlert, RiskIntervention
)
from services.audit import log_activity

AT_RISK_LEVELS = ("Medium", "High")


def _get_assigned_faculty_users(student):
    """Returns distinct active User records for faculty assigned to student's class or creator."""
    assignments = FacultySubject.query.filter_by(class_grade=student.class_grade).all()
    seen = set()
    result = []
    for a in assignments:
        fac = a.faculty
        if fac and fac.user_id and fac.user_id not in seen:
            u = db.session.get(User, fac.user_id)
            if u and u.is_active:
                seen.add(u.id)
                result.append(u)
    if student.added_by_faculty_id:
        creator = db.session.get(Faculty, student.added_by_faculty_id)
        if creator and creator.user_id and creator.user_id not in seen:
            u = db.session.get(User, creator.user_id)
            if u and u.is_active:
                seen.add(u.id)
                result.append(u)
    return result


def _get_linked_parent_users(student):
    """Returns distinct active User records for verified parents of student."""
    links = ParentStudent.query.filter_by(student_id=student.id, is_verified=True).all()
    seen = set()
    result = []
    for link in links:
        par = link.parent
        if par and par.user_id and par.user_id not in seen:
            u = db.session.get(User, par.user_id)
            if u and u.is_active:
                seen.add(u.id)
                result.append(u)
    return result


def _get_admin_users():
    """Returns active administrator User records."""
    return User.query.filter_by(role="admin", is_active=True).all()


def _build_event_key(student, risk_level, pred_score, model_version, previous_risk=None):
    """
    Deterministic dedupe key.
    - Unchanged risk & similar score (< ~2 pt shift) -> SAME key -> zero duplicates.
    - Risk transition (e.g. Low->Medium, Medium->High, High->Low) -> NEW key.
    - Meaningful score shift while at risk (e.g. new exam drops score by >=3 pts) -> NEW key.
    """
    score_bucket = int(round(float(pred_score) / 2.0) * 2)
    prev_label = previous_risk or "INIT"
    return f"risk:{student.id}:{prev_label}->{risk_level}:{score_bucket}:{model_version}"


def should_trigger_risk_alert(risk_level, previous_risk, pred_score, previous_score):
    """
    Determines whether an actual ML result warrants firing a centralized alert.
    Uses existing ML model risk categories without altering thresholds.
    """
    if risk_level in AT_RISK_LEVELS:
        if previous_risk is None:
            return True
        if previous_risk != risk_level:
            return True
        if previous_score is not None and abs(float(pred_score) - float(previous_score)) >= 3.0:
            return True
        # Also ensure at least one RiskAlert exists in the database for current at-risk students
        return False

    # Recovery notification when moving from Medium/High back to Low
    if previous_risk in AT_RISK_LEVELS and risk_level == "Low":
        return True

    return False


def dispatch_risk_notifications(
    student,
    pred_res,
    subjects_summary=None,
    attendance_pct=None,
    avg_internal_pct=None,
    previous_risk=None,
    previous_score=None,
    force=False
):
    """
    Evaluates a real ML prediction result and distributes notifications to:
    Student, Linked Parent(s), Assigned Faculty, and Admin(s).
    Returns dict: {"triggered": bool, "alert": RiskAlert|None, "notifications_created": int}.
    """
    risk_level = pred_res.get("risk_level", "Low")
    pred_score = round(float(pred_res.get("predicted_percentage", 0.0)), 2)
    perf_cat = pred_res.get("performance_category", "Unknown")
    model_version = pred_res.get("model_version", "v2.0-scikit-ensemble")
    reasons_text = pred_res.get("weak_areas") or "ML risk assessment factors"
    recs_list = pred_res.get("recommendations_list") or []
    recs_text = " | ".join(recs_list) if recs_list else (pred_res.get("recommendations") or "")

    weak_subs = []
    if subjects_summary:
        weak_subs = [f"{s['name']} ({s['avg_pct']}%)" for s in subjects_summary if s["avg_pct"] < 65.0 or s.get("trend") == "declining"]
    weak_subs_text = ", ".join(weak_subs) if weak_subs else "None specifically below 65%"

    has_existing_alert = RiskAlert.query.filter_by(student_id=student.id, risk_level=risk_level).first() is not None

    if not force:
        triggered_by_change = should_trigger_risk_alert(risk_level, previous_risk, pred_score, previous_score)
        # Ensure current at-risk students have at least one persisted centralized alert
        if not triggered_by_change and not (risk_level in AT_RISK_LEVELS and not has_existing_alert):
            return {"triggered": False, "alert": None, "notifications_created": 0}

    event_key = _build_event_key(student, risk_level, pred_score, model_version, previous_risk)
    if not force:
        if RiskAlert.query.filter_by(event_key=event_key).first():
            return {"triggered": False, "alert": None, "notifications_created": 0}
        # If an alert already exists for this exact student + risk level with no meaningful score change, skip
        if risk_level in AT_RISK_LEVELS and previous_risk == risk_level and has_existing_alert:
            if previous_score is None or abs(pred_score - float(previous_score)) < 3.0:
                return {"triggered": False, "alert": None, "notifications_created": 0}
    else:
        # When explicitly forced (e.g. testing), append a unique suffix only if base key exists
        if RiskAlert.query.filter_by(event_key=event_key).first():
            import time
            event_key = f"{event_key}:manual:{int(time.time())}"

    is_recovery = (risk_level == "Low")
    title = "Academic Risk Improved" if is_recovery else "Academic Risk Alert"
    dept_label = student.department.code if student.department else "N/A"
    att_label = f"{attendance_pct}%" if attendance_pct is not None else "N/A"
    int_label = f"{avg_internal_pct}%" if avg_internal_pct is not None else "N/A"

    # Tailored role-specific messages referencing the real ML prediction
    if is_recovery:
        student_msg = (
            f"Great progress! Your ML risk status improved from {previous_risk} Risk to Low Risk "
            f"(projected score: {pred_score}%, {perf_cat}). Keep up your study routine."
        )
        parent_msg = (
            f"Good news: {student.full_name} improved from {previous_risk} Risk to Low Risk "
            f"(projected score: {pred_score}%, attendance: {att_label})."
        )
        faculty_msg = (
            f"{student.full_name} ({student.student_id}) improved from {previous_risk} Risk to Low Risk "
            f"(projected score: {pred_score}%, internal avg: {int_label})."
        )
        admin_msg = (
            f"{student.full_name} ({student.student_id}, {dept_label}) moved from {previous_risk} Risk to Low Risk "
            f"(projected score: {pred_score}%)."
        )
    else:
        change_note = f" (changed from {previous_risk} Risk)" if previous_risk and previous_risk != risk_level else ""
        student_msg = (
            f"You have been identified as an academically at-risk student ({risk_level} Risk{change_note}) "
            f"based on the latest ML assessment (projected score: {pred_score}%). "
            f"Review your focus areas and follow your recommended study plan."
        )
        parent_msg = (
            f"{student.full_name} has been identified as an academically at-risk student ({risk_level} Risk{change_note}) "
            f"based on the latest academic performance assessment (projected score: {pred_score}%, attendance: {att_label}, "
            f"internal avg: {int_label}). Please review their progress and support their study routine."
        )
        faculty_msg = (
            f"{student.full_name} ({student.student_id}, {student.class_grade}) has been identified as an academically "
            f"at-risk student ({risk_level} Risk{change_note}) with a projected score of {pred_score}% "
            f"(attendance: {att_label}, internal avg: {int_label}). Weak subjects: {weak_subs_text}. "
            f"Please review details and log an intervention note."
        )
        admin_msg = (
            f"{student.full_name} ({student.student_id}, {dept_label} / {student.class_grade}) has been identified as "
            f"an academically at-risk student ({risk_level} Risk{change_note}) based on the latest ML assessment "
            f"(projected score: {pred_score}%). Track faculty intervention and follow-up status."
        )

    recipients = []
    # 1. Student
    stu_user = db.session.get(User, student.user_id)
    if stu_user and stu_user.is_active:
        recipients.append((stu_user, "student", student_msg))

    # 2. Linked Parent(s)
    for par_user in _get_linked_parent_users(student):
        recipients.append((par_user, "parent", parent_msg))

    # 3. Assigned Faculty
    for fac_user in _get_assigned_faculty_users(student):
        recipients.append((fac_user, "faculty", faculty_msg))

    # 4. Admin(s)
    for adm_user in _get_admin_users():
        recipients.append((adm_user, "admin", admin_msg))

    alert = RiskAlert(
        student_id=student.id,
        event_key=event_key,
        previous_risk=previous_risk,
        risk_level=risk_level,
        predicted_percentage=pred_score,
        performance_category=perf_cat,
        reasons=reasons_text,
        weak_subjects=weak_subs_text,
        recommendations=recs_text,
        model_version=model_version,
        recipients_count=len(recipients)
    )
    db.session.add(alert)
    db.session.flush()

    created_count = 0
    for user_obj, role_name, msg_body in recipients:
        notif = Notification(
            user_id=user_obj.id,
            student_id=student.id,
            title=title,
            message=msg_body,
            notification_type="Risk" if not is_recovery else "Improvement",
            recipient_role=role_name,
            risk_level=risk_level,
            event_key=event_key,
            reasons=reasons_text,
            recommendations=recs_text,
            is_risk_alert=True,
            is_read=False
        )
        db.session.add(notif)
        created_count += 1

    log_activity(
        "RISK_ALERT_DISPATCHED",
        f"{student.student_id} ({risk_level} Risk, {pred_score}%) -> {created_count} recipient(s)"
    )
    db.session.commit()
    return {"triggered": True, "alert": alert, "notifications_created": created_count}


def sync_all_student_risk_alerts():
    """
    Runs the real ML analytics evaluation across all students and generates
    any missing centralized risk alerts idempotently (no duplicates).
    """
    from services.insights import build_student_analytics
    students = Student.query.all()
    total_alerts = 0
    total_notifs = 0
    for stu in students:
        res = build_student_analytics(stu, persist_prediction=True, dispatch_alerts=True)
        if res.get("alert_triggered"):
            total_alerts += 1
            total_notifs += res.get("alert_notifications_count", 0)
    return {"students_checked": len(students), "alerts_created": total_alerts, "notifications_created": total_notifs}
