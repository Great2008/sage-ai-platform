from datetime import date, time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import User
from app.models.student import StudentProfile
from app.models.study_session import StudySession

router = APIRouter()


class CreateStudySessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=150)
    scheduled_date: date
    start_time: time
    duration_minutes: int = Field(ge=5, le=480)


class UpdateStudySessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(planned|completed)$")


def _learner(db: Session):
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None or not user.is_active or user.role != "student" or user.institution_id is not None:
        raise HTTPException(status_code=403, detail="The study planner is available to active independent learners.")
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).one_or_none()
    if profile is None:
        raise HTTPException(status_code=409, detail="Complete your learner profile before creating study sessions.")
    return auth_user_id, profile


def _serialize(item: StudySession):
    return {
        "id": str(item.id),
        "title": item.title,
        "subject": item.subject,
        "scheduled_date": item.scheduled_date.isoformat(),
        "start_time": item.start_time.strftime("%H:%M"),
        "duration_minutes": item.duration_minutes,
        "status": item.status,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


@router.get("")
def list_study_sessions(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_authenticated_db),
):
    auth_user_id, _ = _learner(db)
    query = db.query(StudySession).filter(StudySession.auth_user_id == auth_user_id)
    if start_date is not None:
        query = query.filter(StudySession.scheduled_date >= start_date)
    if end_date is not None:
        query = query.filter(StudySession.scheduled_date <= end_date)
    items = query.order_by(asc(StudySession.scheduled_date), asc(StudySession.start_time)).limit(500).all()
    return {"sessions": [_serialize(item) for item in items]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_study_session(
    request: CreateStudySessionRequest,
    db: Session = Depends(get_authenticated_db),
):
    auth_user_id, profile = _learner(db)
    item = StudySession(
        auth_user_id=auth_user_id,
        student_id=profile.id,
        title=request.title.strip(),
        subject=request.subject.strip(),
        scheduled_date=request.scheduled_date,
        start_time=request.start_time,
        duration_minutes=request.duration_minutes,
        status="planned",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"session": _serialize(item)}


@router.patch("/{session_id}")
def update_study_session(
    session_id: UUID,
    request: UpdateStudySessionRequest,
    db: Session = Depends(get_authenticated_db),
):
    auth_user_id, _ = _learner(db)
    item = db.query(StudySession).filter(
        StudySession.id == session_id,
        StudySession.auth_user_id == auth_user_id,
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Study session not found.")
    item.status = request.status
    db.commit()
    db.refresh(item)
    return {"session": _serialize(item)}


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_study_session(
    session_id: UUID,
    db: Session = Depends(get_authenticated_db),
):
    auth_user_id, _ = _learner(db)
    item = db.query(StudySession).filter(
        StudySession.id == session_id,
        StudySession.auth_user_id == auth_user_id,
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Study session not found.")
    db.delete(item)
    db.commit()
