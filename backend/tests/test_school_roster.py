import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.endpoints.school_roster import ApproveIn, BulkIn, StudentIn, StudentUpdate


class SchoolRosterValidationTests(unittest.TestCase):
    def test_student_is_trimmed(self):
        student = StudentIn(admission_number="  RC/001 ", full_name=" Ada Obi ")
        self.assertEqual((student.admission_number, student.full_name), ("RC/001", "Ada Obi"))

    def test_student_requires_admission_number_and_name(self):
        for bad in [dict(admission_number="  ", full_name="Ada"), dict(admission_number="1", full_name="  ")]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    StudentIn(**bad)

    def test_client_cannot_set_institution_or_status_on_create(self):
        for extra in [dict(institution_id="x"), dict(status="left")]:
            with self.subTest(extra=extra):
                with self.assertRaises(ValidationError):
                    StudentIn(admission_number="1", full_name="Ada", **extra)

    def test_update_status_is_restricted(self):
        self.assertEqual(StudentUpdate(status="left").status, "left")
        with self.assertRaises(ValidationError):
            StudentUpdate(status="deleted")

    def test_bulk_import_limits(self):
        row = dict(admission_number="1", full_name="Ada")
        self.assertEqual(len(BulkIn(students=[row]).students), 1)
        with self.assertRaises(ValidationError):
            BulkIn(students=[])
        with self.assertRaises(ValidationError):
            BulkIn(students=[dict(admission_number=str(n), full_name="A") for n in range(501)])

    def test_approval_fields_are_strict(self):
        self.assertTrue(ApproveIn(create_student=True, admission_number="SCH/001").create_student)
        self.assertIsNotNone(ApproveIn(school_student_id=uuid4()).school_student_id)
        self.assertEqual(ApproveIn(admission_number=" SCH/002 ").admission_number, "SCH/002")
        with self.assertRaises(ValidationError):
            ApproveIn(status="active")


if __name__ == "__main__":
    unittest.main()
