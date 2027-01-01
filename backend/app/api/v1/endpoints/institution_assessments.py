import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User

router = APIRouter()


class AssessmentQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=5, max_length=1000)
    options: list[str] = Field(min_length=2, max_length=5)
    correct_answer: int = Field(ge=0, le=4)
    explanation: str = Field(min_length=2, max_length=1000)

    @field_validator("prompt", "explanation")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question text and explanation cannot be blank.")
        return value

    @field_validator("options")
    @classmethod
    def validate_options(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if len(cleaned) < 2 or any(not item for item in cleaned) or len(set(cleaned)) != len(cleaned):
            raise ValueError("Provide between two and five distinct, non-empty answer options.")
        return cleaned

    @field_validator("correct_answer")
    @classmethod
    def answer_must_match_an_option(cls, value: int, info) -> int:
        options = info.data.get("options", [])
        if value >= len(options):
            raise ValueError("The correct answer must refer to an available option.")
        return value


class CreateInstitutionAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    teaching_assignment_id: UUID
    title: str = Field(min_length=3, max_length=200)
    subject: str = Field(min_length=2, max_length=150)
    instructions: str | None = Field(default=None, max_length=2000)
    questions: list[AssessmentQuestion] = Field(min_length=3, max_length=50)
    opens_at: datetime
    due_at: datetime
    max_attempts: int = Field(default=1, ge=1, le=5)

    @field_validator("title", "subject")
    @classmethod
    def trim_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("instructions")
    @classmethod
    def trim_instructions(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("opens_at", "due_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Assessment dates must include a timezone.")
        return value


class SubmitInstitutionAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: dict[str, int] = Field(min_length=3, max_length=50)


def _actor(db: Session, roles: tuple[str, ...]) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(401, "Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if actor is None or not actor.is_active or actor.role not in roles or actor.institution_id is None:
        raise HTTPException(403, "Your account is not authorised for this school assessment action.")
    institution = db.query(Institution).filter(
        Institution.id == actor.institution_id, Institution.is_active.is_(True)
    ).one_or_none()
    if institution is None:
        raise HTTPException(403, "Your institution is inactive or unavailable.")
    return actor


def _safe_questions(questions: list[dict], include_key: bool = False) -> list[dict]:
    result = []
    for question in questions:
        item = {
            "id": question["id"],
            "prompt": question["prompt"],
            "options": question["options"],
        }
        if include_key:
            item["correct_answer"] = question["correct_answer"]
            item["explanation"] = question["explanation"]
        result.append(item)
    return result


@router.get("/teacher")
def list_teacher_assessments(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    rows = db.execute(text("""
      SELECT a.id,a.class_id,c.name AS class_name,a.teaching_assignment_id,
             a.title,a.subject,a.instructions,a.questions,a.opens_at,a.due_at,
             a.max_attempts,a.status,a.published_at,a.created_at
      FROM public.institution_assessments a
      JOIN public.institution_classes c ON c.id=a.class_id
      WHERE a.institution_id=:school
        AND (:is_admin OR EXISTS (
          SELECT 1 FROM public.teaching_assignments ta
          WHERE ta.id=a.teaching_assignment_id AND ta.teacher_user_id=:actor
            AND ta.is_active=true
        ))
      ORDER BY a.created_at DESC LIMIT 200
    """), {"school": actor.institution_id, "is_admin": actor.role == "institution_admin",
            "actor": actor.id}).mappings().all()
    return {"assessments": [{
        "id": str(row["id"]), "class_id": str(row["class_id"]),
        "class_name": row["class_name"], "teaching_assignment_id": str(row["teaching_assignment_id"]),
        "title": row["title"], "subject": row["subject"], "instructions": row["instructions"],
        "questions": _safe_questions(row["questions"], include_key=True),
        "opens_at": row["opens_at"].isoformat(), "due_at": row["due_at"].isoformat(),
        "max_attempts": row["max_attempts"], "status": row["status"],
        "published_at": row["published_at"].isoformat() if row["published_at"] else None,
        "created_at": row["created_at"].isoformat(),
    } for row in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_assessment(body: CreateInstitutionAssessment, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    now = datetime.now(timezone.utc)
    if body.due_at <= body.opens_at or body.due_at <= now:
        raise HTTPException(422, "The due date must be after the opening date and in the future.")
    assignment = db.execute(text("""
      SELECT ta.id,ta.class_id,ta.subject,ta.teacher_user_id
      FROM public.teaching_assignments ta
      JOIN public.institution_classes c ON c.id=ta.class_id
      WHERE ta.id=:assignment AND ta.institution_id=:school
        AND ta.class_id=:class_id AND ta.is_active=true AND c.is_active=true
        AND lower(ta.subject)=lower(:subject)
        AND (:is_admin OR ta.teacher_user_id=:actor)
    """), {"assignment": body.teaching_assignment_id, "school": actor.institution_id,
            "class_id": body.class_id, "subject": body.subject,
            "is_admin": actor.role == "institution_admin", "actor": actor.id}).mappings().first()
    if assignment is None:
        raise HTTPException(404, "No active teaching assignment for this subject and class was found.")
    questions = []
    for question in body.questions:
        if question.correct_answer >= len(question.options):
            raise HTTPException(422, "A question's correct answer must match one of its options.")
        questions.append({
            "id": str(uuid4()), "prompt": question.prompt, "options": question.options,
            "correct_answer": question.correct_answer, "explanation": question.explanation,
        })
    row = db.execute(text("""
      INSERT INTO public.institution_assessments
        (institution_id,class_id,teaching_assignment_id,created_by_user_id,title,subject,
         instructions,questions,opens_at,due_at,max_attempts,status)
      VALUES (:school,:class_id,:assignment,:actor,:title,:subject,:instructions,
        CAST(:questions AS jsonb),:opens_at,:due_at,:max_attempts,'draft')
      RETURNING id,created_at
    """), {"school": actor.institution_id, "class_id": body.class_id,
            "assignment": body.teaching_assignment_id, "actor": actor.id,
            "title": body.title, "subject": body.subject, "instructions": body.instructions,
            "questions": json.dumps(questions), "opens_at": body.opens_at,
            "due_at": body.due_at, "max_attempts": body.max_attempts}).mappings().one()
    db.commit()
    return {"assessment": {"id": str(row["id"]), "title": body.title,
        "subject": body.subject, "status": "draft", "created_at": row["created_at"].isoformat()}}


@router.post("/{assessment_id}/publish")
def publish_assessment(assessment_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    row = db.execute(text("""
      SELECT a.id,a.status,a.opens_at,a.due_at,a.teaching_assignment_id
      FROM public.institution_assessments a
      WHERE a.id=:id AND a.institution_id=:school FOR UPDATE
    """), {"id": assessment_id, "school": actor.institution_id}).mappings().first()
    if row is None:
        raise HTTPException(404, "Assessment not found.")
    if row["status"] != "draft":
        raise HTTPException(409, "Only draft assessments can be published.")
    if actor.role == "teacher":
        allowed = db.execute(text("""
          SELECT 1 FROM public.teaching_assignments
          WHERE id=:assignment AND teacher_user_id=:actor AND institution_id=:school AND is_active=true
        """), {"assignment": row["teaching_assignment_id"], "actor": actor.id,
                "school": actor.institution_id}).first()
        if not allowed:
            raise HTTPException(403, "You are no longer assigned to this class and subject.")
    if row["due_at"] <= datetime.now(timezone.utc):
        raise HTTPException(422, "The assessment due date has passed.")
    db.execute(text("""
      UPDATE public.institution_assessments
      SET status='published',published_at=now(),updated_at=now()
      WHERE id=:id AND institution_id=:school
    """), {"id": assessment_id, "school": actor.institution_id})
    db.commit()
    return {"published": True, "assessment_id": str(assessment_id)}


@router.get("/student")
def list_student_assessments(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("student",))
    rows = db.execute(text("""
      SELECT a.id,a.title,a.subject,a.instructions,a.questions,a.opens_at,a.due_at,
             a.max_attempts,a.status,c.name AS class_name,
             count(at.id)::integer AS attempts_used,
             coalesce(max(at.score),NULL) AS best_score
      FROM public.institution_assessments a
      JOIN public.institution_classes c ON c.id=a.class_id
      JOIN public.student_enrolments se ON se.class_id=a.class_id
        AND se.institution_id=a.institution_id AND se.student_user_id=:actor
        AND se.status='active'
      LEFT JOIN public.institution_assessment_attempts at
        ON at.assessment_id=a.id AND at.student_user_id=:actor
      WHERE a.institution_id=:school AND a.status IN ('published','closed')
      GROUP BY a.id,c.name
      ORDER BY a.due_at ASC LIMIT 200
    """), {"school": actor.institution_id, "actor": actor.id}).mappings().all()
    return {"assessments": [{
        "id": str(row["id"]), "title": row["title"], "subject": row["subject"],
        "instructions": row["instructions"], "questions": _safe_questions(row["questions"]),
        "opens_at": row["opens_at"].isoformat(), "due_at": row["due_at"].isoformat(),
        "max_attempts": row["max_attempts"], "status": row["status"],
        "class_name": row["class_name"], "attempts_used": row["attempts_used"],
        "best_score": float(row["best_score"]) if row["best_score"] is not None else None,
        "can_attempt": row["status"] == "published" and row["attempts_used"] < row["max_attempts"]
            and row["opens_at"] <= datetime.now(timezone.utc) and row["due_at"] > datetime.now(timezone.utc),
    } for row in rows]}


@router.post("/{assessment_id}/submit")
def submit_assessment(assessment_id: UUID, body: SubmitInstitutionAssessment,
                      db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("student",))
    assessment = db.execute(text("""
      SELECT a.id,a.class_id,a.questions,a.max_attempts,a.opens_at,a.due_at,a.status
      FROM public.institution_assessments a
      JOIN public.student_enrolments se ON se.class_id=a.class_id
        AND se.institution_id=a.institution_id AND se.student_user_id=:actor
        AND se.status='active'
      WHERE a.id=:id AND a.institution_id=:school
      FOR UPDATE OF a
    """), {"id": assessment_id, "school": actor.institution_id, "actor": actor.id}).mappings().first()
    if assessment is None:
        raise HTTPException(404, "Assessment not found for your active class enrolment.")
    now = datetime.now(timezone.utc)
    if assessment["status"] != "published" or assessment["opens_at"] > now or assessment["due_at"] <= now:
        raise HTTPException(409, "This assessment is not currently open for submissions.")
    previous = db.execute(text("""
      SELECT count(*)::integer FROM public.institution_assessment_attempts
      WHERE assessment_id=:assessment AND student_user_id=:actor
    """), {"assessment": assessment_id, "actor": actor.id}).scalar_one()
    if previous >= assessment["max_attempts"]:
        raise HTTPException(409, "You have used all available attempts.")
    questions = assessment["questions"]
    expected_ids = {item["id"] for item in questions}
    if set(body.answers) != expected_ids:
        raise HTTPException(422, "Submit exactly one answer for every question.")
    correct_count = 0
    answer_key = {}
    for question in questions:
        answer = body.answers[question["id"]]
        if answer < 0 or answer >= len(question["options"]):
            raise HTTPException(422, "An answer does not match an available option.")
        answer_key[question["id"]] = answer
        if answer == question["correct_answer"]:
            correct_count += 1
    total = len(questions)
    score = round(correct_count / total * 100, 2)
    row = db.execute(text("""
      INSERT INTO public.institution_assessment_attempts
        (assessment_id,institution_id,class_id,student_user_id,attempt_number,
         answers,score,correct_count,total_questions)
      VALUES (:assessment,:school,:class_id,:actor,:attempt,
        CAST(:answers AS jsonb),:score,:correct,:total)
      RETURNING id,submitted_at
    """), {"assessment": assessment_id, "school": actor.institution_id,
            "class_id": assessment["class_id"], "actor": actor.id,
            "attempt": previous + 1, "answers": json.dumps(answer_key),
            "score": score, "correct": correct_count, "total": total}).mappings().one()
    db.commit()
    return {"attempt": {"id": str(row["id"]), "score": score,
        "correct_count": correct_count, "total_questions": total,
        "attempt_number": previous + 1, "submitted_at": row["submitted_at"].isoformat()}}


@router.get("/{assessment_id}/results")
def assessment_results(assessment_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    rows = db.execute(text("""
      SELECT at.id,at.student_user_id,u.full_name,at.attempt_number,at.score,
             at.correct_count,at.total_questions,at.submitted_at
      FROM public.institution_assessment_attempts at
      JOIN public.institution_assessments a ON a.id=at.assessment_id
      JOIN public.users u ON u.id=at.student_user_id
      WHERE a.id=:assessment AND a.institution_id=:school
        AND (:is_admin OR EXISTS (
          SELECT 1 FROM public.teaching_assignments ta
          WHERE ta.id=a.teaching_assignment_id AND ta.teacher_user_id=:actor AND ta.is_active=true
        ))
      ORDER BY u.full_name,at.attempt_number
    """), {"assessment": assessment_id, "school": actor.institution_id,
            "is_admin": actor.role == "institution_admin", "actor": actor.id}).mappings().all()
    return {"results": [{
        "attempt_id": str(row["id"]), "student_user_id": str(row["student_user_id"]),
        "student_name": row["full_name"], "attempt_number": row["attempt_number"],
        "score": float(row["score"]), "correct_count": row["correct_count"],
        "total_questions": row["total_questions"], "submitted_at": row["submitted_at"].isoformat(),
    } for row in rows]}


def _gradebook_entry(row) -> dict:
    return {
        "assessment_id": str(row["assessment_id"]),
        "assessment_title": row["assessment_title"],
        "subject": row["subject"],
        "due_at": row["due_at"].isoformat(),
        "class_id": str(row["class_id"]),
        "class_name": row["class_name"],
        "student_user_id": str(row["student_user_id"]),
        "student_name": row["student_name"],
        "attempts_count": row["attempts_count"],
        "best_score": float(row["best_score"]) if row["best_score"] is not None else None,
        "latest_submitted_at": row["latest_submitted_at"].isoformat()
            if row["latest_submitted_at"] else None,
    }


@router.get("/gradebook")
def institution_gradebook(
    class_id: UUID | None = None,
    subject: str | None = None,
    db: Session = Depends(get_authenticated_db),
):
    """Return assessment-level learner results for authorised school staff."""
    actor = _actor(db, ("institution_admin", "teacher"))
    clean_subject = (subject or "").strip()
    if len(clean_subject) > 150:
        raise HTTPException(422, "Subject filter is too long.")
    rows = db.execute(text("""
      SELECT a.id AS assessment_id, a.title AS assessment_title, a.subject,
             a.due_at, c.id AS class_id, c.name AS class_name,
             u.id AS student_user_id, u.full_name AS student_name,
             count(at.id)::integer AS attempts_count,
             max(at.score) AS best_score,
             max(at.submitted_at) AS latest_submitted_at
      FROM public.institution_assessments a
      JOIN public.institution_classes c
        ON c.id=a.class_id AND c.institution_id=a.institution_id
      JOIN public.student_enrolments se
        ON se.class_id=a.class_id AND se.institution_id=a.institution_id
       AND se.status='active'
      JOIN public.users u
        ON u.id=se.student_user_id AND u.institution_id=a.institution_id
       AND u.role='student' AND u.is_active=true
      LEFT JOIN public.institution_assessment_attempts at
        ON at.assessment_id=a.id AND at.student_user_id=u.id
       AND at.institution_id=a.institution_id AND at.class_id=a.class_id
      WHERE a.institution_id=:school
        AND a.status IN ('published','closed')
        AND (CAST(:class_id AS uuid) IS NULL OR c.id=CAST(:class_id AS uuid))
        AND (:subject='' OR lower(a.subject)=lower(:subject))
        AND (:is_admin OR EXISTS (
          SELECT 1 FROM public.teaching_assignments ta
          WHERE ta.id=a.teaching_assignment_id AND ta.institution_id=:school
            AND ta.teacher_user_id=:actor AND ta.is_active=true
        ))
      GROUP BY a.id,a.title,a.subject,a.due_at,c.id,c.name,u.id,u.full_name
      ORDER BY c.name,a.subject,a.due_at DESC,u.full_name
      LIMIT 10000
    """), {
        "school": actor.institution_id,
        "class_id": class_id,
        "subject": clean_subject,
        "is_admin": actor.role == "institution_admin",
        "actor": actor.id,
    }).mappings().all()
    return {
        "rows": [_gradebook_entry(row) for row in rows],
        "truncated": len(rows) == 10000,
    }
