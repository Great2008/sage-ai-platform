import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints.institutions import (
    InstitutionMemberProvisionRequest,
    provision_institution_member,
)


class InstitutionMemberProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.institution_id = uuid4()
        self.actor = SimpleNamespace(
            id=uuid4(), auth_user_id=uuid4(), role="sage_superadmin",
            is_active=True, institution_id=None,
        )
        self.institution = SimpleNamespace(id=self.institution_id, is_active=True)
        self.target = SimpleNamespace(
            id=uuid4(), email="learner@example.com", full_name="Learner",
            role="student", is_active=True, institution_id=None,
        )
        self.db = MagicMock()
        self.db.info = {"sage_claims": {"sub": str(self.actor.auth_user_id)}}
        actor_query = MagicMock()
        actor_query.filter.return_value.one_or_none.return_value = self.actor
        institution_query = MagicMock()
        institution_query.filter.return_value.with_for_update.return_value.one_or_none.return_value = self.institution
        target_query = MagicMock()
        target_query.filter.return_value.with_for_update.return_value.all.return_value = [self.target]
        self.db.query.side_effect = [actor_query, institution_query, target_query]

    def test_links_existing_student_without_changing_role_and_audits(self):
        result = provision_institution_member(
            self.institution_id,
            InstitutionMemberProvisionRequest(email=" LEARNER@example.com ", role="student"),
            self.db,
        )
        self.assertEqual(self.target.role, "student")
        self.assertEqual(self.target.institution_id, self.institution_id)
        self.assertEqual(result["member"]["email"], "learner@example.com")
        self.db.add.assert_called_once()
        self.db.commit.assert_called_once()

    def test_links_existing_teacher(self):
        self.target.role = "teacher"
        result = provision_institution_member(
            self.institution_id,
            InstitutionMemberProvisionRequest(email="learner@example.com", role="teacher"),
            self.db,
        )
        self.assertEqual(result["member"]["role"], "teacher")
        self.assertEqual(self.target.institution_id, self.institution_id)

    def test_rejects_role_mismatch(self):
        with self.assertRaises(HTTPException) as raised:
            provision_institution_member(
                self.institution_id,
                InstitutionMemberProvisionRequest(email="learner@example.com", role="teacher"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)
        self.db.commit.assert_not_called()

    def test_rejects_already_linked_account(self):
        self.target.institution_id = uuid4()
        with self.assertRaises(HTTPException) as raised:
            provision_institution_member(
                self.institution_id,
                InstitutionMemberProvisionRequest(email="learner@example.com", role="student"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)
        self.db.commit.assert_not_called()

    def test_rejects_inactive_account(self):
        self.target.is_active = False
        with self.assertRaises(HTTPException) as raised:
            provision_institution_member(
                self.institution_id,
                InstitutionMemberProvisionRequest(email="learner@example.com", role="student"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_rejects_invalid_roles_and_client_supplied_membership_fields(self):
        with self.assertRaises(ValidationError):
            InstitutionMemberProvisionRequest(email="learner@example.com", role="institution_admin")
        with self.assertRaises(ValidationError):
            InstitutionMemberProvisionRequest(
                email="learner@example.com", role="student", institution_id=str(self.institution_id)
            )

    def test_non_superadmin_cannot_provision(self):
        self.actor.role = "institution_admin"
        with self.assertRaises(HTTPException) as raised:
            provision_institution_member(
                self.institution_id,
                InstitutionMemberProvisionRequest(email="learner@example.com", role="student"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 403)
        self.db.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
