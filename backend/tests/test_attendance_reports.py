import unittest
from datetime import date, datetime, timezone
from fastapi import HTTPException

from app.api.v1.endpoints.attendance_reports import _local_day_bounds


class AttendanceReportDateTests(unittest.TestCase):
    def test_lagos_day_is_converted_to_utc_bounds(self):
        start, end = _local_day_bounds(date(2026, 12, 31), "Africa/Lagos")
        self.assertEqual(start, datetime(2026, 12, 30, 23, 0, tzinfo=timezone.utc))
        self.assertEqual(end, datetime(2026, 12, 31, 23, 0, tzinfo=timezone.utc))

    def test_day_bounds_follow_dst_transition(self):
        start, end = _local_day_bounds(date(2026, 3, 8), "America/New_York")
        self.assertEqual(start, datetime(2026, 3, 8, 5, 0, tzinfo=timezone.utc))
        self.assertEqual(end, datetime(2026, 3, 9, 4, 0, tzinfo=timezone.utc))

    def test_invalid_timezone_fails_closed(self):
        with self.assertRaises(HTTPException) as error:
            _local_day_bounds(date(2026, 12, 31), "Not/A_Timezone")
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
