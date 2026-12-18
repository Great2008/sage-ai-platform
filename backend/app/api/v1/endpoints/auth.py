from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import User

router = APIRouter()


@router.get("/me")
def read_authenticated_user(db: Session = Depends(get_authenticated_db)):
    """Return the account identity and database-managed role for this session."""
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()

    return {
        "id": str(auth_user_id),
        "email": user.email if user else db.info["sage_claims"].get("email"),
        "role": user.role if user and user.is_active else None,
        "active": bool(user and user.is_active),
        "authenticated": True,
    }
