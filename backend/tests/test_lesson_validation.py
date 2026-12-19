import unittest

from pydantic import ValidationError

from app.api.v1.endpoints.lessons import (
    GenerateLessonDraftRequest,
    LessonContentRequest,
    SaveLessonProgressRequest,
)


class LessonRequestValidationTests(unittest.TestCase):
    def valid_content(self):
        return {
            "curriculum": "Nigerian Curriculum",
            "education_level": "Secondary",
            "subject": "Mathematics",
            "topic": "Algebra",
            "title": "Introduction to Algebra",
            "summary": "Learn the foundations of algebraic expressions.",
            "learning_objectives": ["Identify variables"],
            "estimated_minutes": 30,
            "access_type": "free",
            "content": {
                "sections": [
                    {
                        "key": "intro",
                        "type": "introduction",
                        "title": "Introduction",
                        "body": "Algebra uses symbols to represent values.",
                    }
                ]
            },
        }

    def test_manual_lesson_request_accepts_structured_sections(self):
        request = LessonContentRequest(**self.valid_content())
        self.assertEqual(request.title, "Introduction to Algebra")
        self.assertEqual(request.content["sections"][0]["key"], "intro")

    def test_manual_lesson_rejects_blank_required_text(self):
        payload = self.valid_content()
        payload["title"] = "   "
        with self.assertRaises(ValidationError):
            LessonContentRequest(**payload)

    def test_manual_lesson_rejects_duplicate_section_keys(self):
        payload = self.valid_content()
        payload["content"]["sections"].append({
            "key": "intro",
            "type": "summary",
            "title": "Summary",
            "body": "A short recap.",
        })
        with self.assertRaises(ValidationError):
            LessonContentRequest(**payload)

    def test_manual_lesson_rejects_section_without_body(self):
        payload = self.valid_content()
        payload["content"]["sections"][0]["body"] = " "
        with self.assertRaises(ValidationError):
            LessonContentRequest(**payload)

    def test_lesson_rejects_invalid_comprehension_question_options(self):
        payload = self.valid_content()
        payload["content"]["sections"][0]["questions"] = [{
            "prompt": "Which value is a variable?",
            "options": ["x"],
            "correct_answer": 0,
            "explanation": "A variable represents a value.",
        }]
        with self.assertRaises(ValidationError):
            LessonContentRequest(**payload)

    def test_lesson_rejects_out_of_range_correct_answer(self):
        payload = self.valid_content()
        payload["content"]["sections"][0]["questions"] = [{
            "prompt": "Which value is a variable?",
            "options": ["x", "4"],
            "correct_answer": 2,
            "explanation": "A variable represents a value.",
        }]
        with self.assertRaises(ValidationError):
            LessonContentRequest(**payload)

    def test_lesson_accepts_valid_examples_practice_and_questions(self):
        payload = self.valid_content()
        payload["content"]["sections"][0].update({
            "examples": [{"title": "Example", "body": "Let x equal 2."}],
            "practice": [{"prompt": "Find x.", "hint": "Look at the equation."}],
            "questions": [{
                "prompt": "Which is a variable?",
                "options": ["x", "5"],
                "correct_answer": 0,
                "explanation": "x represents an unknown value.",
            }],
        })
        request = LessonContentRequest(**payload)
        self.assertEqual(len(request.content["sections"][0]["questions"]), 1)

    def test_ai_draft_request_trims_required_text(self):
        request = GenerateLessonDraftRequest(
            curriculum="  Nigerian Curriculum ",
            education_level=" Secondary ",
            subject=" Mathematics ",
            topic=" Algebra ",
            title=" Introduction to Algebra ",
        )
        self.assertEqual(request.title, "Introduction to Algebra")
        self.assertEqual(request.subject, "Mathematics")

    def test_progress_status_is_restricted(self):
        with self.assertRaises(ValidationError):
            SaveLessonProgressRequest(status="mastered")


if __name__ == "__main__":
    unittest.main()
