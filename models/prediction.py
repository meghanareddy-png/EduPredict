"""
Prediction, Feedback, and Notification Models
"""

from datetime import datetime
from models import db

class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    predicted_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    performance_category = db.Column(db.String(50), nullable=False)  # 'Distinction', 'First Class', 'Second Class', 'Remedial'
    risk_level = db.Column(db.String(20), nullable=False, index=True)  # 'Low', 'Medium', 'High'
    model_version = db.Column(db.String(50), default="v1.0-rf-regressor")
    weak_areas = db.Column(db.Text, nullable=True)  # JSON or comma-separated subjects
    recommendations = db.Column(db.Text, nullable=True)  # JSON or pipe-separated advice
    input_features = db.Column(db.Text, nullable=True)  # JSON string of input features
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class FacultyFeedback(db.Model):
    __tablename__ = "faculty_feedback"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False)
    feedback_text = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default="Academic Progress")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), default="General")  # 'Risk', 'Attendance', 'Marks', 'Assignment', 'Exam', 'Feedback', 'Announcement'
    recipient_role = db.Column(db.String(20), nullable=True, index=True)
    risk_level = db.Column(db.String(20), nullable=True, index=True)  # 'Low', 'Medium', 'High'
    event_key = db.Column(db.String(180), nullable=True, index=True)
    reasons = db.Column(db.Text, nullable=True)
    recommendations = db.Column(db.Text, nullable=True)
    is_risk_alert = db.Column(db.Boolean, default=False, index=True)
    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    student = db.relationship("Student", foreign_keys=[student_id])

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "type": self.notification_type,
            "recipient_role": self.recipient_role,
            "student_id": self.student_id,
            "student_name": self.student.full_name if self.student else None,
            "student_code": self.student.student_id if self.student else None,
            "risk_level": self.risk_level,
            "reasons": self.reasons,
            "recommendations": self.recommendations,
            "is_risk_alert": bool(self.is_risk_alert),
            "is_read": bool(self.is_read),
            "created_at": self.created_at.strftime("%b %d, %Y %H:%M") if self.created_at else None,
            "short_time": self.created_at.strftime("%b %d, %H:%M") if self.created_at else None
        }


class RiskAlert(db.Model):
    __tablename__ = "risk_alerts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    event_key = db.Column(db.String(180), unique=True, nullable=False, index=True)
    previous_risk = db.Column(db.String(20), nullable=True)
    risk_level = db.Column(db.String(20), nullable=False, index=True)
    predicted_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    performance_category = db.Column(db.String(50), nullable=False)
    reasons = db.Column(db.Text, nullable=True)
    weak_subjects = db.Column(db.Text, nullable=True)
    recommendations = db.Column(db.Text, nullable=True)
    model_version = db.Column(db.String(50), default="v2.0-scikit-ensemble")
    recipients_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    student = db.relationship("Student", foreign_keys=[student_id])
    interventions = db.relationship("RiskIntervention", backref="alert", cascade="all, delete-orphan", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.full_name if self.student else None,
            "student_code": self.student.student_id if self.student else None,
            "department": self.student.department.code if (self.student and self.student.department) else None,
            "previous_risk": self.previous_risk,
            "risk_level": self.risk_level,
            "predicted_percentage": float(self.predicted_percentage),
            "performance_category": self.performance_category,
            "reasons": self.reasons,
            "weak_subjects": self.weak_subjects,
            "recommendations": self.recommendations,
            "model_version": self.model_version,
            "recipients_count": self.recipients_count,
            "created_at": self.created_at.strftime("%b %d, %Y %H:%M") if self.created_at else None
        }


class RiskIntervention(db.Model):
    __tablename__ = "risk_interventions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_id = db.Column(db.Integer, db.ForeignKey("risk_alerts.id", ondelete="SET NULL"), nullable=True)
    status = db.Column(db.String(30), default="Pending", nullable=False, index=True)  # 'Pending', 'In Progress', 'Resolved', 'Escalated'
    notes = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship("Student", foreign_keys=[student_id])
    faculty = db.relationship("Faculty", foreign_keys=[faculty_id])

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.full_name if self.student else None,
            "faculty_name": self.faculty.full_name if self.faculty else None,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.strftime("%b %d, %Y %H:%M") if self.created_at else None,
            "updated_at": self.updated_at.strftime("%b %d, %Y %H:%M") if self.updated_at else None
        }


class StudyTask(db.Model):
    __tablename__ = "study_tasks"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(180), nullable=False)
    task_type = db.Column(db.String(40), default="Study")  # 'Study', 'Revision', 'Assignment', 'Practice'
    target_hours = db.Column(db.Float, default=1.0)
    due_date = db.Column(db.Date, nullable=True, index=True)
    priority = db.Column(db.String(20), default="Medium")  # 'High', 'Medium', 'Low'
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    subject = db.relationship("Subject")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "subject_name": self.subject.name if self.subject else "General",
            "task_type": self.task_type,
            "target_hours": self.target_hours,
            "due_date": self.due_date.strftime("%Y-%m-%d") if self.due_date else None,
            "priority": self.priority,
            "is_completed": self.is_completed
        }


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    username = db.Column(db.String(80), nullable=True)
    user_role = db.Column(db.String(20), nullable=True, index=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    details = db.Column(db.String(300), nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username or "system",
            "user_role": self.user_role or "system",
            "action": self.action,
            "details": self.details,
            "created_at": self.created_at.strftime("%b %d, %Y %H:%M") if self.created_at else None
        }
