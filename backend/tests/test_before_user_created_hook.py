import base64
import hashlib
import hmac
import unittest

from app.api.v1.endpoints.integration import sage_email_is_active, verify_before_user_created_hook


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


class SageActiveEmailLookupTests(unittest.TestCase):
    class Result:
        def __init__(self, value):
            self.value = value

        def scalar(self):
            return self.value

    class FakeDatabase:
        def __init__(self, value):
            self.value = value
            self.query = None
            self.params = None

        def execute(self, query, params):
            self.query = str(query)
            self.params = params
            return SageActiveEmailLookupTests.Result(self.value)

    def test_lookup_uses_private_function_and_returns_active_state(self):
        database = self.FakeDatabase(True)
        self.assertTrue(sage_email_is_active(database, "learner@example.com"))
        self.assertIn("private.sage_is_active_email", database.query)
        self.assertEqual(database.params, {"email": "learner@example.com"})

    def test_lookup_returns_false_for_inactive_or_missing_account(self):
        database = self.FakeDatabase(False)
        self.assertFalse(sage_email_is_active(database, "learner@example.com"))


if __name__ == "__main__":
    unittest.main()
