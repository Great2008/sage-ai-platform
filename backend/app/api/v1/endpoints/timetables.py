from datetime import datetime, time, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.institution_academics import _actor
from app.core.security import get_authenticated_db
from app.models.identity import User
from app.models.institution_academics import (
    AcademicSession, AcademicTimetable, InstitutionClass,
    StudentEnrolment, TeachingAssignment, TimetableSlot,
)

router = APIRouter()


class TimetableCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    academic_session_id: UUID
    class_id: UUID
    title: str = Field(default="Class timetable", min_length=2, max_length=160)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Timetable title cannot be blank.")
        return value


class TimetableSlotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    teaching_assignment_id: UUID
    day_of_week: int = Field(ge=1, le=7)
    starts_at: time
    ends_at: time
    room: str | None = Field(default=None, max_length=100)
    lesson_topic: str | None = Field(default=None, max_length=250)

    @model_validator(mode="after")
    def valid_period(self):
        if self.starts_at.tzinfo is not None or self.ends_at.tzinfo is not None:
            raise ValueError("Timetable periods must use local school wall-clock times.")
        if self.ends_at <= self.starts_at:
            raise ValueError("The lesson end time must be after its start time.")
        return self

    @field_validator("room", "lesson_topic")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


def _timetable_json(item: AcademicTimetable, slot_count: int | None = None) -> dict:
    result = {
        "id": str(item.id),
        "institution_id": str(item.institution_id),
        "academic_session_id": str(item.academic_session_id),
        "class_id": str(item.class_id),
        "title": item.title,
        "status": item.status,
        "published_at": item.published_at.isoformat() if item.published_at else None,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }
    if slot_count is not None:
        result["slot_count"] = slot_count
    return result


def _slot_json(slot: TimetableSlot, assignment: TeachingAssignment, teacher_name: str) -> dict:
    return {
        "id": str(slot.id),
        "timetable_id": str(slot.timetable_id),
        "teaching_assignment_id": str(slot.teaching_assignment_id),
        "subject": assignment.subject,
        "teacher_user_id": str(assignment.teacher_user_id),
        "teacher_name": teacher_name,
        "day_of_week": slot.day_of_week,
        "starts_at": slot.starts_at.strftime("%H:%M"),
        "ends_at": slot.ends_at.strftime("%H:%M"),
        "room": slot.room,
        "lesson_topic": slot.lesson_topic,
    }


def _can_view_class(db: Session, actor, class_id: UUID) -> bool:
    if actor.role == "institution_admin":
        return True
    if actor.role == "teacher":
        return db.query(TeachingAssignment.id).filter(
            TeachingAssignment.class_id == class_id,
            TeachingAssignment.teacher_user_id == actor.id,
            TeachingAssignment.is_active.is_(True),
        ).first() is not None
    if actor.role == "student":
        return db.query(StudentEnrolment.id).filter(
            StudentEnrolment.class_id == class_id,
            StudentEnrolment.student_user_id == actor.id,
            StudentEnrolment.status == "active",
        ).first() is not None
    return False


@router.get("/timetables")
def list_timetables(
    academic_session_id: UUID | None = None,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin", "teacher", "student"))
    query = db.query(AcademicTimetable).filter(
        AcademicTimetable.institution_id == actor.institution_id,
        AcademicTimetable.status != "archived",
    )
    if academic_session_id:
        query = query.filter(AcademicTimetable.academic_session_id == academic_session_id)
    if actor.role != "institution_admin":
        query = query.filter(AcademicTimetable.status == "published")
    if actor.role == "teacher":
        class_ids = db.query(TeachingAssignment.class_id).filter(
            TeachingAssignment.teacher_user_id == actor.id,
            TeachingAssignment.is_active.is_(True),
        )
        query = query.filter(AcademicTimetable.class_id.in_(class_ids))
    elif actor.role == "student":
        class_ids = db.query(StudentEnrolment.class_id).filter(
            StudentEnrolment.student_user_id == actor.id,
            StudentEnrolment.status == "active",
        )
        query = query.filter(AcademicTimetable.class_id.in_(class_ids))
    items = query.order_by(AcademicTimetable.academic_session_id, AcademicTimetable.class_id).all()
    return {"timetables": [
        _timetable_json(item, db.query(TimetableSlot.id).filter(
            TimetableSlot.timetable_id == item.id
        ).count())
        for item in items
    ]}


@router.post("/timetables", status_code=status.HTTP_201_CREATED)
def create_timetable(request: TimetableCreate, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    session = db.query(AcademicSession).filter(
        AcademicSession.id == request.academic_session_id,
        AcademicSession.institution_id == actor.institution_id,
        AcademicSession.is_active.is_(True),
    ).one_or_none()
    class_item = db.query(InstitutionClass).filter(
        InstitutionClass.id == request.class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.academic_session_id == request.academic_session_id,
        InstitutionClass.is_active.is_(True),
    ).one_or_none()
    if session is None or class_item is None:
        raise HTTPException(404, "Choose an active class and academic session in your school.")
    item = AcademicTimetable(
        institution_id=actor.institution_id,
        academic_session_id=session.id,
        class_id=class_item.id,
        title=request.title,
        created_by=actor.id,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A timetable already exists for this class and academic session.") from exc
    db.refresh(item)
    return {"timetable": _timetable_json(item, 0)}


@router.get("/timetables/{timetable_id}")
def get_timetable(timetable_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher", "student"))
    item = db.query(AcademicTimetable).filter(
        AcademicTimetable.id == timetable_id,
        AcademicTimetable.institution_id == actor.institution_id,
        AcademicTimetable.status != "archived",
    ).one_or_none()
    if item is None or not _can_view_class(db, actor, item.class_id):
        raise HTTPException(404, "Timetable not found.")
    if actor.role != "institution_admin" and item.status != "published":
        raise HTTPException(404, "Published timetable not found.")
    rows = db.query(TimetableSlot, TeachingAssignment,).join(
        TeachingAssignment, TeachingAssignment.id == TimetableSlot.teaching_assignment_id
    ).filter(TimetableSlot.timetable_id == item.id).order_by(
        TimetableSlot.day_of_week, TimetableSlot.starts_at
    ).all()
    slots = []
    for slot, assignment in rows:
        teacher = db.query(User).filter(User.id == assignment.teacher_user_id).one()
        slots.append(_slot_json(slot, assignment, teacher.full_name))
    return {"timetable": _timetable_json(item, len(slots)), "slots": slots}


@router.post("/timetables/{timetable_id}/slots", status_code=status.HTTP_201_CREATED)
def add_timetable_slot(
    timetable_id: UUID,
    request: TimetableSlotCreate,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin",))
    item = db.query(AcademicTimetable).filter(
        AcademicTimetable.id == timetable_id,
        AcademicTimetable.institution_id == actor.institution_id,
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(404, "Timetable not found.")
    if item.status != "draft":
        raise HTTPException(409, "Only draft timetables can be edited.")
    assignment = db.query(TeachingAssignment).filter(
        TeachingAssignment.id == request.teaching_assignment_id,
        TeachingAssignment.class_id == item.class_id,
        TeachingAssignment.institution_id == actor.institution_id,
        TeachingAssignment.is_active.is_(True),
    ).one_or_none()
    if assignment is None:
        raise HTTPException(404, "The selected teacher and subject are not assigned to this class.")
    if request.ends_at <= request.starts_at:
        raise HTTPException(422, "The lesson end time must be after its start time.")
    slot = TimetableSlot(
        timetable_id=item.id,
        institution_id=item.institution_id,
        academic_session_id=item.academic_session_id,
        class_id=item.class_id,
        teaching_assignment_id=assignment.id,
        day_of_week=request.day_of_week,
        starts_at=request.starts_at,
        ends_at=request.ends_at,
        room=request.room,
        lesson_topic=request.lesson_topic,
    )
    db.add(slot)
    try:
        db.commit()
    except (IntegrityError, DBAPIError) as exc:
        db.rollback()
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        if code == "23505":
            raise HTTPException(409, "Timetable clash: this class, teacher or room already has a lesson during that period.") from exc
        if code == "22023":
            raise HTTPException(422, "The selected teaching assignment is not valid for this timetable.") from exc
        raise
    db.refresh(slot)
    return {"slot": {
        "id": str(slot.id), "day_of_week": slot.day_of_week,
        "starts_at": slot.starts_at.strftime("%H:%M"),
        "ends_at": slot.ends_at.strftime("%H:%M"),
        "room": slot.room, "lesson_topic": slot.lesson_topic,
        "subject": assignment.subject,
    }}


@router.delete("/timetable-slots/{slot_id}")
def remove_timetable_slot(slot_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    slot = db.query(TimetableSlot).filter(
        TimetableSlot.id == slot_id,
        TimetableSlot.institution_id == actor.institution_id,
    ).with_for_update().one_or_none()
    if slot is None:
        raise HTTPException(404, "Timetable slot not found.")
    timetable = db.query(AcademicTimetable).filter(
        AcademicTimetable.id == slot.timetable_id,
        AcademicTimetable.status == "draft",
    ).one_or_none()
    if timetable is None:
        raise HTTPException(409, "Only draft timetables can be edited.")
    db.delete(slot)
    db.commit()
    return {"deleted": True, "slot_id": str(slot_id)}


@router.post("/timetables/{timetable_id}/publish")
def publish_timetable(timetable_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    item = db.query(AcademicTimetable).filter(
        AcademicTimetable.id == timetable_id,
        AcademicTimetable.institution_id == actor.institution_id,
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(404, "Timetable not found.")
    if item.status != "draft":
        raise HTTPException(409, "Only draft timetables can be published.")
    if db.query(TimetableSlot.id).filter(TimetableSlot.timetable_id == item.id).first() is None:
        raise HTTPException(409, "Add at least one lesson before publishing the timetable.")
    item.status = "published"
    item.published_at = datetime.now(timezone.utc)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"timetable": _timetable_json(item)}


@router.post("/timetables/{timetable_id}/archive")
def archive_timetable(timetable_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    item = db.query(AcademicTimetable).filter(
        AcademicTimetable.id == timetable_id,
        AcademicTimetable.institution_id == actor.institution_id,
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(404, "Timetable not found.")
    if item.status == "archived":
        raise HTTPException(409, "This timetable is already archived.")
    item.status = "archived"
    item.published_at = None
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"timetable": _timetable_json(item)}
