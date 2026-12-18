from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from google import genai
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import get_authenticated_db
from app.engines.quiz_engine import sage_generate_quiz_questions
from app.models.assessment import AssessmentAttempt
from app.models.identity import User
from app.models.student import StudentProfile

router = APIRouter()

class GenerateAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str = Field(min_length=1, max_length=150)
    topic: str = Field(min_length=1, max_length=250)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard|mixed)$")
    number_of_questions: int = Field(default=5, ge=3, le=10)

class SubmitAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: dict[str, str] = Field(min_length=1, max_length=10)

def _learner(db: Session):
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None or user.role != "student" or user.institution_id is not None:
        raise HTTPException(status_code=403, detail="Assessments are currently available to independent learners.")
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).one_or_none()
    if profile is None:
        raise HTTPException(status_code=409, detail="Complete your learner profile before starting an assessment.")
    return auth_user_id, profile

def _public_question(question):
    return {"id": question["id"], "question": question["question"], "options": question["options"], "difficulty": question["difficulty"]}

@router.post("", status_code=status.HTTP_201_CREATED)
def generate_assessment(request: GenerateAssessmentRequest, db: Session = Depends(get_authenticated_db)):
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="Assessment generation is not configured.")
    auth_user_id, profile = _learner(db)
    try:
        questions = sage_generate_quiz_questions(
            subject=request.subject.strip(), topic=request.topic.strip(),
            level=profile.academic_stage, number_of_questions=request.number_of_questions,
            difficulty=request.difficulty, ai_client=genai.Client(api_key=settings.GEMINI_API_KEY),
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="SAGE could not create a valid assessment. Please try again.") from exc
    attempt = AssessmentAttempt(
        auth_user_id=auth_user_id, student_id=profile.id,
        subject=request.subject.strip(), topic=request.topic.strip(),
        education_level=profile.academic_stage, difficulty=request.difficulty,
        questions=questions, total_questions=len(questions), evidence_status="awaiting_submission",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return {"assessment": {
        "id": str(attempt.id), "subject": attempt.subject, "topic": attempt.topic,
        "difficulty": attempt.difficulty, "total_questions": attempt.total_questions,
        "questions": [_public_question(item) for item in questions],
        "evidence_status": attempt.evidence_status,
    }}

@router.post("/{attempt_id}/submit")
def submit_assessment(attempt_id: UUID, request: SubmitAssessmentRequest, db: Session = Depends(get_authenticated_db)):
    auth_user_id, _ = _learner(db)
    attempt = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.id == attempt_id, AssessmentAttempt.auth_user_id == auth_user_id,
    ).one_or_none()
    if attempt is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    if attempt.submitted_at is not None:
        raise HTTPException(status_code=409, detail="This assessment has already been submitted.")
    question_ids = {item["id"] for item in attempt.questions}
    if set(request.answers) != question_ids:
        raise HTTPException(status_code=422, detail="Submit exactly one answer for every question.")
    results, correct_count = [], 0
    for item in attempt.questions:
        answer = request.answers[item["id"]].strip().upper()
        correct = answer == item["correct_answer"]
        correct_count += int(correct)
        results.append({
            "question_id": item["id"], "question": item["question"],
            "student_answer": answer, "is_correct": correct,
            "explanation": item["explanation"], "topic": attempt.topic,
        })
    percentage = round(correct_count / attempt.total_questions * 100, 2)
    attempt.answers = {"responses": request.answers, "results": results}
    attempt.score = percentage
    attempt.submitted_at = datetime.now(timezone.utc)
    # The quiz engine labels generated questions as pending academic review.
    # Keep the result as formative evidence; do not change mastery from unreviewed keys.
    attempt.evidence_status = "provisional_unreviewed_questions"
    attempt.mastery_updated = False
    db.commit()
    return {"result": {
        "assessment_id": str(attempt.id), "subject": attempt.subject, "topic": attempt.topic,
        "score": percentage, "correct_answers": correct_count,
        "total_questions": attempt.total_questions, "results": results,
        "evidence_status": attempt.evidence_status, "mastery_updated": False,
        "mastery_message": "Your attempt has been saved. Topic mastery has not changed because these AI-generated questions are awaiting academic review.",
    }}

@router.get("/history")
def assessment_history(db: Session = Depends(get_authenticated_db)):
    auth_user_id, _ = _learner(db)
    attempts = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.auth_user_id == auth_user_id,
    ).order_by(desc(AssessmentAttempt.created_at)).limit(100).all()
    return {"attempts": [{
        "id": str(item.id), "subject": item.subject, "topic": item.topic,
        "score": item.score, "total_questions": item.total_questions,
        "evidence_status": item.evidence_status, "mastery_updated": item.mastery_updated,
        "created_at": item.created_at, "submitted_at": item.submitted_at,
    } for item in attempts]}
