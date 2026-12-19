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
