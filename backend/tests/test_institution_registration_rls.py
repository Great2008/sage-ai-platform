import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch
from uuid import uuid4

from app.api.v1.endpoints.institutions import InstitutionCreateRequest, create_institution


class InstitutionRegistrationRlsTests(unittest.TestCase):
    def test_flush_and_refresh_happen_before_commit(self):
        actor = SimpleNamespace(
            id=uuid4(), auth_user_id=uuid4(), role="sage_superadmin",
            is_active=True, institution_id=None,
        )
        db = MagicMock()
        db.info = {"sage_claims": {"sub": str(actor.auth_user_id)}}
        actor_query = MagicMock()
        actor_query.filter.return_value.one_or_none.return_value = actor
        db.query.return_value = actor_query

        request = InstitutionCreateRequest(
            name="Riverside College", institution_type="school", country="Nigeria",
        )
        with patch("app.api.v1.endpoints.institutions._actor", return_value=actor):
            result = create_institution(request, db)

        institution = db.add.call_args.args[0]
        self.assertEqual(result["institution"]["name"], "Riverside College")
        self.assertEqual(db.method_calls[-3:], [call.flush(), call.refresh(institution), call.commit()])


if __name__ == "__main__":
    unittest.main()
