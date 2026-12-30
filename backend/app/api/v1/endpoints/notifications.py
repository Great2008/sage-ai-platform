import hmac\nimport os\nfrom datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import text\nfrom sqlalchemy.orm import Session

from app.core.security import get_authenticated_db\nfrom app.core.database import get_db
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
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    unread_only: bool = False,
    db: Session = Depends(get_authenticated_db),
):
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



@router.post("/internal/dispatch-due-reminders", include_in_schema=False)
def dispatch_due_reminders(
    reminder_secret: str | None = Header(default=None, alias="X-SAGE-Reminder-Secret"),
    db: Session = Depends(get_db),
):
    """Internal scheduled job; creates only in-app reminders, never SMS."""
    expected = os.getenv("SAGE_LEARNER_REMINDER_SECRET", "")
    if len(expected) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Learner reminder dispatch is not configured.",
        )
    if not reminder_secret or not hmac.compare_digest(reminder_secret, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid reminder dispatch credentials.")
    inserted = db.execute(
        text("SELECT public.sage_create_due_soon_notifications()")
    ).scalar_one()
    db.commit()
    return {"created": int(inserted), "channel": "in_app"}
