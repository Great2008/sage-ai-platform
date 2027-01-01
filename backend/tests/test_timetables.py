import unittest
from datetime import time
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.endpoints.timetables import (
    TimetableCreate, TimetableSlotCreate, create_timetable,
)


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

    def test_create_timetable_refreshes_before_commit_for_rls(self):
        institution_id = uuid4()
        actor = SimpleNamespace(institution_id=institution_id, id=uuid4())
        session = SimpleNamespace(id=uuid4())
        class_item = SimpleNamespace(id=uuid4())
        db = MagicMock()
        session_query = MagicMock()
        class_query = MagicMock()
        db.query.side_effect = [session_query, class_query]
        session_query.filter.return_value.one_or_none.return_value = session
        class_query.filter.return_value.one_or_none.return_value = class_item
        request = TimetableCreate(
            academic_session_id=session.id,
            class_id=class_item.id,
            title="JSS 1 Timetable",
        )

        with patch("app.api.v1.endpoints.timetables._actor", return_value=actor):
            result = create_timetable(request, db)

        timetable = db.add.call_args.args[0]
        self.assertEqual(result["timetable"]["id"], str(timetable.id))
        calls = db.mock_calls
        self.assertLess(calls.index(call.flush()), calls.index(call.refresh(timetable)))
        self.assertLess(calls.index(call.refresh(timetable)), calls.index(call.commit()))


if __name__ == "__main__":
    unittest.main()
