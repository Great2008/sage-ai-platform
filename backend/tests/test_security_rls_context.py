import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.core.security import _bind_sage_auth_context


class AuthenticatedRlsTransactionContextTests(unittest.TestCase):
    def test_identity_is_rebound_for_each_root_transaction(self):
        auth_user_id = "2e8f4f21-2f5e-4c35-8c39-9bbca3f4d73a"
        session = SimpleNamespace(info={"sage_auth_user_id": auth_user_id})
        connection = MagicMock()

        _bind_sage_auth_context(session, SimpleNamespace(parent=None), connection)
        _bind_sage_auth_context(session, SimpleNamespace(parent=None), connection)

        self.assertEqual(connection.execute.call_count, 2)
        for invocation in connection.execute.call_args_list:
            self.assertIn("set_config", str(invocation.args[0]))
            self.assertEqual(invocation.args[1], {"auth_user_id": auth_user_id})

    def test_nested_transactions_do_not_rebind_the_identity(self):
        session = SimpleNamespace(info={"sage_auth_user_id": "verified-user"})
        connection = MagicMock()

        _bind_sage_auth_context(
            session,
            SimpleNamespace(parent=object()),
            connection,
        )

        connection.execute.assert_not_called()

    def test_sessions_without_verified_identity_do_not_set_rls_context(self):
        session = SimpleNamespace(info={})
        connection = MagicMock()

        _bind_sage_auth_context(session, SimpleNamespace(parent=None), connection)

        connection.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
