import unittest
from datetime import time
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.endpoints.timetables import TimetableCreate, TimetableSlotCreate


class TimetableRequestValidationTests(unittest.TestCase):
    def test_timetable_title_is_trimmed(self):
        request = TimetableCreate(
            academic_session_id=uuid4(),
            class_id=uuid4(),
            title="  JSS 1 Weekly Timetable  ",
        )
        self.assertEqual(request.title, "JSS 1 Weekly Timetable")

    def test_blank_timetable_title_is_rejected(self):
        with self.assertRaises(ValidationError):
            TimetableCreate(
                academic_session_id=uuid4(),
                class_id=uuid4(),
                title="   ",
            )

    def test_valid_local_slot_period_is_accepted(self):
        request = TimetableSlotCreate(
            teaching_assignment_id=uuid4(),
            day_of_week=1,
            starts_at=time(8, 0),
            ends_at=time(8, 40),
            room="  Room 2  ",
        )
        self.assertEqual(request.room, "Room 2")
        self.assertEqual(request.ends_at, time(8, 40))

    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValidationError):
            TimetableSlotCreate(
                teaching_assignment_id=uuid4(),
                day_of_week=1,
                starts_at=time(9, 0),
                ends_at=time(8, 40),
            )

    def test_timezone_aware_weekly_times_are_rejected(self):
        with self.assertRaises(ValidationError):
            TimetableSlotCreate(
                teaching_assignment_id=uuid4(),
                day_of_week=1,
                starts_at=time.fromisoformat("08:00+01:00"),
                ends_at=time.fromisoformat("08:40+01:00"),
            )

    def test_day_outside_week_is_rejected(self):
        with self.assertRaises(ValidationError):
            TimetableSlotCreate(
                teaching_assignment_id=uuid4(),
                day_of_week=8,
                starts_at=time(8, 0),
                ends_at=time(8, 40),
            )


if __name__ == "__main__":
    unittest.main()
