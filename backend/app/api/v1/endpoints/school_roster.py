"""School-managed student list, school code and KNOVA link requests (institution admins and teachers)."""
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.institution_academics import _actor
from app.core.security import get_authenticated_db
from app.models.institution_academics import InstitutionClass

router = APIRouter()
STUDENT_COLUMNS = "id, admission_number, full_name, class_id, guardian_name, guardian_phone, status, created_at"


class StudentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    admission_number: str = Field(min_length=1, max_length=40)
    full_name: str = Field(min_length=1, max_length=120)
    class_id: UUID | None = None
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_phone: str | None = Field(default=None, max_length=30)


class StudentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    admission_number: str | None = Field(default=None, min_length=1, max_length=40)
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    class_id: UUID | None = None
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_phone: str | None = Field(default=None, max_length=30)
    status: Literal["active", "left"] | None = None


class BulkRow(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    admission_number: str = Field(min_length=1, max_length=40)
    full_name: str = Field(min_length=1, max_length=120)
    class_name: str | None = Field(default=None, max_length=120)
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_phone: str | None = Field(default=None, max_length=30)


class BulkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    students: list[BulkRow] = Field(min_length=1, max_length=500)


class ApproveIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    school_student_id: UUID | None = None
    create_student: bool = False
    class_id: UUID | None = None
    admission_number: str | None = Field(default=None, min_length=1, max_length=40)


def _admin(db: Session):
    return _actor(db, ("institution_admin",))


def _class_for(db: Session, actor, class_id: UUID) -> InstitutionClass:
    item = db.query(InstitutionClass).filter(
        InstitutionClass.id == class_id,
        InstitutionClass.institution_id == actor.institution_id,
        InstitutionClass.is_active.is_(True),
    ).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return item


def _blank_to_none(value: str | None) -> str | None:
    return value or None


# School code

@router.get("/school-code")
def get_school_code(db: Session = Depends(get_authenticated_db)):
    _admin(db)
    code = db.execute(text("SELECT public.sage_my_school_code()")).scalar()
    if code is None:
        raise HTTPException(status_code=404, detail="School code not found.")
    return {"school_code": code}


@router.post("/school-code/rotate")
def rotate_school_code(db: Session = Depends(get_authenticated_db)):
    _admin(db)
    try:
        code = db.execute(text("SELECT public.sage_rotate_school_code()")).scalar()
        db.commit()
    except DBAPIError:
        db.rollback()
        raise HTTPException(status_code=403, detail="You cannot change this school's code.")
    return {"school_code": code}


# Student list

@router.get("/students")
def list_students(
    class_id: UUID | None = None,
    q: str | None = Query(default=None, max_length=80),
    include_left: bool = False,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin", "teacher"))
    like = None
    if q and q.strip():
        like = "%" + re.sub(r"([\\%_])", r"\\\1", q.strip()) + "%"
    rows = db.execute(
        text(
            "SELECT s.id, s.admission_number, s.full_name, s.class_id, c.name AS class_name, s.guardian_name, s.guardian_phone, s.status, "
            "EXISTS (SELECT 1 FROM knova_link_requests r WHERE r.school_student_id = s.id AND r.status = 'active') AS on_knova "
            "FROM school_students s LEFT JOIN institution_classes c ON c.id = s.class_id "
            "WHERE (CAST(:class_id AS uuid) IS NULL OR s.class_id = CAST(:class_id AS uuid)) "
            "AND (CAST(:like AS text) IS NULL OR s.full_name ILIKE CAST(:like AS text) ESCAPE '\\' "
            "OR s.admission_number ILIKE CAST(:like AS text) ESCAPE '\\') "
            "AND (:include_left OR s.status = 'active') ORDER BY s.full_name LIMIT 500"
        ),
        {"class_id": class_id, "like": like, "include_left": include_left},
    ).mappings().all()
    students = [dict(row) for row in rows]
    if actor.role == "teacher":  # guardian details are for school administrators only
        for student in students:
            student["guardian_name"] = student["guardian_phone"] = None
    return {"students": students}


@router.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(request: StudentIn, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    if request.class_id:
        _class_for(db, actor, request.class_id)
    try:
        row = db.execute(
            text(
                "INSERT INTO school_students (institution_id, admission_number, full_name, class_id, guardian_name, guardian_phone) "
                f"VALUES (:institution, :admission, :name, :class_id, :guardian, :phone) RETURNING {STUDENT_COLUMNS}"
            ),
            {"institution": actor.institution_id, "admission": request.admission_number, "name": request.full_name,
             "class_id": request.class_id, "guardian": _blank_to_none(request.guardian_name), "phone": _blank_to_none(request.guardian_phone)},
        ).mappings().one()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A student with that admission number already exists.")
    return {"student": dict(row)}


@router.patch("/students/{student_id}")
def update_student(student_id: UUID, request: StudentUpdate, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    if changes.get("class_id"):
        _class_for(db, actor, changes["class_id"])
    for key in ("guardian_name", "guardian_phone"):
        if key in changes:
            changes[key] = _blank_to_none(changes[key])
    columns = {"admission_number": "admission_number", "full_name": "full_name", "class_id": "class_id",
               "guardian_name": "guardian_name", "guardian_phone": "guardian_phone", "status": "status"}
    assignments = ", ".join(f"{columns[key]} = :{key}" for key in changes)
    try:
        row = db.execute(
            text(f"UPDATE school_students SET {assignments}, updated_at = now() WHERE id = :student_id RETURNING {STUDENT_COLUMNS}"),
            {**changes, "student_id": student_id},
        ).mappings().first()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That admission number is already used by another student.")
    if row is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return {"student": dict(row)}


@router.post("/students/bulk")
def bulk_students(request: BulkIn, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    by_name: dict[str, list[UUID]] = {}
    for item in db.query(InstitutionClass).filter(
        InstitutionClass.institution_id == actor.institution_id, InstitutionClass.is_active.is_(True)
    ):
        by_name.setdefault(item.name.strip().lower(), []).append(item.id)
    created, skipped, errors = 0, 0, []
    for number, row in enumerate(request.students, start=2):  # row 1 of the sheet is the header
        class_id = None
        if row.class_name:
            matches = by_name.get(row.class_name.strip().lower(), [])
            if len(matches) != 1:
                reason = "is not one of your classes" if not matches else "matches more than one class"
                errors.append({"row": number, "message": f"Class '{row.class_name}' {reason}."})
                continue
            class_id = matches[0]
        inserted = db.execute(
            text(
                "INSERT INTO school_students (institution_id, admission_number, full_name, class_id, guardian_name, guardian_phone) "
                "VALUES (:institution, :admission, :name, :class_id, :guardian, :phone) "
                "ON CONFLICT (institution_id, lower(admission_number)) DO NOTHING RETURNING id"
            ),
            {"institution": actor.institution_id, "admission": row.admission_number, "name": row.full_name, "class_id": class_id,
             "guardian": _blank_to_none(row.guardian_name), "phone": _blank_to_none(row.guardian_phone)},
        ).first()
        if inserted is None:
            skipped += 1
        else:
            created += 1
    db.commit()
    return {"created": created, "skipped_existing": skipped, "errors": errors}


# KNOVA link requests

@router.get("/link-requests")
def list_link_requests(
    request_status: Literal["pending_school", "active", "rejected", "revoked"] = Query(default="pending_school", alias="status"),
    db: Session = Depends(get_authenticated_db),
):
    _admin(db)
    rows = db.execute(
        text(
            "SELECT r.link_ref, r.display_name, r.claimed_admission_number, r.requested_class_id, rc.name AS requested_class, "
            "r.status, r.requested_at, r.decided_at, "
            "s.id AS student_id, s.full_name AS student_name, sc.name AS student_class, "
            "m.id AS suggested_id, m.full_name AS suggested_name, mc.name AS suggested_class, "
            "EXISTS (SELECT 1 FROM knova_link_requests x WHERE x.school_student_id = m.id AND x.status = 'active') AS suggested_taken "
            "FROM knova_link_requests r "
            "LEFT JOIN school_students s ON s.id = r.school_student_id "
            "LEFT JOIN institution_classes sc ON sc.id = s.class_id "
            "LEFT JOIN institution_classes rc ON rc.id = r.requested_class_id "
            "LEFT JOIN LATERAL (SELECT candidate.id, candidate.full_name, candidate.class_id "
            "  FROM school_students candidate WHERE candidate.institution_id = r.institution_id "
            "    AND candidate.status = 'active' AND lower(candidate.full_name) = lower(r.display_name) "
            "  ORDER BY (candidate.class_id = r.requested_class_id) DESC, candidate.created_at DESC LIMIT 1) m ON true "
            "LEFT JOIN institution_classes mc ON mc.id = m.class_id "
            "WHERE r.status = :status ORDER BY r.requested_at DESC LIMIT 100"
        ),
        {"status": request_status},
    ).mappings().all()
    return {"requests": [{**row, "link_ref": str(row["link_ref"])} for row in rows]}


@router.post("/link-requests/{link_ref}/approve")
def approve_link_request(link_ref: UUID, request: ApproveIn, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    if (request.school_student_id is None) == (not request.create_student):
        raise HTTPException(status_code=422, detail="Choose an existing student, or create a new one.")
    pending = db.execute(
        text("SELECT display_name, claimed_admission_number, requested_class_id FROM knova_link_requests WHERE link_ref = :ref AND status = 'pending_school'"),
        {"ref": link_ref},
    ).mappings().first()
    if pending is None:
        raise HTTPException(status_code=404, detail="Request not found or already decided.")
    try:
        target_class_id = request.class_id or pending["requested_class_id"]
        if target_class_id is None:
            raise HTTPException(status_code=422, detail="Choose a class for this student.")
        _class_for(db, actor, target_class_id)
        if request.create_student:
            admission_number = request.admission_number or pending["claimed_admission_number"]
            if not admission_number:
                raise HTTPException(status_code=422, detail="Enter the student's admission number in the school registry.")
            student_id = db.execute(
                text("INSERT INTO school_students (institution_id, admission_number, full_name, class_id) "
                     "VALUES (:institution, :admission, :name, :class_id) RETURNING id"),
                {"institution": actor.institution_id, "admission": admission_number,
                 "name": pending["display_name"], "class_id": target_class_id},
            ).scalar_one()
        else:
            student_id = db.execute(
                text("SELECT id FROM school_students WHERE id = :id AND institution_id = :institution AND status = 'active'"),
                {"id": request.school_student_id, "institution": actor.institution_id},
            ).scalar()
            if student_id is None:
                raise HTTPException(status_code=404, detail="Student not found.")
            db.execute(
                text("UPDATE school_students SET class_id = :class_id, updated_at = now() WHERE id = :id"),
                {"class_id": target_class_id, "id": student_id},
            )
        done = db.execute(
            text("UPDATE knova_link_requests SET status = 'active', school_student_id = :student, decided_at = now(), "
                 "decided_by_user_id = :actor WHERE link_ref = :ref AND status = 'pending_school' RETURNING link_ref"),
            {"student": student_id, "actor": actor.id, "ref": link_ref},
        ).first()
        if done is None:
            raise HTTPException(status_code=409, detail="This request was just decided by someone else.")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That student is already linked to a KNOVA account, or the admission number is already used.")
    except HTTPException:
        db.rollback()
        raise
    return {"ok": True}


def _decide(db: Session, link_ref: UUID, new_status: str, allowed_from: tuple[str, ...]):
    actor = _admin(db)
    done = db.execute(
        text("UPDATE knova_link_requests SET status = :new, decided_at = now(), decided_by_user_id = :actor, "
             "revoked_at = CASE WHEN :new = 'revoked' THEN now() ELSE revoked_at END "
             "WHERE link_ref = :ref AND status = ANY(:allowed) RETURNING link_ref"),
        {"new": new_status, "actor": actor.id, "ref": link_ref, "allowed": list(allowed_from)},
    ).first()
    db.commit()
    if done is None:
        raise HTTPException(status_code=404, detail="Request not found or already decided.")
    return {"ok": True}


@router.post("/link-requests/{link_ref}/reject")
def reject_link_request(link_ref: UUID, db: Session = Depends(get_authenticated_db)):
    return _decide(db, link_ref, "rejected", ("pending_school",))


@router.post("/link-requests/{link_ref}/revoke")
def revoke_link(link_ref: UUID, db: Session = Depends(get_authenticated_db)):
    return _decide(db, link_ref, "revoked", ("active",))
