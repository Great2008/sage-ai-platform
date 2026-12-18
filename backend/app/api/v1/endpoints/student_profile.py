from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import User
from app.models.student import StudentProfile

router = APIRouter()


class StudentProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    education_level: str = Field(min_length=1, max_length=50)
    academic_stage: str = Field(min_length=1, max_length=100)
    country: str = Field(default="Nigeria", min_length=1, max_length=100)
    curriculum: str = Field(
        default="Nigerian Curriculum", min_length=1, max_length=150
    )
    subjects: list[str] = Field(default_factory=list, max_length=40)
    learning_goals: str | None = Field(default=None, max_length=5000)
    learning_style: str | None = Field(default=None, max_length=100)
    additional_information: dict[str, Any] = Field(default_factory=dict)


def _get_or_create_student_user(db: Session, claims: dict) -> User:
    auth_user_id = UUID(str(claims["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()

    if user:
        if user.role != "student" or user.institution_id is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is not configured as an independent learner.",
            )
        return user

    email = claims.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An email address is required to create a learner profile.",
        )

    metadata = claims.get("user_metadata") or {}
    full_name = (
        metadata.get("full_name")
        or metadata.get("name")
        or email.split("@", 1)[0]
    )

    user = User(
        auth_user_id=auth_user_id,
        full_name=str(full_name)[:200],
        email=email,
        role="student",
        institution_id=None,
    )
    db.add(user)
    db.flush()
    return user


def _profile_response(profile: StudentProfile) -> dict:
    return {
        "id": str(profile.id),
        "education_level": profile.education_level,
        "academic_stage": profile.academic_stage,
        "country": profile.country,
        "curriculum": profile.curriculum,
        "subjects": profile.subjects or [],
        "learning_goals": profile.learning_goals,
        "learning_style": profile.learning_style,
        "additional_information": profile.additional_information or {},
        "created_at": profile.created_at,
        "updated_at": profile.updated_at,
    }


@router.get("/me")
def get_my_student_profile(
    db: Session = Depends(get_authenticated_db),
):
    """Return the signed-in learner's profile, or null if not created yet."""
    claims = db.info["sage_claims"]
    auth_user_id = UUID(str(claims["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None:
        return {"profile": None}
    if user.role != "student" or user.institution_id is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is not configured as an independent learner.",
        )
    profile = (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user.id)
        .one_or_none()
    )
    return {"profile": _profile_response(profile) if profile else None}


@router.put("/me")
def save_my_student_profile(
    request: StudentProfileInput,
    db: Session = Depends(get_authenticated_db),
):
    """Create or update only the signed-in learner's own profile."""
    user = _get_or_create_student_user(db, db.info["sage_claims"])
    profile = (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user.id)
        .one_or_none()
    )

    values = request.model_dump()
    if profile is None:
        profile = StudentProfile(user_id=user.id, **values)
        db.add(profile)
    else:
        for field, value in values.items():
            setattr(profile, field, value)

    db.flush()
    response = _profile_response(profile)
    db.commit()
    return {"profile": response}
