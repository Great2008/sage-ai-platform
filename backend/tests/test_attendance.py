import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints import attendance


class AttendanceRequestTests(unittest.TestCase):
    def test_arrival_and_departure_are_the_only_event_types(self):
        from app.api.v1.endpoints.attendance import AttendanceRecordRequest
        valid = AttendanceRecordRequest(student_auth_user_ids=[uuid4()], event_type="arrived")
        self.assertEqual(valid.event_type, "arrived")
        with self.assertRaises(ValidationError):
            AttendanceRecordRequest(student_auth_user_ids=[uuid4()], event_type="present")

    def test_attendance_requires_at_least_one_student(self):
        from app.api.v1.endpoints.attendance import AttendanceRecordRequest
        with self.assertRaises(ValidationError):
            AttendanceRecordRequest(student_auth_user_ids=[], event_type="departed")

    def test_school_sms_settings_are_independent(self):
        from app.api.v1.endpoints.attendance import AttendanceSettingsRequest
        config = AttendanceSettingsRequest(sms_on_arrival=True, sms_on_departure=False)
        self.assertTrue(config.sms_on_arrival)
        self.assertFalse(config.sms_on_departure)

    def test_qr_verification_rejects_malformed_credentials(self):
        with patch("app.core.config.get_settings", return_value=SimpleNamespace(SAGE_ID_QR_SECRET="s" * 48)):
            with self.assertRaises(HTTPException) as error:
                attendance._verify_qr("not-a-valid-token")
        self.assertEqual(error.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
