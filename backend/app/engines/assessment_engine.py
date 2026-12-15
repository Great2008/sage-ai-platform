
import os
import json
import uuid
import re
from datetime import datetime, timezone


SAGE_ASSESSMENT_MODES = [
    "learning",
    "practice",
    "examination"
]


def sage_validate_assessment(
    question,
    student_answer,
    total_marks,
    mode="learning",
    marking_scheme=None
):
    if not str(question).strip():
        raise ValueError("Assessment question is required.")

    if not str(student_answer).strip():
        raise ValueError("Student answer is required.")

    if not isinstance(total_marks, (int, float)):
        raise ValueError("Total marks must be numeric.")

    if total_marks <= 0:
        raise ValueError("Total marks must be greater than zero.")

    if mode not in SAGE_ASSESSMENT_MODES:
        raise ValueError("Invalid assessment mode.")

    if marking_scheme is not None and not isinstance(
        marking_scheme, (str, list, dict)
    ):
        raise ValueError("Invalid marking scheme.")

    return True


def sage_extract_assessment_json(response_text):

    text = response_text.strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)

        if not match:
            raise ValueError(
                "AI response did not contain valid assessment JSON."
            )

        result = json.loads(match.group())

    required = [
        "marks_awarded",
        "strengths",
        "areas_to_improve",
        "feedback",
        "misconceptions",
        "confidence"
    ]

    for field in required:
        if field not in result:
            raise ValueError(
                "Assessment response missing: " + field
            )

    return result


def sage_assess(
    question,
    student_answer,
    expected_answer,
    ai_client,
    total_marks=5,
    education_level="",
    mode="learning",
    marking_scheme=None
):
    """
    AI-assisted assessment.

    Scores are provisional unless supported by a verified
    objective answer key or an approved marking scheme.
    """

    sage_validate_assessment(
        question,
        student_answer,
        total_marks,
        mode,
        marking_scheme
    )

    if not expected_answer and not marking_scheme:
        raise ValueError(
            "Provide an expected answer or marking scheme."
        )

    reference = (
        marking_scheme
        if marking_scheme is not None
        else expected_answer
    )

    prompt = f"""
You are SAGE, an educational assessment specialist.

ASSESSMENT MODE: {mode}
STUDENT EDUCATION LEVEL: {education_level}
QUESTION: {question}
STUDENT ANSWER: {student_answer}
EXPECTED ANSWER: {expected_answer}
MARKING SCHEME: {reference}
TOTAL AVAILABLE MARKS: {total_marks}

ASSESSMENT INSTRUCTIONS:

1. Evaluate the student's actual understanding.
2. Award marks only for demonstrated knowledge.
3. Follow the supplied marking scheme where available.
4. Accept scientifically or academically valid alternatives.
5. Do not penalise correct answers merely for different wording.
6. Identify strengths and knowledge gaps.
7. Explain misconceptions constructively.
8. Do not invent requirements absent from the question or scheme.
9. Be fair to the student's educational level.
10. Return a provisional AI-assisted score.

Return ONLY valid JSON with these fields:

{{
  "marks_awarded": 0,
  "strengths": [],
  "areas_to_improve": [],
  "feedback": "",
  "misconceptions": [],
  "confidence": "low, medium, or high"
}}
"""

    response = ai_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    result = sage_extract_assessment_json(response.text)

    marks = result["marks_awarded"]

    if isinstance(marks, bool) or not isinstance(
        marks, (int, float)
    ):
        raise ValueError("AI returned an invalid mark.")

    if marks < 0 or marks > total_marks:
        raise ValueError("AI returned marks outside the allowed range.")

    confidence = str(result["confidence"]).lower()

    if confidence not in ["low", "medium", "high"]:
        confidence = "low"

    assessment = {
        "assessment_id": "SAGE-ASSESS-" + uuid.uuid4().hex[:12].upper(),
        "question": question,
        "student_answer": student_answer,
        "expected_answer": expected_answer,
        "education_level": education_level,
        "mode": mode,
        "marks_awarded": marks,
        "total_marks": total_marks,
        "percentage": round(
            (marks / total_marks) * 100, 2
        ),
        "strengths": result["strengths"],
        "areas_to_improve": result["areas_to_improve"],
        "feedback": result["feedback"],
        "misconceptions": result["misconceptions"],
        "confidence": confidence,
        "marking_method": "AI-assisted provisional assessment",
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    return assessment


def sage_save_assessment(
    assessment,
    storage_path
):
    """
    Saves an individual assessment record.
    """

    os.makedirs(os.path.dirname(storage_path), exist_ok=True)

    records = []

    if os.path.exists(storage_path):
        with open(storage_path, "r", encoding="utf-8") as f:
            records = json.load(f)

    if not isinstance(records, list):
        raise ValueError("Assessment history must be a list.")

    records.append(assessment)

    temporary_path = storage_path + ".tmp"

    with open(temporary_path, "w", encoding="utf-8") as f:
        json.dump(
            records,
            f,
            indent=4,
            ensure_ascii=False
        )

    os.replace(temporary_path, storage_path)

    return True


def sage_get_assessment_history(storage_path, student_id=None):

    if not os.path.exists(storage_path):
        return []

    with open(storage_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    if student_id:
        records = [
            record for record in records
            if record.get("student_id") == student_id
        ]

    return records


def sage_assessment_self_test():

    assert sage_validate_assessment(
        "What is photosynthesis?",
        "Plants make food using sunlight.",
        5,
        "learning"
    )

    assert sage_validate_assessment(
        "Explain respiration.",
        "Respiration releases energy.",
        10,
        "practice",
        "Award marks for the correct stages and explanation."
    )

    test_result = sage_extract_assessment_json(
        json.dumps({
            "marks_awarded": 4,
            "strengths": ["Correct definition"],
            "areas_to_improve": ["More detail needed"],
            "feedback": "Good attempt.",
            "misconceptions": [],
            "confidence": "high"
        })
    )

    assert test_result["marks_awarded"] == 4

    try:
        sage_validate_assessment(
            "", "Answer", 5
        )
        raise AssertionError("Empty question was accepted.")
    except ValueError:
        pass

    try:
        sage_validate_assessment(
            "Question", "Answer", -1
        )
        raise AssertionError("Negative marks were accepted.")
    except ValueError:
        pass

    return {
        "status": "PASSED",
        "tests": 5,
        "message": "Assessment Engine validation successful."
    }
