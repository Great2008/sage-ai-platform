"""Transactional SMS adapter and attendance message composition for READS."""
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.core.config import get_settings


@dataclass(frozen=True)
class SmsResult:
    accepted: bool
    provider_message_id: str | None
    status: str
    detail: str | None = None


def build_attendance_message(
    school_name: str,
    child_names: list[str],
    event_type: str,
    attendance_times: dict[str, datetime | str] | None = None,
    timezone_name: str = "Africa/Lagos",
) -> str:
    """Compose one family SMS with an individual local timestamp per child."""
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
    action = ("has arrived at" if len(names) == 1 else "have arrived at") if event_type == "arrived" else ("has been signed out of" if len(names) == 1 else "have been signed out of")
    lines = [f"READS: {family} {action} {school_name}."]
    if attendance_times:
        zone = ZoneInfo(timezone_name)
        for name in names:
            value = attendance_times.get(name)
            if value is None:
                continue
            stamp = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=ZoneInfo("UTC"))
            lines.append(f"{name} - {stamp.astimezone(zone).strftime('%I:%M %p').lstrip('0')}")
    return "\n".join(lines)


def estimate_sms_segments(message: str) -> int:
    """Conservative GSM-7 estimate; Unicode messages use UCS-2 segment limits."""
    gsm_basic = "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
    gsm_extended = "^{}\\[~]|€"
    if all(char in gsm_basic or char in gsm_extended for char in message):
        units = sum(2 if char in gsm_extended else 1 for char in message)
        return max(1, (units + 152) // 153) if units > 160 else 1
    # Count UTF-16 code units: supplementary-plane characters (e.g. emoji)
    # occupy a surrogate pair and therefore consume two UCS-2 units.
    length = len(message.encode("utf-16-be")) // 2
    return max(1, (length + 66) // 67) if length > 70 else 1


def is_valid_nigerian_phone(phone_number: str) -> bool:
    import re
    return bool(re.fullmatch(r"\+234[789][01]\d{8}", phone_number or ""))


def is_configured() -> bool:
    """Whether the transactional provider can be called without exposing secrets."""
    settings = get_settings()
    return bool(
        settings.SMS_PROVIDER == "africas_talking"
        and settings.AFRICASTALKING_USERNAME
        and settings.AFRICASTALKING_API_KEY
        and settings.AFRICASTALKING_SENDER_ID
    )


def send_transactional_sms(phone_number: str, message: str) -> SmsResult:
    settings = get_settings()
    if settings.SMS_PROVIDER != "africas_talking":
        raise RuntimeError("The configured SMS provider is not supported.")
    username, api_key, sender_id = (
        settings.AFRICASTALKING_USERNAME,
        settings.AFRICASTALKING_API_KEY,
        settings.AFRICASTALKING_SENDER_ID,
    )
    if not username or not api_key or not sender_id:
        raise RuntimeError("Africa's Talking SMS credentials and approved sender ID are not configured.")
    if not is_valid_nigerian_phone(phone_number):
        raise ValueError("Parent phone number must be a valid Nigerian E.164 number.")
    if not message.strip():
        raise ValueError("SMS message cannot be empty.")
    response = httpx.post(
        settings.AFRICASTALKING_BASE_URL,
        headers={"apiKey": api_key, "Accept": "application/json"},
        data={"username": username, "to": phone_number, "message": message,
              "from": sender_id, "enqueue": "1"},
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
    return SmsResult(accepted, recipient.get("messageId"),
                     "queued" if accepted else "failed",
                     None if accepted else str(recipient.get("status") or "Provider rejected message."))
