import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.endpoints.institution_assessments import (
    AssessmentQuestion,
    CreateInstitutionAssessment,
    _safe_questions,
    _gradebook_entry,
)


class InstitutionAssessmentValidationTests(unittest.TestCase):
    def test_question_trims_text_and_options(self):
        question = AssessmentQuestion(
            prompt="  Solve 2 + 2  ",
            options=[" 3 ", " 4 "],
            correct_answer=1,
            explanation="  Add the two values. ",
        )
        self.assertEqual(question.prompt, "Solve 2 + 2")
        self.assertEqual(question.options, ["3", "4"])
        self.assertEqual(question.explanation, "Add the two values.")

    def test_question_rejects_duplicate_or_blank_options(self):
        for options in (["same", "same"], ["", "valid"]):
            with self.subTest(options=options), self.assertRaises(ValidationError):
                AssessmentQuestion(
                    prompt="Choose an answer", options=options,
                    correct_answer=0, explanation="Explanation",
                )

    def test_question_rejects_out_of_range_answer(self):
        with self.assertRaises(ValidationError):
            AssessmentQuestion(
                prompt="Choose an answer", options=["A", "B"],
                correct_answer=2, explanation="Explanation",
            )

    def test_assessment_requires_timezone_aware_dates(self):
        with self.assertRaises(ValidationError):
            CreateInstitutionAssessment(
                class_id=uuid4(), teaching_assignment_id=uuid4(),
                title="Term test", subject="Mathematics",
                questions=[
                    {"prompt": f"Question {i}", "options": ["A", "B"],
                     "correct_answer": 0, "explanation": "Why"}
                    for i in range(3)
                ],
                opens_at=datetime.now(), due_at=datetime.now() + timedelta(days=1),
            )

    def test_assessment_rejects_unknown_client_fields(self):
        with self.assertRaises(ValidationError):
            CreateInstitutionAssessment(
                class_id=uuid4(), teaching_assignment_id=uuid4(),
                institution_id=uuid4(), title="Term test", subject="Mathematics",
                questions=[
                    {"prompt": f"Question {i}", "options": ["A", "B"],
                     "correct_answer": 0, "explanation": "Why"}
                    for i in range(3)
                ],
                opens_at=datetime.now(timezone.utc),
                due_at=datetime.now(timezone.utc) + timedelta(days=1),
            )

    def test_student_safe_question_projection_hides_answer_key(self):
        question = {
            "id": "q1", "prompt": "What is 2 + 2?", "options": ["3", "4"],
            "correct_answer": 1, "explanation": "Two plus two is four.",
        }
        safe = _safe_questions([question])[0]
        self.assertEqual(set(safe), {"id", "prompt", "options"})
        self.assertNotIn("correct_answer", safe)
        self.assertNotIn("explanation", safe)

    def test_teacher_question_projection_includes_answer_key(self):
        question = {
            "id": "q1", "prompt": "What is 2 + 2?", "options": ["3", "4"],
            "correct_answer": 1, "explanation": "Two plus two is four.",
        }
        teacher = _safe_questions([question], include_key=True)[0]
        self.assertEqual(teacher["correct_answer"], 1)
        self.assertEqual(teacher["explanation"], "Two plus two is four.")


class InstitutionGradebookProjectionTests(unittest.TestCase):
    def test_gradebook_projection_exposes_aggregate_result_only(self):
        row = {
            "assessment_id": uuid4(),
            "assessment_title": "Algebra test",
            "subject": "Mathematics",
            "due_at": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "class_id": uuid4(),
            "class_name": "JSS 2A",
            "student_user_id": uuid4(),
            "student_name": "Learner A",
            "attempts_count": 2,
            "best_score": 85,
            "latest_submitted_at": datetime(2026, 12, 19, tzinfo=timezone.utc),
        }
        result = _gradebook_entry(row)
        self.assertEqual(result["best_score"], 85.0)
        self.assertEqual(result["attempts_count"], 2)
        self.assertNotIn("answers", result)
        self.assertNotIn("correct_answer", result)
        self.assertNotIn("explanation", result)

    def test_gradebook_projection_keeps_unsubmitted_result_empty(self):
        row = {
            "assessment_id": uuid4(), "assessment_title": "Algebra test",
            "subject": "Mathematics", "due_at": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "class_id": uuid4(), "class_name": "JSS 2A", "student_user_id": uuid4(),
            "student_name": "Learner B", "attempts_count": 0, "best_score": None,
            "latest_submitted_at": None,
        }
        result = _gradebook_entry(row)
        self.assertIsNone(result["best_score"])
        self.assertIsNone(result["latest_submitted_at"])
        self.assertEqual(result["attempts_count"], 0)


if __name__ == "__main__":
    unittest.main()


class InstitutionGradebookProjectionTests(unittest.TestCase):
    def test_gradebook_projection_exposes_aggregate_result_only(self):
        row = {
            "assessment_id": uuid4(),
            "assessment_title": "Algebra test",
            "subject": "Mathematics",
            "due_at": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "class_id": uuid4(),
            "class_name": "JSS 2A",
            "student_user_id": uuid4(),
            "student_name": "Learner A",
            "attempts_count": 2,
            "best_score": 85,
            "latest_submitted_at": datetime(2026, 12, 19, tzinfo=timezone.utc),
        }
        result = _gradebook_entry(row)
        self.assertEqual(result["best_score"], 85.0)
        self.assertEqual(result["attempts_count"], 2)
        self.assertNotIn("answers", result)
        self.assertNotIn("correct_answer", result)
        self.assertNotIn("explanation", result)

    def test_gradebook_projection_keeps_unsubmitted_result_empty(self):
        row = {
            "assessment_id": uuid4(), "assessment_title": "Algebra test",
            "subject": "Mathematics", "due_at": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "class_id": uuid4(), "class_name": "JSS 2A", "student_user_id": uuid4(),
            "student_name": "Learner B", "attempts_count": 0, "best_score": None,
            "latest_submitted_at": None,
        }
        result = _gradebook_entry(row)
        self.assertIsNone(result["best_score"])
        self.assertIsNone(result["latest_submitted_at"])
        self.assertEqual(result["attempts_count"], 0)
