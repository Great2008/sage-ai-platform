from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User
from app.models.institution_academics import (
    ClassLessonAssignment, InstitutionClass, StudentEnrolment, TeachingAssignment,
)
from app.models.lesson import Lesson, LessonVersion, LessonProgress
from app.models.notification import UserNotification
from app.models.student import StudentProfile

router = APIRouter()


class AssignLessonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lesson_id: UUID
    due_at: datetime | None = None


class UpdateClassLessonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    due_at: datetime | None = None


def _validate_due_at(due_at: datetime | None, now: datetime | None = None) -> None:
    if due_at is None:
        return
    if due_at.tzinfo is None or due_at.utcoffset() is None:
        raise HTTPException(status_code=422, detail="Due date must include a timezone.")
    if due_at <= (now or datetime.now(timezone.utc)):
        raise HTTPException(status_code=422, detail="Due date must be in the future.")


def _actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if actor is None or not actor.is_active or actor.role not in ("institution_admin", "teacher"):
        raise HTTPException(status_code=403, detail="Your account is not authorised for class lessons.")
    institution = db.query(Institution).filter(
        Institution.id == actor.institution_id, Institution.is_active.is_(True)
    ).one_or_none()
    if institution is None:
        raise HTTPException(status_code=403, detail="Your institution is inactive or unavailable.")
    return actor


def _class_access(db: Session, actor: User, class_id: UUID) -> InstitutionClass:
    item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    ).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You are not assigned to this class.")
    return item


def _assignment_json(item: ClassLessonAssignment, lesson: Lesson, version: LessonVersion) -> dict:
    return {
        "id": str(item.id),
        "lesson_id": str(lesson.id),
        "lesson_version_id": str(version.id),
        "title": lesson.title,
        "subject": lesson.subject,
        "topic": lesson.topic,
        "summary": lesson.summary,
        "estimated_minutes": lesson.estimated_minutes,
        "due_at": item.due_at.isoformat() if item.due_at else None,
        "assigned_at": item.assigned_at.isoformat() if item.assigned_at else None,
    }


@router.get("/classes/{class_id}/available-lessons")
def list_available_class_lessons(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    query = db.query(Lesson, LessonVersion).join(
        LessonVersion, LessonVersion.lesson_id == Lesson.id
    ).filter(
        Lesson.institution_id == actor.institution_id,
        Lesson.is_active.is_(True),
        Lesson.publication_scope == "institution",
        LessonVersion.status == "published",
    )
    if actor.role == "teacher":
        subjects = db.query(TeachingAssignment.subject).filter(
            TeachingAssignment.class_id == class_id,
            TeachingAssignment.teacher_user_id == actor.id,
            TeachingAssignment.is_active.is_(True),
        ).all()
        subject_names = [row[0] for row in subjects]
        if not subject_names:
            return {"lessons": []}
        query = query.filter(Lesson.subject.in_(subject_names))
    rows = query.order_by(Lesson.updated_at.desc(), LessonVersion.version_number.desc()).all()
    latest = {}
    for lesson, version in rows:
        latest.setdefault(lesson.id, (lesson, version))
    existing_ids = {
        row[0] for row in db.query(ClassLessonAssignment.lesson_id).filter(
            ClassLessonAssignment.class_id == class_id,
            ClassLessonAssignment.is_active.is_(True),
        ).all()
    }
    lessons = []
    for lesson, version in latest.values():
        if lesson.id in existing_ids:
            continue
        lessons.append({
            "id": str(lesson.id), "title": lesson.title, "subject": lesson.subject,
            "topic": lesson.topic, "institution_id": str(lesson.institution_id),
            "version": {"id": str(version.id), "status": version.status, "version_number": version.version_number},
        })
    return {"lessons": lessons}


@router.get("/classes/{class_id}/lessons")
def list_class_lessons(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    query = db.query(ClassLessonAssignment, Lesson, LessonVersion).join(
        Lesson, Lesson.id == ClassLessonAssignment.lesson_id
    ).join(
        LessonVersion, LessonVersion.id == ClassLessonAssignment.lesson_version_id
    ).filter(
        ClassLessonAssignment.class_id == class_id,
        ClassLessonAssignment.institution_id == actor.institution_id,
        ClassLessonAssignment.is_active.is_(True),
        LessonVersion.status == "published",
    )
    if actor.role == "teacher":
        subjects = [row[0] for row in db.query(TeachingAssignment.subject).filter(
            TeachingAssignment.class_id == class_id,
            TeachingAssignment.teacher_user_id == actor.id,
            TeachingAssignment.is_active.is_(True),
        ).all()]
        if not subjects:
            return {"lessons": []}
        query = query.filter(Lesson.subject.in_(subjects))
    rows = query.order_by(ClassLessonAssignment.assigned_at.desc()).all()
    return {"lessons": [_assignment_json(item, lesson, version) for item, lesson, version in rows]}


@router.post("/classes/{class_id}/lessons", status_code=status.HTTP_201_CREATED)
def assign_class_lesson(class_id: UUID, request: AssignLessonRequest, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    lesson = db.query(Lesson).filter(
        Lesson.id == request.lesson_id,
        Lesson.institution_id == actor.institution_id,
        Lesson.is_active.is_(True),
        Lesson.publication_scope == "institution",
    ).one_or_none()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Published institution lesson not found.")
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.subject == lesson.subject,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You may assign lessons only for subjects you teach in this class.")
    version = db.query(LessonVersion).filter(
        LessonVersion.lesson_id == lesson.id,
        LessonVersion.status == "published",
    ).order_by(LessonVersion.version_number.desc()).first()
    if version is None:
        raise HTTPException(status_code=409, detail="This lesson does not have a published version.")
    due_at = request.due_at
    _validate_due_at(due_at)
    existing = db.query(ClassLessonAssignment).filter(
        ClassLessonAssignment.class_id == class_id,
        ClassLessonAssignment.lesson_version_id == version.id,
    ).one_or_none()
    if existing is not None:
        if existing.is_active:
            raise HTTPException(status_code=409, detail="This lesson version is already assigned to the class.")
        existing.is_active = True
        existing.assigned_by_user_id = actor.id
        existing.assigned_at = datetime.now(timezone.utc)
        existing.due_at = due_at
        item = existing
    else:
        item = ClassLessonAssignment(
            institution_id=actor.institution_id,
            class_id=class_id,
            lesson_id=lesson.id,
            lesson_version_id=version.id,
            assigned_by_user_id=actor.id,
            due_at=due_at,
        )
        db.add(item)
    # Persist one in-app notification for every currently enrolled learner.
    # The unique source key makes retries safe and keeps notifications private
    # to the learner's own SAGE account.
    db.flush()
    db.refresh(item)
    enrolments = db.query(StudentEnrolment.student_user_id).join(
        User, User.id == StudentEnrolment.student_user_id
    ).filter(
        StudentEnrolment.class_id == class_id,
        StudentEnrolment.institution_id == actor.institution_id,
        StudentEnrolment.status == "active",
        User.is_active.is_(True),
        User.role == "student",
    ).all()
    assigned_marker = item.assigned_at.isoformat() if item.assigned_at else str(item.id)
    due_text = f" It is due {due_at.astimezone(timezone.utc).strftime('%d %b %Y at %H:%M UTC')}." if due_at else ""
    for (student_user_id,) in enrolments:
        db.add(UserNotification(
            user_id=student_user_id,
            notification_type="lesson_assigned",
            title="New lesson assigned",
            message=f"{lesson.title} has been assigned to your class.{due_text}",
            action_url=f"/learning/lessons/{lesson.id}",
            source_key=f"class-lesson:{item.id}:assigned:{assigned_marker}",
        ))
    db.commit()
    db.refresh(item)
    return {"assignment": _assignment_json(item, lesson, version)}


@router.patch("/classes/{class_id}/lessons/{assignment_id}")
def update_class_lesson(
    class_id: UUID,
    assignment_id: UUID,
    request: UpdateClassLessonRequest,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    assignment = db.query(ClassLessonAssignment).filter(
        ClassLessonAssignment.id == assignment_id,
        ClassLessonAssignment.class_id == class_id,
        ClassLessonAssignment.institution_id == actor.institution_id,
        ClassLessonAssignment.is_active.is_(True),
    ).one_or_none()
    if assignment is None:
        raise HTTPException(status_code=404, detail="Active class lesson assignment not found.")
    lesson = db.query(Lesson).filter(
        Lesson.id == assignment.lesson_id,
        Lesson.institution_id == actor.institution_id,
    ).one_or_none()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Assigned lesson not found.")
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.subject == lesson.subject,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You may manage assignments only for subjects you teach in this class.")
    if "due_at" not in request.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide a due_at value; use null to remove the due date.")
    _validate_due_at(request.due_at)
    assignment.due_at = request.due_at
    db.commit()
    db.refresh(assignment)
    version = db.query(LessonVersion).filter(LessonVersion.id == assignment.lesson_version_id).one()
    return {"assignment": _assignment_json(assignment, lesson, version)}


@router.delete("/classes/{class_id}/lessons/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_class_lesson(
    class_id: UUID,
    assignment_id: UUID,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    assignment = db.query(ClassLessonAssignment).filter(
        ClassLessonAssignment.id == assignment_id,
        ClassLessonAssignment.class_id == class_id,
        ClassLessonAssignment.institution_id == actor.institution_id,
        ClassLessonAssignment.is_active.is_(True),
    ).one_or_none()
    if assignment is None:
        raise HTTPException(status_code=404, detail="Active class lesson assignment not found.")
    lesson = db.query(Lesson).filter(
        Lesson.id == assignment.lesson_id,
        Lesson.institution_id == actor.institution_id,
    ).one_or_none()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Assigned lesson not found.")
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.subject == lesson.subject,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You may manage assignments only for subjects you teach in this class.")
    assignment.is_active = False
    db.commit()
    return None


@router.get("/classes/{class_id}/learning-activity")
def class_learning_activity(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db)
    _class_access(db, actor, class_id)
    enrolments = db.query(StudentEnrolment, User, StudentProfile).join(
        User, User.id == StudentEnrolment.student_user_id
    ).outerjoin(
        StudentProfile, StudentProfile.user_id == User.id
    ).filter(
        StudentEnrolment.class_id == class_id,
        StudentEnrolment.status == "active",
        User.is_active.is_(True),
    ).order_by(User.full_name).all()
    assignment_query = db.query(ClassLessonAssignment, Lesson, LessonVersion).join(
        Lesson, Lesson.id == ClassLessonAssignment.lesson_id
    ).join(
        LessonVersion, LessonVersion.id == ClassLessonAssignment.lesson_version_id
    ).filter(
        ClassLessonAssignment.class_id == class_id,
        ClassLessonAssignment.institution_id == actor.institution_id,
        ClassLessonAssignment.is_active.is_(True),
        LessonVersion.status == "published",
    )
    if actor.role == "teacher":
        subjects = [row[0] for row in db.query(TeachingAssignment.subject).filter(
            TeachingAssignment.class_id == class_id,
            TeachingAssignment.teacher_user_id == actor.id,
            TeachingAssignment.is_active.is_(True),
        ).all()]
        if not subjects:
            assignments = []
        else:
            assignment_query = assignment_query.filter(Lesson.subject.in_(subjects))
            assignments = assignment_query.order_by(ClassLessonAssignment.assigned_at.desc()).all()
    else:
        assignments = assignment_query.order_by(ClassLessonAssignment.assigned_at.desc()).all()

    student_rows = []
    for _, user, profile in enrolments:
        progress_rows = []
        if profile is not None and assignments:
            version_ids = [version.id for _, _, version in assignments]
            progress_rows = db.query(LessonProgress).filter(
                LessonProgress.student_id == profile.id,
                LessonProgress.lesson_version_id.in_(version_ids),
            ).all()
        by_version = {str(progress.lesson_version_id): progress for progress in progress_rows}
        completed = sum(1 for progress in progress_rows if progress.status == "completed")
        student_rows.append({
            "student_id": str(user.id),
            "student_name": user.full_name,
            "assigned_lessons": len(assignments),
            "started_lessons": len(progress_rows),
            "completed_lessons": completed,
            "last_activity_at": max(
                (progress.last_activity_at for progress in progress_rows if progress.last_activity_at),
                default=None,
            ).isoformat() if any(progress.last_activity_at for progress in progress_rows) else None,
            "lessons": [{
                "assignment_id": str(item.id),
                "lesson_id": str(lesson.id),
                "title": lesson.title,
                "status": by_version[str(version.id)].status if str(version.id) in by_version else "not_started",
                "last_activity_at": by_version[str(version.id)].last_activity_at.isoformat()
                    if str(version.id) in by_version and by_version[str(version.id)].last_activity_at else None,
            } for item, lesson, version in assignments],
        })
    total_slots = len(enrolments) * len(assignments)
    started_slots = sum(item["started_lessons"] for item in student_rows)
    completed_slots = sum(item["completed_lessons"] for item in student_rows)
    return {
        "class_id": str(class_id),
        "totals": {
            "active_students": len(enrolments),
            "assigned_lessons": len(assignments),
            "started_activities": started_slots,
            "completed_activities": completed_slots,
            "not_started_activities": max(0, total_slots - started_slots),
        },
        "students": student_rows,
    }
