import unittest
from uuid import uuid4
from pydantic import ValidationError

from app.api.v1.endpoints.parent_sms import (
    PhoneVerificationRequest, PhoneVerificationConfirm, ParentSmsPreferences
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

    def test_withdrawal_requires_explicit_event_selection(self):
        request = ParentSmsPreferences(institution_id=uuid4(), arrival=True, departure=False)
        self.assertTrue(request.arrival)
        self.assertFalse(request.departure)


if __name__ == "__main__":
    unittest.main()
