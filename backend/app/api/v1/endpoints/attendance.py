import secrets
import binascii
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.security import get_authenticated_db
from app.models.identity import User

router = APIRouter()


class AttendanceSettingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sms_on_arrival: bool = False
    sms_on_departure: bool = False
    timezone_name: str = Field(default="Africa/Lagos", min_length=3, max_length=64)


class AttendanceRecordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_auth_user_ids: list[UUID] = Field(min_length=1, max_length=100)
    event_type: str = Field(pattern=r"^(arrived|departed)$")
    source: str = Field(default="manual", pattern=r"^(manual|id_card|bulk)$")


class AttendanceScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    qr_token: str = Field(min_length=40, max_length=200)
    event_type: str = Field(pattern=r"^(arrived|departed)$")


def attendance_actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, "Authenticated identity unavailable.")
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if not actor or not actor.is_active or actor.role not in ("institution_admin", "teacher") or not actor.institution_id:
        raise HTTPException(403, "Only authorised school staff can record attendance.")
    return actor


def family_students(db: Session, school_id: UUID, student_id: UUID) -> list[dict]:
    rows = db.execute(text("""
      SELECT DISTINCT sibling.auth_user_id, sibling.full_name,
             ident.reads_user_id,
             EXISTS(SELECT 1 FROM public.reads_id_cards card
                    WHERE card.auth_user_id=sibling.auth_user_id
                      AND card.institution_id=:school AND card.category='student'
                      AND card.status='active'
                      AND (card.expires_at IS NULL OR card.expires_at>now())) AS has_active_card
      FROM public.reads_guardian_school_access anchor
      JOIN public.reads_guardian_school_access relation
        ON relation.guardian_auth_user_id=anchor.guardian_auth_user_id
       AND relation.institution_id=anchor.institution_id AND relation.status='active'
      JOIN public.users sibling ON sibling.auth_user_id=relation.child_auth_user_id
       AND sibling.institution_id=:school AND sibling.role='student' AND sibling.is_active=true
      LEFT JOIN public.reads_identity_credentials ident ON ident.auth_user_id=sibling.auth_user_id
      WHERE anchor.child_auth_user_id=:student AND anchor.institution_id=:school
        AND anchor.status='active'
      ORDER BY sibling.full_name
    """), {"school":school_id,"student":student_id}).mappings().all()
    return [{"auth_user_id":str(r["auth_user_id"]),"full_name":r["full_name"],
             "reads_user_id":r["reads_user_id"],"has_active_card":r["has_active_card"]} for r in rows]


@router.get("/attendance/settings")
def get_attendance_settings(db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403,"Only school administrators can view or change SMS settings.")
    row=db.execute(text("""SELECT sms_on_arrival,sms_on_departure,timezone_name FROM public.reads_school_attendance_settings
      WHERE institution_id=:school"""),{"school":actor.institution_id}).mappings().first()
    return dict(row) if row else {"sms_on_arrival":False,"sms_on_departure":False,"timezone_name":"Africa/Lagos"}


@router.put("/attendance/settings")
def update_attendance_settings(body: AttendanceSettingsRequest, db: Session = Depends(get_authenticated_db)):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    actor=attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403,"Only school administrators can change SMS settings.")
    try:
        ZoneInfo(body.timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422,"Enter a valid IANA school timezone.")
    db.execute(text("""INSERT INTO public.reads_school_attendance_settings
      (institution_id,sms_on_arrival,sms_on_departure,timezone_name,updated_by)
      VALUES(:school,:arrival,:departure,:timezone,:actor)
      ON CONFLICT(institution_id) DO UPDATE SET sms_on_arrival=EXCLUDED.sms_on_arrival,
        sms_on_departure=EXCLUDED.sms_on_departure,timezone_name=EXCLUDED.timezone_name,
        updated_by=EXCLUDED.updated_by,updated_at=now()"""),
      {"school":actor.institution_id,"arrival":body.sms_on_arrival,
       "departure":body.sms_on_departure,"timezone":body.timezone_name,"actor":actor.auth_user_id})
    db.commit()
    return {"sms_on_arrival":body.sms_on_arrival,"sms_on_departure":body.sms_on_departure,
            "timezone_name":body.timezone_name}


@router.get("/attendance/students")
def search_attendance_students(q: str = "", db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    term=q.strip()
    rows=db.execute(text("""
      SELECT u.auth_user_id,u.full_name,u.email,i.reads_user_id,
        (SELECT max(e.event_at) FROM public.reads_student_attendance_events e
         WHERE e.institution_id=:school AND e.student_auth_user_id=u.auth_user_id) AS last_event_at,
        (SELECT e.event_type FROM public.reads_student_attendance_events e
         WHERE e.institution_id=:school AND e.student_auth_user_id=u.auth_user_id
         ORDER BY e.event_at DESC LIMIT 1) AS last_event_type
      FROM public.users u
      LEFT JOIN public.reads_identity_credentials i ON i.auth_user_id=u.auth_user_id
      WHERE u.institution_id=:school AND u.role='student' AND u.is_active=true
        AND (:term='' OR u.full_name ILIKE :like OR u.email ILIKE :like OR i.reads_user_id ILIKE :like)
      ORDER BY u.full_name LIMIT 250
    """),{"school":actor.institution_id,"term":term,"like":"%"+term+"%"}).mappings().all()
    return {"students":[{"auth_user_id":str(r["auth_user_id"]),"full_name":r["full_name"],
      "email":r["email"],"reads_user_id":r["reads_user_id"],
      "last_event_at":r["last_event_at"].isoformat() if r["last_event_at"] else None,
      "last_event_type":r["last_event_type"]} for r in rows]}


@router.get("/attendance/family/{student_auth_user_id}")
def get_student_family(student_auth_user_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    exists=db.execute(text("""SELECT 1 FROM public.users WHERE auth_user_id=:student
      AND institution_id=:school AND role='student' AND is_active=true"""),
      {"student":student_auth_user_id,"school":actor.institution_id}).first()
    if not exists: raise HTTPException(404,"Student not found in this school.")
    return {"students":family_students(db,actor.institution_id,student_auth_user_id)}


def require_attendance_card_service(db: Session, school_id: UUID) -> None:
    enabled=db.execute(text("""SELECT enabled FROM public.reads_school_service_permissions
      WHERE institution_id=:school AND service_code='attendance' AND audience='student'"""),
      {"school":school_id}).scalar()
    if not enabled:
        raise HTTPException(403,"The school has not enabled student ID-card attendance verification.")


def _verify_qr(token: str) -> UUID:
    import base64, hashlib, hmac
    from app.core.config import get_settings
    secret=get_settings().SAGE_ID_QR_SECRET
    if not secret or len(secret)<32:
        raise HTTPException(503,"ID card QR signing secret is not configured.")
    try:
        raw,signature=token.split(".",1)
        card_id=UUID(raw)
        supplied=base64.urlsafe_b64decode(signature+"="*((4-len(signature)%4)%4))
        expected=hmac.new(secret.encode(),raw.encode(),hashlib.sha256).digest()
    except (ValueError,TypeError,binascii.Error):
        raise HTTPException(400,"Invalid ID card QR credential.")
    if not hmac.compare_digest(supplied,expected):
        raise HTTPException(401,"Invalid ID card QR signature.")
    return card_id


@router.post("/attendance/scan")
def scan_student_card(body: AttendanceScanRequest, db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    require_attendance_card_service(db,actor.institution_id)
    card_id=_verify_qr(body.qr_token)
    card=db.execute(text("""SELECT c.auth_user_id,c.category,c.status,c.expires_at,u.full_name
      FROM public.reads_id_cards c JOIN public.users u ON u.auth_user_id=c.auth_user_id
      WHERE c.id=:card AND c.institution_id=:school"""),
      {"card":card_id,"school":actor.institution_id}).mappings().first()
    if not card or card["category"]!="student" or card["status"]!="active" or (card["expires_at"] and card["expires_at"]<=datetime.now(timezone.utc)):
        raise HTTPException(403,"This is not an active student card for this school.")
    siblings=family_students(db,actor.institution_id,card["auth_user_id"])
    return {"student":{"auth_user_id":str(card["auth_user_id"]),"full_name":card["full_name"]},
            "family_students":siblings,"family_selection_required":len(siblings)>1,
            "event_type":body.event_type}


@router.post("/attendance/events")
def record_attendance(body: AttendanceRecordRequest, db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    ids=list(dict.fromkeys(body.student_auth_user_ids))
    rows=db.execute(text("""SELECT auth_user_id FROM public.users
      WHERE institution_id=:school AND role='student' AND is_active=true
        AND auth_user_id=ANY(:ids)"""),{"school":actor.institution_id,"ids":ids}).scalars().all()
    if len(rows)!=len(ids):
        raise HTTPException(404,"One or more selected students are not active students in this school.")
    settings=db.execute(text("""SELECT sms_on_arrival,sms_on_departure
      FROM public.reads_school_attendance_settings WHERE institution_id=:school"""),
      {"school":actor.institution_id}).mappings().first()
    sms_enabled=bool(settings and (settings["sms_on_arrival"] if body.event_type=="arrived" else settings["sms_on_departure"]))
    batch=UUID(bytes=secrets.token_bytes(16),version=4)
    created=[]
    for student_id in ids:
        latest=db.execute(text("""SELECT event_type FROM public.reads_student_attendance_events
          WHERE institution_id=:school AND student_auth_user_id=:student
          ORDER BY event_at DESC LIMIT 1 FOR UPDATE"""),
          {"school":actor.institution_id,"student":student_id}).scalar()
        if latest==body.event_type:
            continue
        event_id=UUID(bytes=secrets.token_bytes(16),version=4)
        db.execute(text("""INSERT INTO public.reads_student_attendance_events
          (id,institution_id,student_auth_user_id,event_type,recorded_by,source,family_batch_id)
          VALUES(:id,:school,:student,:event,:actor,:source,:batch)"""),
          {"id":event_id,"school":actor.institution_id,"student":student_id,
           "event":body.event_type,"actor":actor.auth_user_id,"source":body.source,"batch":batch})
        created.append({"event_id":str(event_id),"student_auth_user_id":str(student_id)})
    notification_count=0
    wallet_balance = db.execute(text("""SELECT coalesce(balance_units,0)
      FROM public.reads_school_sms_wallets WHERE institution_id=:school"""),
      {"school":actor.institution_id}).scalar() or 0
    if sms_enabled and created and wallet_balance > 0:
        inserted=db.execute(text("""
          INSERT INTO public.reads_attendance_sms_outbox
            (family_batch_id,institution_id,guardian_auth_user_id,event_type,status,recipient_phone)
          SELECT :batch,:school,sr.guardian_auth_user_id,:event,'queued',min(sr.phone_number)
          FROM public.reads_school_sms_recipients sr
          JOIN public.reads_student_attendance_events ev
            ON ev.student_auth_user_id=sr.child_auth_user_id
           AND ev.family_batch_id=:batch AND ev.institution_id=:school
           AND ev.event_type=:event
          JOIN public.reads_guardian_school_access ga
            ON ga.institution_id=sr.institution_id
           AND ga.child_auth_user_id=sr.child_auth_user_id
           AND ga.guardian_auth_user_id=sr.guardian_auth_user_id
           AND ga.status='active'
          WHERE sr.institution_id=:school AND sr.event_type=:event
            AND sr.enabled=true AND sr.consent_confirmed=true
          GROUP BY sr.guardian_auth_user_id
          HAVING count(DISTINCT sr.phone_number)=1
          ON CONFLICT(family_batch_id,guardian_auth_user_id,event_type) DO NOTHING
          RETURNING id
        """),{"batch":batch,"school":actor.institution_id,"event":body.event_type}).scalars().all()
        notification_count=len(inserted)
    db.commit()
    return {"recorded":created,"skipped_duplicates":len(ids)-len(created),
            "sms_enabled":sms_enabled,"family_sms_notifications_created":notification_count,
            "sms_status":("queued_for_delivery" if notification_count > 0 else "no_selected_consented_parent_recipients")
              if sms_enabled and wallet_balance > 0 else ("blocked_sms_units_exhausted" if sms_enabled else "disabled_by_school")}



class SmsRecipientRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    child_auth_user_id: UUID
    guardian_auth_user_id: UUID
    event_type: str = Field(pattern=r"^(arrived|departed)$")
    phone_number: str = Field(pattern=r"^\+234[789][01]\d{8}$")
    enabled: bool = True
    consent_confirmed: bool = False


@router.get("/attendance/sms-recipients")
def list_sms_recipients(db: Session = Depends(get_authenticated_db)):
    actor = attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403, "Only school administrators can manage SMS recipients.")
    rows = db.execute(text("""
      SELECT ga.child_auth_user_id, child.full_name AS child_name,
             ga.guardian_auth_user_id, guardian.full_name AS guardian_name,
             event.event_type, sr.phone_number, coalesce(sr.enabled,false) AS enabled,
             coalesce(sr.consent_confirmed,false) AS consent_confirmed
      FROM public.reads_guardian_school_access ga
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      JOIN public.users guardian ON guardian.auth_user_id=ga.guardian_auth_user_id
      CROSS JOIN (VALUES ('arrived'),('departed')) AS event(event_type)
      LEFT JOIN public.reads_school_sms_recipients sr
        ON sr.institution_id=ga.institution_id
       AND sr.child_auth_user_id=ga.child_auth_user_id
       AND sr.guardian_auth_user_id=ga.guardian_auth_user_id
       AND sr.event_type=event.event_type
      WHERE ga.institution_id=:school AND ga.status='active'
      ORDER BY child.full_name, guardian.full_name, event.event_type
    """), {"school": actor.institution_id}).mappings().all()
    return {"recipients": [dict(row) for row in rows]}


@router.put("/attendance/sms-recipients")
def save_sms_recipient(body: SmsRecipientRequest, db: Session = Depends(get_authenticated_db)):
    actor = attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403, "Only school administrators can manage SMS recipients.")
    allowed = db.execute(text("""
      SELECT 1 FROM public.reads_guardian_school_access
      WHERE institution_id=:school AND child_auth_user_id=:child
        AND guardian_auth_user_id=:guardian AND status='active'
    """), {"school": actor.institution_id, "child": body.child_auth_user_id,
           "guardian": body.guardian_auth_user_id}).first()
    if not allowed:
        raise HTTPException(404, "This parent is not an authorised guardian for the selected student.")
    if body.consent_confirmed:
        raise HTTPException(403, "Parents must verify their own phone and grant SMS consent.")
    consent = db.execute(text("""
      SELECT 1 FROM public.reads_parent_sms_consents c
      JOIN public.reads_parent_sms_verifications v
        ON v.guardian_auth_user_id=c.guardian_auth_user_id
       AND v.institution_id=c.institution_id AND v.phone_number=c.phone_number
       AND v.verified_at IS NOT NULL
      WHERE c.institution_id=:school AND c.child_auth_user_id=:child
        AND c.guardian_auth_user_id=:guardian AND c.event_type=:event
        AND c.phone_number=:phone AND c.withdrawn_at IS NULL
      LIMIT 1
    """), {"school": actor.institution_id, "child": body.child_auth_user_id,
           "guardian": body.guardian_auth_user_id, "event": body.event_type,
           "phone": body.phone_number}).first()
    if not consent:
        raise HTTPException(409, "The parent must verify this phone number and consent before the school can enable notifications.")
    db.execute(text("""
      INSERT INTO public.reads_school_sms_recipients
        (institution_id,child_auth_user_id,guardian_auth_user_id,event_type,
         phone_number,enabled,consent_confirmed,updated_by)
      VALUES(:school,:child,:guardian,:event,:phone,:enabled,true,:actor)
      ON CONFLICT(institution_id,child_auth_user_id,guardian_auth_user_id,event_type)
      DO UPDATE SET phone_number=EXCLUDED.phone_number,enabled=EXCLUDED.enabled,consent_confirmed=true,
        updated_by=EXCLUDED.updated_by,updated_at=now()
    """), {"school": actor.institution_id, "child": body.child_auth_user_id,
           "guardian": body.guardian_auth_user_id, "event": body.event_type,
           "phone": body.phone_number, "enabled": body.enabled, "actor": actor.auth_user_id})
    db.commit()
    return {"saved": True}



class SmsWalletPurchaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    units: int = Field(ge=10, le=100000)


@router.post("/attendance/sms-wallet/purchase")
def initialise_sms_wallet_purchase(body: SmsWalletPurchaseRequest, db: Session = Depends(get_authenticated_db)):
    import httpx
    from app.core.config import get_settings
    actor = attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403, "Only school administrators can purchase SMS units.")
    settings = get_settings()
    if not settings.PAYSTACK_SECRET_KEY:
        raise HTTPException(503, "READS SMS wallet checkout is not configured yet.")
    reference = "reads_sms_" + secrets.token_urlsafe(18)
    amount_kobo = body.units * 800
    db.execute(text("""
      INSERT INTO public.reads_school_sms_purchase_intents(reference,institution_id,units,amount_kobo)
      VALUES(:reference,:school,:units,:amount)
    """), {"reference": reference, "school": actor.institution_id,
           "units": body.units, "amount": amount_kobo})
    db.commit()
    try:
        response = httpx.post(
            "https://api.paystack.co/transaction/initialize",
            headers={"Authorization": "Bearer " + settings.PAYSTACK_SECRET_KEY,
                     "Content-Type": "application/json"},
            json={"email": actor.email, "amount": amount_kobo, "reference": reference,
                  "currency": "NGN", "callback_url": "https://sage-ai-platform.ccgworld.org/admin/attendance",
                  "metadata": {"purpose": "reads_sms_units",
                  "institution_id": str(actor.institution_id), "units": body.units}},
            timeout=20.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        db.execute(text("""UPDATE public.reads_school_sms_purchase_intents
          SET status='failed' WHERE reference=:reference"""), {"reference": reference})
        db.commit()
        raise HTTPException(502, "Could not initialise SMS wallet payment. Please try again.")
    data = payload.get("data") or {}
    if not payload.get("status") or not data.get("authorization_url") or data.get("reference") != reference:
        raise HTTPException(502, "Payment provider did not return a valid checkout session.")
    return {"reference": reference, "units": body.units, "amount_ngn": body.units * 8,
            "checkout_url": data["authorization_url"]}


@router.post("/attendance/sms-wallet/verify/{reference}")
def verify_sms_wallet_purchase(reference: str, db: Session = Depends(get_authenticated_db)):
    import httpx
    from app.core.config import get_settings
    actor = attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403, "Only school administrators can verify SMS wallet purchases.")
    intent = db.execute(text("""
      SELECT units,amount_kobo,status FROM public.reads_school_sms_purchase_intents
      WHERE reference=:reference AND institution_id=:school
    """), {"reference": reference, "school": actor.institution_id}).mappings().first()
    if not intent:
        raise HTTPException(404, "SMS wallet purchase not found.")
    if intent["status"] == "credited":
        balance = db.execute(text("""SELECT balance_units FROM public.reads_school_sms_wallets
          WHERE institution_id=:school"""), {"school": actor.institution_id}).scalar() or 0
        return {"credited": True, "balance_units": int(balance)}
    settings = get_settings()
    if not settings.PAYSTACK_SECRET_KEY:
        raise HTTPException(503, "READS SMS wallet checkout is not configured yet.")
    try:
        response = httpx.get(
            "https://api.paystack.co/transaction/verify/" + reference,
            headers={"Authorization": "Bearer " + settings.PAYSTACK_SECRET_KEY},
            timeout=20.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Could not verify payment with the payment provider.")
    payment = payload.get("data") or {}
    if (not payload.get("status") or payment.get("status") != "success"
        or payment.get("reference") != reference
        or int(payment.get("amount", -1)) != int(intent["amount_kobo"])
        or payment.get("currency") != "NGN"):
        raise HTTPException(402, "Payment is not confirmed. SMS units have not been added.")
    balance = db.execute(text("SELECT public.sage_credit_sms_wallet(:reference)"),
                         {"reference": reference}).scalar_one()
    db.commit()
    return {"credited": True, "units_added": int(intent["units"]),
            "balance_units": int(balance), "unit_price_ngn": 8}


@router.get("/attendance/sms-wallet")
def get_sms_wallet(db: Session = Depends(get_authenticated_db)):
    actor = attendance_actor(db)
    if actor.role != "institution_admin":
        raise HTTPException(403, "Only school administrators can view the SMS wallet.")
    row = db.execute(text("""
      SELECT coalesce(w.balance_units,0) AS balance_units
      FROM (SELECT :school::uuid AS institution_id) s
      LEFT JOIN public.reads_school_sms_wallets w USING(institution_id)
    """), {"school": actor.institution_id}).mappings().one()
    ledger = db.execute(text("""
      SELECT entry_type,units,unit_price_kobo,reference,description,created_at
      FROM public.reads_school_sms_wallet_ledger
      WHERE institution_id=:school ORDER BY created_at DESC LIMIT 20
    """), {"school": actor.institution_id}).mappings().all()
    return {"balance_units": int(row["balance_units"]), "unit_price_ngn": 8,
            "recent_transactions": [dict(item) for item in ledger]}


@router.post("/attendance/scan-and-record")
def scan_and_record_attendance(body: AttendanceScanRequest, db: Session = Depends(get_authenticated_db)):
    actor=attendance_actor(db)
    require_attendance_card_service(db,actor.institution_id)
    card_id=_verify_qr(body.qr_token)
    card=db.execute(text("""SELECT c.auth_user_id,c.category,c.status,c.expires_at
      FROM public.reads_id_cards c WHERE c.id=:card AND c.institution_id=:school"""),
      {"card":card_id,"school":actor.institution_id}).mappings().first()
    if not card or card["category"]!="student" or card["status"]!="active" or (card["expires_at"] and card["expires_at"]<=datetime.now(timezone.utc)):
        raise HTTPException(403,"This is not an active student card for this school.")
    family=family_students(db,actor.institution_id,card["auth_user_id"])
    return {"scanned_student_auth_user_id":str(card["auth_user_id"]),
            "family_students":family,"family_selection_required":len(family)>1,
            "message":"Select which family members have arrived or are leaving, then submit the selected students."}
