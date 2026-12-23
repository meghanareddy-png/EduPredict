"""
End-to-End Tests for the Enhanced EduPredict Faculty Dashboard System:
- 11-section sidebar rendering
- Student activate/deactivate toggle
- Excel (.xlsx) and CSV bulk import template, preview (valid/invalid/duplicate), commit
- Daily bulk attendance & inline attendance edit + Excel/CSV export
- Marks add/edit/delete
- Admin faculty assignment with semester & Class Advisor flag + RBAC isolation
- Assignment grading
- PDF & Excel reports (individual + cohort)
- Profile update & password change validation
"""

import io
import zipfile
import pytest
from werkzeug.security import generate_password_hash
from app import create_app
from config import TestConfig
from models import (
    db, User, Department, Semester, Subject, Faculty, FacultySubject,
    Student, Attendance, Mark, Assignment, AssignmentSubmission
)
from services.excel_io import build_xlsx_bytes


@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        # Add an isolated second faculty member for RBAC checks
        dept = Department.query.filter_by(code="CSE").first()
        sem6 = Semester.query.filter_by(name="Semester 6").first()
        sub1 = Subject.query.filter_by(code="CS501").first()

        # Mark Vidya Devi as Class Advisor for Class CSE-3A in test fixture
        fac = Faculty.query.filter_by(faculty_id="FAC101").first()
        for a in FacultySubject.query.filter_by(faculty_id=fac.id).all():
            a.is_class_advisor = True
            a.semester_id = Semester.query.filter_by(name="Semester 5").first().id

        u_other = User(
            username="faculty_other",
            email="other@edu.test",
            password_hash=generate_password_hash("OtherPass123!"),
            role="faculty",
            full_name="Other Faculty"
        )
        db.session.add(u_other)
        db.session.flush()
        fac_other = Faculty(
            user_id=u_other.id,
            faculty_id="FAC202",
            full_name="Other Faculty",
            email="other@edu.test",
            department_id=dept.id
        )
        db.session.add(fac_other)
        db.session.flush()
        db.session.add(FacultySubject(
            faculty_id=fac_other.id,
            subject_id=sub1.id,
            semester_id=sem6.id,
            class_grade="Class CSE-4B",
            academic_year="2026-2027",
            is_class_advisor=False
        ))
        db.session.commit()

        with app.test_client() as test_client:
            test_client.app = app
            yield test_client
        db.session.remove()
        db.drop_all()


def _login(client, username, password):
    return client.post("/login", data={"login_id": username, "password": password}, follow_redirects=True)


def test_faculty_dashboard_has_all_11_sections(client):
    _login(client, "faculty_sharma", "FacultyPass123!")
    res = client.get("/faculty/dashboard")
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    for label in [
        "Dashboard", "My Students", "Add Student", "Bulk Import",
        "Attendance Management", "Marks &amp; Assessments",
        "Student Risk Monitoring", "Assignments", "Academic Reports",
        "Notifications", "Profile &amp; Settings"
    ]:
        assert label in body
    assert "Class Advisor: Class CSE-3A" in body


def test_toggle_student_account_status(client):
    _login(client, "faculty_sharma", "FacultyPass123!")
    with client.app.app_context():
        stu = Student.query.filter_by(student_id="STU1001").first()
        stu_id = stu.id
    res = client.post(f"/faculty/students/{stu_id}/toggle-status", follow_redirects=True)
    assert res.status_code == 200
    with client.app.app_context():
        stu = db.session.get(Student, stu_id)
        assert stu.user.is_active is False
    # Re-enable
    client.post(f"/faculty/students/{stu_id}/toggle-status", follow_redirects=True)
    with client.app.app_context():
        stu = db.session.get(Student, stu_id)
        assert stu.user.is_active is True


def test_bulk_import_template_preview_and_commit(client):
    _login(client, "faculty_sharma", "FacultyPass123!")

    # Templates download cleanly
    t_xlsx = client.get("/faculty/students/import/template?format=xlsx")
    assert t_xlsx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(t_xlsx.data)) as zf:
        assert "xl/workbook.xml" in zf.namelist()
    t_csv = client.get("/faculty/students/import/template?format=csv")
    assert t_csv.status_code == 200
    assert b"Student Name" in t_csv.data

    # Upload XLSX with 1 valid row, 1 duplicate DB ID, 1 invalid email
    headers = ["Student Name", "Student ID", "Email", "Phone Number", "Department", "Academic Year", "Semester", "Section", "Roll Number", "Parent Name", "Parent Email", "Parent Phone Number"]
    rows = [
        ["Ananya Rao", "STU2001", "ananya@edu.test", "+91 90001", "CSE", "2026-2027", "Semester 5", "Class CSE-3A", "23CSE051", "Prakash Rao", "prakash@family.test", "+91 90002"],
        ["Dup Student", "STU1001", "dup@edu.test", "", "CSE", "2026-2027", "Semester 5", "Class CSE-3A", "", "", "", ""],
        ["Bad Email", "STU2003", "not-an-email", "", "CSE", "2026-2027", "Semester 5", "Class CSE-3A", "", "", "", ""],
    ]
    xlsx_buf = build_xlsx_bytes([("Students", headers, rows)])
    prev = client.post(
        "/faculty/students/import/preview",
        data={"file": (xlsx_buf, "students.xlsx")},
        content_type="multipart/form-data"
    )
    assert prev.status_code == 200
    data = prev.get_json()
    assert data["success"] is True
    assert data["total"] == 3
    assert data["valid_count"] == 1
    assert data["invalid_count"] == 2

    # Fix invalid row inline and commit; duplicate should still fail safely
    edited_rows = data["rows"]
    edited_rows[2]["email"] = "fixed.email@edu.test"
    commit = client.post("/faculty/students/import/commit", json={"rows": edited_rows})
    assert commit.status_code == 200
    cdata = commit.get_json()
    assert cdata["imported_count"] == 2
    assert cdata["failed_count"] == 1

    with client.app.app_context():
        s1 = Student.query.filter_by(student_id="STU2001").first()
        s2 = Student.query.filter_by(student_id="STU2003").first()
        assert s1 is not None and s1.primary_parent().email == "prakash@family.test"
        assert s2 is not None and s2.email == "fixed.email@edu.test"


def test_bulk_attendance_marks_crud_reports_and_profile(client):
    _login(client, "faculty_sharma", "FacultyPass123!")
    with client.app.app_context():
        stu = Student.query.filter_by(student_id="STU1001").first()
        sub = Subject.query.filter_by(code="CS501").first()
        stu_id, sub_id = stu.id, sub.id

    # Bulk daily attendance on a fresh date
    r = client.post("/faculty/attendance/bulk", data={
        "subject_id": sub_id,
        "att_date": "2026-12-31",
        f"status_{stu_id}": "Absent"
    }, follow_redirects=True)
    assert r.status_code == 200
    with client.app.app_context():
        from datetime import date
        att = Attendance.query.filter_by(student_id=stu_id, subject_id=sub_id, date=date(2026, 12, 31)).first()
        assert att is not None and att.status == "Absent"
        att_id = att.id

    # Inline edit attendance
    client.post(f"/faculty/attendance/{att_id}/edit", data={"status": "Present"}, follow_redirects=True)
    with client.app.app_context():
        assert db.session.get(Attendance, att_id).status == "Present"

    # Marks add -> edit -> delete
    client.post("/faculty/add-marks", data={
        "student_id": stu_id, "subject_id": sub_id, "exam_type": "Midterm",
        "marks_obtained": 40, "max_marks": 50, "remarks": "Initial"
    }, follow_redirects=True)
    with client.app.app_context():
        m = Mark.query.filter_by(student_id=stu_id, exam_type="Midterm").first()
        assert m is not None and float(m.marks_obtained) == 40.0
        mark_id = m.id

    client.post(f"/faculty/marks/{mark_id}/edit", data={
        "exam_type": "Midterm", "marks_obtained": 45, "max_marks": 50, "remarks": "Re-evaluated"
    }, follow_redirects=True)
    with client.app.app_context():
        assert float(db.session.get(Mark, mark_id).marks_obtained) == 45.0

    # Assignment post & grade
    client.post("/faculty/add-assignment", data={
        "subject_id": sub_id, "title": "Graph Algorithms", "description": "BFS & DFS",
        "max_marks": 100, "due_date": "2026-12-30", "class_grade": "Class CSE-3A"
    }, follow_redirects=True)
    with client.app.app_context():
        asg = Assignment.query.filter_by(title="Graph Algorithms").first()
        asg_id = asg.id
    client.post(f"/faculty/assignments/{asg_id}/grade", data={
        "student_id": stu_id, "marks_obtained": 92, "feedback": "Well structured"
    }, follow_redirects=True)
    with client.app.app_context():
        sub_row = AssignmentSubmission.query.filter_by(assignment_id=asg_id, student_id=stu_id).first()
        assert sub_row is not None and float(sub_row.marks_obtained) == 92.0

    # Reports: PDF, Student Excel, Cohort Excel, Attendance Excel/CSV
    pdf_res = client.get(f"/faculty/download-report/{stu_id}")
    assert pdf_res.status_code == 200 and pdf_res.data[:4] == b"%PDF"

    stu_xlsx = client.get(f"/faculty/download-report-excel/{stu_id}")
    assert stu_xlsx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(stu_xlsx.data)) as zf:
        assert "xl/worksheets/sheet1.xml" in zf.namelist()

    coh_xlsx = client.get("/faculty/reports/cohort-excel")
    assert coh_xlsx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(coh_xlsx.data)) as zf:
        assert "xl/worksheets/sheet1.xml" in zf.namelist()

    att_xlsx = client.get("/faculty/reports/attendance?format=xlsx")
    assert att_xlsx.status_code == 200
    att_csv = client.get("/faculty/reports/attendance?format=csv")
    assert att_csv.status_code == 200 and b"STU1001" in att_csv.data

    # Delete mark
    client.post(f"/faculty/marks/{mark_id}/delete", follow_redirects=True)
    with client.app.app_context():
        assert db.session.get(Mark, mark_id) is None

    # Profile update & wrong password rejection
    bad_pw = client.post("/faculty/profile/update", data={
        "full_name": "Vidya Devi", "phone": "+91 99999 88888",
        "current_password": "WrongPassword", "new_password": "NewPassword1!", "confirm_password": "NewPassword1!"
    }, follow_redirects=True)
    assert b"Current password is incorrect" in bad_pw.data

    ok_prof = client.post("/faculty/profile/update", data={
        "full_name": "Prof. Vidya Devi", "phone": "+91 99999 77777"
    }, follow_redirects=True)
    assert ok_prof.status_code == 200
    with client.app.app_context():
        f = Faculty.query.filter_by(faculty_id="FAC101").first()
        assert f.full_name == "Prof. Vidya Devi" and f.phone == "+91 99999 77777"


def test_rbac_blocks_unassigned_faculty_across_new_endpoints(client):
    _login(client, "faculty_other", "OtherPass123!")
    with client.app.app_context():
        stu = Student.query.filter_by(student_id="STU1001").first()
        stu_id = stu.id

    assert client.get(f"/faculty/students/{stu_id}/json").status_code == 403
    assert client.get(f"/faculty/student-profile/{stu_id}").status_code == 403
    res_toggle = client.post(f"/faculty/students/{stu_id}/toggle-status", follow_redirects=True)
    assert b"Unauthorized" in res_toggle.data
    res_xlsx = client.get(f"/faculty/download-report-excel/{stu_id}", follow_redirects=True)
    assert b"Unauthorized" in res_xlsx.data


def test_admin_assign_faculty_with_semester_and_advisor(client):
    _login(client, "admin", "AdminPass123!")
    with client.app.app_context():
        fac = Faculty.query.filter_by(faculty_id="FAC202").first()
        sub = Subject.query.filter_by(code="CS501").first()
        sem5 = Semester.query.filter_by(name="Semester 5").first()
        fac_id, sub_id, sem_id = fac.id, sub.id, sem5.id

    res = client.post("/admin/assign-faculty", data={
        "faculty_id": fac_id,
        "subject_id": sub_id,
        "semester_id": sem_id,
        "class_grade": "Class CSE-3A",
        "academic_year": "2026-2027",
        "is_class_advisor": "1"
    }, follow_redirects=True)
    assert res.status_code == 200
    with client.app.app_context():
        fs = FacultySubject.query.filter_by(faculty_id=fac_id, class_grade="Class CSE-3A", semester_id=sem_id).first()
        assert fs is not None and fs.is_class_advisor is True
