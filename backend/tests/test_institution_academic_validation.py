import unittest
from datetime import date

from pydantic import ValidationError

from app.api.v1.endpoints.institution_academics import (
    AcademicSessionCreate,
    ClassCreate,
    TeachingAssignmentRequest,
)


class InstitutionAcademicValidationTests(unittest.TestCase):
    def test_session_trims_name_and_accepts_valid_dates(self):
        request = AcademicSessionCreate(
            name="  2026/2027  ",
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 7, 31),
        )
        self.assertEqual(request.name, "2026/2027")

    def test_session_rejects_end_date_before_start(self):
        with self.assertRaises(ValidationError):
            AcademicSessionCreate(
                name="2026/2027",
                starts_on=date(2027, 7, 31),
                ends_on=date(2026, 9, 1),
            )

    def test_class_rejects_client_supplied_institution_id(self):
        with self.assertRaises(ValidationError):
            ClassCreate(
                academic_session_id="00000000-0000-0000-0000-000000000001",
                name="JSS 2 Gold",
                grade_level="JSS 2",
                institution_id="00000000-0000-0000-0000-000000000002",
            )

    def test_class_rejects_non_positive_capacity(self):
        with self.assertRaises(ValidationError):
            ClassCreate(
                academic_session_id="00000000-0000-0000-0000-000000000001",
                name="JSS 2 Gold",
                grade_level="JSS 2",
                capacity=0,
            )

    def test_teacher_assignment_trims_subject(self):
        request = TeachingAssignmentRequest(
            teacher_user_id="00000000-0000-0000-0000-000000000001",
            subject="  Mathematics  ",
        )
        self.assertEqual(request.subject, "Mathematics")

    def test_teacher_assignment_rejects_blank_subject(self):
        with self.assertRaises(ValidationError):
            TeachingAssignmentRequest(
                teacher_user_id="00000000-0000-0000-0000-000000000001",
                subject="  ",
            )


if __name__ == "__main__":
    unittest.main()
