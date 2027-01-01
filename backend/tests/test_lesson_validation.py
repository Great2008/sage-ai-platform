import unittest
from types import SimpleNamespace

from pydantic import ValidationError

from app.api.v1.endpoints.lessons import (
    GenerateLessonDraftRequest,
    LessonContentRequest,
    SaveLessonProgressRequest,
    _serialize_lesson,
    _normalise_generated_sections,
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

    def test_ai_sections_accept_common_content_aliases(self):
        sections = _normalise_generated_sections([{
            "heading": "Worked example",
            "section_type": "example",
            "content": "Expand 2(x + 3) to get 2x + 6.",
        }])
        self.assertEqual(sections[0]["key"], "worked-example")
        self.assertEqual(sections[0]["type"], "example")
        self.assertEqual(sections[0]["title"], "Worked example")
        self.assertEqual(sections[0]["body"], "Expand 2(x + 3) to get 2x + 6.")

    def test_ai_sections_reject_missing_readable_content(self):
        with self.assertRaises(ValueError):
            _normalise_generated_sections([{"title": "Empty section"}])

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

    def test_serialization_uses_version_metadata_without_mutating_lesson(self):
        lesson = SimpleNamespace(
            id="lesson-id", title="Published title", slug="published-title",
            summary="Published summary", curriculum="Old curriculum",
            education_level="Secondary", subject="Maths", topic="Old topic",
            subtopic=None, learning_objectives=["Old objective"],
            estimated_minutes=30, content_source="teacher", access_type="free",
            publication_scope="platform", institution_id=None,
            created_at=None, updated_at=None,
        )
        version = SimpleNamespace(
            id="version-id", version_number=2, status="draft",
            requested_publication_scope="platform",
            content={"sections": [], "metadata": {
                "title": "New draft title",
                "summary": "New draft summary",
                "curriculum": "Updated curriculum",
                "education_level": "Senior Secondary",
                "subject": "Physics",
                "topic": "Motion",
                "subtopic": "Speed",
                "learning_objectives": ["Explain speed"],
                "estimated_minutes": 45,
                "access_type": "subscription",
            }},
            submitted_at=None, published_at=None,
        )
        result = _serialize_lesson(lesson, version)
        self.assertEqual(result["title"], "New draft title")
        self.assertEqual(result["subject"], "Physics")
        self.assertEqual(result["access_type"], "subscription")
        self.assertEqual(lesson.title, "Published title")
        self.assertEqual(lesson.subject, "Maths")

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
