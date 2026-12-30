import unittest
from uuid import uuid4
from pydantic import ValidationError
from types import SimpleNamespace
from unittest.mock import patch

from app.api.v1.endpoints.parent_sms import (
    PhoneVerificationRequest, PhoneVerificationConfirm, ParentSmsPreferences,
    ParentCollectorRequest
)


class ParentSmsConsentRequestTests(unittest.TestCase):
    def test_phone_request_requires_nigerian_e164(self):
        request = PhoneVerificationRequest(institution_id=uuid4(), phone_number="+2348031234567")
        self.assertEqual(request.phone_number, "+2348031234567")
        with self.assertRaises(ValidationError):
            PhoneVerificationRequest(institution_id=uuid4(), phone_number="08031234567")

    def test_verification_code_must_be_six_digits(self):
        with self.assertRaises(ValidationError):
            PhoneVerificationConfirm(institution_id=uuid4(), phone_number="+2348031234567",
                                     code="12345", arrival=True)

    def test_otp_digest_is_peppered_and_deterministic(self):
        from app.api.v1.endpoints.parent_sms import otp_digest
        guardian, school = uuid4(), uuid4()
        with patch("app.api.v1.endpoints.parent_sms.get_settings",
                   return_value=SimpleNamespace(SAGE_ID_QR_SECRET="s" * 48)):
            first = otp_digest(guardian, school, "+2348031234567", "123456")
            second = otp_digest(guardian, school, "+2348031234567", "123456")
            other = otp_digest(guardian, school, "+2348031234567", "654321")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), 64)

    def test_parent_collector_request_limits_uses_and_requires_reads_id(self):
        request = ParentCollectorRequest(
            institution_id=uuid4(), child_auth_user_id=uuid4(),
            collector_reads_user_id="RDS-0123456789",
            valid_until=__import__("datetime").datetime(2027, 1, 1, tzinfo=__import__("datetime").timezone.utc),
            max_uses=5,
        )
        self.assertEqual(request.max_uses, 5)
        with self.assertRaises(ValidationError):
            ParentCollectorRequest(
                institution_id=uuid4(), child_auth_user_id=uuid4(),
                collector_reads_user_id="not-a-reads-id",
                valid_until=__import__("datetime").datetime(2027, 1, 1, tzinfo=__import__("datetime").timezone.utc),
                max_uses=21,
            )

    def test_withdrawal_requires_explicit_event_selection(self):
        request = ParentSmsPreferences(institution_id=uuid4(), arrival=True, departure=False)
        self.assertTrue(request.arrival)
        self.assertFalse(request.departure)


if __name__ == "__main__":
    unittest.main()
