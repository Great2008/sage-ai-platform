"""Internal durable dispatcher for prepaid school attendance SMS."""
import hmac
import logging
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services import sms_gateway

router = APIRouter()
logger = logging.getLogger(__name__)


def _authorised_dispatch(authorization: str | None, expected: str | None) -> bool:
    if not expected or len(expected) < 32 or not authorization:
        return False
    supplied = authorization.removeprefix("Bearer ").strip()
    return hmac.compare_digest(supplied, expected)


def _message_payload(row: Any) -> tuple[str, int]:
    children = row["out_children"] or []
    names = [item.get("name", "").strip() for item in children if item.get("name")]
    times = {
        item["name"]: item["event_at"]
        for item in children
        if item.get("name") and item.get("event_at")
    }
    message = sms_gateway.build_attendance_message(
        row["out_school_name"],
        names,
        row["out_event_type"],
        times,
        row["out_timezone"],
    )
    return message, sms_gateway.estimate_sms_segments(message)


@router.get("/attendance/sms-dispatch", include_in_schema=False)
def dispatch_attendance_sms(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Scheduled internal entry point. No authenticated school session is accepted."""
    settings = get_settings()
    if not _authorised_dispatch(authorization, settings.SAGE_SMS_DISPATCH_SECRET):
        raise HTTPException(401, "Invalid dispatcher credential.")
    if not sms_gateway.is_configured():
        # Leave queued messages and wallet units untouched until the provider is ready.
        raise HTTPException(503, "Transactional SMS provider is not configured.")

    recovered = db.execute(
        text("SELECT public.sage_recover_stale_attendance_sms()")
    ).scalar_one()
    claimed = db.execute(
        text("SELECT * FROM public.sage_claim_attendance_sms(:limit)"),
        {"limit": 10},
    ).mappings().all()
    db.commit()

    sent = 0
    awaiting_funds = 0
    rejected = 0
    uncertain = 0
    for row in claimed:
        try:
            try:
                message, segments = _message_payload(row)
                if segments > 20 or len(message) > 5000:
                    raise ValueError("family_sms_payload_exceeds_limit")
            except (ValueError, KeyError, TypeError) as exc:
                db.execute(
                    text("SELECT public.sage_fail_sms_preparation(:id,:error)"),
                    {"id": row["out_id"], "error": type(exc).__name__},
                )
                db.commit()
                rejected += 1
                continue

            prepared = db.execute(
                text("SELECT public.sage_prepare_attendance_sms(:id,:message,:segments)"),
                {"id": row["out_id"], "message": message, "segments": segments},
            ).scalar_one()
            db.commit()
            if not prepared:
                awaiting_funds += 1
                continue

            if not sms_gateway.is_valid_nigerian_phone(row["out_phone"]):
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,'rejected',NULL,:error)"),
                    {"id": row["out_id"], "error": "invalid_recipient"},
                )
                db.commit()
                rejected += 1
                continue

            try:
                result = sms_gateway.send_transactional_sms(row["out_phone"], message)
            except httpx.HTTPStatusError as exc:
                if 400 <= exc.response.status_code < 500:
                    outcome = "rejected"
                    rejected += 1
                else:
                    outcome = "uncertain"
                    uncertain += 1
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,:outcome,NULL,:error)"),
                    {"id": row["out_id"], "outcome": outcome,
                     "error": f"provider_http_{exc.response.status_code}"},
                )
                db.commit()
                continue
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                # The provider may have accepted the message before the connection failed.
                # Never automatically resend an ambiguous submission.
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,'uncertain',NULL,:error)"),
                    {"id": row["out_id"], "error": type(exc).__name__},
                )
                db.commit()
                uncertain += 1
                continue

            except Exception as exc:
                # Unexpected provider/response errors are ambiguous after submission.
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,'uncertain',NULL,:error)"),
                    {"id": row["out_id"], "error": type(exc).__name__[:80]},
                )
                db.commit()
                uncertain += 1
                continue

            if result.accepted:
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,'accepted',:provider_id,NULL)"),
                    {"id": row["out_id"], "provider_id": result.provider_message_id},
                )
                db.commit()
                sent += 1
            else:
                db.execute(
                    text("SELECT public.sage_finish_attendance_sms(:id,'rejected',:provider_id,:error)"),
                    {"id": row["out_id"], "provider_id": result.provider_message_id,
                     "error": (result.detail or "provider_rejected")[:80]},
                )
                db.commit()
                rejected += 1
        except Exception:
            db.rollback()
            logger.exception("Attendance SMS dispatch failed for outbox item %s", row["out_id"])
            # If the row was already moved to 'submitting', lease recovery will
            # mark it uncertain rather than risk sending a duplicate.
            continue

    return {
        "claimed": len(claimed),
        "sent": sent,
        "awaiting_funds": awaiting_funds,
        "rejected": rejected,
        "uncertain": uncertain,
        "stale_items_recovered": int(recovered or 0),
    }
