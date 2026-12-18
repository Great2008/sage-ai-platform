from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.assessment import AssessmentAttempt
from app.models.identity import User
from app.models.learning_progress import LearningProgress
from app.models.student import StudentProfile

router = APIRouter()


def _empty_summary(profile_required: bool = False):
    return {
        "profile_required": profile_required,
        "summary": {
            "tracked_topics": 0,
            "mastered_topics": 0,
            "average_mastery": None,
            "assessment_attempts": 0,
            "submitted_assessments": 0,
            "average_assessment_score": None,
            "pending_reviews": 0,
        },
        "subjects": [],
        "recent_activity": [],
    }


@router.get("/summary")
def learner_summary(db: Session = Depends(get_authenticated_db)):
    """Return account-scoped learning records for the learner dashboard."""
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="An active SAGE learner account is required.")
    if user.role != "student" or user.institution_id is not None:
        raise HTTPException(status_code=403, detail="This dashboard is currently available to independent learners.")

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).one_or_none()
    if profile is None:
        return _empty_summary(profile_required=True)

    progress_rows = db.query(LearningProgress).filter(
        LearningProgress.student_id == profile.id,
    ).order_by(desc(LearningProgress.updated_at)).all()
    attempts = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.auth_user_id == auth_user_id,
    ).order_by(desc(AssessmentAttempt.created_at)).limit(100).all()

    mastered = sum(1 for row in progress_rows if float(row.mastery_level or 0) >= 80)
    mastery_values = [float(row.mastery_level or 0) for row in progress_rows]
    submitted = [item for item in attempts if item.submitted_at is not None and item.score is not None]
    pending = sum(1 for item in attempts if item.evidence_status == "pending_academic_review")
    average_score = (
        round(sum(float(item.score) for item in submitted) / len(submitted), 1)
        if submitted else None
    )

    subjects_by_name = {}
    for row in progress_rows:
        item = subjects_by_name.setdefault(row.subject, {
            "name": row.subject,
            "tracked_topics": 0,
            "mastered_topics": 0,
            "average_mastery": 0.0,
            "topics": [],
        })
        item["tracked_topics"] += 1
        item["mastered_topics"] += int(float(row.mastery_level or 0) >= 80)
        item["topics"].append({
            "name": row.topic,
            "mastery": round(float(row.mastery_level or 0), 1),
            "status": row.status,
            "updated_at": row.updated_at,
        })
    subjects = []
    for item in subjects_by_name.values():
        item["average_mastery"] = round(
            sum(topic["mastery"] for topic in item["topics"]) / item["tracked_topics"], 1
        )
        subjects.append(item)
    subjects.sort(key=lambda item: item["name"].casefold())

    activity = []
    for attempt in attempts:
        if attempt.submitted_at is not None:
            activity.append({
                "id": f"assessment-{attempt.id}",
                "type": "assessment",
                "title": f"{attempt.subject}: {attempt.topic}",
                "detail": f"Assessment submitted · {attempt.evidence_status.replace('_', ' ')}",
                "occurred_at": attempt.submitted_at,
                "score": attempt.score,
            })
    for row in progress_rows:
        if row.updated_at is not None:
            activity.append({
                "id": f"topic-{row.id}",
                "type": "topic",
                "title": f"{row.subject}: {row.topic}",
                "detail": "Topic mastery record updated",
                "occurred_at": row.updated_at,
                "score": None,
            })
    activity.sort(key=lambda item: item["occurred_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    return {
        "learner_name": user.full_name,
        "profile_required": False,
        "summary": {
            "tracked_topics": len(progress_rows),
            "mastered_topics": mastered,
            "average_mastery": round(sum(mastery_values) / len(mastery_values), 1) if mastery_values else None,
            "assessment_attempts": len(attempts),
            "submitted_assessments": len(submitted),
            "average_assessment_score": average_score,
            "pending_reviews": pending,
        },
        "subjects": subjects,
        "recent_activity": activity[:10],
    }
