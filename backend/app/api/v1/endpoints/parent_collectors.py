"""Parent self-service management of temporary child collector authorisations."""
import hashlib
import secrets
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import User

router = APIRouter()


class ParentCollectorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID
    child_auth_user_id: UUID
    collector_reads_user_id: str = Field(pattern=r"^RDS-[A-F0-9]{10}$")
    valid_until: datetime
    max_uses: int = Field(default=1, ge=1, le=20)


class ParentCollectorRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID


def guardian_actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, "Authenticated identity unavailable.")
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if not actor or not actor.is_active or actor.role not in ("guardian", "parent"):
        raise HTTPException(403, "Only an authenticated parent or guardian can manage child collectors.")
    return actor


def active_family(db: Session, school_id: UUID) -> list[dict]:
    rows = db.execute(text("""
        SELECT out_child_auth_user_id,out_child_name,out_school_link_ref
        FROM public.sage_parent_sms_children(:school)
    """), {"school": school_id}).mappings().all()
    if not rows:
        raise HTTPException(404, "No active children are linked to this parent at the selected school.")
    return [dict(row) for row in rows]


@router.get("/parent/sms-schools")
def get_parent_collector_schools(db: Session = Depends(get_authenticated_db)):
    guardian_actor(db)
    rows = db.execute(text("SELECT * FROM public.sage_parent_sms_schools()")).mappings().all()
    return {"schools": [{
        "institution_id": str(row["institution_id"]),
        "name": row["school_name"],
        "child_count": row["child_count"],
    } for row in rows]}


@router.get("/parent/collector-options")
def get_parent_collector_options(institution_id: UUID, db: Session = Depends(get_authenticated_db)):
    guardian_actor(db)
    children = active_family(db, institution_id)
    return {"children": [{
        "auth_user_id": str(row["out_child_auth_user_id"]),
        "full_name": row["out_child_name"],
    } for row in children]}


@router.get("/parent/collectors")
def list_parent_collectors(institution_id: UUID, db: Session = Depends(get_authenticated_db)):
    guardian_actor(db)
    active_family(db, institution_id)
    rows = db.execute(text("SELECT * FROM public.sage_parent_list_collectors(:school)"),
                      {"school": institution_id}).mappings().all()
    return {"authorisations": [{
        **dict(row),
        "authorization_id": str(row["authorization_id"]),
        "child_auth_user_id": str(row["child_auth_user_id"]),
    } for row in rows]}


@router.post("/parent/collectors")
def request_parent_collector(body: ParentCollectorRequest, db: Session = Depends(get_authenticated_db)):
    guardian = guardian_actor(db)
    if body.valid_until.tzinfo is None:
        raise HTTPException(422, "Choose a timezone-aware expiry date.")
    children = active_family(db, body.institution_id)
    child = next((row for row in children if row["out_child_auth_user_id"] == body.child_auth_user_id), None)
    if not child:
        raise HTTPException(404, "This child is not actively linked to your READS account at the selected school.")
    raw_credential = secrets.token_urlsafe(32)
    credential_hash = hashlib.sha256(raw_credential.encode()).hexdigest()
    try:
        result = db.execute(text("""
            SELECT * FROM public.sage_request_guardian_collector(
              :guardian,:child,:school_link,:collector,:credential_hash,
              :valid_from,:valid_until,:max_uses
            )
        """), {
            "guardian": guardian.auth_user_id,
            "child": body.child_auth_user_id,
            "school_link": child["out_school_link_ref"],
            "collector": body.collector_reads_user_id,
            "credential_hash": credential_hash,
            "valid_from": datetime.now(timezone.utc),
            "valid_until": body.valid_until,
            "max_uses": body.max_uses,
        }).mappings().one()
        db.commit()
    except Exception as error:
        db.rollback()
        code = getattr(getattr(error, "orig", None), "sqlstate", None)
        if code == "42501":
            raise HTTPException(403, "You are not authorised for this child at the selected school.")
        if code == "22023":
            raise HTTPException(422, "Collector READS ID or authorisation period is invalid.")
        raise
    return {
        "requested": True,
        "authorization_id": str(result["out_authorization_id"]),
        "status": "pending_school",
        "collector_credential": raw_credential,
        "message": "The school must approve this temporary collector credential before it can be used. Save it now; it is shown only once.",
    }


@router.post("/parent/collectors/{authorization_id}/revoke")
def revoke_parent_collector(
    authorization_id: UUID,
    body: ParentCollectorRevokeRequest,
    db: Session = Depends(get_authenticated_db),
):
    guardian_actor(db)
    active_family(db, body.institution_id)
    revoked = db.execute(text("SELECT public.sage_parent_revoke_collector(:authorization)"),
                         {"authorization": authorization_id}).scalar()
    if not revoked:
        raise HTTPException(409, "This collector authorisation is no longer pending or active.")
    db.commit()
    return {"revoked": True, "authorization_id": str(authorization_id)}
