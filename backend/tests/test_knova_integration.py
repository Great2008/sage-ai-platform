import time
import unittest

from pydantic import ValidationError

from app.api.v1.endpoints.integration import ClassesRequest, LinkRequest, signature_for, signature_is_valid

SECRET = "x" * 40
BODY = b'{"link_ref":"7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11"}'
REQUEST = dict(link_ref="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11", display_name="Ada Obi", class_id="b2a2c0e0-2e3f-4f55-8e11-123456789abc", terms_version="2026-12")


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
        for other in ("links.request", "links.status"):
            self.assertFalse(signature_is_valid(SECRET, other, stamp, signature, BODY))

    def test_old_timestamp_is_rejected(self):
        old = str(int(time.time()) - 3600)
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", old, signature_for(SECRET, old, "links.revoke", BODY), BODY))

    def test_malformed_timestamp_is_rejected(self):
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", "abc", "00", BODY))

    def test_wrong_secret_is_rejected(self):
        stamp = str(int(time.time()))
        signature = signature_for("y" * 40, stamp, "links.revoke", BODY)
        self.assertFalse(signature_is_valid(SECRET, "links.revoke", stamp, signature, BODY))


class KnovaIntegrationRequestTests(unittest.TestCase):
    def test_valid_request_is_accepted(self):
        data = LinkRequest(school_code="TESTJN23", **REQUEST)
        self.assertEqual(str(data.class_id), REQUEST["class_id"])

    def test_school_code_must_use_the_allowed_alphabet_and_length(self):
        for bad in ["testjn23", "TESTJN2", "TESTJN20", "TESTJNIO", "TESTJN234"]:
            with self.subTest(code=bad):
                with self.assertRaises(ValidationError):
                    LinkRequest(school_code=bad, **REQUEST)

    def test_new_class_selection_and_legacy_admission_are_supported(self):
        self.assertIsNotNone(LinkRequest(school_code="TESTJN23", **REQUEST).class_id)
        legacy = dict(REQUEST)
        legacy.pop("class_id")
        legacy["admission_number"] = "RC/2024/001"
        self.assertEqual(LinkRequest(school_code="TESTJN23", **legacy).admission_number, "RC/2024/001")

    def test_link_request_requires_a_class_or_legacy_admission(self):
        request = dict(REQUEST)
        request.pop("class_id")
        with self.assertRaises(ValidationError):
            LinkRequest(school_code="TESTJN23", **request)

    def test_class_lookup_requires_a_valid_school_code(self):
        self.assertEqual(ClassesRequest(school_code="TESTJN23").school_code, "TESTJN23")
        with self.assertRaises(ValidationError):
            ClassesRequest(school_code="TESTJN20")


if __name__ == "__main__":
    unittest.main()
