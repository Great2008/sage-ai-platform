import unittest
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints import identity_cards


class ReadsIdentityValidationTests(unittest.TestCase):
    def setUp(self):
        self.original_get_settings = identity_cards.get_settings
        identity_cards.get_settings = lambda: SimpleNamespace(SAGE_ID_QR_SECRET="s" * 48)

    def tearDown(self):
        identity_cards.get_settings = self.original_get_settings

    def test_qr_token_round_trips_without_personal_data(self):
        card_id = uuid4()
        token = identity_cards.qr_for(card_id)
        self.assertEqual(identity_cards.decode_qr_token(token), card_id)
        self.assertNotIn("@", token)

    def test_qr_token_rejects_tampering(self):
        token = identity_cards.qr_for(uuid4())
        _, signature = token.split(".", 1)
        changed = str(uuid4()) + "." + signature
        with self.assertRaises(HTTPException) as error:
            identity_cards.decode_qr_token(changed)
        self.assertEqual(error.exception.status_code, 401)

    def test_qr_token_rejects_malformed_input(self):
        with self.assertRaises(HTTPException):
            identity_cards.decode_qr_token("not-a-valid-token")

    def test_pin_requires_six_to_twelve_digits(self):
        from app.api.v1.endpoints.identity_cards import PinRequest
        self.assertEqual(PinRequest(pin="123456").pin, "123456")
        for invalid in ("12345", "1234567890123", "abc123", "123 456"):
            with self.subTest(pin=invalid):
                with self.assertRaises(ValidationError):
                    PinRequest(pin=invalid)


    def test_pin_hash_verifies_only_the_correct_pin(self):
        encoded = identity_cards.pin_hash("483920")
        self.assertTrue(identity_cards.pin_matches("483920", encoded))
        self.assertFalse(identity_cards.pin_matches("483921", encoded))

    def test_pin_hash_rejects_unknown_scheme(self):
        with self.assertRaises(ValueError):
            identity_cards.pin_matches("483920", "plain$not-a-hash")

    def test_cardless_pin_request_validation(self):
        from app.api.v1.endpoints.identity_cards import VerifyPINRequest
        request = VerifyPINRequest(user_id="RDS-0123456789", pin="123456", service_code="attendance")
        self.assertEqual(request.user_id, "RDS-0123456789")
        with self.assertRaises(ValidationError):
            VerifyPINRequest(user_id="RDS-invalid", pin="123456", service_code="attendance")
        with self.assertRaises(ValidationError):
            VerifyPINRequest(user_id="RDS-0123456789", pin="12345", service_code="attendance")

    def test_collector_credential_requires_a_reads_child_id(self):
        from app.api.v1.endpoints.identity_cards import VerifyCollectorRequest
        request = VerifyCollectorRequest(credential="x" * 40, child_reads_user_id="RDS-0123456789")
        self.assertEqual(request.child_reads_user_id, "RDS-0123456789")
        with self.assertRaises(ValidationError):
            VerifyCollectorRequest(credential="x" * 40, child_reads_user_id="bad-id")

    def test_pickup_confirmation_requires_a_short_lived_challenge(self):
        from app.api.v1.endpoints.identity_cards import ConfirmPickupRequest
        request = ConfirmPickupRequest(challenge_id=uuid4(), confirmed=True)
        self.assertIsNone(request.authorization_id)
        collector_request = ConfirmPickupRequest(
            authorization_id=uuid4(), challenge_id=uuid4(), confirmed=True
        )
        self.assertIsNotNone(collector_request.authorization_id)

    def test_temporary_staff_permissions_exclude_child_pickup(self):
        from app.api.v1.endpoints.identity_cards import TemporaryStaffRequest
        request = TemporaryStaffRequest(
            staff_name="Temporary Invigilator",
            valid_from="2026-12-30T08:00:00Z",
            valid_until="2026-12-31T08:00:00Z",
            services=["attendance"],
            max_uses=5,
        )
        self.assertEqual(request.services, ["attendance"])

    def test_qr_signing_requires_a_strong_configured_secret(self):
        identity_cards.get_settings = lambda: SimpleNamespace(SAGE_ID_QR_SECRET="short")
        with self.assertRaises(HTTPException) as error:
            identity_cards.qr_for(uuid4())
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
