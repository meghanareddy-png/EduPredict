"""
Comprehensive Tests for Faculty Student Management Feature
Covers: Add, Duplicate Prevention, View, Edit, Delete, Parent Linking,
Admin Synchronization, Persistence Across Logout/Login, and RBAC Isolation.
"""

import pytest
from app import create_app
from config import TestConfig
from models import (
    db, User, Student, Parent, ParentStudent, Faculty, Department, Semester, StudentSubject
)


@pytest.fixture
def app_and_client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            yield app, client
        db.session.remove()
        db.drop_all()


def test_faculty_add_view_edit_delete_student_flow(app_and_client):
    app, client = app_and_client
    dept = Department.query.filter_by(code="CSE").first()
    sem = Semester.query.first()

    # Log in as Faculty (Vidya Devi)
    client.get("/demo-login/faculty", follow_redirects=True)

    # 1. Add student with all 12 fields
    res_add = client.post("/faculty/students/add", data={
        "full_name": "Kavya Reddy",
        "student_id": "STU2001",
        "email": "kavya.reddy@student.edu",
        "phone": "+91 98765 00001",
        "department_id": dept.id,
        "academic_year": "2026-2027",
        "semester_id": sem.id,
        "class_grade": "Class CSE-3A",
        "roll_number": "23CSE099",
        "parent_name": "Ramesh Reddy",
        "parent_email": "ramesh.reddy@family.org",
        "parent_phone": "+91 98765 00002"
    }, follow_redirects=True)
    assert res_add.status_code == 200
    assert b"Kavya Reddy" in res_add.data

    stu = Student.query.filter_by(student_id="STU2001").first()
    assert stu is not None
    assert stu.phone == "+91 98765 00001"
    assert stu.roll_number == "23CSE099"
    assert stu.academic_year == "2026-2027"
    assert StudentSubject.query.filter_by(student_id=stu.id).count() >= 1

    # Verify parent created & linked
    par = Parent.query.filter_by(email="ramesh.reddy@family.org").first()
    assert par is not None
    assert par.full_name == "Ramesh Reddy"
    assert ParentStudent.query.filter_by(parent_id=par.id, student_id=stu.id, is_verified=True).first() is not None

    # 2. Prevent duplicate student ID and email
    res_dup_id = client.post("/faculty/students/add", data={
        "full_name": "Duplicate ID",
        "student_id": "stu2001",
        "email": "unique@student.edu",
        "department_id": dept.id,
        "semester_id": sem.id,
        "class_grade": "Class CSE-3A"
    }, follow_redirects=True)
    assert b"already exists" in res_dup_id.data

    res_dup_email = client.post("/faculty/students/add", data={
        "full_name": "Duplicate Email",
        "student_id": "STU2002",
        "email": "kavya.reddy@student.edu",
        "department_id": dept.id,
        "semester_id": sem.id,
        "class_grade": "Class CSE-3A"
    }, follow_redirects=True)
    assert b"already registered" in res_dup_email.data

    # 3. View student details modal fragment
    res_view = client.get(f"/faculty/student-profile/{stu.id}?modal=1")
    assert res_view.status_code == 200
    assert b"<!DOCTYPE html>" not in res_view.data
    assert b"Kavya Reddy" in res_view.data
    assert b"Ramesh Reddy" in res_view.data
    assert b"23CSE099" in res_view.data

    # 4. JSON fetch & Edit student + parent info
    res_json = client.get(f"/faculty/students/{stu.id}/json")
    assert res_json.status_code == 200
    assert res_json.get_json()["student"]["full_name"] == "Kavya Reddy"

    res_edit = client.post(f"/faculty/students/{stu.id}/edit", data={
        "full_name": "Kavya Reddy K",
        "student_id": "STU2001",
        "email": "kavya.reddy@student.edu",
        "phone": "+91 99999 88888",
        "department_id": dept.id,
        "academic_year": "2026-2027",
        "semester_id": sem.id,
        "class_grade": "Class CSE-3A",
        "roll_number": "23CSE100",
        "parent_name": "Ramesh Reddy K",
        "parent_email": "ramesh.reddy@family.org",
        "parent_phone": "+91 99999 77777"
    }, follow_redirects=True)
    assert res_edit.status_code == 200
    db.session.refresh(stu)
    db.session.refresh(par)
    assert stu.full_name == "Kavya Reddy K"
    assert stu.phone == "+91 99999 88888"
    assert stu.roll_number == "23CSE100"
    assert par.full_name == "Ramesh Reddy K"

    # 5. Logout & login as Admin -> verify student appears in Admin Student Management
    client.get("/logout", follow_redirects=True)
    res_adm = client.get("/demo-login/admin", follow_redirects=True)
    assert res_adm.status_code == 200
    assert b"Kavya Reddy K" in res_adm.data
    assert b"STU2001" in res_adm.data
    assert b"Ramesh Reddy K" in res_adm.data

    # 6. Log back in as Faculty -> persistence confirmed, then Delete student
    client.get("/logout", follow_redirects=True)
    res_fac = client.get("/demo-login/faculty", follow_redirects=True)
    assert b"Kavya Reddy K" in res_fac.data

    res_del = client.post(f"/faculty/students/{stu.id}/delete", follow_redirects=True)
    assert res_del.status_code == 200
    assert Student.query.filter_by(student_id="STU2001").first() is None
    assert User.query.filter_by(email="kavya.reddy@student.edu").first() is None


def test_student_management_rbac_isolation(app_and_client):
    app, client = app_and_client
    dept_ece = Department.query.filter_by(code="ECE").first()

    # Create a separate unassigned faculty member in ECE
    other_u = User(username="fac_other", email="other@fac.edu", role="faculty", full_name="Other Faculty")
    other_u.set_password("OtherPass123!")
    db.session.add(other_u)
    db.session.flush()
    other_fac = Faculty(user_id=other_u.id, faculty_id="FAC888", full_name="Other Faculty", email="other@fac.edu", department_id=dept_ece.id)
    db.session.add(other_fac)
    db.session.commit()

    # Log in as unassigned faculty
    client.post("/login", data={"login_id": "fac_other", "password": "OtherPass123!"}, follow_redirects=True)

    stu_cse = Student.query.filter_by(student_id="STU1001").first()
    # Cannot fetch JSON, view profile, edit, or delete CSE student
    assert client.get(f"/faculty/students/{stu_cse.id}/json").status_code == 403
    assert client.get(f"/faculty/student-profile/{stu_cse.id}?modal=1").status_code == 403
    res_del = client.post(f"/faculty/students/{stu_cse.id}/delete", follow_redirects=True)
    assert b"Unauthorized" in res_del.data
    assert Student.query.filter_by(student_id="STU1001").first() is not None

    # Student role cannot access faculty add-student route
    client.get("/logout", follow_redirects=True)
    client.get("/demo-login/student", follow_redirects=True)
    res_stu = client.post("/faculty/students/add", data={"full_name": "Hacker"}, follow_redirects=False)
    assert res_stu.status_code == 302
