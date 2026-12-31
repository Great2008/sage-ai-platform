from datetime import datetime, timezone
import unittest

from app.api.v1.endpoints.institution_report_cards import get_family_report_cards


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _Database:
    def __init__(self, rows):
        self.rows = rows
        self.statement = ""

    def execute(self, statement):
        self.statement = str(statement)
        return _Rows(self.rows)


class GuardianReportCardAccessTests(unittest.TestCase):
    def test_family_endpoint_uses_scoped_database_function(self):
        published_at = datetime(2026, 12, 31, tzinfo=timezone.utc)
        db = _Database([{
            "out_id": "a2000000-0000-4000-8000-000000000001",
            "out_snapshot": {"learner_name": "Student A", "term": "First Term"},
            "out_published_at": published_at,
        }])

        response = get_family_report_cards(db)

        self.assertIn("sage_guardian_published_report_cards", db.statement)
        self.assertNotIn("withheld_reason", response["report_cards"][0])
        self.assertEqual(len(response["report_cards"]), 1)
        self.assertEqual(response["report_cards"][0]["snapshot"]["learner_name"], "Student A")
        self.assertEqual(response["report_cards"][0]["published_at"], published_at.isoformat())

    def test_family_endpoint_returns_empty_list_when_no_active_child_reports(self):
        db = _Database([])
        self.assertEqual(get_family_report_cards(db), {"report_cards": []})


if __name__ == "__main__":
    unittest.main()
