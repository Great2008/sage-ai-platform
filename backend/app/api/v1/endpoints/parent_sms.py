"""Parent-controlled phone verification and attendance SMS consent."""
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.core.config import get_settings
from app.models.identity import User
from app.services.sms_gateway import is_valid_nigerian_phone, send_transactional_sms

router = APIRouter()


class PhoneVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID
    phone_number: str = Field(pattern=r"^\+234[789][01]\d{8}$")


class PhoneVerificationConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID
    phone_number: str = Field(pattern=r"^\+234[789][01]\d{8}$")
    code: str = Field(pattern=r"^\d{6}$")
    arrival: bool = False
    departure: bool = False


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


class ParentSmsPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID
    arrival: bool = False
    departure: bool = False


def otp_digest(guardian_id: UUID, school_id: UUID, phone_number: str, code: str) -> str:
    secret = get_settings().SAGE_ID_QR_SECRET
    if not secret or len(secret) < 32:
        raise HTTPException(503, "READS phone verification is not configured.")
    payload = f"reads-parent-sms-otp|{guardian_id}|{school_id}|{phone_number}|{code}".encode()
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def guardian_actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, "Authenticated identity unavailable.")
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if not actor or not actor.is_active or actor.role not in ("guardian", "parent"):
        raise HTTPException(403, "Only an authenticated parent or guardian can manage family SMS consent.")
    return actor


def require_active_family(db: Session, guardian_id: UUID, school_id: UUID) -> list[UUID]:
    children = db.execute(text("SELECT out_child_auth_user_id AS child_auth_user_id FROM public.sage_parent_sms_children(:school)"),
                          {"school": school_id}).scalars().all()
    if not children:
        raise HTTPException(404, "No active children are linked to this parent at the selected school.")
    return list(children)


def audit_consent(db: Session, school_id: UUID, guardian_id: UUID, child_ids: list[UUID], action: str, phone: str, event_types: list[str]):
    for child_id in child_ids:
        for event_type in event_types:
            db.execute(text("""
              INSERT INTO public.reads_parent_sms_consent_events
                (guardian_auth_user_id,child_auth_user_id,institution_id,event_type,action,phone_suffix)
              VALUES(:guardian,:child,:school,:event,:action,:suffix)
            """), {"guardian": guardian_id, "child": child_id, "school": school_id,
                   "event": event_type, "action": action, "suffix": phone[-4:] if phone else "****"})


@router.get("/parent/sms-schools")
def get_parent_sms_schools(db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    rows = db.execute(text("SELECT * FROM public.sage_parent_sms_schools()")).mappings().all()
    return {"schools": [{"institution_id": str(row["institution_id"]),
                         "name": row["school_name"], "child_count": row["child_count"]} for row in rows]}


@router.get("/parent/collector-options")
def get_parent_collector_options(institution_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    children = require_active_family(db, actor.auth_user_id, institution_id)
    rows = db.execute(text("SELECT out_child_auth_user_id AS child_auth_user_id,out_child_name AS child_name FROM public.sage_parent_sms_children(:school)"),
                      {"school": institution_id}).mappings().all()
    return {"children": [{"auth_user_id": str(row["child_auth_user_id"]), "full_name": row["child_name"]}
                         for row in rows]}


@router.get("/parent/collectors")
def list_parent_collectors(institution_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    require_active_family(db, actor.auth_user_id, institution_id)
    rows = db.execute(text("SELECT * FROM public.sage_parent_list_collectors(:school)"),
                      {"school": institution_id}).mappings().all()
    return {"authorisations": [{**dict(row), "authorization_id": str(row["authorization_id"]),
        "child_auth_user_id": str(row["child_auth_user_id"])} for row in rows]}


@router.post("/parent/collectors")
def request_parent_collector(body: ParentCollectorRequest, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    if body.valid_until.tzinfo is None:
        raise HTTPException(422, "Choose a timezone-aware expiry date.")
    link_ref = db.execute(text("""
      SELECT knova_link_ref FROM public.reads_guardian_school_access
      WHERE guardian_auth_user_id=:guardian AND child_auth_user_id=:child
        AND institution_id=:school AND status='active'
    """), {"guardian": actor.auth_user_id, "child": body.child_auth_user_id,
           "school": body.institution_id}).scalar()
    if not link_ref:
        raise HTTPException(404, "This child is not actively linked to your READS account at the selected school.")
    raw_credential = secrets.token_urlsafe(32)
    credential_hash = hashlib.sha256(raw_credential.encode()).hexdigest()
    valid_from = datetime.now(timezone.utc)
    try:
        result = db.execute(text("""
          SELECT * FROM public.sage_request_guardian_collector(
            :guardian,:child,:school_link,:collector,:credential_hash,
            :valid_from,:valid_until,:max_uses
          )
        """), {"guardian": actor.auth_user_id, "child": body.child_auth_user_id,
               "school_link": link_ref, "collector": body.collector_reads_user_id,
               "credential_hash": credential_hash, "valid_from": valid_from,
               "valid_until": body.valid_until, "max_uses": body.max_uses}).mappings().one()
        db.commit()
    except Exception as error:
        db.rollback()
        code = getattr(getattr(error, "orig", None), "sqlstate", None)
        if code == "42501":
            raise HTTPException(403, "You are not authorised for this child at the selected school.")
        if code == "22023":
            raise HTTPException(422, "Collector READS ID or authorisation period is invalid.")
        raise
    return {"requested": True, "authorization_id": str(result["out_authorization_id"]),
            "status": "pending_school", "collector_credential": raw_credential,
            "message": "The school must approve this temporary collector credential before it can be used. Save the credential now; it is shown only once."}


@router.post("/parent/collectors/{authorization_id}/revoke")
def revoke_parent_collector(authorization_id: UUID, body: ParentCollectorRevokeRequest,
                            db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    require_active_family(db, actor.auth_user_id, body.institution_id)
    revoked = db.execute(text("SELECT public.sage_parent_revoke_collector(:authorization)"),
                         {"authorization": authorization_id}).scalar()
    if not revoked:
        raise HTTPException(409, "This collector authorisation is no longer pending or active.")
    db.commit()
    return {"revoked": True, "authorization_id": str(authorization_id)}


@router.get("/parent/sms-preferences")
def get_parent_sms_preferences(institution_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    children = db.execute(text("SELECT out_child_auth_user_id AS child_auth_user_id,out_child_name AS child_name FROM public.sage_parent_sms_children(:school)"),
                          {"school": institution_id}).mappings().all()
    if not children:
        raise HTTPException(404, "No active children are linked to this school.")
    rows = db.execute(text("""
      SELECT c.child_auth_user_id,ch.out_child_name AS full_name,c.phone_number,c.event_type,
             c.consented_at,c.withdrawn_at,
             (c.withdrawn_at IS NULL) AS enabled
      FROM public.reads_parent_sms_consents c
      JOIN public.sage_parent_sms_children(:school) ch ON ch.out_child_auth_user_id=c.child_auth_user_id
      WHERE c.guardian_auth_user_id=:guardian AND c.institution_id=:school
      ORDER BY ch.out_child_name,c.event_type
    """), {"guardian": actor.auth_user_id, "school": institution_id}).mappings().all()
    return {"children": [{"auth_user_id": str(child["child_auth_user_id"]), "full_name": child["child_name"]} for child in children],
            "preferences": [dict(row) for row in rows]}


@router.post("/parent/sms-phone/request")
def request_parent_phone_verification(body: PhoneVerificationRequest, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    require_active_family(db, actor.auth_user_id, body.institution_id)
    if not is_valid_nigerian_phone(body.phone_number):
        raise HTTPException(422, "Enter a valid Nigerian mobile number in +234 format.")
    recent = db.execute(text("""
      SELECT last_sent_at FROM public.reads_parent_sms_verifications
      WHERE guardian_auth_user_id=:guardian AND institution_id=:school
        AND last_sent_at>now()-interval '60 seconds'
      ORDER BY created_at DESC LIMIT 1
    """), {"guardian": actor.auth_user_id, "school": body.institution_id}).scalar()
    if recent:
        raise HTTPException(429, "Please wait at least 60 seconds before requesting another code.")
    hourly_requests = db.execute(text("""
      SELECT count(*) FROM public.reads_parent_sms_verifications
      WHERE guardian_auth_user_id=:guardian AND institution_id=:school
        AND created_at>now()-interval '1 hour'
    """), {"guardian": actor.auth_user_id, "school": body.institution_id}).scalar() or 0
    daily_requests = db.execute(text("""
      SELECT count(*) FROM public.reads_parent_sms_verifications
      WHERE guardian_auth_user_id=:guardian AND institution_id=:school
        AND created_at>now()-interval '1 day'
    """), {"guardian": actor.auth_user_id, "school": body.institution_id}).scalar() or 0
    if hourly_requests >= 5 or daily_requests >= 10:
        raise HTTPException(429, "Verification SMS limit reached. Please try again later.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    digest = otp_digest(actor.auth_user_id, body.institution_id, body.phone_number, code)
    reference = "parent-otp:" + str(uuid4())
    debited = db.execute(text("""
      SELECT public.sage_debit_sms_wallet(:school,1,:reference,'Parent phone verification SMS')
    """), {"school": body.institution_id, "reference": reference}).scalar()
    if not debited:
        db.rollback()
        raise HTTPException(402, "The school's SMS units are exhausted. Ask the school to top up before verifying your number.")
    db.execute(text("""
      UPDATE public.reads_parent_sms_verifications SET expires_at=now()
      WHERE guardian_auth_user_id=:guardian AND institution_id=:school AND verified_at IS NULL
    """), {"guardian": actor.auth_user_id, "school": body.institution_id})
    db.execute(text("""
      INSERT INTO public.reads_parent_sms_verifications
        (guardian_auth_user_id,institution_id,phone_number,code_hash,expires_at)
      VALUES(:guardian,:school,:phone,:hash,now()+interval '5 minutes')
    """), {"guardian": actor.auth_user_id, "school": body.institution_id,
           "phone": body.phone_number, "hash": digest})
    db.commit()
    try:
        result = send_transactional_sms(body.phone_number, f"Your READS verification code is {code}. It expires in 5 minutes. Do not share it.")
    except RuntimeError:
        db.execute(text("SELECT public.sage_refund_parent_verification_sms(:school,:reference)"),
                   {"school": body.institution_id, "reference": reference})
        db.execute(text("UPDATE public.reads_parent_sms_verifications SET expires_at=now() WHERE guardian_auth_user_id=:guardian AND institution_id=:school AND phone_number=:phone AND verified_at IS NULL"), {"guardian": actor.auth_user_id, "school": body.institution_id, "phone": body.phone_number})
        db.commit()
        raise HTTPException(503, "Phone verification SMS is temporarily unavailable. Please try again later.")
    except httpx.HTTPStatusError as exc:
        if 400 <= exc.response.status_code < 500:
            db.execute(text("SELECT public.sage_refund_parent_verification_sms(:school,:reference)"),
                       {"school": body.institution_id, "reference": reference})
        db.execute(text("UPDATE public.reads_parent_sms_verifications SET expires_at=now() WHERE guardian_auth_user_id=:guardian AND institution_id=:school AND phone_number=:phone AND verified_at IS NULL"), {"guardian": actor.auth_user_id, "school": body.institution_id, "phone": body.phone_number})
        db.commit()
        raise HTTPException(502, "The SMS provider could not complete phone verification.")
    except Exception:
        # The provider may have accepted the SMS before a network failure; retain the charge.
        db.execute(text("UPDATE public.reads_parent_sms_verifications SET expires_at=now() WHERE guardian_auth_user_id=:guardian AND institution_id=:school AND phone_number=:phone AND verified_at IS NULL"), {"guardian": actor.auth_user_id, "school": body.institution_id, "phone": body.phone_number})
        db.commit()
        raise HTTPException(503, "Phone verification result is uncertain. Wait before requesting another code.")
    if not result.accepted:
        db.execute(text("SELECT public.sage_refund_parent_verification_sms(:school,:reference)"),
                   {"school": body.institution_id, "reference": reference})
        db.execute(text("UPDATE public.reads_parent_sms_verifications SET expires_at=now() WHERE guardian_auth_user_id=:guardian AND institution_id=:school AND phone_number=:phone AND verified_at IS NULL"), {"guardian": actor.auth_user_id, "school": body.institution_id, "phone": body.phone_number})
        db.commit()
        raise HTTPException(502, "The SMS provider did not accept the verification message.")
    return {"sent": True, "expires_in_seconds": 300, "resend_after_seconds": 60}


@router.post("/parent/sms-phone/confirm")
def confirm_parent_phone(body: PhoneVerificationConfirm, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    children = require_active_family(db, actor.auth_user_id, body.institution_id)
    if not body.arrival and not body.departure:
        raise HTTPException(422, "Choose at least one notification type.")
    row = db.execute(text("""
      SELECT id,code_hash,attempts FROM public.reads_parent_sms_verifications
      WHERE guardian_auth_user_id=:guardian AND institution_id=:school
        AND phone_number=:phone AND verified_at IS NULL AND expires_at>now()
      ORDER BY created_at DESC LIMIT 1 FOR UPDATE
    """), {"guardian": actor.auth_user_id, "school": body.institution_id,
           "phone": body.phone_number}).mappings().first()
    if not row or row["attempts"] >= 5:
        raise HTTPException(400, "Verification code is invalid or expired. Request a new code.")
    digest = otp_digest(actor.auth_user_id, body.institution_id, body.phone_number, body.code)
    if not secrets.compare_digest(digest, row["code_hash"]):
        db.execute(text("UPDATE public.reads_parent_sms_verifications SET attempts=attempts+1 WHERE id=:id"),
                   {"id": row["id"]})
        db.commit()
        raise HTTPException(400, "Verification code is invalid or expired.")
    db.execute(text("UPDATE public.reads_parent_sms_verifications SET verified_at=now() WHERE id=:id"),
               {"id": row["id"]})
    for child_id in children:
        for event_type, enabled in (("arrived", body.arrival), ("departed", body.departure)):
            if enabled:
                db.execute(text("""
                  INSERT INTO public.reads_parent_sms_consents
                    (guardian_auth_user_id,child_auth_user_id,institution_id,phone_number,event_type,consented_at,withdrawn_at,updated_at)
                  VALUES(:guardian,:child,:school,:phone,:event,now(),NULL,now())
                  ON CONFLICT(institution_id,guardian_auth_user_id,child_auth_user_id,event_type)
                  DO UPDATE SET phone_number=EXCLUDED.phone_number,consented_at=now(),withdrawn_at=NULL,updated_at=now()
                """), {"guardian": actor.auth_user_id, "child": child_id, "school": body.institution_id,
                       "phone": body.phone_number, "event": event_type})
                db.execute(text("""
                  INSERT INTO public.reads_school_sms_recipients
                    (institution_id,child_auth_user_id,guardian_auth_user_id,event_type,phone_number,enabled,consent_confirmed,updated_by)
                  VALUES(:school,:child,:guardian,:event,:phone,true,true,:guardian)
                  ON CONFLICT(institution_id,child_auth_user_id,guardian_auth_user_id,event_type)
                  DO UPDATE SET phone_number=EXCLUDED.phone_number,enabled=true,consent_confirmed=true,
                    updated_by=EXCLUDED.updated_by,updated_at=now()
                """), {"school": body.institution_id, "child": child_id, "guardian": actor.auth_user_id,
                       "event": event_type, "phone": body.phone_number})
            else:
                db.execute(text("""
                  UPDATE public.reads_parent_sms_consents SET withdrawn_at=now(),updated_at=now()
                  WHERE institution_id=:school AND guardian_auth_user_id=:guardian
                    AND child_auth_user_id=:child AND event_type=:event AND withdrawn_at IS NULL
                """), {"school": body.institution_id, "guardian": actor.auth_user_id,
                       "child": child_id, "event": event_type})
                db.execute(text("""
                  UPDATE public.reads_school_sms_recipients SET enabled=false,consent_confirmed=false,updated_by=:guardian,updated_at=now()
                  WHERE institution_id=:school AND guardian_auth_user_id=:guardian
                    AND child_auth_user_id=:child AND event_type=:event
                """), {"school": body.institution_id, "guardian": actor.auth_user_id,
                       "child": child_id, "event": event_type})
    selected_events = (["arrived"] if body.arrival else []) + (["departed"] if body.departure else [])
    withdrawn_events = (["departed"] if body.arrival else []) + (["arrived"] if body.departure else [])
    audit_consent(db, body.institution_id, actor.auth_user_id, children, "consented", body.phone_number, selected_events)
    if withdrawn_events:
        audit_consent(db, body.institution_id, actor.auth_user_id, children, "withdrawn", "", withdrawn_events)
    db.commit()
    return {"verified": True, "children_updated": len(children), "arrival": body.arrival, "departure": body.departure}


@router.post("/parent/sms-preferences/withdraw")
def withdraw_parent_sms_consent(body: ParentSmsPreferences, db: Session = Depends(get_authenticated_db)):
    actor = guardian_actor(db)
    children = require_active_family(db, actor.auth_user_id, body.institution_id)
    if not body.arrival and not body.departure:
        raise HTTPException(422, "Choose arrival and/or departure notifications to withdraw.")
    events = (["arrived"] if body.arrival else []) + (["departed"] if body.departure else [])
    for child_id in children:
        for event_type in events:
            db.execute(text("""
              UPDATE public.reads_parent_sms_consents SET withdrawn_at=now(),updated_at=now()
              WHERE institution_id=:school AND guardian_auth_user_id=:guardian
                AND child_auth_user_id=:child AND event_type=:event AND withdrawn_at IS NULL
            """), {"school": body.institution_id, "guardian": actor.auth_user_id,
                   "child": child_id, "event": event_type})
            db.execute(text("""
              UPDATE public.reads_school_sms_recipients SET enabled=false,consent_confirmed=false,
                updated_by=:guardian,updated_at=now()
              WHERE institution_id=:school AND guardian_auth_user_id=:guardian
                AND child_auth_user_id=:child AND event_type=:event
            """), {"school": body.institution_id, "guardian": actor.auth_user_id,
                   "child": child_id, "event": event_type})
    audit_consent(db, body.institution_id, actor.auth_user_id, children, "withdrawn", "", events)
    db.commit()
    return {"withdrawn": True, "children_updated": len(children), "events": events}
