"""
Integration & Security Tests for Upgraded EduPredict Platform
Covers:
- Explainable ML prediction outputs & strict input validation
- Study Planner CRUD & auto-generation
- EduPredict AI Insights & Prediction History persistence
- PDF report generation (Student, Parent, Faculty)
- Multi-role RBAC isolation
- Admin System Health & Activity Logs
"""

import pytest
from app import create_app
from config import TestConfig
from models import db, Student, StudyTask, Prediction, ActivityLog
from ml.predict import predict_student_performance


@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.session.remove()
            db.drop_all()


def test_explainable_ml_outputs():
    res = predict_student_performance({
        "previous_semester_marks": 58,
        "attendance_percentage": 64,
        "internal_examination_marks": 55,
        "assignment_completion_pct": 60,
        "practical_examination_marks": 62,
        "classroom_participation": 5,
        "study_hours_per_day": 1.5
    })
    assert res["success"] is True
    assert res["demo_mode"] is True
    assert "prediction_interval_low" in res and "prediction_interval_high" in res
    assert res["prediction_interval_low"] <= res["predicted_percentage"] <= res["prediction_interval_high"]
    assert len(res["influencing_factors"]) == 7
    assert sum(res["risk_probabilities"].values()) == pytest.approx(100.0, abs=0.5)


def test_api_validation_rejects_bad_input(client):
    res = client.post("/api/prediction/predict", json={"internal_examination_marks": "not_a_number"})
    assert res.status_code == 400
    assert res.get_json()["success"] is False


def test_study_planner_flow(client):
    client.get("/demo-login/student", follow_redirects=True)
    # Auto-generate personalized tasks
    res = client.post("/student/study-tasks/auto-generate", follow_redirects=True)
    assert res.status_code == 200
    assert StudyTask.query.count() >= 1

    # Add custom task
    res = client.post("/student/study-tasks/add", data={
        "title": "Practice Graph Traversal",
        "target_hours": "2.0",
        "priority": "High"
    }, follow_redirects=True)
    assert res.status_code == 200
    task = StudyTask.query.filter_by(title="Practice Graph Traversal").first()
    assert task is not None

    # Toggle complete
    res = client.post(f"/student/study-tasks/{task.id}/toggle", follow_redirects=True)
    assert res.status_code == 200
    db.session.refresh(task)
    assert task.is_completed is True

    # Delete task
    res = client.post(f"/student/study-tasks/{task.id}/delete", follow_redirects=True)
    assert res.status_code == 200
    assert db.session.get(StudyTask, task.id) is None


def test_prediction_history_and_insights_render(client):
    res = client.get("/demo-login/student", follow_redirects=True)
    assert res.status_code == 200
    assert b"EduPredict AI Insights" in res.data
    assert b"Prediction History" in res.data
    assert b"HYPOTHETICAL SIMULATION" in res.data
    assert Prediction.query.count() >= 1


def test_pdf_reports_authorized_roles(client):
    # Student report
    client.get("/demo-login/student", follow_redirects=True)
    r_stu = client.get("/student/download-report")
    assert r_stu.status_code == 200
    assert r_stu.data.startswith(b"%PDF")

    # Faculty report
    client.get("/demo-login/faculty", follow_redirects=True)
    stu = Student.query.first()
    r_fac = client.get(f"/faculty/download-report/{stu.id}")
    assert r_fac.status_code == 200
    assert r_fac.data.startswith(b"%PDF")

    # Parent report for linked child
    client.get("/demo-login/parent", follow_redirects=True)
    r_par = client.get(f"/parent/download-report/{stu.id}")
    assert r_par.status_code == 200
    assert r_par.data.startswith(b"%PDF")

    # Parent blocked from accessing another unlinked student's report
    other_stu = Student.query.filter(Student.student_id == "STU1003").first()
    if other_stu:
        r_unauth = client.get(f"/parent/download-report/{other_stu.id}", follow_redirects=False)
        assert r_unauth.status_code == 302


def test_admin_health_analytics_and_logs(client):
    res = client.get("/demo-login/admin", follow_redirects=True)
    assert res.status_code == 200
    assert b"Department-Wise Performance Statistics" in res.data
    assert b"System Health" in res.data
    assert b"Recent System Activity Logs" in res.data
    assert ActivityLog.query.count() >= 1


def test_faculty_filters_and_profile_modal(client):
    res = client.get("/demo-login/faculty", follow_redirects=True)
    assert res.status_code == 200
    assert b"All Departments" in res.data
    assert b"All Semesters" in res.data
    stu = Student.query.first()
    prof = client.get(f"/faculty/student-profile/{stu.id}")
    assert prof.status_code == 200
