from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User
from app.models.institution_academics import (
    AcademicSession,
    InstitutionClass,
    StudentEnrolment,
    StudentEnrolmentEvent,
    TeachingAssignment,
)

router = APIRouter()


class AcademicSessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    starts_on: date
    ends_on: date
    is_current: bool = False

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Session name cannot be blank.")
        return value

    @field_validator("ends_on")
    @classmethod
    def valid_dates(cls, value: date, info):
        start = info.data.get("starts_on")
        if start and value <= start:
            raise ValueError("The end date must be after the start date.")
        return value


class ClassCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    academic_session_id: UUID
    name: str = Field(min_length=1, max_length=120)
    grade_level: str = Field(min_length=1, max_length=80)
    section: str | None = Field(default=None, max_length=80)
    capacity: int | None = Field(default=None, gt=0)

    @field_validator("name", "grade_level", "section")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Text fields cannot be blank.")
        return value


class EnrolStudentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_user_id: UUID


class TeachingAssignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    teacher_user_id: UUID
    subject: str = Field(min_length=2, max_length=150)

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Subject cannot be blank.")
        return value


def _actor(db: Session, roles: tuple[str, ...]) -> User:
    try:
        auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if actor is None or not actor.is_active or actor.role not in roles:
        raise HTTPException(status_code=403, detail="Your account is not authorised for this action.")
    if actor.institution_id is None:
        raise HTTPException(status_code=403, detail="Your account is not linked to an institution.")
    institution = db.query(Institution).filter(Institution.id == actor.institution_id).one_or_none()
    if institution is None or not institution.is_active:
        raise HTTPException(status_code=403, detail="Your institution is inactive or unavailable.")
    return actor


def _session_json(item: AcademicSession) -> dict:
    return {
        "id": str(item.id), "name": item.name,
        "starts_on": item.starts_on.isoformat(), "ends_on": item.ends_on.isoformat(),
        "is_current": item.is_current, "is_active": item.is_active,
    }


def _class_json(item: InstitutionClass, enrolment_count: int | None = None) -> dict:
    result = {
        "id": str(item.id), "academic_session_id": str(item.academic_session_id),
        "name": item.name, "grade_level": item.grade_level, "section": item.section,
        "capacity": item.capacity, "is_active": item.is_active,
    }
    if enrolment_count is not None:
        result["active_student_count"] = enrolment_count
    return result


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher", "student"))
    items = db.query(AcademicSession).filter(
        AcademicSession.institution_id == actor.institution_id,
        AcademicSession.is_active.is_(True),
    ).order_by(AcademicSession.starts_on.desc()).all()
    return {"sessions": [_session_json(item) for item in items]}


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(request: AcademicSessionCreate, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    if request.ends_on <= request.starts_on:
        raise HTTPException(status_code=422, detail="The end date must be after the start date.")
    if request.is_current:
        db.query(AcademicSession).filter(
            AcademicSession.institution_id == actor.institution_id,
            AcademicSession.is_current.is_(True),
        ).update({"is_current": False}, synchronize_session=False)
    item = AcademicSession(
        institution_id=actor.institution_id, name=request.name,
        starts_on=request.starts_on, ends_on=request.ends_on, is_current=request.is_current,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"session": _session_json(item)}


@router.get("/classes")
def list_classes(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher", "student"))
    query = db.query(InstitutionClass).filter(
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    )
    if actor.role == "teacher":
        query = query.filter(InstitutionClass.id.in_(
            db.query(TeachingAssignment.class_id).filter(
                TeachingAssignment.teacher_user_id == actor.id,
                TeachingAssignment.is_active.is_(True),
            )
        ))
    elif actor.role == "student":
        query = query.filter(InstitutionClass.id.in_(
            db.query(StudentEnrolment.class_id).filter(
                StudentEnrolment.student_user_id == actor.id,
                StudentEnrolment.status == "active",
            )
        ))
    items = query.order_by(InstitutionClass.grade_level, InstitutionClass.name).all()
    return {"classes": [_class_json(item) for item in items]}


@router.post("/classes", status_code=status.HTTP_201_CREATED)
def create_class(request: ClassCreate, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    session = db.query(AcademicSession).filter(
        AcademicSession.id == request.academic_session_id,
        AcademicSession.institution_id == actor.institution_id,
        AcademicSession.is_active.is_(True),
    ).one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Academic session not found in your institution.")
    item = InstitutionClass(
        institution_id=actor.institution_id,
        academic_session_id=session.id,
        name=request.name, grade_level=request.grade_level,
        section=request.section, capacity=request.capacity,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"class": _class_json(item, 0)}


@router.get("/members")
def list_institution_members(role: str = "student", db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    if role not in ("student", "teacher"):
        raise HTTPException(status_code=422, detail="Role must be student or teacher.")
    members = db.query(User).filter(
        User.institution_id == actor.institution_id,
        User.role == role,
        User.is_active.is_(True),
    ).order_by(User.full_name).all()
    return {"members": [
        {"id": str(member.id), "full_name": member.full_name, "email": member.email, "role": member.role}
        for member in members
    ]}



@router.get("/classes/{class_id}/assignments")
def list_class_assignments(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    class_item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
    ).one_or_none()
    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    query = db.query(TeachingAssignment, User).join(
        User, User.id == TeachingAssignment.teacher_user_id
    ).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.is_active.is_(True),
    )
    if actor.role == "teacher":
        query = query.filter(TeachingAssignment.teacher_user_id == actor.id)
    rows = query.order_by(TeachingAssignment.subject, User.full_name).all()
    return {"assignments": [
        {"id": str(assignment.id), "teacher_user_id": str(teacher.id),
         "teacher_name": teacher.full_name, "subject": assignment.subject}
        for assignment, teacher in rows
    ]}


@router.get("/classes/{class_id}/enrolments")
def list_enrolments(class_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    class_item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
    ).one_or_none()
    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    if actor.role == "teacher" and db.query(TeachingAssignment.id).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == actor.id,
        TeachingAssignment.is_active.is_(True),
    ).first() is None:
        raise HTTPException(status_code=403, detail="You are not assigned to this class.")
    rows = db.query(StudentEnrolment, User).join(
        User, User.id == StudentEnrolment.student_user_id
    ).filter(
        StudentEnrolment.class_id == class_id,
        StudentEnrolment.status == "active",
    ).order_by(User.full_name).all()
    return {"students": [
        {"enrolment_id": str(enrolment.id), "user_id": str(user.id),
         "full_name": user.full_name, "email": user.email}
        for enrolment, user in rows
    ]}


@router.post("/classes/{class_id}/enrolments", status_code=status.HTTP_201_CREATED)
def enrol_student(class_id: UUID, request: EnrolStudentRequest, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    class_item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    ).with_for_update().one_or_none()
    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    student = db.query(User).filter(
        User.id == request.student_user_id,
        User.institution_id == actor.institution_id,
        User.role == "student",
        User.is_active.is_(True),
    ).one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="An active student account in your institution was not found.")
    existing = db.query(StudentEnrolment).filter(
        StudentEnrolment.student_user_id == student.id,
        StudentEnrolment.status == "active",
    ).with_for_update().one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="This student already has an active class enrolment.")
    count = db.query(StudentEnrolment).filter(
        StudentEnrolment.class_id == class_id,
        StudentEnrolment.status == "active",
    ).count()
    if class_item.capacity is not None and count >= class_item.capacity:
        raise HTTPException(status_code=409, detail="This class has reached its capacity.")
    enrolment = StudentEnrolment(
        institution_id=actor.institution_id, class_id=class_id,
        student_user_id=student.id, status="active",
    )
    db.add(enrolment)
    db.flush()
    db.add(StudentEnrolmentEvent(
        enrolment_id=enrolment.id, actor_user_id=actor.id, event_type="enrolled",
    ))
    db.commit()
    db.refresh(enrolment)
    return {"enrolment": {"id": str(enrolment.id), "class_id": str(class_id), "student_user_id": str(student.id), "status": enrolment.status}}


@router.post("/classes/{class_id}/assignments", status_code=status.HTTP_201_CREATED)
def assign_teacher(class_id: UUID, request: TeachingAssignmentRequest, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    class_item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    ).one_or_none()
    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    teacher = db.query(User).filter(
        User.id == request.teacher_user_id,
        User.institution_id == actor.institution_id,
        User.role == "teacher",
        User.is_active.is_(True),
    ).one_or_none()
    if teacher is None:
        raise HTTPException(status_code=404, detail="An active teacher account in your institution was not found.")
    existing = db.query(TeachingAssignment).filter(
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.teacher_user_id == teacher.id,
        TeachingAssignment.subject == request.subject,
        TeachingAssignment.is_active.is_(True),
    ).one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="This teacher is already assigned to that subject and class.")
    item = TeachingAssignment(
        institution_id=actor.institution_id, class_id=class_id,
        teacher_user_id=teacher.id, subject=request.subject,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"assignment": {"id": str(item.id), "class_id": str(class_id), "teacher_user_id": str(teacher.id), "subject": item.subject, "is_active": item.is_active}}


@router.delete("/classes/{class_id}/assignments/{assignment_id}")
def remove_teacher_assignment(
    class_id: UUID,
    assignment_id: UUID,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin",))
    assignment = db.query(TeachingAssignment).filter(
        TeachingAssignment.id == assignment_id,
        TeachingAssignment.class_id == class_id,
        TeachingAssignment.institution_id == actor.institution_id,
        TeachingAssignment.is_active.is_(True),
    ).with_for_update().one_or_none()
    if assignment is None:
        raise HTTPException(status_code=404, detail="Active teaching assignment not found.")
    assignment.is_active = False
    db.commit()
    return {"assignment_id": str(assignment.id), "is_active": False}


@router.patch("/enrolments/{enrolment_id}/end")
def end_enrolment(enrolment_id: UUID, event_type: str, notes: str | None = None, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    if event_type not in ("transferred", "withdrawn", "completed"):
        raise HTTPException(status_code=422, detail="Use transferred, withdrawn or completed.")
    item = db.query(StudentEnrolment).filter(
        StudentEnrolment.id == enrolment_id,
        StudentEnrolment.institution_id == actor.institution_id,
        StudentEnrolment.status == "active",
    ).with_for_update().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Active enrolment not found.")
    item.status = event_type
    item.ended_at = datetime.now(timezone.utc)
    item.end_reason = (notes or "").strip() or None
    db.add(StudentEnrolmentEvent(
        enrolment_id=item.id, actor_user_id=actor.id,
        event_type=event_type, notes=item.end_reason,
    ))
    db.commit()
    return {"enrolment_id": str(item.id), "status": item.status}
