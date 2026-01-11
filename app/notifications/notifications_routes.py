from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth.auth_dependencies import get_current_user, get_db
from .notifications_schemas import NotificationOut
from .notifications_service import (list_user_notifications,
                                    mark_notification_read)

router = APIRouter()

@router.get("/me", response_model=list[NotificationOut])
def get_my_notifications(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    return list_user_notifications(db, current_user.id)

@router.post("/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    notification = mark_notification_read(db, notification_id, current_user.id)
    if not notification:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return notification
