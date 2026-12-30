import unittest
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app.api.v1.endpoints.class_lessons import UpdateClassLessonRequest, _validate_due_at


class ClassLessonAssignmentValidationTests(unittest.TestCase):
    def test_accepts_optional_due_date(self):
        _validate_due_at(None)

    def test_accepts_future_timezone_aware_due_date(self):
        now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
        _validate_due_at(now + timedelta(hours=1), now)

    def test_rejects_timezone_naive_due_date(self):
        now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
        with self.assertRaises(HTTPException) as raised:
            _validate_due_at(datetime(2026, 12, 31, 12, 0), now)
        self.assertEqual(raised.exception.status_code, 422)

    def test_update_requires_explicit_due_date_field(self):
        request = UpdateClassLessonRequest()
        self.assertNotIn("due_at", request.model_fields_set)

    def test_update_can_explicitly_clear_due_date(self):
        request = UpdateClassLessonRequest(due_at=None)
        self.assertIn("due_at", request.model_fields_set)
        self.assertIsNone(request.due_at)

    def test_rejects_past_due_date(self):
        now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
        with self.assertRaises(HTTPException) as raised:
            _validate_due_at(now - timedelta(seconds=1), now)
        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
