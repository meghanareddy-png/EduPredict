"""
EduPredict AI Insights & Real Analytics Engine
Generates evidence-based insights strictly from real database records and ML outputs.
Never fabricates hardcoded chart trends or unsupported academic claims.
"""

import json
import os
import time
from collections import defaultdict
from datetime import datetime, date
from sqlalchemy import text

from models import (
    db, User, Student, Parent, Faculty, Department, Semester, Subject,
    FacultySubject, StudentSubject, Attendance, Mark, Assignment,
    AssignmentSubmission, Prediction, StudyTask, ActivityLog, ParentStudent
)
from ml.predict import predict_student_performance, get_model_metadata


def _pct(obt, maximum):
    m = float(maximum or 0)
    if m <= 0:
        return 0.0
    return round((float(obt or 0) / m) * 100.0, 1)


def _compute_monthly_attendance(att_records):
    """Aggregates real attendance rows chronologically by YYYY-MM."""
    if not att_records:
        return [], [], []
    buckets = defaultdict(lambda: [0, 0])
    for rec in att_records:
        if not rec.date:
            continue
        key = rec.date.strftime("%Y-%m")
        buckets[key][0] += int(rec.attended_sessions or 0)
        buckets[key][1] += int(rec.total_sessions or 0)

    labels, pcts, counts = [], [], []
    for key in sorted(buckets.keys()):
        att, tot = buckets[key]
        dt = datetime.strptime(key, "%Y-%m")
        labels.append(dt.strftime("%b %Y"))
        pcts.append(round((att / tot) * 100.0, 1) if tot > 0 else 0.0)
        counts.append({"attended": att, "total": tot})
    return labels, pcts, counts


def _compute_subject_performance(marks_records):
    """Computes average %, latest %, previous %, and trend delta per subject from real marks."""
    grouped = defaultdict(list)
    for m in marks_records:
        sub_id = m.subject_id
        sub_name = m.subject.name if m.subject else f"Subject #{sub_id}"
        sub_code = m.subject.code if m.subject else "SUB"
        grouped[(sub_id, sub_code, sub_name)].append(m)

    subjects_summary = []
    for (sub_id, sub_code, sub_name), records in grouped.items():
        records_sorted = sorted(
            records,
            key=lambda x: (x.exam_date or date.min, x.id)
        )
        scores = [_pct(r.marks_obtained, r.max_marks) for r in records_sorted]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        latest = scores[-1] if scores else 0.0
        previous = scores[-2] if len(scores) >= 2 else None
        delta = round(latest - previous, 1) if previous is not None else None

        if delta is not None and delta <= -5.0:
            trend = "declining"
        elif delta is not None and delta >= 5.0:
            trend = "improving"
        else:
            trend = "steady"

        subjects_summary.append({
            "subject_id": sub_id,
            "code": sub_code,
            "name": sub_name,
            "avg_pct": avg_score,
            "latest_pct": latest,
            "previous_pct": previous,
            "delta": delta,
            "trend": trend,
            "exam_count": len(scores)
        })

    subjects_summary.sort(key=lambda s: s["avg_pct"])
    return subjects_summary


def _compute_exam_trend(marks_records):
    """Builds chronological exam score trend labels and percentages."""
    if not marks_records:
        return [], []
    sorted_marks = sorted(marks_records, key=lambda x: (x.exam_date or date.min, x.id))
    labels, scores = [], []
    for m in sorted_marks:
        code = m.subject.code if m.subject else "SUB"
        date_str = m.exam_date.strftime("%b %d") if m.exam_date else f"#{m.id}"
        labels.append(f"{code} ({date_str})")
        scores.append(_pct(m.marks_obtained, m.max_marks))
    return labels, scores


def _generate_edu_insights(student, attendance_pct, attended, total_sessions, avg_internal,
                           assignment_pct, completed_asg, total_asg, subjects_summary,
                           pred_res, att_monthly_pcts):
    """
    Generates EduPredict AI Insights strictly from real student records.
    Every statement cites an exact observed metric or delta — never fabricated claims.
    """
    insights = []

    # 1. Declining subject alerts (real previous vs latest comparison)
    declining = [s for s in subjects_summary if s["trend"] == "declining"]
    for s in declining[:2]:
        insights.append({
            "title": f"Declining Trend in {s['name']}",
            "message": (
                f"Your latest assessment in {s['name']} ({s['latest_pct']}%) declined by "
                f"{abs(s['delta'])} percentage points compared with your previous assessment ({s['previous_pct']}%). "
                "Consider scheduling focused revision for this subject."
            ),
            "severity": "danger" if s["latest_pct"] < 60 else "warning",
            "category": "Subject Trend",
            "evidence": f"{s['previous_pct']}% → {s['latest_pct']}%"
        })

    # 2. Weak subjects based on real average
    weak_subs = [s for s in subjects_summary if s["avg_pct"] < 65.0]
    if weak_subs:
        names = ", ".join(f"{s['name']} ({s['avg_pct']}%)" for s in weak_subs[:3])
        insights.append({
            "title": "Priority Focus Subjects Identified",
            "message": (
                f"Based on recorded exam marks, your lowest-scoring subject(s) are {names}. "
                "Allocating extra weekly study blocks here will yield the fastest overall improvement."
            ),
            "severity": "warning",
            "category": "Weak Areas",
            "evidence": f"Avg below 65% in {len(weak_subs)} subject(s)"
        })

    # 3. Improving or strong subjects
    improving = [s for s in subjects_summary if s["trend"] == "improving"]
    strong = [s for s in subjects_summary if s["avg_pct"] >= 80.0]
    if improving:
        top_imp = max(improving, key=lambda x: x["delta"])
        insights.append({
            "title": f"Positive Momentum in {top_imp['name']}",
            "message": (
                f"Your score in {top_imp['name']} improved by +{top_imp['delta']} percentage points "
                f"({top_imp['previous_pct']}% → {top_imp['latest_pct']}%). Keep applying the same study approach."
            ),
            "severity": "success",
            "category": "Strength",
            "evidence": f"+{top_imp['delta']} pts"
        })
    elif strong:
        best = strong[-1]
        insights.append({
            "title": f"Strong Performance in {best['name']}",
            "message": (
                f"You are averaging {best['avg_pct']}% in {best['name']} across {best['exam_count']} recorded assessment(s). "
                "This is currently your strongest academic indicator."
            ),
            "severity": "success",
            "category": "Strength",
            "evidence": f"{best['avg_pct']}% average"
        })

    # 4. Attendance impact (real sessions)
    if total_sessions > 0:
        if attendance_pct < 75.0:
            needed = max(1, int(round((0.75 * total_sessions - attended) / 0.25)))
            insights.append({
                "title": "Attendance Below 75% Institutional Threshold",
                "message": (
                    f"You have attended {attended} of {total_sessions} recorded sessions ({attendance_pct}%). "
                    f"Your attendance is affecting your academic risk rating. Attending approximately {needed} consecutive sessions "
                    "without absence is needed to recover above 75%."
                ),
                "severity": "danger",
                "category": "Attendance",
                "evidence": f"{attended}/{total_sessions} sessions ({attendance_pct}%)"
            })
        elif len(att_monthly_pcts) >= 2 and att_monthly_pcts[-1] < att_monthly_pcts[-2] - 8:
            insights.append({
                "title": "Recent Dip in Monthly Attendance",
                "message": (
                    f"Your attendance moved from {att_monthly_pcts[-2]}% in the prior month to "
                    f"{att_monthly_pcts[-1]}% in the latest recorded month. Watch consistency so you stay well above 75%."
                ),
                "severity": "warning",
                "category": "Attendance",
                "evidence": f"{att_monthly_pcts[-2]}% → {att_monthly_pcts[-1]}%"
            })
        else:
            insights.append({
                "title": "Consistent Classroom Attendance",
                "message": (
                    f"Your attendance stands at {attendance_pct}% ({attended}/{total_sessions} sessions), "
                    "meeting the 75% institutional requirement."
                ),
                "severity": "success",
                "category": "Attendance",
                "evidence": f"{attendance_pct}% attendance"
            })
    else:
        insights.append({
            "title": "Attendance Data Pending",
            "message": "No attendance sessions have been recorded for your profile yet. Insights will update automatically once faculty log attendance.",
            "severity": "info",
            "category": "Attendance",
            "evidence": "0 sessions logged"
        })

    # 5. Assignment completion
    if total_asg > 0:
        pending = total_asg - completed_asg
        if pending > 0:
            insights.append({
                "title": f"{pending} Pending Assignment(s) Remaining",
                "message": (
                    f"You have completed {completed_asg} of {total_asg} assigned coursework tasks ({assignment_pct}%). "
                    "Completing pending tasks on time protects your coursework marks and reduces academic risk."
                ),
                "severity": "warning" if assignment_pct >= 60 else "danger",
                "category": "Assignments",
                "evidence": f"{completed_asg}/{total_asg} submitted"
            })
        else:
            insights.append({
                "title": "All Posted Assignments Submitted",
                "message": f"You have completed all {total_asg} coursework assignments posted for {student.class_grade}.",
                "severity": "success",
                "category": "Assignments",
                "evidence": "100% completion"
            })

    # 6. Overall ML prediction & risk summary
    pred_score = pred_res["predicted_percentage"]
    risk = pred_res["risk_level"]
    low_i = pred_res["prediction_interval_low"]
    high_i = pred_res["prediction_interval_high"]
    insights.append({
        "title": f"Projected Final Score: {pred_score}% ({risk} Risk)",
        "message": (
            f"Based on your recorded metrics (internal avg {avg_internal}%, attendance {attendance_pct}%, "
            f"assignments {assignment_pct}%), the Random Forest model projects {pred_score}% "
            f"(typical ensemble range: {low_i}%–{high_i}%). "
            + ("Note: current model is trained on a development demo dataset." if pred_res.get("demo_mode") else "")
        ).strip(),
        "severity": "success" if risk == "Low" else ("warning" if risk == "Medium" else "danger"),
        "category": "ML Forecast",
        "evidence": f"{pred_res['performance_category']} • Range {low_i}–{high_i}%"
    })

    return insights


def build_student_analytics(student, persist_prediction: bool = True, dispatch_alerts: bool = True):
    """
    Single source of truth for student KPIs, real trends, ML prediction,
    explainable factors, Prediction History, EduPredict AI Insights,
    and automatic centralized risk notifications.
    """
    # 1. Enrolled subjects
    enrolled_subs = StudentSubject.query.filter_by(student_id=student.id).all()
    total_subjects = len(enrolled_subs)

    # 2. Real Attendance stats & monthly trend
    att_records = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date.asc()).all()
    total_sessions = sum(int(a.total_sessions or 0) for a in att_records)
    attended_sessions = sum(int(a.attended_sessions or 0) for a in att_records)
    has_attendance = total_sessions > 0
    attendance_pct = round((attended_sessions / total_sessions) * 100.0, 1) if has_attendance else 0.0
    missed_sessions = max(0, total_sessions - attended_sessions)

    att_month_labels, att_month_pcts, att_month_counts = _compute_monthly_attendance(att_records)

    # 3. Marks stats, subject summaries & exam score trend
    marks_records = Mark.query.filter_by(student_id=student.id).order_by(Mark.exam_date.asc(), Mark.id.asc()).all()
    has_marks = len(marks_records) > 0
    if has_marks:
        total_obt = sum(float(m.marks_obtained) for m in marks_records)
        total_max = sum(float(m.max_marks) for m in marks_records)
        avg_internal_pct = round((total_obt / total_max) * 100.0, 1) if total_max > 0 else 0.0
    else:
        avg_internal_pct = 0.0

    prac_marks = [_pct(m.marks_obtained, m.max_marks) for m in marks_records if "practical" in (m.exam_type or "").lower()]
    practical_pct = round(sum(prac_marks) / len(prac_marks), 1) if prac_marks else (avg_internal_pct if has_marks else 0.0)

    subjects_summary = _compute_subject_performance(marks_records)
    exam_trend_labels, exam_trend_scores = _compute_exam_trend(marks_records)

    strengths = [s for s in subjects_summary if s["avg_pct"] >= 80.0 or s["trend"] == "improving"]
    weak_subjects = [s for s in subjects_summary if s["avg_pct"] < 65.0 or s["trend"] == "declining"]

    # 4. Assignments
    class_assignments = Assignment.query.filter_by(class_grade=student.class_grade).all()
    total_assignments = len(class_assignments)
    completed_subs = AssignmentSubmission.query.filter_by(student_id=student.id, is_completed=True).all()
    completed_ids = {s.assignment_id for s in completed_subs}
    completed_assignments = sum(1 for a in class_assignments if a.id in completed_ids)
    pending_assignments = max(0, total_assignments - completed_assignments)
    assignment_pct = round((completed_assignments / total_assignments) * 100.0, 1) if total_assignments > 0 else 0.0

    # 5. Live ML prediction using honest fallback defaults only when zero rows exist
    study_tasks = StudyTask.query.filter_by(student_id=student.id).all()
    completed_study_hours = sum(float(t.target_hours or 0) for t in study_tasks if t.is_completed)
    est_study_hours = round(min(8.0, max(1.0, (completed_study_hours / 7.0) if completed_study_hours > 0 else 2.5)), 1)

    features = {
        "previous_semester_marks": avg_internal_pct if has_marks else 70.0,
        "attendance_percentage": attendance_pct if has_attendance else 75.0,
        "internal_examination_marks": avg_internal_pct if has_marks else 65.0,
        "assignment_completion_pct": assignment_pct if total_assignments > 0 else 70.0,
        "practical_examination_marks": practical_pct if has_marks else 70.0,
        "classroom_participation": round(min(10.0, max(3.5, (attendance_pct if has_attendance else 70.0) / 10.0)), 1),
        "study_hours_per_day": est_study_hours
    }

    pred_res = predict_student_performance(features)

    # 6. Prediction History (NEVER delete old snapshots — append on meaningful change!)
    latest_db_pred = Prediction.query.filter_by(student_id=student.id).order_by(Prediction.created_at.desc(), Prediction.id.desc()).first()
    previous_risk = latest_db_pred.risk_level if latest_db_pred else None
    previous_score = float(latest_db_pred.predicted_percentage) if latest_db_pred else None

    if persist_prediction:
        should_save = False
        if not latest_db_pred:
            should_save = True
        else:
            if (
                abs(previous_score - pred_res["predicted_percentage"]) >= 0.5
                or latest_db_pred.risk_level != pred_res["risk_level"]
                or latest_db_pred.model_version != pred_res["model_version"]
            ):
                should_save = True

        if should_save:
            latest_db_pred = Prediction(
                student_id=student.id,
                predicted_percentage=pred_res["predicted_percentage"],
                performance_category=pred_res["performance_category"],
                risk_level=pred_res["risk_level"],
                model_version=pred_res["model_version"],
                weak_areas=pred_res["weak_areas"],
                recommendations=pred_res["recommendations"],
                input_features=json.dumps(features)
            )
            db.session.add(latest_db_pred)
            db.session.commit()

    # 6b. Centralized AI Academic Risk Notification Trigger (idempotent, all 4 roles)
    alert_info = {"triggered": False, "notifications_created": 0}
    if dispatch_alerts and persist_prediction:
        from services.notifications import dispatch_risk_notifications
        alert_info = dispatch_risk_notifications(
            student=student,
            pred_res=pred_res,
            subjects_summary=subjects_summary,
            attendance_pct=attendance_pct if has_attendance else None,
            avg_internal_pct=avg_internal_pct if has_marks else None,
            previous_risk=previous_risk,
            previous_score=previous_score
        )

    history_rows = Prediction.query.filter_by(student_id=student.id).order_by(Prediction.created_at.asc(), Prediction.id.asc()).all()
    prediction_history = []
    for row in history_rows:
        p_val = float(row.predicted_percentage)
        gap = round(avg_internal_pct - p_val, 1) if has_marks else None
        prediction_history.append({
            "id": row.id,
            "date": row.created_at.strftime("%b %d, %Y %H:%M") if row.created_at else "Initial",
            "short_date": row.created_at.strftime("%b %d") if row.created_at else "Init",
            "predicted_percentage": round(p_val, 1),
            "actual_percentage": avg_internal_pct if has_marks else None,
            "gap": gap,
            "performance_category": row.performance_category,
            "risk_level": row.risk_level,
            "model_version": row.model_version or "v1.0"
        })

    # 7. Overall academic standing indicator
    if not has_marks and not has_attendance:
        overall_indicator = "Data Pending"
    elif avg_internal_pct >= 80 and attendance_pct >= 80:
        overall_indicator = "Excellent Standing"
    elif avg_internal_pct >= 65 and attendance_pct >= 75:
        overall_indicator = "Good Progress"
    elif avg_internal_pct >= 50:
        overall_indicator = "Needs Attention"
    else:
        overall_indicator = "Critical Support Needed"

    # 8. EduPredict AI Insights
    ai_insights = _generate_edu_insights(
        student, attendance_pct, attended_sessions, total_sessions,
        avg_internal_pct, assignment_pct, completed_assignments, total_assignments,
        subjects_summary, pred_res, att_month_pcts
    )

    return {
        "total_subjects": total_subjects,
        "has_marks": has_marks,
        "has_attendance": has_attendance,
        "attendance_pct": attendance_pct,
        "total_sessions": total_sessions,
        "attended_sessions": attended_sessions,
        "missed_sessions": missed_sessions,
        "att_month_labels": att_month_labels,
        "att_month_pcts": att_month_pcts,
        "avg_internal_pct": avg_internal_pct,
        "practical_pct": practical_pct,
        "total_assignments": total_assignments,
        "completed_assignments": completed_assignments,
        "pending_assignments": pending_assignments,
        "assignment_pct": assignment_pct,
        "subjects_summary": subjects_summary,
        "exam_trend_labels": exam_trend_labels,
        "exam_trend_scores": exam_trend_scores,
        "strengths": strengths,
        "weak_subjects": weak_subjects,
        "overall_indicator": overall_indicator,
        "predicted_score": pred_res["predicted_percentage"],
        "prediction_interval_low": pred_res["prediction_interval_low"],
        "prediction_interval_high": pred_res["prediction_interval_high"],
        "ensemble_spread": pred_res["ensemble_spread"],
        "performance_category": pred_res["performance_category"],
        "risk_level": pred_res["risk_level"],
        "risk_probabilities": pred_res["risk_probabilities"],
        "influencing_factors": pred_res["influencing_factors"],
        "weak_areas": pred_res["weak_areas"],
        "recommendations": pred_res["recommendations_list"],
        "model_version": pred_res["model_version"],
        "demo_mode": pred_res["demo_mode"],
        "dataset_notice": pred_res["dataset_notice"],
        "ai_insights": ai_insights,
        "prediction_history": prediction_history,
        "input_features": features,
        "study_tasks_completed": sum(1 for t in study_tasks if t.is_completed),
        "study_tasks_total": len(study_tasks),
        "study_hours_logged": round(completed_study_hours, 1),
        "alert_triggered": alert_info.get("triggered", False),
        "alert_notifications_count": alert_info.get("notifications_created", 0)
    }


def get_system_health():
    """Real database & ML artifact health diagnostics for Admin dashboard."""
    t0 = time.perf_counter()
    db_ok = True
    db_error = None
    try:
        db.session.execute(text("SELECT 1"))
    except Exception as exc:
        db_ok = False
        db_error = str(exc)
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    engine_name = db.engine.name.upper()
    artifacts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ml", "model_artifacts")
    required_files = ["regressor.joblib", "cat_classifier.joblib", "risk_classifier.joblib", "scaler.joblib", "metadata.json"]
    missing_artifacts = [f for f in required_files if not os.path.exists(os.path.join(artifacts_dir, f))]

    table_counts = {
        "Users": User.query.count(),
        "Students": Student.query.count(),
        "Marks": Mark.query.count(),
        "Attendance": Attendance.query.count(),
        "Assignments": Assignment.query.count(),
        "Predictions": Prediction.query.count(),
        "Study Tasks": StudyTask.query.count(),
        "Activity Logs": ActivityLog.query.count()
    }

    return {
        "db_ok": db_ok,
        "db_error": db_error,
        "db_engine": engine_name,
        "db_latency_ms": db_latency_ms,
        "ml_ok": len(missing_artifacts) == 0,
        "missing_artifacts": missing_artifacts,
        "table_counts": table_counts,
        "checked_at": datetime.now().strftime("%b %d, %Y %H:%M:%S")
    }


def get_admin_analytics():
    """Computes department-wise statistics, risk distribution, and institutional performance."""
    departments = Department.query.all()
    all_students = Student.query.all()

    dept_stats = []
    risk_counts = {"Low": 0, "Medium": 0, "High": 0}
    total_pred = 0.0
    total_att = 0.0
    total_internal = 0.0
    student_analytics_map = {}

    for s in all_students:
        an = build_student_analytics(s, persist_prediction=False)
        student_analytics_map[s.id] = an
        risk_counts[an["risk_level"]] = risk_counts.get(an["risk_level"], 0) + 1
        total_pred += an["predicted_score"]
        total_att += an["attendance_pct"]
        total_internal += an["avg_internal_pct"]

    n = len(all_students)
    overall = {
        "avg_predicted": round(total_pred / n, 1) if n else 0.0,
        "avg_attendance": round(total_att / n, 1) if n else 0.0,
        "avg_internal": round(total_internal / n, 1) if n else 0.0,
        "risk_counts": risk_counts
    }

    for d in departments:
        d_students = [s for s in all_students if s.department_id == d.id]
        dn = len(d_students)
        if dn:
            d_att = round(sum(student_analytics_map[s.id]["attendance_pct"] for s in d_students) / dn, 1)
            d_int = round(sum(student_analytics_map[s.id]["avg_internal_pct"] for s in d_students) / dn, 1)
            d_pred = round(sum(student_analytics_map[s.id]["predicted_score"] for s in d_students) / dn, 1)
            d_risk = sum(1 for s in d_students if student_analytics_map[s.id]["risk_level"] in ("Medium", "High"))
        else:
            d_att = d_int = d_pred = 0.0
            d_risk = 0
        dept_stats.append({
            "id": d.id,
            "code": d.code,
            "name": d.name,
            "student_count": dn,
            "faculty_count": d.faculty_members.count(),
            "avg_attendance": d_att,
            "avg_internal": d_int,
            "avg_predicted": d_pred,
            "at_risk_count": d_risk
        })

    return {
        "overall": overall,
        "dept_stats": dept_stats,
        "health": get_system_health(),
        "ml_meta": get_model_metadata()
    }
