"""
Bulk Student Import Service (Excel .xlsx & CSV)
Provides template generation, strict row-by-row validation, duplicate detection
(both against the database and within the uploaded file), preview results,
and safe commit with inline-correction support.
"""

import re
from models import db, User, Student, Department, Semester
from services.excel_io import build_xlsx_bytes, build_csv_bytes, read_tabular_upload
from services.students import create_student_record

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

TEMPLATE_HEADERS = [
    "Student Name",
    "Student ID",
    "Email",
    "Phone Number",
    "Department",
    "Academic Year",
    "Semester",
    "Section",
    "Roll Number",
    "Parent Name",
    "Parent Email",
    "Parent Phone Number",
]

TEMPLATE_SAMPLE_ROWS = [
    [
        "Ananya Rao", "STU2001", "ananya.rao@student.edu", "+91 98765 20001",
        "CSE", "2026-2027", "Semester 5", "Class CSE-3A", "23CSE051",
        "Prakash Rao", "prakash.rao@family.org", "+91 98765 30001"
    ],
    [
        "Vikram Nair", "STU2002", "vikram.nair@student.edu", "+91 98765 20002",
        "CSE", "2026-2027", "Semester 5", "Class CSE-3A", "23CSE052",
        "Meena Nair", "meena.nair@family.org", "+91 98765 30002"
    ],
]

_HEADER_ALIASES = {
    "full_name": ["student name", "full name", "fullname", "name", "student_name"],
    "student_id": ["student id", "student_id", "studentid", "id", "reg no", "registration number"],
    "email": ["email", "email address", "student email", "e-mail"],
    "phone": ["phone", "phone number", "mobile", "contact", "student phone", "phone_number"],
    "department": ["department", "dept", "department code", "department_id", "branch"],
    "academic_year": ["academic year", "academic_year", "year", "batch"],
    "semester": ["semester", "sem", "semester_id"],
    "class_grade": ["section", "class", "class_grade", "class section", "grade"],
    "roll_number": ["roll number", "roll_number", "roll no", "rollno", "roll"],
    "parent_name": ["parent name", "parent_name", "guardian name", "father name", "mother name"],
    "parent_email": ["parent email", "parent_email", "guardian email", "parent email address"],
    "parent_phone": ["parent phone", "parent phone number", "parent_phone", "guardian phone"],
}


def generate_import_template(fmt: str = "xlsx"):
    if fmt == "csv":
        return build_csv_bytes(TEMPLATE_HEADERS, TEMPLATE_SAMPLE_ROWS), "EduPredict_Student_Import_Template.csv", "text/csv"
    buf = build_xlsx_bytes([("Students Import", TEMPLATE_HEADERS, TEMPLATE_SAMPLE_ROWS)])
    return buf, "EduPredict_Student_Import_Template.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _normalize_row(raw: dict) -> dict:
    """Maps flexible CSV/Excel column headers to canonical EduPredict keys."""
    lower_map = {re.sub(r"\s+", " ", str(k).strip().lower()): str(v or "").strip() for k, v in raw.items()}
    out = {}
    for canonical, aliases in _HEADER_ALIASES.items():
        val = ""
        for alias in aliases:
            if alias in lower_map and lower_map[alias] != "":
                val = lower_map[alias]
                break
        if not val and canonical in lower_map:
            val = lower_map[canonical]
        out[canonical] = val
    return out


def _resolve_department(value: str, departments):
    v = (value or "").strip().lower()
    if not v:
        return None
    for d in departments:
        if str(d.id) == v or d.code.lower() == v or d.name.lower() == v:
            return d
    return None


def _resolve_semester(value: str, semesters):
    v = (value or "").strip().lower()
    if not v:
        return None
    for s in semesters:
        if str(s.id) == v or s.name.lower() == v or s.name.lower().replace("semester ", "") == v:
            return s
    return None


def validate_import_rows(raw_rows: list) -> dict:
    """
    Validates normalized or raw row dicts against DB constraints and intra-batch duplicates.
    Returns summary dict with valid/invalid counts and per-row error details.
    """
    departments = Department.query.all()
    semesters = Semester.query.all()
    existing_ids = {r[0].upper() for r in db.session.query(Student.student_id).all() if r[0]}
    existing_emails = {r[0].lower() for r in db.session.query(Student.email).all() if r[0]}
    existing_user_emails = {r[0].lower() for r in db.session.query(User.email).all() if r[0]}
    all_existing_emails = existing_emails | existing_user_emails

    seen_ids = set()
    seen_emails = set()
    preview = []
    valid_count = 0
    invalid_count = 0

    for idx, raw in enumerate(raw_rows, start=1):
        row = _normalize_row(raw) if not ("full_name" in raw and "class_grade" in raw) else {
            k: str(raw.get(k) or "").strip() for k in _HEADER_ALIASES.keys()
        }
        errors = []

        full_name = row["full_name"]
        student_id = row["student_id"].upper()
        email = row["email"].lower()
        parent_email = row["parent_email"].lower()
        section = row["class_grade"]
        academic_year = row["academic_year"] or "2026-2027"

        if not full_name:
            errors.append("Student Name is required.")
        if not student_id:
            errors.append("Student ID is required.")
        if not email:
            errors.append("Email is required.")
        elif not EMAIL_RE.match(email):
            errors.append(f"Invalid email format '{email}'.")
        if not section:
            errors.append("Section / Class is required.")

        dept = _resolve_department(row["department"], departments)
        if not dept:
            codes = ", ".join(d.code for d in departments)
            errors.append(f"Department '{row['department']}' not found (use: {codes}).")

        sem = _resolve_semester(row["semester"], semesters)
        if not sem:
            names = ", ".join(s.name for s in semesters)
            errors.append(f"Semester '{row['semester']}' not found (use: {names}).")

        # Duplicate detection
        if student_id:
            if student_id in existing_ids:
                errors.append(f"Duplicate Student ID '{student_id}' already exists in database.")
            elif student_id in seen_ids:
                errors.append(f"Duplicate Student ID '{student_id}' repeated inside uploaded file.")
            seen_ids.add(student_id)

        if email:
            if email in all_existing_emails:
                errors.append(f"Duplicate Email '{email}' already exists in database.")
            elif email in seen_emails:
                errors.append(f"Duplicate Email '{email}' repeated inside uploaded file.")
            seen_emails.add(email)

        if parent_email:
            if not EMAIL_RE.match(parent_email):
                errors.append(f"Invalid parent email '{parent_email}'.")
            elif parent_email == email:
                errors.append("Parent email cannot match student email.")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            invalid_count += 1

        preview.append({
            "row_number": idx,
            "full_name": full_name,
            "student_id": student_id,
            "email": email,
            "phone": row["phone"],
            "department": dept.code if dept else row["department"],
            "department_id": dept.id if dept else None,
            "academic_year": academic_year,
            "semester": sem.name if sem else row["semester"],
            "semester_id": sem.id if sem else None,
            "class_grade": section,
            "roll_number": row["roll_number"],
            "parent_name": row["parent_name"],
            "parent_email": parent_email,
            "parent_phone": row["parent_phone"],
            "valid": is_valid,
            "errors": errors
        })

    return {
        "total": len(preview),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "rows": preview
    }


def parse_and_preview_upload(filename: str, raw_bytes: bytes) -> dict:
    _, raw_rows = read_tabular_upload(filename, raw_bytes)
    if not raw_rows:
        raise ValueError("No student data rows found below the header row.")
    if len(raw_rows) > 500:
        raise ValueError("Maximum 500 students can be imported per batch.")
    return validate_import_rows(raw_rows)


def commit_bulk_import(rows: list, acting_user, faculty=None) -> dict:
    """
    Re-validates and imports student rows individually so valid students succeed
    and invalid rows are reported accurately with reasons.
    """
    departments = Department.query.all()
    semesters = Semester.query.all()
    imported = []
    failed = []

    for idx, item in enumerate(rows, start=1):
        dept = _resolve_department(str(item.get("department_id") or item.get("department") or ""), departments)
        sem = _resolve_semester(str(item.get("semester_id") or item.get("semester") or ""), semesters)

        form_payload = {
            "full_name": item.get("full_name", ""),
            "student_id": item.get("student_id", ""),
            "email": item.get("email", ""),
            "phone": item.get("phone", ""),
            "department_id": dept.id if dept else "",
            "semester_id": sem.id if sem else "",
            "academic_year": item.get("academic_year", "2026-2027"),
            "class_grade": item.get("class_grade", ""),
            "roll_number": item.get("roll_number", ""),
            "parent_name": item.get("parent_name", ""),
            "parent_email": item.get("parent_email", ""),
            "parent_phone": item.get("parent_phone", ""),
        }

        try:
            student, parent_linked = create_student_record(form_payload, acting_user, faculty=faculty)
            imported.append({
                "row_number": item.get("row_number", idx),
                "student_id": student.student_id,
                "full_name": student.full_name,
                "parent_linked": parent_linked
            })
        except ValueError as exc:
            db.session.rollback()
            failed.append({
                "row_number": item.get("row_number", idx),
                "student_id": str(item.get("student_id") or "").upper(),
                "full_name": str(item.get("full_name") or ""),
                "error": str(exc)
            })
        except Exception:
            db.session.rollback()
            failed.append({
                "row_number": item.get("row_number", idx),
                "student_id": str(item.get("student_id") or "").upper(),
                "full_name": str(item.get("full_name") or ""),
                "error": "Unexpected error while saving student record."
            })

    return {
        "imported_count": len(imported),
        "failed_count": len(failed),
        "imported": imported,
        "failed": failed
    }
