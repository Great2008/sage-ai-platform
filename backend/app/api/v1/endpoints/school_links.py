"""Staff endpoints for KNOVA class codes and the students linked to a class."""
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.institution_academics import _actor
from app.core.security import get_authenticated_db
from app.models.institution_academics import InstitutionClass, TeachingAssignment

router = APIRouter()
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0, O, 1 or I, so codes are easy to read out


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


class JoinCodeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expires_in_days: int = Field(default=14, ge=1, le=90)
    max_uses: int = Field(default=100, ge=1, le=500)


def _class_for(db: Session, actor, class_id: UUID) -> InstitutionClass:
    item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    ).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return item


@router.post("/classes/{class_id}/join-codes", status_code=status.HTTP_201_CREATED)
def create_join_code(class_id: UUID, request: JoinCodeCreate, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    _class_for(db, actor, class_id)
    try:
        row = db.execute(
            text(
                "INSERT INTO school_join_codes (code, institution_id, class_id, created_by_user_id, expires_at, max_uses) "
                "VALUES (:code, :institution, :class_id, :creator, now() + make_interval(days => :days), :max_uses) "
                "RETURNING code, expires_at, max_uses, uses, is_active, created_at"
            ),
            {"code": generate_code(), "institution": actor.institution_id, "class_id": class_id,
             "creator": actor.id, "days": request.expires_in_days, "max_uses": request.max_uses},
        ).mappings().one()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Could not create a code. Please try again.")
    return {"join_code": {**row, "expired": False}}


@router.get("/classes/{class_id}/join-codes")
def list_join_codes(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    _class_for(db, actor, class_id)
    rows = db.execute(
        text(
            "SELECT code, expires_at, max_uses, uses, is_active, created_at, (expires_at <= now()) AS expired "
            "FROM school_join_codes WHERE class_id = :class_id ORDER BY created_at DESC LIMIT 20"
        ),
        {"class_id": class_id},
    ).mappings().all()
    return {"join_codes": [dict(row) for row in rows]}


@router.post("/join-codes/{code}/deactivate")
def deactivate_join_code(code: str = Path(pattern=r"^[A-HJ-NP-Z2-9]{8}$"), db: Session = Depends(get_authenticated_db)):
    _actor(db, ("institution_admin",))
    done = db.execute(
        text("UPDATE school_join_codes SET is_active = false WHERE code = :code AND is_active RETURNING code"),
        {"code": code},
    ).first()
    db.commit()
    if done is None:
        raise HTTPException(status_code=404, detail="Code not found or already turned off.")
    return {"ok": True}


@router.get("/classes/{class_id}/knova-students")
def list_knova_students(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    _class_for(db, actor, class_id)
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You are not assigned to this class.")
    rows = db.execute(
        text(
            "SELECT link_ref, display_name, linked_at FROM knova_student_links "
            "WHERE class_id = :class_id AND status = 'active' ORDER BY display_name"
        ),
        {"class_id": class_id},
    ).mappings().all()
    return {"students": [{"link_ref": str(r["link_ref"]), "full_name": r["display_name"], "linked_at": r["linked_at"]} for r in rows]}
