import unittest
from pydantic import ValidationError

from app.api.v1.endpoints.institution_report_cards import (
    GradeBand, GenerateReportCards, ReportCardConfiguration, SaveReportCardTemplate, _grade_for,
)


class ReportCardConfigurationTests(unittest.TestCase):
    def test_school_can_customize_grade_bands_and_visibility(self):
        config = ReportCardConfiguration(
            primary_colour="#123456",
            show_class_position=True,
            show_behaviour=False,
            grading_scale=[
                {"minimum_score": 90, "grade": "A1", "remark": "Outstanding"},
                {"minimum_score": 0, "grade": "F", "remark": "Needs support"},
            ],
            custom_fields=["Club participation", "Leadership"],
        )
        self.assertTrue(config.show_class_position)
        self.assertFalse(config.show_behaviour)
        self.assertEqual(_grade_for(93, [item.model_dump() for item in config.grading_scale])["grade"], "A1")
        self.assertEqual(config.custom_fields, ["Club participation", "Leadership"])

    def test_grade_scale_requires_zero_and_unique_thresholds(self):
        with self.assertRaises(ValidationError):
            ReportCardConfiguration(grading_scale=[
                {"minimum_score": 80, "grade": "A", "remark": "Great"},
                {"minimum_score": 70, "grade": "B", "remark": "Good"},
            ])
        with self.assertRaises(ValidationError):
            ReportCardConfiguration(grading_scale=[
                {"minimum_score": 80, "grade": "A", "remark": "Great"},
                {"minimum_score": 80, "grade": "B", "remark": "Good"},
                {"minimum_score": 0, "grade": "F", "remark": "Try again"},
            ])

    def test_template_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError):
            SaveReportCardTemplate(
                name="School template",
                configuration={"unexpected": True},
            )

    def test_subject_weights_must_be_positive_and_bounded(self):
        with self.assertRaises(ValidationError):
            ReportCardConfiguration(subject_weights={"Mathematics": 0})
        with self.assertRaises(ValidationError):
            ReportCardConfiguration(subject_weights={"English": 101})
        config = ReportCardConfiguration(subject_weights={"Mathematics": 2, "English": 1})
        self.assertEqual(config.subject_weights["Mathematics"], 2)

    def test_report_generation_requires_valid_term_dates(self):
        with self.assertRaises(ValidationError):
            GenerateReportCards(
                class_id="10000000-0000-4000-8000-000000000001",
                academic_session_id="20000000-0000-4000-8000-000000000001",
                term="First Term", term_starts_on="2026-09-01",
                term_ends_on="2026-08-31",
            )

    def test_grade_bands_are_sorted_highest_first(self):
        config = ReportCardConfiguration(grading_scale=[
            {"minimum_score": 0, "grade": "F", "remark": "Fail"},
            {"minimum_score": 70, "grade": "B", "remark": "Good"},
            {"minimum_score": 90, "grade": "A", "remark": "Excellent"},
        ])
        self.assertEqual([item.minimum_score for item in config.grading_scale], [90,70,0])


if __name__ == "__main__":
    unittest.main()
