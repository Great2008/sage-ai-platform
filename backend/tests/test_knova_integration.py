import time
import unittest
from unittest.mock import Mock
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.api.v1.endpoints.integration import (ClassesRequest, GuardianReportCardsPayload, KnovaIdentityPayload, KnovaMigrationPayload, LinkRequest, _bind_verified_knova_identity, _ensure_sage_student_profile, signature_for, signature_is_valid)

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



class SharedIdentityRequestTests(unittest.TestCase):
    def test_verified_knova_identity_is_bound_transaction_locally_for_rls(self):
        db = Mock()
        auth_id = UUID("7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11")
        _bind_verified_knova_identity(db, auth_id)
        db.execute.assert_called_once()
        args, kwargs = db.execute.call_args
        self.assertEqual(kwargs, {})
        self.assertEqual(args[1], {"auth_user_id": str(auth_id)})

    def test_knova_student_provisioning_uses_atomic_auth_identity_conflict_handling(self):
        db = Mock()
        db.query.return_value.filter.return_value.one_or_none.return_value = None
        db.query.return_value.filter.return_value.limit.return_value.all.return_value = []
        auth_id = UUID("7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11")

        _ensure_sage_student_profile(db, auth_id, "student@example.com", "Ada Obi")

        statement = db.execute.call_args_list[-1].args[0]
        compiled = str(statement.compile(dialect=postgresql.dialect()))
        self.assertIn("ON CONFLICT (auth_user_id) DO NOTHING", compiled)
        db.commit.assert_called_once()

    def test_knova_student_provisioning_reports_concurrent_email_conflict(self):
        db = Mock()
        db.query.return_value.filter.return_value.one_or_none.side_effect = [None, None]
        db.query.return_value.filter.return_value.limit.return_value.all.side_effect = [[], [Mock()]]
        db.commit.side_effect = IntegrityError("insert", {}, Exception("duplicate email"))
        auth_id = UUID("7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11")

        with self.assertRaises(HTTPException) as raised:
            _ensure_sage_student_profile(db, auth_id, "student@example.com", "Ada Obi")

        self.assertEqual(raised.exception.status_code, 409)
        db.rollback.assert_called_once()

    def test_knova_provision_payload_requires_identity_and_email(self):
        data = KnovaIdentityPayload(
            central_user_id="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11",
            email="student@example.com",
            full_name="Ada Obi",
        )
        self.assertEqual(data.email, "student@example.com")

    def test_migration_preserves_supported_knova_roles(self):
        for role in ("student", "guardian", "admin"):
            with self.subTest(role=role):
                data = KnovaMigrationPayload(
                    knova_user_id="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11",
                    email="student@example.com",
                    full_name="Ada Obi",
                    knova_role=role,
                )
                self.assertEqual(data.knova_role, role)

    def test_migration_rejects_unknown_privileged_role(self):
        with self.assertRaises(ValidationError):
            KnovaMigrationPayload(
                knova_user_id="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11",
                email="student@example.com",
                full_name="Ada Obi",
                knova_role="super_admin",
            )


    def test_guardian_report_card_payload_requires_central_identity_and_email(self):
        data = GuardianReportCardsPayload(
            central_user_id="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11",
            email="parent@example.com",
        )
        self.assertEqual(data.email, "parent@example.com")

    def test_guardian_report_card_payload_rejects_missing_identity(self):
        with self.assertRaises(ValidationError):
            GuardianReportCardsPayload(email="parent@example.com")

    def test_guardian_report_card_action_signature_is_scoped(self):
        stamp = str(int(time.time()))
        action = "knova.guardian.report-cards.list"
        signature = signature_for(SECRET, stamp, action, BODY)
        self.assertTrue(signature_is_valid(SECRET, action, stamp, signature, BODY))
        self.assertFalse(signature_is_valid(SECRET, "knova.guardian.collectors.list", stamp, signature, BODY))

    def test_shared_identity_signatures_are_action_scoped(self):
        for action in ("knova.account.migrate", "knova.user.provision"):
            stamp = str(int(time.time()))
            signature = signature_for(SECRET, stamp, action, BODY)
            self.assertTrue(signature_is_valid(SECRET, action, stamp, signature, BODY))
            self.assertFalse(signature_is_valid(SECRET, "knova.other", stamp, signature, BODY))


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
