
import json
import os
import random
import uuid
from datetime import datetime, timezone


def sage_quiz_validate_config(
    subject,
    topic,
    level,
    difficulty,
    number_of_questions
):
    if not subject or not topic or not level:
        raise ValueError("Subject, topic and level are required.")

    if difficulty not in ["easy", "medium", "hard", "mixed"]:
        raise ValueError("Invalid difficulty.")

    if (
        not isinstance(number_of_questions, int)
        or isinstance(number_of_questions, bool)
        or number_of_questions < 1
        or number_of_questions > 100
    ):
        raise ValueError("Question count must be between 1 and 100.")

    return True


def sage_generate_quiz_questions(
    subject,
    topic,
    level,
    number_of_questions=5,
    difficulty="medium",
    ai_client=None
):
    sage_quiz_validate_config(
        subject, topic, level, difficulty,
        number_of_questions
    )

    if ai_client is None:
        raise ValueError("An AI client is required.")

    prompt = f"""
You are an experienced Nigerian educational question setter.

Generate {number_of_questions} original multiple-choice questions.

Subject: {subject}
Topic: {topic}
Education level: {level}
Difficulty: {difficulty}

Requirements:
- Four options labelled A, B, C and D.
- Exactly one correct answer per question.
- Questions must be academically accurate.
- Use language appropriate to the student's level.
- Avoid ambiguous questions.
- Do not repeat questions.
- Include a concise explanation for each answer.

Return ONLY valid JSON in this format:

{{
  "questions": [
    {{
      "question": "Question text",
      "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      }},
      "correct_answer": "A",
      "explanation": "Explanation",
      "difficulty": "{difficulty}"
    }}
  ]
}}
"""

    response = ai_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    text = response.text.strip()
    text = text.replace("```json", "").replace("```", "").strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("AI returned invalid question JSON.")

    questions = data.get("questions", [])

    if len(questions) != number_of_questions:
        raise ValueError("AI returned an incorrect question count.")

    validated = []

    for item in questions:
        options = item.get("options", {})
        answer = item.get("correct_answer")

        if (
            not item.get("question")
            or not isinstance(options, dict)
            or set(options.keys()) != {"A", "B", "C", "D"}
            or answer not in ["A", "B", "C", "D"]
            or not all(
                isinstance(options[k], str) and options[k].strip()
                for k in ["A", "B", "C", "D"]
            )
            or not item.get("explanation")
        ):
            raise ValueError("An AI-generated question failed validation.")

        validated.append({
            "id": "SAGE-Q-" + uuid.uuid4().hex[:10].upper(),
            "subject": subject,
            "topic": topic,
            "level": level,
            "question": item["question"],
            "options": options,
            "correct_answer": answer,
            "explanation": item["explanation"],
            "difficulty": item.get("difficulty", difficulty),
            "source": "AI-generated; requires academic review",
            "review_status": "pending"
        })

    return validated


def sage_add_quiz_questions(questions, question_bank):
    existing = {q.get("id") for q in question_bank}

    added = 0

    for question in questions:
        if question.get("id") not in existing:
            question_bank.append(question)
            existing.add(question.get("id"))
            added += 1

    return added


def sage_get_quiz_questions(
    question_bank,
    subject=None,
    topic=None,
    level=None,
    difficulty=None,
    approved_only=False
):
    results = []

    for question in question_bank:
        if subject and question.get("subject") != subject:
            continue

        if topic and question.get("topic") != topic:
            continue

        if level and question.get("level") != level:
            continue

        if difficulty and difficulty != "mixed":
            if question.get("difficulty") != difficulty:
                continue

        if approved_only:
            if question.get("review_status") != "approved":
                continue

        results.append(question)

    return results


def sage_create_quiz(
    question_bank,
    subject,
    topic,
    level,
    number_of_questions=5,
    difficulty="medium",
    approved_only=False
):
    sage_quiz_validate_config(
        subject, topic, level,
        difficulty, number_of_questions
    )

    available = sage_get_quiz_questions(
        question_bank,
        subject=subject,
        topic=topic,
        level=level,
        difficulty=difficulty,
        approved_only=approved_only
    )

    if len(available) < number_of_questions:
        raise ValueError(
            f"Only {len(available)} suitable questions available. "
            f"{number_of_questions} requested."
        )

    selected = random.sample(
        available,
        number_of_questions
    )

    quiz = {
        "quiz_id": "SAGE-QUIZ-" + uuid.uuid4().hex[:10].upper(),
        "subject": subject,
        "topic": topic,
        "level": level,
        "difficulty": difficulty,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "questions": []
    }

    for question in selected:
        options = question["options"].copy()
        option_items = list(options.items())
        random.shuffle(option_items)

        new_options = {
            letter: item[1]
            for letter, item in zip(
                ["A", "B", "C", "D"],
                option_items
            )
        }

        correct_text = question["options"][
            question["correct_answer"]
        ]

        correct_letter = next(
            letter for letter, value in new_options.items()
            if value == correct_text
        )

        quiz["questions"].append({
            "question_id": question["id"],
            "question": question["question"],
            "options": new_options,
            "explanation": question.get(
                "explanation",
                "Review the expected answer to understand this question."
            ),
            "correct_answer": correct_letter
        })

    return quiz


def sage_mark_quiz(quiz, student_answers):
    questions = quiz["questions"]
    results = []
    score = 0

    for index, question in enumerate(questions, start=1):
        answer = student_answers.get(
            str(index),
            student_answers.get(index)
        )

        if isinstance(answer, str):
            answer = answer.strip().upper()

        correct = answer == question["correct_answer"]

        if correct:
            score += 1

        results.append({
            "question_number": index,
            "question": question["question"],
            "student_answer": answer,
            "correct_answer": question["correct_answer"],
            "is_correct": correct,
            "explanation": question["explanation"]
        })

    total = len(questions)

    return {
        "quiz_id": quiz["quiz_id"],
        "subject": quiz["subject"],
        "topic": quiz["topic"],
        "score": score,
        "total_questions": total,
        "percentage": round(score / total * 100, 2),
        "results": results
    }


def sage_save_quiz_attempt(result, storage_path):
    os.makedirs(os.path.dirname(storage_path), exist_ok=True)

    records = []

    if os.path.exists(storage_path):
        with open(storage_path, "r", encoding="utf-8") as f:
            records = json.load(f)

    if not isinstance(records, list):
        raise ValueError("Quiz history must be a list.")

    result["attempt_id"] = (
        "SAGE-ATTEMPT-" + uuid.uuid4().hex[:10].upper()
    )
    result["created_at"] = datetime.now(timezone.utc).isoformat()

    records.append(result)

    temporary_path = storage_path + ".tmp"

    with open(temporary_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=4, ensure_ascii=False)

    os.replace(temporary_path, storage_path)

    return True


def sage_quiz_engine_self_test():

    bank = [
        {
            "id": f"TEST-{i}",
            "subject": "Basic Science",
            "topic": "Photosynthesis",
            "level": "JSS 2",
            "question": f"Test question {i}?",
            "options": {
                "A": "Wrong one",
                "B": "Correct one",
                "C": "Wrong two",
                "D": "Wrong three"
            },
            "correct_answer": "B",
            "explanation": "B is correct.",
            "difficulty": "easy",
            "review_status": "approved"
        }
        for i in range(1, 6)
    ]

    quiz = sage_create_quiz(
        bank,
        "Basic Science",
        "Photosynthesis",
        "JSS 2",
        number_of_questions=3,
        difficulty="easy",
        approved_only=True
    )

    assert len(quiz["questions"]) == 3

    for question in quiz["questions"]:
        assert set(question["options"]) == {"A", "B", "C", "D"}

    answers = {
        str(i): q["correct_answer"]
        for i, q in enumerate(quiz["questions"], start=1)
    }

    result = sage_mark_quiz(quiz, answers)

    assert result["score"] == 3
    assert result["percentage"] == 100

    try:
        sage_quiz_validate_config(
            "Basic Science", "Photosynthesis",
            "JSS 2", "invalid", 5
        )
        raise AssertionError("Invalid difficulty accepted.")
    except ValueError:
        pass

    return {
        "status": "PASSED",
        "tests": 4,
        "message": "Quiz Engine tests successful."
    }
