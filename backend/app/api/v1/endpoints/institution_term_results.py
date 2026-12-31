"""Official term results and auditable student promotion for school rosters."""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.institution_academics import _actor
from app.core.security import get_authenticated_db

router = APIRouter()


class ResultEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    school_student_id: UUID
    subject: str = Field(min_length=2, max_length=150)
    score: Decimal = Field(ge=0, max_digits=7, decimal_places=2)
    max_score: Decimal = Field(gt=0, max_digits=7, decimal_places=2)
    teacher_remark: str | None = Field(default=None, max_length=1000)

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, value: str) -> str:
        if not value:
            raise ValueError("Subject cannot be blank.")
        return value


class SaveResults(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    academic_session_id: UUID
    term: str = Field(min_length=2, max_length=80)
    results: list[ResultEntry] = Field(min_length=1, max_length=500)

    @field_validator("term")
    @classmethod
    def clean_term(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Term cannot be blank.")
        return value

    @field_validator("results")
    @classmethod
    def validate_scores(cls, rows: list[ResultEntry]) -> list[ResultEntry]:
        keys = [(row.school_student_id, row.subject.casefold()) for row in rows]
        if len(keys) != len(set(keys)):
            raise ValueError("A student may appear only once per subject in a submission.")
        for row in rows:
            if row.score > row.max_score:
                raise ValueError("A score cannot exceed its maximum score.")
        return rows


class PublishResults(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    academic_session_id: UUID
    term: str = Field(min_length=2, max_length=80)


class PromoteStudents(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_ids: list[UUID] = Field(min_length=1, max_length=500)
    to_class_id: UUID
    to_session_id: UUID
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Give a clear promotion reason.")
        return value

    @field_validator("student_ids")
    @classmethod
    def unique_students(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("A student can only be promoted once per request.")
        return value


def _class_and_session(db: Session, actor, class_id: UUID, session_id: UUID):
    row = db.execute(text("""
      SELECT c.id,c.academic_session_id FROM public.institution_classes c
      JOIN public.academic_sessions s ON s.id=c.academic_session_id
        AND s.institution_id=c.institution_id
      WHERE c.id=:class_id AND c.institution_id=:school
        AND c.academic_session_id=:session_id AND c.is_active=true AND s.is_active=true
    """), {"class_id": class_id, "school": actor.institution_id, "session_id": session_id}).first()
    if row is None:
        raise HTTPException(404, "Class and academic session were not found in your school.")
    return row


@router.post("/results/draft")
def save_term_results(body: SaveResults, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    _class_and_session(db, actor, body.class_id, body.academic_session_id)
    if actor.role == "teacher":
        assigned = db.execute(text("""
          SELECT 1 FROM public.teaching_assignments
          WHERE institution_id=:school AND class_id=:class_id
            AND teacher_user_id=:actor AND is_active=true
            AND lower(subject)=ANY(:subjects)
          LIMIT 1
        """), {"school": actor.institution_id, "class_id": body.class_id, "actor": actor.id,
                "subjects": [item.subject.lower() for item in body.results]}).first()
        if assigned is None:
            raise HTTPException(403, "You are not assigned to a subject in this class.")
    student_ids = [str(item.school_student_id) for item in body.results]
    rows = db.execute(text("""
      SELECT id FROM public.school_students
      WHERE institution_id=:school AND class_id=:class_id AND status='active'
        AND id=ANY(CAST(:students AS uuid[]))
      FOR UPDATE
    """), {"school": actor.institution_id, "class_id": body.class_id, "students": student_ids}).all()
    if len(rows) != len(student_ids):
        raise HTTPException(422, "Every student must be an active member of this class in your school.")
    saved = 0
    try:
        for item in body.results:
            if actor.role == "teacher":
                allowed = db.execute(text("""
                  SELECT 1 FROM public.teaching_assignments
                  WHERE institution_id=:school AND class_id=:class_id
                    AND teacher_user_id=:actor AND is_active=true
                    AND lower(subject)=lower(:subject)
                """), {"school": actor.institution_id, "class_id": body.class_id,
                        "actor": actor.id, "subject": item.subject}).first()
                if allowed is None:
                    raise HTTPException(403, "You are not assigned to every submitted subject.")
            db.execute(text("""
              INSERT INTO public.institution_term_results
                (institution_id,school_student_id,class_id,academic_session_id,term,subject,
                 score,max_score,teacher_remark,status,entered_by_user_id)
              VALUES (:school,:student,:class_id,:session_id,:term,:subject,
                      :score,:max_score,:remark,'draft',:actor)
              ON CONFLICT (institution_id,school_student_id,academic_session_id,term,subject)
              DO UPDATE SET score=EXCLUDED.score,max_score=EXCLUDED.max_score,
                teacher_remark=EXCLUDED.teacher_remark,updated_at=now()
              WHERE institution_term_results.status='draft'
              RETURNING id
            """), {"school": actor.institution_id, "student": item.school_student_id,
                    "class_id": body.class_id, "session_id": body.academic_session_id,
                    "term": body.term, "subject": item.subject, "score": item.score,
                    "max_score": item.max_score, "remark": item.teacher_remark, "actor": actor.id})
            saved += 1
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A published result cannot be changed. Contact the school administrator.")
    except Exception:
        db.rollback()
        raise
    return {"saved": saved, "status": "draft"}


@router.get("/results")
def list_term_results(
    class_id: UUID,
    academic_session_id: UUID,
    term: str = Query(min_length=2, max_length=80),
    subject: str | None = Query(default=None, max_length=150),
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin", "teacher"))
    _class_and_session(db, actor, class_id, academic_session_id)
    query = """
      SELECT r.id,r.school_student_id,s.admission_number,s.full_name,r.subject,
        r.score,r.max_score,r.teacher_remark,r.status,r.published_at
      FROM public.institution_term_results r
      JOIN public.school_students s ON s.id=r.school_student_id
      WHERE r.institution_id=:school AND r.class_id=:class_id
        AND r.academic_session_id=:session_id AND r.term=:term
    """
    params = {"school": actor.institution_id, "class_id": class_id,
              "session_id": academic_session_id, "term": term}
    if subject:
        query += " AND lower(r.subject)=lower(:subject)"
        params["subject"] = subject
    query += " ORDER BY s.full_name,r.subject LIMIT 5000"
    rows = db.execute(text(query), params).mappings().all()
    if actor.role == "teacher":
        rows = [row for row in rows if db.execute(text("""
          SELECT 1 FROM public.teaching_assignments
          WHERE institution_id=:school AND class_id=:class_id
            AND teacher_user_id=:actor AND is_active=true AND lower(subject)=lower(:subject)
        """), {"school": actor.institution_id, "class_id": class_id,
                "actor": actor.id, "subject": row["subject"]}).first()]
    return {"results": [{**dict(row), "score": float(row["score"]),
                         "max_score": float(row["max_score"])} for row in rows]}


@router.post("/results/publish")
def publish_term_results(body: PublishResults, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    _class_and_session(db, actor, body.class_id, body.academic_session_id)
    result = db.execute(text("""
      UPDATE public.institution_term_results
      SET status='published',published_by_user_id=:actor,published_at=now(),updated_at=now()
      WHERE institution_id=:school AND class_id=:class_id
        AND academic_session_id=:session_id AND term=:term AND status='draft'
      RETURNING id
    """), {"actor": actor.id, "school": actor.institution_id, "class_id": body.class_id,
            "session_id": body.academic_session_id, "term": body.term}).all()
    db.commit()
    return {"published": len(result), "status": "published"}


@router.post("/promotion")
def promote_students(body: PromoteStudents, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    target = _class_and_session(db, actor, body.to_class_id, body.to_session_id)
    students = db.execute(text("""
      SELECT id,class_id FROM public.school_students
      WHERE institution_id=:school AND status='active' AND id=ANY(CAST(:ids AS uuid[]))
      FOR UPDATE
    """), {"school": actor.institution_id, "ids": [str(item) for item in body.student_ids]}).all()
    if len(students) != len(body.student_ids):
        raise HTTPException(422, "Every selected student must be active and belong to your school.")
    for student in students:
        source_session = None
        if student.class_id:
            source_session = db.execute(text("""
              SELECT academic_session_id FROM public.institution_classes
              WHERE id=:class_id AND institution_id=:school
            """), {"class_id": student.class_id, "school": actor.institution_id}).scalar()
        db.execute(text("""
          INSERT INTO public.school_student_class_history
            (institution_id,school_student_id,from_class_id,to_class_id,from_session_id,
             to_session_id,reason,promoted_by_user_id)
          VALUES (:school,:student,:from_class,:to_class,:from_session,:to_session,:reason,:actor)
        """), {"school": actor.institution_id, "student": student.id, "from_class": student.class_id,
                "to_class": body.to_class_id, "from_session": source_session,
                "to_session": body.to_session_id, "reason": body.reason, "actor": actor.id})
        db.execute(text("""
          UPDATE public.school_students SET class_id=:class_id,updated_at=now()
          WHERE id=:student AND institution_id=:school
        """), {"class_id": body.to_class_id, "student": student.id, "school": actor.institution_id})
    db.commit()
    return {"promoted": len(students), "class_id": str(body.to_class_id),
            "academic_session_id": str(target.academic_session_id)}


@router.get("/promotion/history")
def promotion_history(
    student_id: UUID | None = None,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("institution_admin",))
    rows = db.execute(text("""
      SELECT h.id,h.school_student_id,s.admission_number,s.full_name,
        fc.name AS from_class,tc.name AS to_class,fs.name AS from_session,
        ts.name AS to_session,h.reason,h.promoted_at,u.full_name AS promoted_by
      FROM public.school_student_class_history h
      JOIN public.school_students s ON s.id=h.school_student_id
      LEFT JOIN public.institution_classes fc ON fc.id=h.from_class_id
      JOIN public.institution_classes tc ON tc.id=h.to_class_id
      LEFT JOIN public.academic_sessions fs ON fs.id=h.from_session_id
      JOIN public.academic_sessions ts ON ts.id=h.to_session_id
      JOIN public.users u ON u.id=h.promoted_by_user_id
      WHERE h.institution_id=:school
        AND (CAST(:student AS uuid) IS NULL OR h.school_student_id=CAST(:student AS uuid))
      ORDER BY h.promoted_at DESC LIMIT 1000
    """), {"school": actor.institution_id, "student": student_id}).mappings().all()
    return {"history": [dict(row) for row in rows]}
