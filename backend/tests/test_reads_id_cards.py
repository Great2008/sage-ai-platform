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

    def test_qr_signing_requires_a_strong_configured_secret(self):
        identity_cards.get_settings = lambda: SimpleNamespace(SAGE_ID_QR_SECRET="short")
        with self.assertRaises(HTTPException) as error:
            identity_cards.qr_for(uuid4())
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
