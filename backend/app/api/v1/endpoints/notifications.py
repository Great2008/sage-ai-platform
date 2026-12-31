"""Private in-app notifications for authenticated SAGE users."""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import User
from app.models.notification import UserNotification

router = APIRouter()


def _actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_id, User.is_active.is_(True)).one_or_none()
    if actor is None:
        raise HTTPException(status_code=403, detail="Your account is not authorised to view notifications.")
    return actor


def _json(item: UserNotification) -> dict:
    return {
        "id": str(item.id),
        "type": item.notification_type,
        "title": item.title,
        "message": item.message,
        "action_url": item.action_url,
        "read_at": item.read_at.isoformat() if item.read_at else None,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


@router.get("")
def list_notifications(limit: int = 30, unread_only: bool = False,
                       db: Session = Depends(get_authenticated_db)):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100.")
    actor = _actor(db)
    query = db.query(UserNotification).filter(UserNotification.user_id == actor.id)
    if unread_only:
        query = query.filter(UserNotification.read_at.is_(None))
    rows = query.order_by(UserNotification.created_at.desc(), UserNotification.id.desc()).limit(limit).all()
    unread_count = db.query(UserNotification.id).filter(
        UserNotification.user_id == actor.id, UserNotification.read_at.is_(None)
    ).count()
    return {"notifications": [_json(item) for item in rows], "unread_count": unread_count}


@router.patch("/{notification_id}/read")
def mark_notification_read(notification_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    item = db.query(UserNotification).filter(
        UserNotification.id == notification_id, UserNotification.user_id == actor.id
    ).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if item.read_at is None:
        item.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(item)
    return {"notification": _json(item)}


@router.post("/read-all")
def mark_all_notifications_read(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    now = datetime.now(timezone.utc)
    count = db.query(UserNotification).filter(
        UserNotification.user_id == actor.id, UserNotification.read_at.is_(None)
    ).update({UserNotification.read_at: now}, synchronize_session=False)
    db.commit()
    return {"updated": count}
