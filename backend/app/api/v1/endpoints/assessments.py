from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from google import genai
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_authenticated_db
from app.engines.quiz_engine import sage_generate_quiz_questions
from app.models.assessment import AssessmentAttempt, AssessmentReviewEvent
from app.models.identity import User
from app.models.learning_progress import LearningProgress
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


class QuestionReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(min_length=1, max_length=80)
    decision: str = Field(pattern="^(approved|rejected)$")
    note: str | None = Field(default=None, max_length=1000)


class ReviewAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decisions: list[QuestionReviewDecision] = Field(min_length=3, max_length=10)
    notes: str | None = Field(default=None, max_length=2000)


def _learner(db: Session):
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None or not user.is_active or user.role != "student" or user.institution_id is not None:
        raise HTTPException(status_code=403, detail="Assessments are currently available to active independent learners.")
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).one_or_none()
    if profile is None:
        raise HTTPException(status_code=409, detail="Complete your learner profile before starting an assessment.")
    return auth_user_id, profile


def _reviewer(db: Session):
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    reviewer = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if reviewer is None or not reviewer.is_active or reviewer.role != "sage_superadmin":
        raise HTTPException(status_code=403, detail="Only an authorised SAGE academic reviewer can review assessment evidence.")
    return auth_user_id


def _public_question(question):
    return {
        "id": question["id"], "question": question["question"],
        "options": question["options"], "difficulty": question["difficulty"],
    }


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
    ).with_for_update().one_or_none()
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
    attempt.evidence_status = "pending_academic_review"
    attempt.mastery_updated = False
    db.commit()
    return {"result": {
        "assessment_id": str(attempt.id), "subject": attempt.subject, "topic": attempt.topic,
        "score": percentage, "correct_answers": correct_count,
        "total_questions": attempt.total_questions, "results": results,
        "evidence_status": attempt.evidence_status, "mastery_updated": False,
        "mastery_message": "Your attempt is saved. A SAGE academic reviewer must verify the questions and answer keys before this result can contribute to topic mastery.",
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
        "reviewed_at": item.reviewed_at, "created_at": item.created_at,
        "submitted_at": item.submitted_at,
    } for item in attempts]}


@router.get("/review-queue")
def academic_review_queue(db: Session = Depends(get_authenticated_db)):
    _reviewer(db)
    attempts = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.evidence_status == "pending_academic_review",
        AssessmentAttempt.submitted_at.is_not(None),
    ).order_by(AssessmentAttempt.submitted_at.asc()).limit(100).all()
    return {"attempts": [{
        "id": str(item.id), "subject": item.subject, "topic": item.topic,
        "education_level": item.education_level, "difficulty": item.difficulty,
        "score": item.score, "total_questions": item.total_questions,
        "questions": [{
            "id": q["id"], "question": q["question"], "options": q["options"],
            "proposed_answer": q["correct_answer"], "explanation": q["explanation"],
            "review_status": q.get("review_status", "pending"),
        } for q in item.questions],
        "submitted_at": item.submitted_at,
    } for item in attempts]}


@router.post("/{attempt_id}/review")
def review_assessment(attempt_id: UUID, request: ReviewAssessmentRequest, db: Session = Depends(get_authenticated_db)):
    reviewer_id = _reviewer(db)
    # Lock before checking state: competing reviewers serialize here, so only
    # the first transaction can transition a pending attempt.
    attempt = db.execute(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.id == attempt_id)
        .with_for_update()
    ).scalar_one_or_none()
    if attempt is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    if attempt.evidence_status != "pending_academic_review" or attempt.submitted_at is None:
        raise HTTPException(status_code=409, detail="Only submitted, pending assessments can be reviewed.")
    expected = {q["id"] for q in attempt.questions}
    supplied = [d.question_id for d in request.decisions]
    if len(supplied) != len(set(supplied)) or set(supplied) != expected:
        raise HTTPException(status_code=422, detail="Provide exactly one review decision for every question.")

    decisions = {d.question_id: d for d in request.decisions}
    reviewed_questions = [{
        **question,
        "review_status": decisions[question["id"]].decision,
        "review_note": decisions[question["id"]].note,
    } for question in attempt.questions]
    rejected = any(d.decision == "rejected" for d in request.decisions)
    attempt.questions = reviewed_questions
    attempt.reviewed_by = reviewer_id
    attempt.reviewed_at = datetime.now(timezone.utc)
    attempt.review_notes = request.notes
    attempt.evidence_status = "rejected_after_review" if rejected else "approved_verified"
    attempt.mastery_updated = False

    # Immutable review record: the database role receives INSERT/SELECT only.
    db.add(AssessmentReviewEvent(
        attempt_id=attempt.id,
        reviewer_auth_user_id=reviewer_id,
        decision="rejected" if rejected else "approved",
        question_decisions=[{
            "question_id": d.question_id,
            "decision": d.decision,
            "note": d.note,
        } for d in request.decisions],
        notes=request.notes,
        reviewed_at=attempt.reviewed_at,
    ))

    if rejected:
        db.commit()
        return {"review": {
            "assessment_id": str(attempt.id), "evidence_status": attempt.evidence_status,
            "mastery_updated": False,
            "message": "At least one question or answer key was rejected. This attempt will not affect mastery.",
        }}

    # The unique topic key plus ON CONFLICT prevents duplicate progress rows
    # when different assessments for the same topic are reviewed concurrently.
    db.execute(pg_insert(LearningProgress).values(
        student_id=attempt.student_id,
        subject=attempt.subject,
        topic=attempt.topic,
        mastery_level=0.0,
        attempts=0,
        average_score=0.0,
        strengths=[],
        improvement_areas=[],
    ).on_conflict_do_nothing(constraint="uq_student_subject_topic"))

    progress = db.execute(
        select(LearningProgress).where(
            LearningProgress.student_id == attempt.student_id,
            LearningProgress.subject == attempt.subject,
            LearningProgress.topic == attempt.topic,
        ).with_for_update()
    ).scalar_one()

    # Recalculate from every approved attempt, not just the latest three.
    # Existing mastery is preserved: verified assessment evidence may raise
    # mastery, but this workflow never silently lowers previously recorded mastery.
    verified = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.student_id == attempt.student_id,
        AssessmentAttempt.subject == attempt.subject,
        AssessmentAttempt.topic == attempt.topic,
        AssessmentAttempt.evidence_status == "approved_verified",
        AssessmentAttempt.score.is_not(None),
    ).all()
    verified_count = len(verified)
    mastery_updated = verified_count >= 2
    mastery_value = None
    if mastery_updated:
        evidence_average = round(sum(item.score for item in verified) / verified_count, 2)
        previous_mastery = float(progress.mastery_level or 0.0)
        mastery_value = max(previous_mastery, evidence_average)
        progress.mastery_level = mastery_value
        progress.average_score = evidence_average
        progress.attempts = max(int(progress.attempts or 0), verified_count)
        # Mark all verified attempts represented by the cumulative average.
        for verified_attempt in verified:
            verified_attempt.mastery_updated = True

    db.commit()
    return {"review": {
        "assessment_id": str(attempt.id), "evidence_status": attempt.evidence_status,
        "mastery_updated": mastery_updated, "mastery_level": mastery_value,
        "verified_attempts": verified_count,
        "message": (
            "The reviewed evidence has updated topic mastery."
            if mastery_updated else
            "The questions are approved. One more independently reviewed attempt is required before topic mastery can be updated."
        ),
    }}


@router.get("/{attempt_id}/review-history")
def assessment_review_history(attempt_id: UUID, db: Session = Depends(get_authenticated_db)):
    _reviewer(db)
    events = db.query(AssessmentReviewEvent).filter(
        AssessmentReviewEvent.attempt_id == attempt_id,
    ).order_by(desc(AssessmentReviewEvent.reviewed_at)).all()
    return {"reviews": [{
        "reviewer_auth_user_id": str(event.reviewer_auth_user_id),
        "decision": event.decision,
        "question_decisions": event.question_decisions,
        "notes": event.notes,
        "reviewed_at": event.reviewed_at,
    } for event in events]}
