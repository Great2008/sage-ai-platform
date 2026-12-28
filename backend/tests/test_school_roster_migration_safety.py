from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic" / "versions" / "c5e7a9b1d3f6_school_roster_and_link_requests.py"
INTEGRATION = ROOT / "backend" / "app" / "api" / "v1" / "endpoints" / "integration.py"


class SchoolRosterMigrationSafetyTests(unittest.TestCase):
    def test_legacy_school_link_tables_are_not_dropped(self):
        source = MIGRATION.read_text(encoding="utf-8")
        self.assertNotIn("DROP TABLE IF EXISTS public.school_join_codes", source)
        self.assertNotIn("DROP TABLE IF EXISTS public.knova_student_links", source)

    def test_legacy_integration_functions_are_not_dropped(self):
        source = MIGRATION.read_text(encoding="utf-8")
        self.assertNotIn("DROP FUNCTION IF EXISTS public.sage_integration_redeem_link", source)
        self.assertNotIn("DROP FUNCTION IF EXISTS public.sage_integration_revoke_link", source)

    def test_legacy_class_code_join_path_is_preserved(self):
        source = MIGRATION.read_text(encoding="utf-8")
        self.assertIn("FROM public.school_join_codes jc", source)
        self.assertIn("uses = uses + 1", source)

    def test_new_integration_uses_versioned_functions(self):
        migration = MIGRATION.read_text(encoding="utf-8")
        integration = INTEGRATION.read_text(encoding="utf-8")
        for name in (
            "sage_v2_integration_link_status",
            "sage_v2_integration_request_link",
            "sage_v2_integration_school_classes",
            "sage_v2_integration_revoke_link",
        ):
            with self.subTest(function=name):
                self.assertIn(f"CREATE FUNCTION public.{name}", migration)
                self.assertIn(f"public.{name}", integration)


if __name__ == "__main__":
    unittest.main()
