import unittest

from app.api.v1.endpoints.sms_dispatch import _authorised_dispatch, _message_payload
from app.services.sms_gateway import is_valid_nigerian_phone


class SmsDispatchTests(unittest.TestCase):
    def test_dispatch_requires_long_shared_secret(self):
        self.assertFalse(_authorised_dispatch("Bearer token", "short"))
        self.assertFalse(_authorised_dispatch(None, "s" * 40))
        self.assertFalse(_authorised_dispatch("Bearer " + "x" * 40, "s" * 40))
        self.assertTrue(_authorised_dispatch("Bearer " + "s" * 40, "s" * 40))

    def test_payload_composes_one_timestamped_family_message(self):
        row = {
            "out_children": [
                {"name": "Ada", "event_at": "2026-12-30T06:42:00+00:00"},
                {"name": "David", "event_at": "2026-12-30T06:45:00+00:00"},
            ],
            "out_school_name": "Greenfield School",
            "out_event_type": "arrived",
            "out_timezone": "Africa/Lagos",
        }
        message, segments = _message_payload(row)
        self.assertIn("Ada and David have arrived at Greenfield School.", message)
        self.assertIn("Ada - 7:42 AM", message)
        self.assertIn("David - 7:45 AM", message)
        self.assertGreaterEqual(segments, 1)

    def test_nigerian_phone_validation_matches_gateway_format(self):
        self.assertTrue(is_valid_nigerian_phone("+2348031234567"))
        self.assertTrue(is_valid_nigerian_phone("+2347012345678"))
        self.assertFalse(is_valid_nigerian_phone("08031234567"))
        self.assertFalse(is_valid_nigerian_phone("+234803123456"))
        self.assertFalse(is_valid_nigerian_phone("+23480312345678"))

    def test_payload_rejects_empty_child_data(self):
        row = {
            "out_children": [],
            "out_school_name": "Greenfield School",
            "out_event_type": "departed",
            "out_timezone": "Africa/Lagos",
        }
        with self.assertRaises(ValueError):
            _message_payload(row)


if __name__ == "__main__":
    unittest.main()
