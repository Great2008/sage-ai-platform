import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints.institutions import (
    InstitutionAdminProvisionRequest,
    provision_institution_admin,
)


class InstitutionAdminProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.institution_id = uuid4()
        self.actor = SimpleNamespace(
            id=uuid4(), auth_user_id=uuid4(), role="sage_superadmin",
            is_active=True, institution_id=None,
        )
        self.institution = SimpleNamespace(
            id=self.institution_id, is_active=True, name="Riverside College",
        )
        self.target = SimpleNamespace(
            id=uuid4(), email="admin@example.com", full_name="New Admin",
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

    def test_provisions_only_existing_unassigned_account_and_audits_it(self):
        result = provision_institution_admin(
            self.institution_id,
            InstitutionAdminProvisionRequest(email=" ADMIN@example.com "),
            self.db,
        )
        self.assertEqual(self.target.role, "institution_admin")
        self.assertEqual(self.target.institution_id, self.institution_id)
        self.assertEqual(result["admin"]["email"], "admin@example.com")
        self.db.add.assert_called_once()
        self.db.commit.assert_called_once()

    def test_rejects_inactive_institution(self):
        self.institution.is_active = False
        with self.assertRaises(HTTPException) as raised:
            provision_institution_admin(
                self.institution_id,
                InstitutionAdminProvisionRequest(email="admin@example.com"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)
        self.db.commit.assert_not_called()

    def test_rejects_account_already_linked_to_an_institution(self):
        self.target.institution_id = uuid4()
        with self.assertRaises(HTTPException) as raised:
            provision_institution_admin(
                self.institution_id,
                InstitutionAdminProvisionRequest(email="admin@example.com"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)
        self.db.commit.assert_not_called()

    def test_rejects_inactive_target_account(self):
        self.target.is_active = False
        with self.assertRaises(HTTPException) as raised:
            provision_institution_admin(
                self.institution_id,
                InstitutionAdminProvisionRequest(email="admin@example.com"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_rejects_superadmin_target(self):
        self.target.role = "sage_superadmin"
        with self.assertRaises(HTTPException) as raised:
            provision_institution_admin(
                self.institution_id,
                InstitutionAdminProvisionRequest(email="admin@example.com"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_requires_valid_email(self):
        with self.assertRaises(ValidationError):
            InstitutionAdminProvisionRequest(email="not-an-email")

    def test_rejects_client_supplied_role_or_institution(self):
        with self.assertRaises(ValidationError):
            InstitutionAdminProvisionRequest(
                email="admin@example.com",
                role="institution_admin",
                institution_id=str(self.institution_id),
            )

    def test_non_superadmin_cannot_provision(self):
        self.actor.role = "institution_admin"
        with self.assertRaises(HTTPException) as raised:
            provision_institution_admin(
                self.institution_id,
                InstitutionAdminProvisionRequest(email="admin@example.com"),
                self.db,
            )
        self.assertEqual(raised.exception.status_code, 403)
        self.db.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
