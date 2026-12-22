import time
import unittest

from pydantic import ValidationError

from app.api.v1.endpoints.integration import RedeemRequest, signature_for, signature_is_valid

SECRET = "x" * 40
BODY = b'{"link_ref":"7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11"}'
REDEEM = dict(link_ref="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11", display_name="Ada", guardian_pending=False, terms_version="2026-12")


def signed(action="links.revoke", body=BODY):
    stamp = str(int(time.time()))
    return stamp, signature_for(SECRET, stamp, action, body)


class KnovaIntegrationSignatureTests(unittest.TestCase):
    def test_valid_signature_is_accepted(self):
        stamp, signature = signed()
        self.assertTrue(signature_is_valid(SECRET, "links.revoke", stamp, signature, BODY))

    def test_changed_body_is_rejected(self):
        stamp, signature = signed()
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", stamp, signature, BODY + b" "))

    def test_signature_cannot_be_reused_for_another_action(self):
        stamp, signature = signed("links.revoke")
        self.assertFalse(signature_is_valid(SECRET, "links.redeem", stamp, signature, BODY))

    def test_old_timestamp_is_rejected(self):
        old = str(int(time.time()) - 3600)
        signature = signature_for(SECRET, old, "links.revoke", BODY)
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", old, signature, BODY))

    def test_malformed_timestamp_is_rejected(self):
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", "abc", "00", BODY))

    def test_wrong_secret_is_rejected(self):
        stamp = str(int(time.time()))
        signature = signature_for("y" * 40, stamp, "links.revoke", BODY)
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", stamp, signature, BODY))


class KnovaIntegrationRequestTests(unittest.TestCase):
    def test_valid_code_is_accepted(self):
        self.assertEqual(RedeemRequest(code="TESTJN23", **REDEEM).code, "TESTJN23")

    def test_code_must_use_the_allowed_alphabet_and_length(self):
        for bad in ["testjn23", "TESTJN2", "TESTJN20", "TESTJNIO", "TESTJN234"]:
            with self.subTest(code=bad):
                with self.assertRaises(ValidationError):
                    RedeemRequest(code=bad, **REDEEM)


if __name__ == "__main__":
    unittest.main()
