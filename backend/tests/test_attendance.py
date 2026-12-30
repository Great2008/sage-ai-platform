import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints import attendance
from app.services.sms_gateway import build_attendance_message, estimate_sms_segments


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

    def test_family_sms_combines_siblings_in_one_message(self):
        message = build_attendance_message("Greenfield School", ["Ada", "David", "Peter"], "departed")
        self.assertEqual(
            message,
            "READS: Ada, David and Peter have been signed out of Greenfield School.",
        )

    def test_single_child_sms_uses_singular_grammar(self):
        message = build_attendance_message("Greenfield School", ["Ada"], "arrived")
        self.assertEqual(message, "READS: Ada has arrived at Greenfield School.")

    def test_family_sms_rejects_empty_child_list(self):
        with self.assertRaises(ValueError):
            build_attendance_message("Greenfield School", [], "arrived")


    def test_family_sms_includes_each_child_local_timestamp(self):
        message = build_attendance_message(
            "Greenfield School",
            ["Ada", "David"],
            "arrived",
            {"Ada": datetime(2026, 12, 30, 6, 42, tzinfo=timezone.utc),
             "David": datetime(2026, 12, 30, 6, 45, tzinfo=timezone.utc)},
            "Africa/Lagos",
        )
        self.assertIn("Ada - 7:42 AM", message)
        self.assertIn("David - 7:45 AM", message)

    def test_sms_segment_estimate_counts_long_messages(self):
        self.assertEqual(estimate_sms_segments("A" * 161), 2)
        self.assertEqual(estimate_sms_segments("A" * 71 + "😀"), 2)

    def test_sms_segment_estimate_counts_emoji_as_two_utf16_units(self):
        self.assertEqual(estimate_sms_segments("😀" * 35), 1)
        self.assertEqual(estimate_sms_segments("😀" * 36), 2)
        self.assertEqual(estimate_sms_segments("😀" * 68), 3)

    def test_school_timezone_is_stored_in_settings_model(self):
        from app.api.v1.endpoints.attendance import AttendanceSettingsRequest
        settings = AttendanceSettingsRequest(timezone_name="Africa/Lagos")
        self.assertEqual(settings.timezone_name, "Africa/Lagos")

    def test_qr_verification_rejects_malformed_credentials(self):
        with patch("app.core.config.get_settings", return_value=SimpleNamespace(SAGE_ID_QR_SECRET="s" * 48)):
            with self.assertRaises(HTTPException) as error:
                attendance._verify_qr("not-a-valid-token")
        self.assertEqual(error.exception.status_code, 400)


    def test_sms_recipient_accepts_nigerian_e164_number(self):
        from app.api.v1.endpoints.attendance import SmsRecipientRequest
        request = SmsRecipientRequest(
            child_auth_user_id=uuid4(), guardian_auth_user_id=uuid4(),
            event_type="arrived", phone_number="+2348031234567",
        )
        self.assertEqual(request.phone_number, "+2348031234567")

    def test_sms_recipient_rejects_local_or_malformed_number(self):
        from app.api.v1.endpoints.attendance import SmsRecipientRequest
        for phone in ("08031234567", "+234803123456", "+23480312345678"):
            with self.subTest(phone=phone), self.assertRaises(ValidationError):
                SmsRecipientRequest(
                    child_auth_user_id=uuid4(), guardian_auth_user_id=uuid4(),
                    event_type="arrived", phone_number=phone,
                )


if __name__ == "__main__":
    unittest.main()
