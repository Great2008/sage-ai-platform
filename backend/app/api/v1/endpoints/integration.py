"""Server-to-server endpoints used by KNOVA. Every request is signed with a shared secret."""
import hashlib
import hmac
import os
import time
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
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
