"""
Audit Logging & Safe Notification Utilities
"""

from datetime import datetime, timedelta
from flask import request, session
from models import db, ActivityLog, Notification


def log_activity(action: str, details: str = "", user=None):
    """Records a system activity log entry safely without breaking caller transactions."""
    try:
        user_id = user.id if user else session.get("user_id")
        username = user.username if user else session.get("username")
        user_role = user.role if user else session.get("role")
        ip_addr = request.remote_addr if request else None

        entry = ActivityLog(
            user_id=user_id,
            username=username or "anonymous",
            user_role=user_role or "system",
            action=action[:80],
            details=(details or "")[:300],
            ip_address=ip_addr
        )
        db.session.add(entry)
    except Exception:
        pass


def create_notification_safe(user_id: int, title: str, message: str, notification_type: str = "General", dedupe_hours: int = 12):
    """Creates an in-app notification while avoiding duplicate spam within dedupe_hours."""
    if not user_id:
        return None
    since = datetime.utcnow() - timedelta(hours=dedupe_hours)
    exists = Notification.query.filter(
        Notification.user_id == user_id,
        Notification.title == title,
        Notification.created_at >= since
    ).first()
    if exists:
        return exists

    notif = Notification(
        user_id=user_id,
        title=title[:150],
        message=message,
        notification_type=notification_type
    )
    db.session.add(notif)
    return notif
