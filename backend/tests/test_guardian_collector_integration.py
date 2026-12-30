import unittest
from uuid import UUID

from pydantic import ValidationError

from app.api.v1.endpoints.integration import (
    GuardianCollectorListPayload,
    GuardianCollectorRevokePayload,
)


class GuardianCollectorIntegrationPayloadTests(unittest.TestCase):
    def test_list_payload_requires_central_identity_and_email(self):
        payload = GuardianCollectorListPayload(
            central_user_id="00000000-0000-0000-0000-000000000001",
            email="parent@example.com",
        )
        self.assertEqual(
            payload.central_user_id,
            UUID("00000000-0000-0000-0000-000000000001"),
        )
        self.assertEqual(payload.email, "parent@example.com")

    def test_revoke_payload_requires_authorisation_uuid(self):
        payload = GuardianCollectorRevokePayload(
            central_user_id="00000000-0000-0000-0000-000000000001",
            email="parent@example.com",
            authorization_id="00000000-0000-0000-0000-000000000002",
        )
        self.assertEqual(
            payload.authorization_id,
            UUID("00000000-0000-0000-0000-000000000002"),
        )

    def test_revoke_payload_rejects_malformed_authorisation_uuid(self):
        with self.assertRaises(ValidationError):
            GuardianCollectorRevokePayload(
                central_user_id="00000000-0000-0000-0000-000000000001",
                email="parent@example.com",
                authorization_id="not-a-uuid",
            )


if __name__ == "__main__":
    unittest.main()
