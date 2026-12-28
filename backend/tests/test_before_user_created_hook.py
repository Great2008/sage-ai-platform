import base64
import hashlib
import hmac
import unittest

from app.api.v1.endpoints.integration import verify_before_user_created_hook


class BeforeUserCreatedHookSignatureTests(unittest.TestCase):
    def setUp(self):
        self.key = b"test-hook-secret"
        self.secret = "v1,whsec_" + base64.b64encode(self.key).decode()
        self.webhook_id = "msg_123"
        self.timestamp = "1760000000"
        self.body = b'{"user":{"email":"student@example.com"}}'
        signed = f"{self.webhook_id}.{self.timestamp}.".encode() + self.body
        digest = base64.b64encode(hmac.new(self.key, signed, hashlib.sha256).digest()).decode()
        self.signature = f"v1,{digest}"

    def test_valid_supabase_hook_signature_is_accepted(self):
        self.assertTrue(verify_before_user_created_hook(
            self.secret, self.webhook_id, self.timestamp, self.signature,
            self.body, now=1760000000,
        ))

    def test_modified_body_is_rejected(self):
        self.assertFalse(verify_before_user_created_hook(
            self.secret, self.webhook_id, self.timestamp, self.signature,
            self.body + b" ", now=1760000000,
        ))

    def test_wrong_webhook_id_is_rejected(self):
        self.assertFalse(verify_before_user_created_hook(
            self.secret, "other", self.timestamp, self.signature,
            self.body, now=1760000000,
        ))

    def test_stale_signature_is_rejected(self):
        self.assertFalse(verify_before_user_created_hook(
            self.secret, self.webhook_id, self.timestamp, self.signature,
            self.body, now=1760001000,
        ))

    def test_malformed_secret_is_rejected(self):
        self.assertFalse(verify_before_user_created_hook(
            "not-a-hook-secret", self.webhook_id, self.timestamp,
            self.signature, self.body, now=1760000000,
        ))


if __name__ == "__main__":
    unittest.main()
