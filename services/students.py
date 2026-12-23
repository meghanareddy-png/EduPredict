"""
Shared Student Management Service
Handles validated creation, editing, parent account linking, subject enrollment,
faculty association, and safe deletion across Faculty and Admin dashboards.
"""

import re
from werkzeug.security import generate_password_hash
from models import (
    db, User, Student, Parent, ParentStudent, Faculty, FacultySubject,
    Department, Semester, Subject, StudentSubject, RiskAlert, RiskIntervention,
    Notification
)
from services.audit import log_activity

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEFAULT_STUDENT_PASSWORD = "StudentPass123!"
DEFAULT_PARENT_PASSWORD = "ParentPass123!"


def _generate_unique_username(base: str) -> str:
    clean = re.sub(r"[^a-z0-9_]", "_", (base or "user").lower()).strip("_") or "user"
    candidate = clean
    counter = 1
    while User.query.filter_by(username=candidate).first():
        candidate = f"{clean}_{counter}"
        counter += 1
    return candidate


def _upsert_parent_link(student: Student, parent_name: str, parent_email: str, parent_phone: str):
    """Links or updates a verified parent account for the given student without duplicating accounts."""
    parent_name = (parent_name or "").strip()
    parent_email = (parent_email or "").strip().lower()
    parent_phone = (parent_phone or "").strip()

    if not parent_email and not parent_name:
        return None

    if parent_email and not EMAIL_RE.match(parent_email):
        raise ValueError("Please enter a valid parent email address.")

    existing_link = student.parent_links.first()

    # Case 1: Parent email matches an existing Parent profile -> reuse and link
    parent = Parent.query.filter_by(email=parent_email).first() if parent_email else None

    if not parent and existing_link:
        # Update currently linked parent cleanly if no conflicting user email exists
        parent = existing_link.parent
        if parent_email and parent_email != parent.email:
            conflict = User.query.filter(User.email == parent_email, User.id != parent.user_id).first()
            if conflict:
                raise ValueError(f"Parent email '{parent_email}' is already used by another account.")
            parent.email = parent_email
            u_par = db.session.get(User, parent.user_id)
            if u_par:
                u_par.email = parent_email
        if parent_name:
            parent.full_name = parent_name
            u_par = db.session.get(User, parent.user_id)
            if u_par:
                u_par.full_name = parent_name
        if parent_phone:
            parent.phone = parent_phone
        return parent

    if not parent and parent_email:
        # Guard against email belonging to a non-parent user (e.g., student/faculty/admin)
        existing_user = User.query.filter_by(email=parent_email).first()
        if existing_user:
            if existing_user.role != "parent":
                raise ValueError(f"Parent email '{parent_email}' is already registered under a {existing_user.role} account.")
            parent = Parent.query.filter_by(user_id=existing_user.id).first()
        if not parent:
            u_par = existing_user or User(
                username=_generate_unique_username(f"parent_{parent_email.split('@')[0]}"),
                email=parent_email,
                password_hash=generate_password_hash(DEFAULT_PARENT_PASSWORD),
                role="parent",
                full_name=parent_name or f"Parent of {student.full_name}",
                is_active=True
            )
            if not existing_user:
                db.session.add(u_par)
                db.session.flush()
            parent = Parent(
                user_id=u_par.id,
                full_name=parent_name or f"Parent of {student.full_name}",
                email=parent_email,
                phone=parent_phone or None
            )
            db.session.add(parent)
            db.session.flush()
    elif parent:
        if parent_name:
            parent.full_name = parent_name
            u_par = db.session.get(User, parent.user_id)
            if u_par:
                u_par.full_name = parent_name
        if parent_phone:
            parent.phone = parent_phone

    if parent:
        link = ParentStudent.query.filter_by(parent_id=parent.id, student_id=student.id).first()
        if not link:
            db.session.add(ParentStudent(
                parent_id=parent.id,
                student_id=student.id,
                relationship_type="Parent/Guardian",
                is_verified=True
            ))
    return parent


def create_student_record(form_data: dict, acting_user, faculty: Faculty = None):
    """
    Validates and creates a new student account, profile, subject enrollments,
    faculty section association, and optional parent account link.
    Returns (student, created_parent_bool).
    """
    full_name = (form_data.get("full_name") or "").strip()
    student_id = (form_data.get("student_id") or "").strip().upper()
    email = (form_data.get("email") or "").strip().lower()
    phone = (form_data.get("phone") or "").strip()
    academic_year = (form_data.get("academic_year") or "2026-2027").strip()
    section = (form_data.get("class_grade") or "").strip()
    roll_number = (form_data.get("roll_number") or "").strip()
    parent_name = (form_data.get("parent_name") or "").strip()
    parent_email = (form_data.get("parent_email") or "").strip().lower()
    parent_phone = (form_data.get("parent_phone") or "").strip()

    if not full_name or not student_id or not email or not section:
        raise ValueError("Student Name, Student ID, Email, and Section are required.")
    if not EMAIL_RE.match(email):
        raise ValueError("Please enter a valid student email address.")

    try:
        department_id = int(form_data.get("department_id"))
        semester_id = int(form_data.get("semester_id"))
    except (TypeError, ValueError):
        raise ValueError("Please select a valid Department and Semester.")

    dept = db.session.get(Department, department_id)
    sem = db.session.get(Semester, semester_id)
    if not dept or not sem:
        raise ValueError("Selected Department or Semester does not exist.")

    # Duplicate checks
    if Student.query.filter(db.func.upper(Student.student_id) == student_id).first():
        raise ValueError(f"Student ID '{student_id}' already exists.")
    if Student.query.filter(db.func.lower(Student.email) == email).first() or User.query.filter(db.func.lower(User.email) == email).first():
        raise ValueError(f"Email address '{email}' is already registered.")
    if parent_email and parent_email == email:
        raise ValueError("Parent email must be different from the student's email.")

    # Create student User account
    username = _generate_unique_username(f"student_{student_id}")
    u_stu = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(DEFAULT_STUDENT_PASSWORD),
        role="student",
        full_name=full_name,
        is_active=True
    )
    db.session.add(u_stu)
    db.session.flush()

    student = Student(
        user_id=u_stu.id,
        student_id=student_id,
        full_name=full_name,
        email=email,
        phone=phone or None,
        department_id=dept.id,
        semester_id=sem.id,
        academic_year=academic_year or "2026-2027",
        class_grade=section,
        roll_number=roll_number or None,
        added_by_faculty_id=faculty.id if faculty else None
    )
    db.session.add(student)
    db.session.flush()

    # Enroll student in matching curriculum subjects (or faculty's assigned subjects)
    subjects = Subject.query.filter_by(department_id=dept.id, semester_id=sem.id).all()
    if not subjects and faculty:
        subjects = [a.subject for a in FacultySubject.query.filter_by(faculty_id=faculty.id).all() if a.subject]
    enrolled_ids = set()
    for sub in subjects:
        if sub.id not in enrolled_ids:
            enrolled_ids.add(sub.id)
            db.session.add(StudentSubject(student_id=student.id, subject_id=sub.id, semester_id=sem.id))

    # Ensure logged-in faculty is associated with the student's section
    if faculty:
        has_section = FacultySubject.query.filter_by(faculty_id=faculty.id, class_grade=section).first()
        if not has_section:
            anchor_sub = None
            existing_assign = FacultySubject.query.filter_by(faculty_id=faculty.id).first()
            if existing_assign:
                anchor_sub = existing_assign.subject
            elif subjects:
                anchor_sub = subjects[0]
            if anchor_sub:
                db.session.add(FacultySubject(
                    faculty_id=faculty.id,
                    subject_id=anchor_sub.id,
                    semester_id=sem.id,
                    class_grade=section,
                    academic_year=academic_year or "2026-2027"
                ))

    # Optional parent linking
    parent_linked = False
    if parent_email or parent_name:
        par = _upsert_parent_link(student, parent_name, parent_email, parent_phone)
        parent_linked = par is not None

    log_activity("ADD_STUDENT", f"Added student {student.student_id} ({student.full_name}, {section})", acting_user)
    db.session.commit()
    return student, parent_linked


def update_student_record(student: Student, form_data: dict, acting_user):
    """Updates student & parent details with full validation and duplicate protection."""
    full_name = (form_data.get("full_name") or "").strip()
    student_id = (form_data.get("student_id") or "").strip().upper()
    email = (form_data.get("email") or "").strip().lower()
    phone = (form_data.get("phone") or "").strip()
    academic_year = (form_data.get("academic_year") or student.academic_year or "2026-2027").strip()
    section = (form_data.get("class_grade") or "").strip()
    roll_number = (form_data.get("roll_number") or "").strip()
    parent_name = (form_data.get("parent_name") or "").strip()
    parent_email = (form_data.get("parent_email") or "").strip().lower()
    parent_phone = (form_data.get("parent_phone") or "").strip()

    if not full_name or not student_id or not email or not section:
        raise ValueError("Student Name, Student ID, Email, and Section are required.")
    if not EMAIL_RE.match(email):
        raise ValueError("Please enter a valid student email address.")

    try:
        department_id = int(form_data.get("department_id"))
        semester_id = int(form_data.get("semester_id"))
    except (TypeError, ValueError):
        raise ValueError("Please select a valid Department and Semester.")

    # Duplicate checks excluding current student
    if Student.query.filter(db.func.upper(Student.student_id) == student_id, Student.id != student.id).first():
        raise ValueError(f"Student ID '{student_id}' is already used by another student.")
    if Student.query.filter(db.func.lower(Student.email) == email, Student.id != student.id).first():
        raise ValueError(f"Email '{email}' is already used by another student.")
    if User.query.filter(db.func.lower(User.email) == email, User.id != student.user_id).first():
        raise ValueError(f"Email '{email}' is already used by another account.")
    if parent_email and parent_email == email:
        raise ValueError("Parent email must be different from the student's email.")

    student.student_id = student_id
    student.full_name = full_name
    student.email = email
    student.phone = phone or None
    student.department_id = department_id
    student.semester_id = semester_id
    student.academic_year = academic_year
    student.class_grade = section
    student.roll_number = roll_number or None

    u_stu = db.session.get(User, student.user_id)
    if u_stu:
        u_stu.full_name = full_name
        u_stu.email = email

    if parent_email or parent_name or parent_phone:
        _upsert_parent_link(student, parent_name, parent_email, parent_phone)

    log_activity("EDIT_STUDENT", f"Updated student {student.student_id} ({student.full_name})", acting_user)
    db.session.commit()
    return student


def delete_student_record(student: Student, acting_user):
    """Safely removes a student, their login user, alerts, interventions, and academic rows."""
    code = student.student_id
    name = student.full_name
    user_id = student.user_id

    # Clean up alerts/interventions/notifications referencing this student
    Notification.query.filter_by(student_id=student.id).delete()
    RiskIntervention.query.filter_by(student_id=student.id).delete()
    RiskAlert.query.filter_by(student_id=student.id).delete()

    u_stu = db.session.get(User, user_id)
    if u_stu:
        db.session.delete(u_stu)  # Cascades to Student + marks/attendance/submissions/predictions/links
    else:
        db.session.delete(student)

    log_activity("DELETE_STUDENT", f"Deleted student {code} ({name})", acting_user)
    db.session.commit()
