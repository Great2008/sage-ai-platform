"""Server-to-server endpoints used by KNOVA. Every request is signed with a shared secret."""
import base64
import hashlib
import hmac
import json
import os
import time
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.database import get_db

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
        sage_active = bool(
            db.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM public.users "
                    "WHERE lower(trim(email)) = :email AND is_active IS TRUE)"
                ),
                {"email": email},
            ).scalar()
        )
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
