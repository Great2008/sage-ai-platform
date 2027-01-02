"""Server-to-server endpoints used by KNOVA. Every request is signed with a shared secret."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime
from uuid import UUID
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.identity import User

router = APIRouter()
MAX_CLOCK_SKEW_SECONDS = 300


class LinkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    school_code: str = Field(pattern=r"^[A-HJ-NP-Z2-9]{8}$")
    link_ref: UUID
    display_name: str = Field(min_length=1, max_length=120)
    class_id: UUID | None = None
    admission_number: str | None = Field(default=None, min_length=1, max_length=40)
    terms_version: str = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def require_class_or_legacy_admission(self):
        if self.class_id is None and self.admission_number is None:
            raise ValueError("A class selection is required")
        return self


class LinkRef(BaseModel):
    link_ref: UUID


class ClassesRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    school_code: str = Field(pattern=r"^[A-HJ-NP-Z2-9]{8}$")


def signature_for(secret: str, timestamp: str, action: str, body: bytes) -> str:
    return hmac.new(secret.encode(), f"{timestamp}.{action}.".encode() + body, hashlib.sha256).hexdigest()


def signature_is_valid(secret: str, action: str, timestamp: str, signature: str, body: bytes, now: float | None = None) -> bool:
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False
    if abs((now if now is not None else time.time()) - sent_at) > MAX_CLOCK_SKEW_SECONDS:
        return False
    return hmac.compare_digest(signature_for(secret, timestamp, action, body), signature)


def signed(action: str):
    async def check(request: Request, x_timestamp: str = Header(), x_signature: str = Header()) -> bytes:
        secret = os.environ.get("SAGE_INTEGRATION_SECRET", "")
        if len(secret) < 32:
            raise HTTPException(503, "Integration is not configured")
        body = await request.body()
        if not signature_is_valid(secret, action, x_timestamp, x_signature, body):
            raise HTTPException(401, "Invalid signature")
        return body

    return check


def parse(model, body: bytes):
    try:
        return model.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid request")


def as_link(row) -> dict:
    return {"institution": row["out_institution"], "class_name": row["out_class"], "status": row["out_status"]}


def sage_email_is_active(db: Session, email: str) -> bool:
    return bool(
        db.execute(
            text("SELECT private.sage_is_active_email(:email)"),
            {"email": email},
        ).scalar()
    )


@router.post("/links/request")
def request_link(body: bytes = Depends(signed("links.request")), db: Session = Depends(get_db)):
    data = parse(LinkRequest, body)
    if data.class_id is None and data.admission_number is None:
        raise HTTPException(422, "Choose a class or provide the legacy student reference")
    try:
        row = db.execute(
            text("SELECT * FROM public.sage_v2_integration_request_link(:code, :ref, :name, :class_id, :admission, :terms)"),
            {"code": data.school_code, "ref": data.link_ref, "name": data.display_name,
             "class_id": data.class_id, "admission": data.admission_number, "terms": data.terms_version},
        ).mappings().first()
        db.commit()
    except DBAPIError as error:
        db.rollback()
        if getattr(error.orig, "sqlstate", None) == "P0002":
            raise HTTPException(404, "Invalid code")
        if getattr(error.orig, "sqlstate", None) == "22023":
            raise HTTPException(422, "The selected class does not belong to this school")
        raise
    return as_link(row)


@router.post("/links/classes")
def link_classes(body: bytes = Depends(signed("links.classes")), db: Session = Depends(get_db)):
    data = parse(ClassesRequest, body)
    rows = db.execute(
        text("SELECT * FROM public.sage_v2_integration_school_classes(:code)"),
        {"code": data.school_code},
    ).mappings().all()
    if not rows:
        raise HTTPException(404, "School code is invalid or the school has no active classes")
    return {
        "institution": rows[0]["out_institution"],
        "classes": [{"id": str(row["out_class_id"]), "name": row["out_class"]} for row in rows],
    }


@router.post("/links/status")
def link_status(body: bytes = Depends(signed("links.status")), db: Session = Depends(get_db)):
    data = parse(LinkRef, body)
    row = db.execute(text("SELECT * FROM public.sage_v2_integration_link_status(:ref)"), {"ref": data.link_ref}).mappings().first()
    if row is None:
        raise HTTPException(404, "Link not found")
    return as_link(row)


@router.post("/links/revoke")
def revoke(body: bytes = Depends(signed("links.revoke")), db: Session = Depends(get_db)):
    data = parse(LinkRef, body)
    found = db.execute(text("SELECT public.sage_v2_integration_revoke_link(:ref)"), {"ref": data.link_ref}).scalar()
    db.commit()
    if not found:
        raise HTTPException(404, "Link not found")
    return {"ok": True}



def verify_before_user_created_hook(
    secret: str,
    webhook_id: str,
    webhook_timestamp: str,
    webhook_signature: str,
    body: bytes,
    now: float | None = None,
) -> bool:
    """Verify Supabase's Standard Webhooks signature for the Auth signup hook."""
    if not secret.startswith("v1,whsec_") or not webhook_id or not webhook_timestamp:
        return False
    try:
        sent_at = int(webhook_timestamp)
        key = base64.b64decode(secret.removeprefix("v1,whsec_"), validate=True)
    except (TypeError, ValueError):
        return False
    if abs((now if now is not None else time.time()) - sent_at) > MAX_CLOCK_SKEW_SECONDS:
        return False

    signed_content = f"{webhook_id}.{webhook_timestamp}.".encode() + body
    digest = base64.b64encode(
        hmac.new(key, signed_content, hashlib.sha256).digest()
    ).decode()
    candidates = [
        item.split(",", 1)[1]
        for item in webhook_signature.split()
        if item.startswith("v1,") and "," in item
    ]
    return any(hmac.compare_digest(digest, candidate) for candidate in candidates)


@router.post("/before-user-created")
async def before_user_created(request: Request, db: Session = Depends(get_db)):
    """Supabase Auth hook: reject email signups already active in either platform."""
    raw_body = await request.body()
    platform = request.query_params.get("platform", "").strip().lower()
    hook_secrets = {
        "sage": os.environ.get("SAGE_BEFORE_USER_CREATED_HOOK_SECRET", ""),
        "knova": os.environ.get("KNOVA_BEFORE_USER_CREATED_HOOK_SECRET", ""),
    }
    hook_secret = hook_secrets.get(platform, "")
    if not hook_secret:
        raise HTTPException(503, "Signup verification is not configured")
    if not verify_before_user_created_hook(
        hook_secret,
        request.headers.get("webhook-id", ""),
        request.headers.get("webhook-timestamp", ""),
        request.headers.get("webhook-signature", ""),
        raw_body,
    ):
        raise HTTPException(401, "Invalid signup verification")

    try:
        payload = json.loads(raw_body)
        email = str(payload.get("user", {}).get("email") or "").strip().casefold()
    except (TypeError, ValueError):
        raise HTTPException(400, "Invalid signup payload")

    if not email:
        return {}

    if "@" not in email or len(email) > 254:
        raise HTTPException(400, "Enter a valid email address")

    try:
        sage_active = sage_email_is_active(db, email)
    except Exception:
        db.rollback()
        raise HTTPException(503, "Could not verify account status. Try again shortly")

    if sage_active:
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "http_code": 409,
                    "message": "An active account with this email already exists in SAGE or KNOVA. Sign in to your existing account instead.",
                }
            },
        )

    integration_secret = os.environ.get("SAGE_INTEGRATION_SECRET", "")
    if len(integration_secret) < 32:
        raise HTTPException(503, "Cross-platform account verification is not configured")

    knova_url = os.environ.get(
        "KNOVA_INTEGRATION_URL",
        "https://backend-production-165ea380.up.railway.app",
    ).rstrip("/")
    check_body = json.dumps({"email": email}, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    signature = signature_for(integration_secret, timestamp, "email.active", check_body)

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{knova_url}/api/integration/email/active",
                content=check_body,
                headers={
                    "Content-Type": "application/json",
                    "X-Timestamp": timestamp,
                    "X-Signature": signature,
                },
            )
        response.raise_for_status()
        knova_active = bool(response.json().get("active"))
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Could not verify account status. Try again shortly")

    if knova_active:
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "http_code": 409,
                    "message": "An active account with this email already exists in SAGE or KNOVA. Sign in to your existing account instead.",
                }
            },
        )

    return {}


class KnovaIdentityPayload(BaseModel):
    central_user_id: UUID
    email: str = Field(min_length=3, max_length=254)
    full_name: str = Field(default="", max_length=200)


class KnovaMigrationPayload(BaseModel):
    knova_user_id: UUID
    email: str = Field(min_length=3, max_length=254)
    full_name: str = Field(default="", max_length=200)
    knova_role: str = Field(pattern=r"^(student|guardian|admin)$")


def _verify_knova_identity_request(request: Request, raw_body: bytes, action: str) -> None:
    secret = os.environ.get("SAGE_INTEGRATION_SECRET", "")
    timestamp = request.headers.get("x-timestamp", "")
    signature = request.headers.get("x-signature", "")
    if len(secret) < 32 or not signature_is_valid(secret, action, timestamp, signature, raw_body):
        raise HTTPException(401, "Invalid integration signature")


def _supabase_admin_headers(secret_key: str) -> dict:
    return {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }


async def _verify_central_sage_user(auth_user_id: UUID, email: str) -> None:
    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "")
    if not supabase_url or not secret_key:
        raise HTTPException(503, "Central identity verification is not configured")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{supabase_url}/auth/v1/admin/users/{auth_user_id}",
                headers=_supabase_admin_headers(secret_key),
            )
        if response.status_code != 200:
            raise HTTPException(401, "The central SAGE account could not be verified")
        payload = response.json()
        user = payload.get("user", payload)
        if (
            str(user.get("id")) != str(auth_user_id)
            or (user.get("email") or "").strip().casefold() != email
            or user.get("email_confirmed_at") is None
        ):
            raise HTTPException(403, "Verify the central SAGE email before linking this account")
    except httpx.HTTPError:
        raise HTTPException(503, "Could not verify the central SAGE account. Please try again")


def _bind_verified_knova_identity(db: Session, auth_user_id: UUID) -> None:
    """Set transaction-local identity after HMAC and Supabase Auth verification."""
    db.execute(
        text("SELECT set_config('sage.auth_user_id', :auth_user_id, true)"),
        {"auth_user_id": str(auth_user_id)},
    )


def _ensure_sage_student_profile(db: Session, auth_user_id: UUID, email: str, full_name: str) -> None:
    existing = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if existing:
        return
    email_owners = db.query(User).filter(User.email.ilike(email)).limit(2).all()
    if len(email_owners) > 1:
        raise HTTPException(409, "More than one SAGE profile matches this email and needs account review")
    if email_owners and email_owners[0].auth_user_id != auth_user_id:
        raise HTTPException(409, "A SAGE profile already owns this email and needs account review")
    # HMAC and central Auth verification have completed before this call.
    # The unique auth_user_id conflict is handled atomically so simultaneous
    # KNOVA retries cannot race between the lookup above and the insert.
    _bind_verified_knova_identity(db, auth_user_id)
    statement = pg_insert(User).values(
        auth_user_id=auth_user_id,
        institution_id=None,
        full_name=full_name.strip() or "KNOVA Learner",
        email=email,
        role="student",
        is_active=True,
    ).on_conflict_do_nothing(index_elements=[User.auth_user_id])
    try:
        db.execute(statement)
        db.commit()
    except IntegrityError as exc:
        # A concurrent request may have claimed the email for another
        # central identity. Re-check after rollback and return a clear
        # conflict rather than leaking a database exception.
        db.rollback()
        _bind_verified_knova_identity(db, auth_user_id)
        existing = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
        if existing:
            return
        email_owners = db.query(User).filter(User.email.ilike(email)).limit(2).all()
        if email_owners:
            raise HTTPException(409, "A SAGE profile already owns this email and needs account review") from exc
        raise HTTPException(409, "The SAGE learner profile could not be provisioned; retry the request") from exc


@router.post("/knova-user-provision")
async def provision_knova_user(request: Request, db: Session = Depends(get_db)):
    """Idempotently create a least-privilege SAGE student profile for KNOVA users."""
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.user.provision")
    data = parse(KnovaIdentityPayload, raw_body)
    email = data.email.strip().casefold()
    if "@" not in email:
        raise HTTPException(422, "Invalid email address")
    await _verify_central_sage_user(data.central_user_id, email)
    _ensure_sage_student_profile(db, data.central_user_id, email, data.full_name)
    return {"ok": True}


@router.post("/knova-account-migration")
async def migrate_knova_account(request: Request, db: Session = Depends(get_db)):
    """Create the central SAGE identity for a verified legacy KNOVA account."""
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.account.migrate")
    data = parse(KnovaMigrationPayload, raw_body)
    email = data.email.strip().casefold()
    if "@" not in email:
        raise HTTPException(422, "Invalid email address")

    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "")
    publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
    frontend_url = os.environ.get("SAGE_FRONTEND_URL", "https://sage-ai-platform.ccgworld.org").rstrip("/")
    if not supabase_url or not secret_key or not publishable_key:
        raise HTTPException(503, "Secure account migration is not configured")

    admin_headers = _supabase_admin_headers(secret_key)
    async with httpx.AsyncClient(timeout=12.0) as client:
        response = await client.post(
            f"{supabase_url}/auth/v1/admin/users",
            headers=admin_headers,
            json={
                "email": email,
                "password": secrets.token_urlsafe(48),
                "email_confirm": True,
                "user_metadata": {
                    "full_name": data.full_name,
                    "account_type": data.knova_role,
                },
            },
        )
        if response.status_code in (409, 422):
            # Do not disclose whether an account exists. The user can use the
            # central SAGE login; KNOVA will link it after verified sign-in.
            raise HTTPException(409, "A central SAGE account already exists")
        if response.status_code not in (200, 201):
            raise HTTPException(502, "SAGE could not create the shared account")

        try:
            central_user_id = UUID(response.json()["id"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(502, "SAGE returned an invalid account response")

        email_setup_sent = False
        redirect_to = f"{frontend_url}/reset-password"
        recovery_url = f"{supabase_url}/auth/v1/recover?redirect_to={quote(redirect_to, safe='')}"
        recovery_headers = {
            "apikey": publishable_key,
            "Authorization": f"Bearer {publishable_key}",
            "Content-Type": "application/json",
        }
        try:
            recovery = await client.post(
                recovery_url,
                headers=recovery_headers,
                json={"email": email},
            )
            email_setup_sent = recovery.status_code in (200, 201, 204)
        except httpx.HTTPError:
            email_setup_sent = False

    if data.knova_role == "student":
        _ensure_sage_student_profile(db, central_user_id, email, data.full_name)

    return {
        "central_user_id": str(central_user_id),
        "password_setup_email_sent": email_setup_sent,
    }


class GuardianSchoolLink(BaseModel):
    guardian_link_ref: UUID
    child_auth_user_id: UUID
    school_link_ref: UUID


class GuardianIdentitySyncPayload(BaseModel):
    central_user_id: UUID
    email: str = Field(min_length=3, max_length=254)
    full_name: str = Field(default="", max_length=200)
    links: list[GuardianSchoolLink] = Field(default_factory=list, max_length=100)


@router.post("/guardian-identity-sync")
async def sync_guardian_identity(request: Request, db: Session = Depends(get_db)):
    """Sync only verified KNOVA guardian links and school-approved child links."""
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.guardian.identity.sync")
    data = parse(GuardianIdentitySyncPayload, raw_body)
    email = data.email.strip().casefold()
    if "@" not in email:
        raise HTTPException(422, "Invalid email address")
    await _verify_central_sage_user(data.central_user_id, email)

    links_json = json.dumps(
        [link.model_dump(mode="json") for link in data.links],
        separators=(",", ":"),
    )
    try:
        result = db.execute(text("""
            SELECT * FROM public.sage_sync_guardian_identity(
              :uid,:email,:full_name,CAST(:links AS jsonb)
            )
        """), {
            "uid": data.central_user_id,
            "email": email,
            "full_name": data.full_name,
            "links": links_json,
        }).mappings().one()
        db.commit()
    except Exception as error:
        db.rollback()
        if getattr(getattr(error, "orig", None), "sqlstate", None) == "23514":
            raise HTTPException(409, "This account is already assigned a non-guardian school role")
        raise
    return {
        "synced": True,
        "reads_user_id": result["out_reads_user_id"],
        "family_card_number": result["out_card_number"],
        "family_card_id": str(result["out_card_id"]),
        "active_school_links": len(data.links),
    }


class GuardianCollectorRequestPayload(BaseModel):
    central_user_id: UUID
    email: str = Field(min_length=3, max_length=254)
    child_auth_user_id: UUID
    school_link_ref: UUID
    collector_reads_user_id: str = Field(pattern=r"^RDS-[A-F0-9]{10}$")
    valid_from: datetime
    valid_until: datetime
    max_uses: int = Field(default=1, ge=1, le=20)


class GuardianCollectorListPayload(BaseModel):
    central_user_id: UUID
    email: str = Field(min_length=3, max_length=254)


class GuardianCollectorRevokePayload(GuardianCollectorListPayload):
    authorization_id: UUID


@router.post("/guardian-collectors")
async def list_guardian_collectors(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.guardian.collectors.list")
    data = parse(GuardianCollectorListPayload, raw_body)
    email = data.email.strip().casefold()
    await _verify_central_sage_user(data.central_user_id, email)
    rows = db.execute(text("""
        SELECT * FROM public.sage_list_guardian_collectors(:guardian)
    """), {"guardian": data.central_user_id}).mappings().all()
    return {"collectors": [{
        "authorization_id": str(row["out_id"]),
        "institution_id": str(row["out_institution_id"]),
        "school_name": row["out_school_name"],
        "child_name": row["out_child_name"],
        "collector_name": row["out_collector_name"],
        "collector_reads_user_id": row["out_collector_reads_id"],
        "valid_from": row["out_valid_from"],
        "valid_until": row["out_valid_until"],
        "max_uses": row["out_max_uses"],
        "uses": row["out_uses"],
        "status": row["out_status"],
        "created_at": row["out_created_at"],
    } for row in rows]}


@router.post("/guardian-collector-revoke")
async def revoke_guardian_collector(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.guardian.collector.revoke")
    data = parse(GuardianCollectorRevokePayload, raw_body)
    email = data.email.strip().casefold()
    await _verify_central_sage_user(data.central_user_id, email)
    row = db.execute(text("""
        SELECT * FROM public.sage_revoke_guardian_collector(:guardian,:authorization)
    """), {"guardian": data.central_user_id,
           "authorization": data.authorization_id}).mappings().first()
    if row is None:
        db.rollback()
        raise HTTPException(404, "An active collector authorisation for this family was not found.")
    db.commit()
    return {"revoked": True, "authorization_id": str(row["out_id"])}



@router.post("/guardian-collector-request")
async def request_guardian_collector(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.guardian.collector.request")
    data = parse(GuardianCollectorRequestPayload, raw_body)
    email = data.email.strip().casefold()
    await _verify_central_sage_user(data.central_user_id, email)
    raw_credential = secrets.token_urlsafe(32)
    credential_hash = hashlib.sha256(raw_credential.encode()).hexdigest()
    try:
        result = db.execute(text("""
            SELECT * FROM public.sage_request_guardian_collector(
              :guardian,:child,:school_link,:collector,:credential_hash,
              :valid_from,:valid_until,:max_uses
            )
        """), {
            "guardian": data.central_user_id,
            "child": data.child_auth_user_id,
            "school_link": data.school_link_ref,
            "collector": data.collector_reads_user_id,
            "credential_hash": credential_hash,
            "valid_from": data.valid_from,
            "valid_until": data.valid_until,
            "max_uses": data.max_uses,
        }).mappings().one()
        db.commit()
    except Exception as error:
        db.rollback()
        code = getattr(getattr(error, "orig", None), "sqlstate", None)
        if code == "42501":
            raise HTTPException(403, "You are not authorised for this child at the selected school")
        if code == "22023":
            raise HTTPException(422, "Collector identity or authorisation period is invalid")
        raise
    return {
        "requested": True,
        "authorization_id": str(result["out_authorization_id"]),
        "institution_id": str(result["out_institution_id"]),
        "collector_credential": raw_credential,
        "status": "pending_school",
        "message": "The school must approve this temporary collector credential before it can be used.",
    }

class GuardianReportCardsPayload(BaseModel):
    central_user_id: UUID
    email: str = Field(min_length=3, max_length=254)


@router.post("/guardian-report-cards")
async def get_guardian_report_cards(request: Request, db: Session = Depends(get_db)):
    """Return published reports to KNOVA after verifying the shared guardian identity."""
    raw_body = await request.body()
    _verify_knova_identity_request(request, raw_body, "knova.guardian.report-cards.list")
    data = parse(GuardianReportCardsPayload, raw_body)
    email = data.email.strip().casefold()
    if "@" not in email:
        raise HTTPException(422, "Invalid email address")
    await _verify_central_sage_user(data.central_user_id, email)
    db.execute(
        text("SELECT set_config('sage.auth_user_id', :auth_user_id, true)"),
        {"auth_user_id": str(data.central_user_id)},
    )
    rows = db.execute(text("""
        SELECT out_id,out_snapshot,out_published_at
        FROM public.sage_guardian_published_report_cards()
        ORDER BY out_published_at DESC NULLS LAST
        LIMIT 100
    """)).mappings().all()
    official_rows = db.execute(text("""
        SELECT out_id,out_snapshot,out_published_at
        FROM public.sage_guardian_published_term_results()
        ORDER BY out_published_at DESC NULLS LAST
        LIMIT 100
    """)).mappings().all()
    cards = [{
        "id": str(row["out_id"]),
        "snapshot": row["out_snapshot"],
        "published_at": row["out_published_at"].isoformat() if row["out_published_at"] else None,
    } for row in rows]
    cards.extend({
        "id": str(row["out_id"]),
        "snapshot": row["out_snapshot"],
        "published_at": row["out_published_at"].isoformat() if row["out_published_at"] else None,
    } for row in official_rows)
    cards.sort(key=lambda item: item["published_at"] or "", reverse=True)
    return {"report_cards": cards[:100]}
