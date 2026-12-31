import unittest
from uuid import uuid4
from pydantic import ValidationError

from app.api.v1.endpoints.institution_term_results import (
    PromoteStudents, PublishResults, ResultEntry, SaveResults,
)


class OfficialTermResultValidationTests(unittest.TestCase):
    def test_score_cannot_exceed_maximum(self):
        with self.assertRaises(ValidationError):
            SaveResults(
                class_id=uuid4(), academic_session_id=uuid4(), term="First Term",
                results=[{"school_student_id":uuid4(),"subject":"Mathematics","score":101,"max_score":100}],
            )

    def test_submission_rejects_duplicate_student_subject_pairs(self):
        student = uuid4()
        row = {"school_student_id":student,"subject":"Mathematics","score":70,"max_score":100}
        with self.assertRaises(ValidationError):
            SaveResults(class_id=uuid4(),academic_session_id=uuid4(),term="First Term",results=[row,row])

    def test_result_rejects_unknown_client_control_fields(self):
        with self.assertRaises(ValidationError):
            ResultEntry(school_student_id=uuid4(),subject="English",score=80,max_score=100,status="published")

    def test_promotion_requires_unique_students_and_reason(self):
        student = uuid4()
        request = PromoteStudents(student_ids=[student],to_class_id=uuid4(),to_session_id=uuid4(),reason="Completed the academic year")
        self.assertEqual(len(request.student_ids),1)
        with self.assertRaises(ValidationError):
            PromoteStudents(student_ids=[student,student],to_class_id=uuid4(),to_session_id=uuid4(),reason="Completed the academic year")
        with self.assertRaises(ValidationError):
            PromoteStudents(student_ids=[student],to_class_id=uuid4(),to_session_id=uuid4(),reason="No")

    def test_publish_request_requires_school_context(self):
        with self.assertRaises(ValidationError):
            PublishResults(class_id=uuid4(),academic_session_id=uuid4())


if __name__ == "__main__":
    unittest.main()
