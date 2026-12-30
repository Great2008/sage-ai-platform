"""Transactional SMS adapter for READS notifications.

Africa's Talking is the selected Nigerian gateway. Credentials are supplied only
through deployment environment variables; they are never stored in the database.
"""
from dataclasses import dataclass

import httpx

from app.core.config import get_settings


@dataclass(frozen=True)
class SmsResult:
    accepted: bool
    provider_message_id: str | None
    status: str
    detail: str | None = None


def build_attendance_message(school_name: str, child_names: list[str], event_type: str) -> str:
    if event_type not in {"arrived", "departed"}:
        raise ValueError("Unsupported attendance event type.")
    names = [name.strip() for name in child_names if name and name.strip()]
    if not names:
        raise ValueError("At least one child name is required.")
    if len(names) == 1:
        family = names[0]
    elif len(names) == 2:
        family = f"{names[0]} and {names[1]}"
    else:
        family = ", ".join(names[:-1]) + f" and {names[-1]}"
    if event_type == "arrived":
        action = "has arrived at" if len(names) == 1 else "have arrived at"
    else:
        action = "has been signed out of" if len(names) == 1 else "have been signed out of"
    return f"READS: {family} {action} {school_name}."


def send_transactional_sms(phone_number: str, message: str) -> SmsResult:
    settings = get_settings()
    if settings.SMS_PROVIDER != "africas_talking":
        raise RuntimeError("The configured SMS provider is not supported.")

    username = settings.AFRICASTALKING_USERNAME
    api_key = settings.AFRICASTALKING_API_KEY
    sender_id = settings.AFRICASTALKING_SENDER_ID
    if not username or not api_key or not sender_id:
        raise RuntimeError("Africa's Talking SMS credentials and approved sender ID are not configured.")
    if not phone_number.startswith("+234") or len(phone_number) < 14 or len(phone_number) > 15:
        raise ValueError("Parent phone number must be a valid Nigerian E.164 number.")
    if not message.strip():
        raise ValueError("SMS message cannot be empty.")

    response = httpx.post(
        settings.AFRICASTALKING_BASE_URL,
        headers={"apiKey": api_key, "Accept": "application/json"},
        data={
            "username": username,
            "to": phone_number,
            "message": message,
            "from": sender_id,
            "enqueue": "1",
        },
        timeout=15.0,
    )
    response.raise_for_status()
    payload = response.json()
    recipients = (payload.get("SMSMessageData") or {}).get("Recipients") or []
    if not recipients:
        return SmsResult(False, None, "failed", "Provider returned no recipient status.")
    recipient = recipients[0]
    code = str(recipient.get("statusCode", ""))
    accepted = code == "101"
    return SmsResult(
        accepted=accepted,
        provider_message_id=recipient.get("messageId"),
        status="queued" if accepted else "failed",
        detail=None if accepted else str(recipient.get("status") or "Provider rejected message."),
    )
