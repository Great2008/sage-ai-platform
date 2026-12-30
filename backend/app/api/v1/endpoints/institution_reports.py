from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, distinct, func
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User
from app.models.institution_academics import (
    AcademicSession,
    InstitutionClass,
    StudentEnrolment,
    TeachingAssignment,
)
from app.models.student import StudentProfile
from app.models.lesson import Lesson, LessonProgress, LessonVersion

router = APIRouter()


def _validate_report_dates(from_date: date | None, to_date: date | None) -> None:
    if from_date and to_date and to_date < from_date:
        raise HTTPException(status_code=422, detail="The end date must not be before the start date.")
    if from_date and to_date and (to_date - from_date).days > 365:
        raise HTTPException(status_code=422, detail="Report date ranges cannot exceed 366 days.")


def _report_actor(db: Session) -> User:
    try:
        auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if actor is None or not actor.is_active or actor.role not in ("institution_admin", "teacher"):
        raise HTTPException(status_code=403, detail="Your account is not authorised for institution reports.")
    if actor.institution_id is None:
        raise HTTPException(status_code=403, detail="Your account is not linked to an institution.")
    institution = db.query(Institution).filter(
        Institution.id == actor.institution_id,
        Institution.is_active.is_(True),
    ).one_or_none()
    if institution is None:
        raise HTTPException(status_code=403, detail="Your institution is inactive or unavailable.")
    return actor


@router.get("/reports/learning")
def institution_learning_report(
    academic_session_id: UUID | None = None,
    class_id: UUID | None = None,
    subject: str | None = Query(default=None, min_length=1, max_length=150),
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_authenticated_db),
):
    """Read-only institution lesson activity summary; it never changes mastery."""
    actor = _report_actor(db)
    if from_date and to_date and to_date < from_date:
        raise HTTPException(status_code=422, detail="The end date must not be before the start date.")
    if from_date and to_date and (to_date - from_date).days > 365:
        raise HTTPException(status_code=422, detail="Report date ranges cannot exceed 366 days.")
    if subject is not None:
        subject = subject.strip()
        if not subject:
            raise HTTPException(status_code=422, detail="Subject cannot be blank.")

    if academic_session_id is not None:
        session = db.query(AcademicSession.id).filter(
            AcademicSession.id == academic_session_id,
            AcademicSession.institution_id == actor.institution_id,
            AcademicSession.is_active.is_(True),
        ).one_or_none()
        if session is None:
            raise HTTPException(status_code=404, detail="Academic session not found.")

    classes_query = db.query(InstitutionClass).filter(
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    )
    if academic_session_id is not None:
        classes_query = classes_query.filter(
            InstitutionClass.academic_session_id == academic_session_id
        )
    if class_id is not None:
        classes_query = classes_query.filter(InstitutionClass.id == class_id)
    if actor.role == "teacher":
        classes_query = classes_query.filter(InstitutionClass.id.in_(
            db.query(TeachingAssignment.class_id).filter(
                TeachingAssignment.teacher_user_id == actor.id,
                TeachingAssignment.is_active.is_(True),
            )
        ))

    classes = classes_query.order_by(
        InstitutionClass.grade_level, InstitutionClass.name
    ).all()
    if class_id is not None and not classes:
        raise HTTPException(status_code=404, detail="Class not found in your authorised institution scope.")

    start_at = datetime.combine(from_date, time.min, tzinfo=timezone.utc) if from_date else None
    end_at = datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc) if to_date else None
    rows = []
    totals = {
        "active_students": 0,
        "assigned_teachers": 0,
        "lesson_activities": 0,
        "completed_activities": 0,
        "active_learners": 0,
    }

    for item in classes:
        active_students = db.query(func.count(StudentEnrolment.id)).filter(
            StudentEnrolment.class_id == item.id,
            StudentEnrolment.institution_id == actor.institution_id,
            StudentEnrolment.status == "active",
        ).scalar() or 0
        assigned_teachers = db.query(func.count(TeachingAssignment.id)).filter(
            TeachingAssignment.class_id == item.id,
            TeachingAssignment.institution_id == actor.institution_id,
            TeachingAssignment.is_active.is_(True),
        ).scalar() or 0

        student_profiles = db.query(StudentProfile.id).join(
            StudentEnrolment,
            StudentEnrolment.student_user_id == StudentProfile.user_id,
        ).filter(
            StudentEnrolment.class_id == item.id,
            StudentEnrolment.institution_id == actor.institution_id,
            StudentEnrolment.status == "active",
        )
        activity_query = db.query(
            func.count(LessonProgress.id),
            func.count(distinct(LessonProgress.student_id)),
            func.coalesce(func.sum(case(
                (LessonProgress.status == "completed", 1), else_=0
            )), 0),
        ).join(
            LessonVersion, LessonVersion.id == LessonProgress.lesson_version_id
        ).join(
            Lesson, Lesson.id == LessonVersion.lesson_id
        ).filter(
            LessonProgress.student_id.in_(student_profiles),
            Lesson.institution_id == actor.institution_id,
            Lesson.is_active.is_(True),
            LessonVersion.status == "published",
        )
        if subject:
            activity_query = activity_query.filter(Lesson.subject == subject)
        if start_at:
            activity_query = activity_query.filter(LessonProgress.last_activity_at >= start_at)
        if end_at:
            activity_query = activity_query.filter(LessonProgress.last_activity_at < end_at)
        activity_count, active_learners, completed_count = activity_query.one()
        activity_count = int(activity_count or 0)
        active_learners = int(active_learners or 0)
        completed_count = int(completed_count or 0)
        row = {
            "class_id": str(item.id),
            "class_name": item.name,
            "grade_level": item.grade_level,
            "section": item.section,
            "academic_session_id": str(item.academic_session_id),
            "active_students": int(active_students),
            "assigned_teachers": int(assigned_teachers),
            "lesson_activities": activity_count,
            "completed_activities": completed_count,
            "active_learners": active_learners,
        }
        rows.append(row)
        for key in totals:
            totals[key] += row[key]

    return {
        "filters": {
            "academic_session_id": str(academic_session_id) if academic_session_id else None,
            "class_id": str(class_id) if class_id else None,
            "subject": subject,
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
        },
        "totals": totals,
        "classes": rows,
        "note": "Lesson activity is descriptive only. It does not calculate or update learner mastery.",
    }
