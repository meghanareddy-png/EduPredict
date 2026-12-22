"""
Automated Tests for Centralized AI Academic Risk Notification System
Verifies:
- All 4 roles (Student, Linked Parent, Assigned Faculty, Admin) receive risk alerts
- Duplicate alerts are prevented for unchanged risk state
- Parent isolation (linked children only)
- Faculty isolation (assigned students only)
- Student isolation (own alerts only)
- Unread count updates via API and persists across logout/login
- Faculty intervention logging & follow-up status
- Notification Center & bell render cleanly across roles
"""

import pytest
from app import create_app
from config import TestConfig
from models import (
    db, User, Student, Parent, ParentStudent, Faculty, Department,
    Notification, RiskAlert, RiskIntervention
)
from services.notifications import dispatch_risk_notifications


@pytest.fixture
def app_and_client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            yield app, client
        db.session.remove()
        db.drop_all()


def test_risk_alert_notifies_all_four_roles_and_dedupes(app_and_client):
    app, client = app_and_client
    # Priya Singh (STU1002) has linked parent (Sunita Singh), assigned faculty (Vidya Devi), and admin (Srinivas Reddy)
    stu = Student.query.filter_by(student_id="STU1002").first()
    assert stu is not None

    pred_res = {
        "risk_level": "High",
        "predicted_percentage": 48.5,
        "performance_category": "Remedial",
        "model_version": "v2.0-scikit-ensemble",
        "weak_areas": "Low Attendance (60% < 75%); Sub-optimal Internal Marks (46%)",
        "recommendations_list": ["Attend all remaining lectures.", "Meet faculty advisor."]
    }

    res1 = dispatch_risk_notifications(
        student=stu,
        pred_res=pred_res,
        attendance_pct=60.0,
        avg_internal_pct=46.0,
        previous_risk="Low",
        previous_score=76.0
    )
    assert res1["triggered"] is True
    assert res1["notifications_created"] == 4

    # Verify all 4 roles received a notification for this exact event
    event_key = res1["alert"].event_key
    notifs = Notification.query.filter_by(event_key=event_key).all()
    roles_notified = {n.recipient_role for n in notifs}
    assert roles_notified == {"student", "parent", "faculty", "admin"}

    # Calling again with unchanged risk must NOT create duplicates
    res2 = dispatch_risk_notifications(
        student=stu,
        pred_res=pred_res,
        attendance_pct=60.0,
        avg_internal_pct=46.0,
        previous_risk="High",
        previous_score=48.5
    )
    assert res2["triggered"] is False
    assert res2["notifications_created"] == 0
    assert Notification.query.filter_by(event_key=event_key).count() == 4


def test_role_isolation_for_parents_students_and_faculty(app_and_client):
    app, client = app_and_client

    # Create an unassigned faculty member in ECE
    ece = Department.query.filter_by(code="ECE").first()
    other_fac_user = User(username="fac_ece", email="ece@test.edu", role="faculty", full_name="ECE Faculty")
    other_fac_user.set_password("Pass123!")
    db.session.add(other_fac_user)
    db.session.flush()
    other_fac = Faculty(user_id=other_fac_user.id, faculty_id="FAC999", full_name="ECE Faculty", email="ece@test.edu", department_id=ece.id)
    db.session.add(other_fac)
    db.session.commit()

    # Trigger High Risk alert for STU1001 (Sai Teja -> linked parent Venkatesh, assigned faculty Vidya Devi)
    stu1 = Student.query.filter_by(student_id="STU1001").first()
    pred_res = {
        "risk_level": "High",
        "predicted_percentage": 50.0,
        "performance_category": "Remedial",
        "model_version": "v2.0-scikit-ensemble",
        "weak_areas": "Low Internal Marks",
        "recommendations_list": ["Schedule advising."]
    }
    res = dispatch_risk_notifications(stu1, pred_res, previous_risk="Low", previous_score=85.0)
    assert res["triggered"] is True
    event_key = res["alert"].event_key

    # Unlinked parent (Sunita Singh -> parent_singh) must NOT receive Sai Teja's alert
    other_parent = User.query.filter_by(username="parent_singh").first()
    assert Notification.query.filter_by(user_id=other_parent.id, event_key=event_key).count() == 0

    # Unassigned faculty (fac_ece) must NOT receive Sai Teja's alert
    assert Notification.query.filter_by(user_id=other_fac_user.id, event_key=event_key).count() == 0

    # Another student (Priya -> student_priya) must NOT receive Sai Teja's alert
    other_student = User.query.filter_by(username="student_priya").first()
    assert Notification.query.filter_by(user_id=other_student.id, event_key=event_key).count() == 0

    # Linked parent (Venkatesh -> parent_patel), assigned faculty (Vidya Devi), student (Sai Teja), admin (Srinivas Reddy) MUST receive it
    for uname in ["student_aarav", "parent_patel", "faculty_sharma", "admin"]:
        u = User.query.filter_by(username=uname).first()
        assert Notification.query.filter_by(user_id=u.id, event_key=event_key).count() == 1


def test_api_unread_mark_read_isolation_and_persistence(app_and_client):
    app, client = app_and_client

    # Trigger alert for STU1001 so Sai Teja & Venkatesh both get unread notifications
    stu1 = Student.query.filter_by(student_id="STU1001").first()
    dispatch_risk_notifications(
        stu1,
        {
            "risk_level": "Medium",
            "predicted_percentage": 63.0,
            "performance_category": "Second Class",
            "model_version": "v2.0-scikit-ensemble",
            "weak_areas": "Declining internal marks",
            "recommendations_list": ["Revise weak chapters."]
        },
        previous_risk="Low",
        previous_score=88.0
    )

    # Log in as Sai Teja
    client.get("/demo-login/student", follow_redirects=True)
    r_list = client.get("/api/notifications")
    assert r_list.status_code == 200
    data = r_list.get_json()
    assert data["authenticated"] is True
    assert data["unread_count"] >= 1
    initial_unread = data["unread_count"]
    own_notif_id = data["notifications"][0]["id"]

    # Attempt to mark parent's notification as read -> MUST fail with 404
    par_user = User.query.filter_by(username="parent_patel").first()
    par_notif = Notification.query.filter_by(user_id=par_user.id, is_risk_alert=True).first()
    r_block = client.post(f"/api/notifications/{par_notif.id}/read")
    assert r_block.status_code == 404

    # Mark own notification as read -> unread count decrements by 1
    r_mark = client.post(f"/api/notifications/{own_notif_id}/read")
    assert r_mark.status_code == 200
    assert r_mark.get_json()["unread_count"] == initial_unread - 1

    # Logout and log back in -> state persists in DB
    client.get("/logout", follow_redirects=True)
    client.get("/demo-login/student", follow_redirects=True)
    r_after = client.get("/api/notifications").get_json()
    assert r_after["unread_count"] == initial_unread - 1

    # Mark all read
    r_all = client.post("/api/notifications/read-all")
    assert r_all.status_code == 200
    assert r_all.get_json()["unread_count"] == 0


def test_notification_center_bell_and_faculty_intervention(app_and_client):
    app, client = app_and_client

    # Hub renders notification bell wrapper
    hub = client.get("/")
    assert hub.status_code == 200
    assert b"notif-bell-btn" in hub.data

    # All 4 roles can access /notifications center cleanly
    for role in ["student", "parent", "faculty", "admin"]:
        client.get(f"/demo-login/{role}", follow_redirects=True)
        res = client.get("/notifications")
        assert res.status_code == 200
        assert b"Notifications & Academic Risk Alerts" in res.data

    # Faculty logs intervention note for assigned student STU1002
    client.get("/demo-login/faculty", follow_redirects=True)
    stu2 = Student.query.filter_by(student_id="STU1002").first()
    r_iv = client.post("/faculty/interventions/add", data={
        "student_id": stu2.id,
        "status": "In Progress",
        "notes": "Conducted 1-on-1 review and shared extra practice sheets."
    }, follow_redirects=True)
    assert r_iv.status_code == 200
    iv = RiskIntervention.query.filter_by(student_id=stu2.id).first()
    assert iv is not None
    assert iv.status == "In Progress"

    # Admin sees faculty intervention activity in /notifications
    client.get("/demo-login/admin", follow_redirects=True)
    r_adm = client.get("/notifications")
    assert r_adm.status_code == 200
    assert b"Conducted 1-on-1 review" in r_adm.data
    assert b"Department-Wise Risk Alert Statistics" in r_adm.data
