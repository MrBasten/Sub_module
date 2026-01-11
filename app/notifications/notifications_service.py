from datetime import datetime

from sqlalchemy.orm import Session

from ..models import Notification, User
from .email_client import send_email


def create_notification(
    db: Session,
    user_id: int,
    type: str,
    message: str,
    commit: bool = True,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        type=type,
        message=message,
    )
    db.add(notification)
    user = db.query(User).filter(User.id == user_id).first()
    if user and user.email:
        subject = f"Notification: {type}"
        send_email(user.email, subject, message)
    if commit:
        db.commit()
        db.refresh(notification)
    return notification

def list_user_notifications(db: Session, user_id: int):
    return db.query(Notification).filter(Notification.user_id == user_id).order_by(Notification.created_at.desc()).all()

def mark_notification_read(db: Session, notification_id: int, user_id: int):
    notification = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user_id)
        .first()
    )
    if not notification:
        return None
    notification.read_at = datetime.utcnow()
    db.commit()
    db.refresh(notification)
    return notification
