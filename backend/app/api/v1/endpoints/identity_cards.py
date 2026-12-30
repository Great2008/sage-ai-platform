import base64, binascii, hashlib, hmac, json, secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import get_authenticated_db
from app.models.identity import Institution, User

router = APIRouter()

class PinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = Field(pattern=r"^\d{6,12}$")

class IssueCardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID
    category: str = Field(pattern=r"^(student|staff)$")
    expires_at: datetime | None = None

class ServiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_code: str = Field(pattern=r"^(attendance|library|examinations|facilities|learning_resources|school_activities|child_pickup)$")
    audience: str = Field(pattern=r"^(parent|student|staff)$")
    enabled: bool
    policy: dict = Field(default_factory=dict)

class VerifyPINRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(pattern=r"^RDS-[A-F0-9]{10}$")
    pin: str = Field(pattern=r"^\d{6,12}$")
    service_code: str = Field(pattern=r"^(attendance|library|examinations|facilities|learning_resources|school_activities|child_pickup)$")

class VerifyQRRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    qr_token: str = Field(min_length=40, max_length=200)
    service_code: str = Field(pattern=r"^(attendance|library|examinations|facilities|learning_resources|school_activities|child_pickup)$")



class TemporaryStaffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    staff_name: str = Field(min_length=2, max_length=200)
    valid_from: datetime
    valid_until: datetime
    services: list[str] = Field(min_length=1, max_length=8)
    max_uses: int | None = Field(default=None, ge=1, le=500)


class TemporaryCredentialStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern=r"^revoked$")


class VerifyTemporaryStaffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: str = Field(min_length=32, max_length=200)
    service_code: str = Field(pattern=r"^(attendance|library|examinations|facilities|learning_resources|school_activities)$")


class CollectorStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern=r"^(active|rejected|revoked)$")


class VerifyCollectorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: str = Field(min_length=32, max_length=200)
    child_reads_user_id: str = Field(pattern=r"^RDS-[A-F0-9]{10}$")


class ConfirmPickupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    authorization_id: UUID | None = None
    challenge_id: UUID
    confirmed: bool


class SchoolCardBrandingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, max_length=120)
    logo_url: str | None = Field(default=None, max_length=500)
    primary_color: str = Field(default="#593D72", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_color: str = Field(default="#B8A5C9", pattern=r"^#[0-9A-Fa-f]{6}$")
    show_reads_user_id: bool = True
    show_card_number: bool = True
    show_expiry: bool = True

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value):
        if value is not None:
            value = value.strip()
            if value and len(value) < 2:
                raise ValueError("Printed school name must contain at least two characters.")
            return value or None
        return value

    @field_validator("logo_url")
    @classmethod
    def validate_logo_url(cls, value):
        if value is not None:
            parsed = urlsplit(value)
            if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or any(ch.isspace() for ch in value):
                raise ValueError("Logo URL must be a valid HTTPS address.")
        return value


class StatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern=r"^(active|suspended|revoked)$")

def actor_for(db: Session, roles=("institution_admin",)) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, "Authenticated identity unavailable.")
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if not actor or not actor.is_active or actor.role not in roles or not actor.institution_id:
        raise HTTPException(403, "Not authorised for this school operation.")
    school = db.query(Institution).filter(Institution.id == actor.institution_id, Institution.is_active.is_(True)).one_or_none()
    if not school:
        raise HTTPException(403, "School is inactive or unavailable.")
    return actor

def ensure_identity(db: Session, auth_id: UUID):
    row = db.execute(text("SELECT reads_user_id, pin_set_at FROM public.reads_identity_credentials WHERE auth_user_id=:uid"), {"uid":auth_id}).mappings().first()
    if row: return dict(row)
    for _ in range(5):
        reads_id = "RDS-" + secrets.token_hex(5).upper()
        try:
            db.execute(text("INSERT INTO public.reads_identity_credentials(auth_user_id,reads_user_id) VALUES(:uid,:rid) ON CONFLICT(auth_user_id) DO NOTHING"), {"uid":auth_id,"rid":reads_id})
            db.commit()
            claims = db.info.get("sage_claims", {})
            if claims.get("sub"):
                db.execute(text("SELECT set_config('sage.auth_user_id', :uid, true)"),
                           {"uid": str(UUID(str(claims["sub"])))})
            break
        except Exception:
            db.rollback()
            claims = db.info.get("sage_claims", {})
            if claims.get("sub"):
                db.execute(text("SELECT set_config('sage.auth_user_id', :uid, true)"),
                           {"uid": str(UUID(str(claims["sub"])))})
    row = db.execute(text("SELECT reads_user_id, pin_set_at FROM public.reads_identity_credentials WHERE auth_user_id=:uid"), {"uid":auth_id}).mappings().first()
    if not row: raise HTTPException(503, "Could not create READS identity.")
    return dict(row)

def qr_svg_data_uri(token: str) -> str:
    import base64
    import qrcode
    from qrcode.image.svg import SvgPathImage

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=5,
        border=2,
    )
    qr.add_data(token)
    qr.make(fit=True)
    svg = qr.make_image(image_factory=SvgPathImage).to_string()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def qr_for(card_id: UUID):
    secret = get_settings().SAGE_ID_QR_SECRET
    if not secret or len(secret) < 32:
        raise HTTPException(503, "ID card QR signing secret is not configured.")
    raw = str(card_id)
    sig = hmac.new(secret.encode(), raw.encode(), hashlib.sha256).digest()
    return raw + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")

def pin_hash(pin: str):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()

def pin_matches(pin: str, encoded_hash: str) -> bool:
    scheme, salt_text, digest_text = encoded_hash.split("$", 2)
    if scheme != "scrypt":
        raise ValueError("Unsupported PIN hash scheme")
    salt = base64.urlsafe_b64decode(salt_text)
    expected = base64.urlsafe_b64decode(digest_text)
    supplied = hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1, dklen=len(expected))
    return hmac.compare_digest(expected, supplied)

@router.get("/identity/me")
def identity_me(db: Session = Depends(get_authenticated_db)):
    auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    item = ensure_identity(db, auth_id)
    return {"user_id":item["reads_user_id"],"pin_configured":item["pin_set_at"] is not None}

@router.post("/identity/me/cards/{card_id}/report-lost")
def report_lost_card(card_id: UUID, db: Session = Depends(get_authenticated_db)):
    auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    card = db.execute(text("""SELECT * FROM public.sage_report_lost_card(:id)"""),
        {"id":card_id}).mappings().first()
    if not card:
        raise HTTPException(404,"Active card not found on your account.")
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (card_id,institution_id,actor_auth_user_id,event_type,details)
        VALUES(:id,:school,:actor,'revoked',jsonb_build_object('reason','owner_reported_lost'))"""),
        {"id":card["out_card_id"],"school":card["out_institution_id"],"actor":auth_id})
    db.commit()
    return {"reported":True,"card_id":str(card["id"]),"status":"revoked",
            "message":"The card has been revoked. Contact your school for a replacement."}


@router.put("/identity/me/pin")
def identity_set_pin(body: PinRequest, db: Session = Depends(get_authenticated_db)):
    auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    ensure_identity(db, auth_id)
    db.execute(text("""UPDATE public.reads_identity_credentials SET pin_hash=:hash,
      pin_failed_attempts=0,pin_locked_until=NULL,pin_set_at=now(),updated_at=now()
      WHERE auth_user_id=:uid"""), {"hash":pin_hash(body.pin),"uid":auth_id})
    db.commit()
    return {"pin_configured":True}

@router.get("/identity/me/cards")
def digital_cards(db: Session = Depends(get_authenticated_db)):
    auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    rows = db.execute(text("""SELECT c.id,c.institution_id,c.category,c.card_number,c.status,c.issued_at,c.expires_at,
        COALESCE(branding.display_name,school.name) AS institution_name,owner.full_name,identity.reads_user_id,
        branding.logo_url,COALESCE(branding.primary_color,'#593D72') AS primary_color,
        COALESCE(branding.accent_color,'#B8A5C9') AS accent_color,
        COALESCE(branding.show_reads_user_id,true) AS show_reads_user_id,
        COALESCE(branding.show_card_number,true) AS show_card_number,
        COALESCE(branding.show_expiry,true) AS show_expiry
      FROM public.reads_id_cards c
      JOIN public.users owner ON owner.auth_user_id=c.auth_user_id
      LEFT JOIN public.institutions school ON school.id=c.institution_id
      LEFT JOIN public.reads_identity_credentials identity ON identity.auth_user_id=c.auth_user_id
      LEFT JOIN public.reads_school_card_branding branding ON branding.institution_id=c.institution_id
      WHERE c.auth_user_id=:uid AND c.status='active'
        AND (c.expires_at IS NULL OR c.expires_at>now()) ORDER BY c.issued_at DESC"""),
      {"uid":auth_id}).mappings().all()
    cards = []
    for row in rows:
        try:
            token = qr_for(row["id"])
        except HTTPException as error:
            if error.status_code != 503:
                raise
            token = None
        cards.append({**dict(row),"id":str(row["id"]),
            "institution_id":str(row["institution_id"]) if row["institution_id"] else None,
            "qr_token":token,"qr_svg_data_uri":qr_svg_data_uri(token) if token else None})
    return {"cards":cards}

@router.post("/identity/cards",status_code=status.HTTP_201_CREATED)
def issue_card(body: IssueCardRequest, db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    target=db.query(User).filter(User.id==body.user_id,User.institution_id==admin.institution_id,User.role==('teacher' if body.category=='staff' else body.category),User.is_active.is_(True)).one_or_none()
    if not target: raise HTTPException(404,"Active student or staff account not found in this school.")
    if body.expires_at and body.expires_at<=datetime.now(timezone.utc): raise HTTPException(422,"Expiry must be in the future.")
    identity=ensure_identity(db,target.auth_user_id)
    card_id=UUID(bytes=secrets.token_bytes(16),version=4)
    number="ID-"+secrets.token_hex(6).upper()
    db.execute(text("""INSERT INTO public.reads_id_cards(id,auth_user_id,institution_id,category,card_number,expires_at,created_by)
      VALUES(:id,:uid,:school,:category,:number,:expiry,:actor)"""),{"id":card_id,"uid":target.auth_user_id,"school":admin.institution_id,"category":body.category,"number":number,"expiry":body.expires_at,"actor":admin.auth_user_id})
    db.execute(text("""INSERT INTO public.reads_id_card_events(card_id,institution_id,actor_auth_user_id,event_type)
      VALUES(:id,:school,:actor,'issued')"""),{"id":card_id,"school":admin.institution_id,"actor":admin.auth_user_id})
    db.commit()
    try:
        token = qr_for(card_id)
    except HTTPException as error:
        if error.status_code != 503:
            raise
        token = None
    return {"card":{"id":str(card_id),"card_number":number,"user_id":identity["reads_user_id"],"category":body.category,"status":"active","expires_at":body.expires_at},"qr_token":token,"qr_svg_data_uri":qr_svg_data_uri(token) if token else None}

@router.get("/identity/cards")
def school_cards(db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    rows=db.execute(text("""SELECT c.id,c.auth_user_id,c.category,c.card_number,c.status,c.issued_at,c.expires_at,
        identity.reads_user_id,owner.full_name,COALESCE(branding.display_name,school.name) AS institution_name,
        branding.logo_url,COALESCE(branding.primary_color,'#593D72') AS primary_color,
        COALESCE(branding.accent_color,'#B8A5C9') AS accent_color,
        COALESCE(branding.show_reads_user_id,true) AS show_reads_user_id,
        COALESCE(branding.show_card_number,true) AS show_card_number,
        COALESCE(branding.show_expiry,true) AS show_expiry
      FROM public.reads_id_cards c
      JOIN public.users owner ON owner.auth_user_id=c.auth_user_id
      JOIN public.institutions school ON school.id=c.institution_id
      LEFT JOIN public.reads_identity_credentials identity ON identity.auth_user_id=c.auth_user_id
      LEFT JOIN public.reads_school_card_branding branding ON branding.institution_id=c.institution_id
      WHERE c.institution_id=:school ORDER BY c.issued_at DESC"""),
      {"school":admin.institution_id}).mappings().all()
    return {"cards":[{**dict(row),"id":str(row["id"]),"auth_user_id":str(row["auth_user_id"])} for row in rows]}


@router.get("/identity/card-branding")
def get_school_card_branding(db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    row=db.execute(text("""SELECT display_name,logo_url,primary_color,accent_color,show_reads_user_id,
        show_card_number,show_expiry FROM public.reads_school_card_branding
      WHERE institution_id=:school"""), {"school":admin.institution_id}).mappings().first()
    return dict(row) if row else {
        "display_name":None,"logo_url":None,"primary_color":"#593D72","accent_color":"#B8A5C9",
        "show_reads_user_id":True,"show_card_number":True,"show_expiry":True,
    }


@router.put("/identity/card-branding")
def update_school_card_branding(body: SchoolCardBrandingRequest, db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    db.execute(text("""INSERT INTO public.reads_school_card_branding
      (institution_id,display_name,logo_url,primary_color,accent_color,show_reads_user_id,show_card_number,show_expiry,updated_by)
      VALUES(:school,:display_name,:logo,:primary,:accent,:show_user,:show_number,:show_expiry,:actor)
      ON CONFLICT(institution_id) DO UPDATE SET display_name=EXCLUDED.display_name,logo_url=EXCLUDED.logo_url,
        primary_color=EXCLUDED.primary_color,accent_color=EXCLUDED.accent_color,
        show_reads_user_id=EXCLUDED.show_reads_user_id,show_card_number=EXCLUDED.show_card_number,
        show_expiry=EXCLUDED.show_expiry,updated_by=EXCLUDED.updated_by,updated_at=now()"""),
      {"school":admin.institution_id,"display_name":body.display_name,"logo":body.logo_url,"primary":body.primary_color,
       "accent":body.accent_color,"show_user":body.show_reads_user_id,
       "show_number":body.show_card_number,"show_expiry":body.show_expiry,"actor":admin.auth_user_id})
    db.commit()
    return body.model_dump()


@router.get("/identity/cards/{card_id}/print-data")
def school_card_print_data(card_id: UUID, db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    row=db.execute(text("""SELECT c.id,c.auth_user_id,c.category,c.card_number,c.status,c.issued_at,c.expires_at,
        identity.reads_user_id,owner.full_name,COALESCE(branding.display_name,school.name) AS institution_name,
        branding.logo_url,COALESCE(branding.primary_color,'#593D72') AS primary_color,
        COALESCE(branding.accent_color,'#B8A5C9') AS accent_color,
        COALESCE(branding.show_reads_user_id,true) AS show_reads_user_id,
        COALESCE(branding.show_card_number,true) AS show_card_number,
        COALESCE(branding.show_expiry,true) AS show_expiry
      FROM public.reads_id_cards c
      JOIN public.users owner ON owner.auth_user_id=c.auth_user_id
      JOIN public.institutions school ON school.id=c.institution_id
      LEFT JOIN public.reads_identity_credentials identity ON identity.auth_user_id=c.auth_user_id
      LEFT JOIN public.reads_school_card_branding branding ON branding.institution_id=c.institution_id
      WHERE c.id=:card AND c.institution_id=:school AND c.status='active'
        AND (c.expires_at IS NULL OR c.expires_at>now())"""),
      {"card":card_id,"school":admin.institution_id}).mappings().first()
    if not row:
        raise HTTPException(404,"Active ID card not found in this school.")
    token=qr_for(card_id)
    return {**dict(row),"id":str(row["id"]),"auth_user_id":str(row["auth_user_id"]),
            "qr_token":token,"qr_svg_data_uri":qr_svg_data_uri(token)}


@router.patch("/identity/cards/{card_id}/status")
def card_status(card_id: UUID, body: StatusRequest, db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    found=db.execute(text("SELECT id,status FROM public.reads_id_cards WHERE id=:id AND institution_id=:school FOR UPDATE"),{"id":card_id,"school":admin.institution_id}).mappings().first()
    if not found: raise HTTPException(404,"Card not found in this school.")
    if found["status"] == "revoked" and body.status != "revoked":
        raise HTTPException(409,"A revoked card cannot be reactivated. Issue a replacement card.")
    db.execute(text("""UPDATE public.reads_id_cards
      SET status=:status, revoked_at=CASE WHEN :status='revoked' THEN now() WHEN :status='active' THEN NULL ELSE revoked_at END
      WHERE id=:id AND institution_id=:school"""),{"status":body.status,"id":card_id,"school":admin.institution_id})
    db.execute(text("""INSERT INTO public.reads_id_card_events(card_id,institution_id,actor_auth_user_id,event_type)
      VALUES(:id,:school,:actor,:event)"""),{"id":card_id,"school":admin.institution_id,"actor":admin.auth_user_id,"event":{"active":"reactivated","suspended":"suspended","revoked":"revoked"}[body.status]})
    db.commit()
    return {"card_id":str(card_id),"status":body.status}

@router.post("/identity/verify-pin")
def verify_user_pin(body: VerifyPINRequest, db: Session = Depends(get_authenticated_db)):
    """Cardless identity verification for active SAGE students and permanent staff."""
    admin = actor_for(db, ("institution_admin", "teacher"))
    row = db.execute(text("""SELECT c.auth_user_id,c.reads_user_id,c.pin_hash,c.pin_failed_attempts,
        c.pin_locked_until,u.full_name,u.role
        FROM public.reads_identity_credentials c
        JOIN public.users u ON u.auth_user_id=c.auth_user_id
        WHERE c.reads_user_id=:reads_id AND u.is_active=true
          AND (
            (u.institution_id=:school AND u.role IN ('student','teacher'))
            OR (u.institution_id IS NULL AND u.role='guardian' AND EXISTS (
              SELECT 1 FROM public.reads_guardian_school_access ga
              WHERE ga.guardian_auth_user_id=c.auth_user_id
                AND ga.institution_id=:school AND ga.status='active'
            ))
          )
        FOR UPDATE OF c"""),
        {"reads_id": body.user_id, "school": admin.institution_id}).mappings().first()
    if not row or not row["pin_hash"]:
        raise HTTPException(401, "READS User ID or PIN is incorrect.")
    category = "parent" if row["role"] == "guardian" else ("staff" if row["role"] == "teacher" else "student")
    if body.service_code == "child_pickup" and category != "parent":
        raise HTTPException(409, "Child pickup requires a verified parent or authorised collector.")
    enabled = db.execute(text("""SELECT enabled FROM public.reads_school_service_permissions
        WHERE institution_id=:school AND service_code=:service AND audience=:audience"""),
        {"school": admin.institution_id, "service": body.service_code, "audience": category}).scalar()
    if not enabled:
        raise HTTPException(403, "This school has not enabled the selected service.")
    now = datetime.now(timezone.utc)
    if row["pin_locked_until"] and row["pin_locked_until"] > now:
        raise HTTPException(429, "PIN verification is temporarily locked. Try again later.")
    try:
        valid = pin_matches(body.pin, row["pin_hash"])
    except (ValueError, TypeError):
        raise HTTPException(503, "PIN verification is temporarily unavailable.")
    if not valid:
        db.execute(text("""UPDATE public.reads_identity_credentials
            SET pin_failed_attempts=pin_failed_attempts+1,
                pin_locked_until=CASE WHEN pin_failed_attempts+1>=5
                  THEN now()+interval '15 minutes' ELSE pin_locked_until END,
                updated_at=now() WHERE auth_user_id=:uid"""), {"uid": row["auth_user_id"]})
        db.execute(text("""INSERT INTO public.reads_id_card_events
            (institution_id,actor_auth_user_id,event_type,service_code,outcome,details)
            VALUES(:school,:actor,'service_denied',:service,'denied',
              jsonb_build_object('method','user_id_pin','reason','invalid_credentials'))"""),
            {"school": admin.institution_id, "actor": admin.auth_user_id, "service": body.service_code})
        db.commit()
        raise HTTPException(401, "READS User ID or PIN is incorrect.")
    db.execute(text("""UPDATE public.reads_identity_credentials
        SET pin_failed_attempts=0,pin_locked_until=NULL,updated_at=now()
        WHERE auth_user_id=:uid"""), {"uid": row["auth_user_id"]})
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,service_code,outcome,details)
        VALUES(:school,:actor,'verified',:service,'success',
          jsonb_build_object('method','user_id_pin','subject_category',:category))"""),
        {"school": admin.institution_id, "actor": admin.auth_user_id,
         "service": body.service_code, "category": category})
    db.commit()
    children = []
    if category == "parent":
        child_rows = db.execute(text("""SELECT ga.child_auth_user_id,u.full_name,i.reads_user_id
            FROM public.reads_guardian_school_access ga
            LEFT JOIN public.users u ON u.auth_user_id=ga.child_auth_user_id
            LEFT JOIN public.reads_identity_credentials i ON i.auth_user_id=ga.child_auth_user_id
            WHERE ga.guardian_auth_user_id=:guardian AND ga.institution_id=:school AND ga.status='active'
            ORDER BY u.full_name"""),
            {"guardian": row["auth_user_id"], "school": admin.institution_id}).mappings().all()
        for child in child_rows:
            challenge_id = None
            if body.service_code == "child_pickup":
                challenge_id = UUID(bytes=secrets.token_bytes(16), version=4)
                db.execute(text("""INSERT INTO public.reads_pickup_verification_challenges
                    (id,guardian_auth_user_id,institution_id,child_auth_user_id,actor_auth_user_id,expires_at)
                    VALUES(:id,:guardian,:school,:child,:actor,now()+interval '2 minutes')"""),
                    {"id":challenge_id,"guardian":row["auth_user_id"],"school":admin.institution_id,
                     "child":child["child_auth_user_id"],"actor":admin.auth_user_id})
            children.append({"user_id":str(child["child_auth_user_id"]),
                "full_name":child["full_name"] or "Student","reads_user_id":child["reads_user_id"],
                "pickup_challenge_id":str(challenge_id) if challenge_id else None})
        if body.service_code == "child_pickup":
            db.commit()
    return {"verified": True, "user_id": row["reads_user_id"],
            "full_name": row["full_name"], "category": category,
            "children": children, "service_code": body.service_code,
            "verification_method": "user_id_pin"}




@router.post("/identity/temporary-staff",status_code=status.HTTP_201_CREATED)
def issue_temporary_staff(body: TemporaryStaffRequest, db: Session = Depends(get_authenticated_db)):
    admin = actor_for(db)
    if len(body.staff_name.strip()) < 2:
        raise HTTPException(422,"Enter the temporary staff member’s full name.")
    now = datetime.now(timezone.utc)
    if body.valid_from.tzinfo is None or body.valid_until.tzinfo is None or body.valid_from > now + timedelta(minutes=2) or body.valid_until <= now or body.valid_until <= body.valid_from or body.valid_until > body.valid_from + timedelta(days=30):
        raise HTTPException(422,"Temporary staff credentials must have a future validity window of no more than 30 days.")
    allowed = {"attendance","library","examinations","facilities","learning_resources","school_activities"}
    if not set(body.services).issubset(allowed):
        raise HTTPException(422,"One or more temporary staff services are not permitted.")
    credential = secrets.token_urlsafe(32)
    digest = hashlib.sha256(credential.encode()).hexdigest()
    row = db.execute(text("""INSERT INTO public.reads_temporary_credentials
        (institution_id,category,subject_name,credential_hash,permissions,valid_from,valid_until,max_uses,created_by)
        VALUES(:school,'temporary_staff',:name,:digest,CAST(:permissions AS jsonb),:start,:end,:max_uses,:actor)
        RETURNING id,valid_until"""),
        {"school":admin.institution_id,"name":body.staff_name.strip(),"digest":digest,
         "permissions":json.dumps({"services":body.services}),"start":body.valid_from,
         "end":body.valid_until,"max_uses":body.max_uses,"actor":admin.auth_user_id}).mappings().one()
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,details)
        VALUES(:school,:actor,'issued',jsonb_build_object('credential_type','temporary_staff',
          'temporary_staff_name',:name,'services',CAST(:services AS jsonb)))"""),
        {"school":admin.institution_id,"actor":admin.auth_user_id,
         "name":body.staff_name.strip(),"services":json.dumps(body.services)})
    db.commit()
    return {"credential_id":str(row["id"]),"temporary_staff_name":body.staff_name.strip(),
        "credential":credential,"valid_until":row["valid_until"],
        "services":body.services,"max_uses":body.max_uses}


@router.get("/identity/temporary-staff")
def list_temporary_staff_credentials(db: Session = Depends(get_authenticated_db)):
    admin = actor_for(db)
    rows = db.execute(text("""SELECT id,subject_name,valid_from,valid_until,max_uses,uses,status,permissions,created_at
        FROM public.reads_temporary_credentials
        WHERE institution_id=:school AND category='temporary_staff'
        ORDER BY created_at DESC LIMIT 200"""), {"school":admin.institution_id}).mappings().all()
    return {"credentials":[{**dict(row),"id":str(row["id"])} for row in rows]}


@router.patch("/identity/temporary-staff/{credential_id}")
def revoke_temporary_staff_credential(credential_id: UUID, body: TemporaryCredentialStatusRequest,
                                      db: Session = Depends(get_authenticated_db)):
    admin = actor_for(db)
    row = db.execute(text("""UPDATE public.reads_temporary_credentials
        SET status='revoked',revoked_at=now()
        WHERE id=:id AND institution_id=:school AND category='temporary_staff' AND status='active'
        RETURNING id,subject_name"""), {"id":credential_id,"school":admin.institution_id}).mappings().first()
    if not row:
        raise HTTPException(404,"Active temporary staff credential not found.")
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,details)
        VALUES(:school,:actor,'revoked',jsonb_build_object('credential_type','temporary_staff',
          'credential_id',:id,'temporary_staff_name',:name))"""),
        {"school":admin.institution_id,"actor":admin.auth_user_id,
         "id":str(row["id"]),"name":row["subject_name"]})
    db.commit()
    return {"credential_id":str(row["id"]),"status":"revoked"}


@router.post("/identity/verify-temporary-staff")
def verify_temporary_staff(body: VerifyTemporaryStaffRequest, db: Session = Depends(get_authenticated_db)):
    staff = actor_for(db,("institution_admin","teacher"))
    digest = hashlib.sha256(body.credential.encode()).hexdigest()
    row = db.execute(text("""SELECT t.id,t.subject_auth_user_id,t.permissions,t.uses,t.max_uses,
        t.valid_from,t.valid_until,t.status,t.subject_name AS full_name
        FROM public.reads_temporary_credentials t
        WHERE t.credential_hash=:digest AND t.institution_id=:school
          AND t.category='temporary_staff' AND t.status='active'
          AND t.valid_from<=now() AND t.valid_until>now()
          AND (t.max_uses IS NULL OR t.uses<t.max_uses)
        FOR UPDATE OF t"""),{"digest":digest,"school":staff.institution_id}).mappings().first()
    if not row:
        raise HTTPException(403,"This temporary staff credential is invalid, expired, revoked or exhausted.")
    if body.service_code not in (row["permissions"] or {}).get("services",[]):
        raise HTTPException(403,"This temporary credential is not authorised for the selected service.")
    updated = db.execute(text("""UPDATE public.reads_temporary_credentials
        SET uses=uses+1,status=CASE WHEN max_uses IS NOT NULL AND uses+1>=max_uses THEN 'exhausted' ELSE status END
        WHERE id=:id RETURNING uses,max_uses,status"""),{"id":row["id"]}).mappings().one()
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,service_code,outcome,details)
        VALUES(:school,:actor,'verified',:service,'success',
          jsonb_build_object('credential_type','temporary_staff','credential_id',:id,
            'subject_auth_user_id',:subject,'uses',:uses,'status',:status))"""),
        {"school":staff.institution_id,"actor":staff.auth_user_id,"service":body.service_code,
         "id":str(row["id"]),"subject":str(row["subject_auth_user_id"]),
         "uses":updated["uses"],"status":updated["status"]})
    db.commit()
    return {"verified":True,"name":row["full_name"],"service_code":body.service_code,
        "uses_remaining":None if updated["max_uses"] is None else updated["max_uses"]-updated["uses"],
        "credential_status":updated["status"]}


@router.get("/identity/collectors/pending")
def pending_collectors(db: Session = Depends(get_authenticated_db)):
    admin = actor_for(db)
    rows = db.execute(text("""SELECT a.id,a.child_auth_user_id,child.full_name AS child_name,
        a.collector_auth_user_id,collector.full_name AS collector_name,
        a.valid_from,a.valid_until,a.max_uses,a.uses,a.status,a.created_at
        FROM public.reads_guardian_collector_authorizations a
        LEFT JOIN public.users child ON child.auth_user_id=a.child_auth_user_id
        LEFT JOIN public.users collector ON collector.auth_user_id=a.collector_auth_user_id
        WHERE a.institution_id=:school ORDER BY a.created_at DESC"""),
        {"school":admin.institution_id}).mappings().all()
    return {"requests":[{**dict(r),"id":str(r["id"]),
        "child_auth_user_id":str(r["child_auth_user_id"]),
        "collector_auth_user_id":str(r["collector_auth_user_id"])} for r in rows]}


@router.patch("/identity/collectors/{authorization_id}")
def decide_collector(authorization_id: UUID, body: CollectorStatusRequest,
                     db: Session = Depends(get_authenticated_db)):
    admin = actor_for(db)
    row = db.execute(text("""UPDATE public.reads_guardian_collector_authorizations
        SET status=:status,approved_by=CASE WHEN :status='active' THEN :actor ELSE approved_by END,
            approved_at=CASE WHEN :status='active' THEN now() ELSE approved_at END,
            revoked_at=CASE WHEN :status='revoked' THEN now() ELSE revoked_at END
        WHERE id=:id AND institution_id=:school AND status IN ('pending_school','active')
        RETURNING id,child_auth_user_id,collector_auth_user_id,status"""),
        {"status":body.status,"actor":admin.auth_user_id,"id":authorization_id,
         "school":admin.institution_id}).mappings().first()
    if not row:
        raise HTTPException(404,"Pending collector request not found in this school.")
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,outcome,details)
        VALUES(:school,:actor,'permission_changed','success',
          jsonb_build_object('action','collector_authorisation','authorization_id',:id,'status',:status))"""),
        {"school":admin.institution_id,"actor":admin.auth_user_id,
         "id":str(authorization_id),"status":body.status})
    db.commit()
    return {"authorization_id":str(row["id"]),"status":row["status"]}


@router.post("/identity/verify-collector")
def verify_collector(body: VerifyCollectorRequest, db: Session = Depends(get_authenticated_db)):
    staff = actor_for(db,("institution_admin","teacher"))
    if not db.execute(text("""SELECT enabled FROM public.reads_school_service_permissions
        WHERE institution_id=:school AND service_code='child_pickup' AND audience='parent'"""),
        {"school":staff.institution_id}).scalar():
        raise HTTPException(403,"Child pickup is not enabled by this school.")
    digest = hashlib.sha256(body.credential.encode()).hexdigest()
    row = db.execute(text("""SELECT a.id,a.child_auth_user_id,a.collector_auth_user_id,
        child.full_name AS child_name,collector.full_name AS collector_name,
        child_identity.reads_user_id,a.valid_from,a.valid_until,a.uses,a.max_uses
        FROM public.reads_guardian_collector_authorizations a
        JOIN public.reads_identity_credentials child_identity ON child_identity.auth_user_id=a.child_auth_user_id
        LEFT JOIN public.users child ON child.auth_user_id=a.child_auth_user_id
        LEFT JOIN public.users collector ON collector.auth_user_id=a.collector_auth_user_id
        WHERE a.credential_hash=:digest AND a.institution_id=:school
          AND child_identity.reads_user_id=:child_reads_id AND a.status='active'
          AND a.valid_from<=now() AND a.valid_until>now() AND a.uses<a.max_uses
        FOR UPDATE OF a"""),{"digest":digest,"school":staff.institution_id,
                              "child_reads_id":body.child_reads_user_id}).mappings().first()
    if not row:
        raise HTTPException(403,"This collector credential is invalid, expired, exhausted or not authorised for this child.")
    challenge_id = UUID(bytes=secrets.token_bytes(16), version=4)
    db.execute(text("""INSERT INTO public.reads_pickup_verification_challenges
        (id,authorization_id,institution_id,child_auth_user_id,actor_auth_user_id,expires_at)
        VALUES(:id,:authorization,:school,:child,:actor,now()+interval '2 minutes')"""),
        {"id":challenge_id,"authorization":row["id"],"school":staff.institution_id,
         "child":row["child_auth_user_id"],"actor":staff.auth_user_id})
    db.commit()
    return {"verified":True,"authorization_id":str(row["id"]),
        "challenge_id":str(challenge_id),
        "collector_name":row["collector_name"] or "Authorised collector",
        "child_user_id":str(row["child_auth_user_id"]),
        "child_reads_user_id":row["reads_user_id"],
        "child_name":row["child_name"] or "Student",
        "uses_remaining":row["max_uses"]-row["uses"],
        "valid_until":row["valid_until"],"handover_required":True}


@router.post("/identity/confirm-pickup")
def confirm_pickup(body: ConfirmPickupRequest, db: Session = Depends(get_authenticated_db)):
    staff = actor_for(db,("institution_admin","teacher"))
    if not body.confirmed:
        raise HTTPException(422,"Staff confirmation is required to complete child handover.")
    if body.authorization_id is None:
        parent_challenge = db.execute(text("""UPDATE public.reads_pickup_verification_challenges
            SET consumed_at=now()
            WHERE id=:challenge AND institution_id=:school AND actor_auth_user_id=:actor
              AND authorization_id IS NULL AND consumed_at IS NULL AND expires_at>now()
            RETURNING guardian_auth_user_id,child_auth_user_id"""),
            {"challenge":body.challenge_id,"school":staff.institution_id,
             "actor":staff.auth_user_id}).mappings().first()
        if not parent_challenge:
            raise HTTPException(409,"The parent pickup verification expired or has already been used. Verify the parent again.")
        authorised = db.execute(text("""SELECT EXISTS(
            SELECT 1 FROM public.reads_guardian_school_access
            WHERE guardian_auth_user_id=:guardian AND child_auth_user_id=:child
              AND institution_id=:school AND status='active')"""),
            {"guardian":parent_challenge["guardian_auth_user_id"],
             "child":parent_challenge["child_auth_user_id"],
             "school":staff.institution_id}).scalar()
        if not authorised:
            raise HTTPException(403,"This parent is no longer authorised for this child at this school.")
        db.execute(text("""INSERT INTO public.reads_id_card_events
            (institution_id,actor_auth_user_id,event_type,service_code,outcome,details)
            VALUES(:school,:actor,'verified','child_pickup','success',
              jsonb_build_object('action','parent_handover_confirmed',
                'guardian_auth_user_id',:guardian,'child_auth_user_id',:child))"""),
            {"school":staff.institution_id,"actor":staff.auth_user_id,
             "guardian":str(parent_challenge["guardian_auth_user_id"]),
             "child":str(parent_challenge["child_auth_user_id"])})
        db.commit()
        return {"handover_confirmed":True,"method":"parent_card_or_pin"}
    challenge = db.execute(text("""UPDATE public.reads_pickup_verification_challenges
        SET consumed_at=now()
        WHERE id=:challenge AND authorization_id=:authorization
          AND institution_id=:school AND actor_auth_user_id=:actor
          AND consumed_at IS NULL AND expires_at>now()
        RETURNING child_auth_user_id"""), {"challenge":body.challenge_id,"authorization":body.authorization_id,
        "school":staff.institution_id,"actor":staff.auth_user_id}).mappings().first()
    if not challenge:
        raise HTTPException(409,"The pickup verification expired or has already been used. Verify the collector again.")
    row = db.execute(text("""UPDATE public.reads_guardian_collector_authorizations
        SET uses=uses+1,
            status=CASE WHEN uses+1>=max_uses THEN 'exhausted' ELSE status END
        WHERE id=:id AND institution_id=:school
          AND child_auth_user_id=:child AND status='active'
          AND valid_from<=now() AND valid_until>now() AND uses<max_uses
        RETURNING guardian_auth_user_id,collector_auth_user_id,child_auth_user_id,uses,max_uses,status"""),
        {"id":body.authorization_id,"school":staff.institution_id,
         "child":challenge["child_auth_user_id"]}).mappings().first()
    if not row:
        raise HTTPException(409,"This collector authorisation is no longer valid or has already been used.")
    db.execute(text("""INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,service_code,outcome,details)
        VALUES(:school,:actor,'verified','child_pickup','success',
          jsonb_build_object('action','child_handover_confirmed',
            'authorization_id',:id,'child_auth_user_id',:child,
            'collector_auth_user_id',:collector,'uses',:uses,'status',:status))"""),
        {"school":staff.institution_id,"actor":staff.auth_user_id,
         "id":str(body.authorization_id),"child":str(row["child_auth_user_id"]),
         "collector":str(row["collector_auth_user_id"]),"uses":row["uses"],"status":row["status"]})
    db.commit()
    return {"handover_confirmed":True,"uses_remaining":row["max_uses"]-row["uses"],
            "authorization_status":row["status"]}


@router.get("/identity/services")
def list_services(db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    rows=db.execute(text("""SELECT service_code,audience,enabled,policy,updated_at FROM public.reads_school_service_permissions
      WHERE institution_id=:school ORDER BY service_code,audience"""),{"school":admin.institution_id}).mappings().all()
    return {"services":[dict(r) for r in rows]}

@router.put("/identity/services")
def set_service(body: ServiceRequest, db: Session = Depends(get_authenticated_db)):
    admin=actor_for(db)
    db.execute(text("""INSERT INTO public.reads_school_service_permissions(institution_id,service_code,audience,enabled,policy,updated_by,updated_at)
      VALUES(:school,:service,:audience,:enabled,CAST(:policy AS jsonb),:actor,now())
      ON CONFLICT(institution_id,service_code,audience) DO UPDATE SET enabled=EXCLUDED.enabled,policy=EXCLUDED.policy,updated_by=EXCLUDED.updated_by,updated_at=now()"""),
      {"school":admin.institution_id,"service":body.service_code,"audience":body.audience,"enabled":body.enabled,"policy":json.dumps(body.policy),"actor":admin.auth_user_id})
    db.commit()
    return {"service_code":body.service_code,"audience":body.audience,"enabled":body.enabled,"policy":body.policy}

def decode_qr_token(token: str) -> UUID:
    try:
        card_text, signature_text = token.split(".", 1)
        card_id = UUID(card_text)
        secret = get_settings().SAGE_ID_QR_SECRET
        if not secret or len(secret) < 32:
            raise ValueError("QR signing is not configured")
        expected = hmac.new(secret.encode(), str(card_id).encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature_text + "=" * (-len(signature_text) % 4))
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("Invalid QR signature")
        return card_id
    except (ValueError, TypeError, binascii.Error):
        raise HTTPException(401, "Invalid ID card QR credential.")

@router.post("/identity/verify-qr")
def verify_card_qr(body: VerifyQRRequest, db: Session = Depends(get_authenticated_db)):
    staff = actor_for(db, ("institution_admin", "teacher"))
    card_id = decode_qr_token(body.qr_token)
    card = db.execute(text("""SELECT reads_id_cards.id,reads_id_cards.auth_user_id,reads_id_cards.category,
        reads_id_cards.status,reads_id_cards.expires_at,reads_id_cards.institution_id,parent.full_name
        FROM public.reads_id_cards
        LEFT JOIN public.users parent ON parent.auth_user_id=reads_id_cards.auth_user_id
        WHERE reads_id_cards.id=:id AND (
          reads_id_cards.institution_id=:school OR
          (reads_id_cards.category='parent' AND reads_id_cards.institution_id IS NULL AND EXISTS (
            SELECT 1 FROM public.reads_guardian_school_access ga
            WHERE ga.guardian_auth_user_id=reads_id_cards.auth_user_id
              AND ga.institution_id=:school AND ga.status='active'
          ))
        )"""), {"id":card_id,"school":staff.institution_id}).mappings().first()
    if not card or card["status"] != "active" or (card["expires_at"] and card["expires_at"] <= datetime.now(timezone.utc)):
        db.execute(text("""INSERT INTO public.reads_id_card_events
          (card_id,institution_id,actor_auth_user_id,event_type,service_code,outcome)
          VALUES(:card,:school,:actor,'service_denied',:service,'denied')"""),
          {"card":card_id if card else None,"school":staff.institution_id,"actor":staff.auth_user_id,"service":body.service_code})
        db.commit()
        raise HTTPException(403, "This ID card is not active or is not valid for this school.")
    if body.service_code == "child_pickup" and card["category"] != "parent":
        raise HTTPException(409, "Child pickup requires a verified parent or authorised collector.")
    enabled = db.execute(text("""SELECT enabled FROM public.reads_school_service_permissions
        WHERE institution_id=:school AND service_code=:service AND audience=:audience"""),
        {"school":staff.institution_id,"service":body.service_code,"audience":card["category"]}).scalar()
    if not enabled:
        db.execute(text("""INSERT INTO public.reads_id_card_events
          (card_id,institution_id,actor_auth_user_id,event_type,service_code,outcome)
          VALUES(:card,:school,:actor,'service_denied',:service,'denied')"""),
          {"card":card_id,"school":staff.institution_id,"actor":staff.auth_user_id,"service":body.service_code})
        db.commit()
        raise HTTPException(403, "This school has not authorised this card for the selected service.")
    db.execute(text("""INSERT INTO public.reads_id_card_events
      (card_id,institution_id,actor_auth_user_id,event_type,service_code,outcome)
      VALUES(:card,:school,:actor,'verified',:service,'success')"""),
      {"card":card_id,"school":staff.institution_id,"actor":staff.auth_user_id,"service":body.service_code})
    db.commit()
    children = []
    if card["category"] == "parent":
        child_rows = db.execute(text("""SELECT ga.child_auth_user_id,u.full_name,i.reads_user_id
            FROM public.reads_guardian_school_access ga
            LEFT JOIN public.users u ON u.auth_user_id=ga.child_auth_user_id
            LEFT JOIN public.reads_identity_credentials i ON i.auth_user_id=ga.child_auth_user_id
            WHERE ga.guardian_auth_user_id=:guardian AND ga.institution_id=:school AND ga.status='active'
            ORDER BY u.full_name"""),
            {"guardian":card["auth_user_id"],"school":staff.institution_id}).mappings().all()
        for child in child_rows:
            challenge_id = None
            if body.service_code == "child_pickup":
                challenge_id = UUID(bytes=secrets.token_bytes(16), version=4)
                db.execute(text("""INSERT INTO public.reads_pickup_verification_challenges
                    (id,guardian_auth_user_id,institution_id,child_auth_user_id,actor_auth_user_id,expires_at)
                    VALUES(:id,:guardian,:school,:child,:actor,now()+interval '2 minutes')"""),
                    {"id":challenge_id,"guardian":card["auth_user_id"],"school":staff.institution_id,
                     "child":child["child_auth_user_id"],"actor":staff.auth_user_id})
            children.append({"user_id":str(child["child_auth_user_id"]),
                "full_name":child["full_name"] or "Student","reads_user_id":child["reads_user_id"],
                "pickup_challenge_id":str(challenge_id) if challenge_id else None})
        if body.service_code == "child_pickup":
            db.commit()
    return {"verified":True,"category":card["category"],"full_name":card["full_name"],"children":children,
            "service_code":body.service_code,"school_id":str(staff.institution_id),
            "card_status":"active"}
