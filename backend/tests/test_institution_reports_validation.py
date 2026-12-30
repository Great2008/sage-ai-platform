import unittest
from datetime import date

from fastapi import HTTPException

from app.api.v1.endpoints.institution_reports import _validate_report_dates


class InstitutionLearningReportValidationTests(unittest.TestCase):
    def test_accepts_single_day_and_366_day_windows(self):
        _validate_report_dates(date(2026, 1, 1), date(2026, 1, 1))
        _validate_report_dates(date(2026, 1, 1), date(2027, 1, 1))

    def test_rejects_end_before_start(self):
        with self.assertRaises(HTTPException) as raised:
            _validate_report_dates(date(2026, 2, 1), date(2026, 1, 31))
        self.assertEqual(raised.exception.status_code, 422)

    def test_rejects_windows_longer_than_366_days(self):
        with self.assertRaises(HTTPException) as raised:
            _validate_report_dates(date(2026, 1, 1), date(2027, 1, 2))
        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
