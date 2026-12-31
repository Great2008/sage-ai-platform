import json
from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User

router = APIRouter()


class GradeBand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minimum_score: int = Field(ge=0, le=100)
    grade: str = Field(min_length=1, max_length=12)
    remark: str = Field(min_length=1, max_length=120)


class ReportCardConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    school_name: str | None = Field(default=None, max_length=200)
    school_address: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=1000)
    primary_colour: str = Field(default="#4b267d", pattern=r"^#[0-9A-Fa-f]{6}$")
    show_attendance: bool = True
    show_class_position: bool = False
    show_teacher_comment: bool = True
    show_principal_comment: bool = True
    show_behaviour: bool = True
    show_skills: bool = True
    show_next_term_begins: bool = True
    grading_scale: list[GradeBand] = Field(
        default_factory=lambda: [
            GradeBand(minimum_score=80, grade="A", remark="Excellent"),
            GradeBand(minimum_score=70, grade="B", remark="Very good"),
            GradeBand(minimum_score=60, grade="C", remark="Good"),
            GradeBand(minimum_score=50, grade="D", remark="Pass"),
            GradeBand(minimum_score=0, grade="F", remark="Needs improvement"),
        ], min_length=2, max_length=12
    )
    subject_weights: dict[str, float] = Field(default_factory=dict)
    custom_fields: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("grading_scale")
    @classmethod
    def validate_grading_scale(cls, value: list[GradeBand]) -> list[GradeBand]:
        scores = [band.minimum_score for band in value]
        if len(scores) != len(set(scores)) or 0 not in scores:
            raise ValueError("Grade bands must have unique thresholds and include 0.")
        return sorted(value, key=lambda band: band.minimum_score, reverse=True)

    @field_validator("subject_weights")
    @classmethod
    def validate_subject_weights(cls, value: dict[str, float]) -> dict[str, float]:
        cleaned = {key.strip(): weight for key, weight in value.items()}
        if any(not key or not 0 < weight <= 100 for key, weight in cleaned.items()):
            raise ValueError("Subject weights must have non-empty names and values above 0 up to 100.")
        return cleaned

    @field_validator("logo_url")
    @classmethod
    def validate_logo_url(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("https://", "http://")):
            raise ValueError("Logo URL must use HTTP or HTTPS.")
        return value

    @field_validator("custom_fields")
    @classmethod
    def validate_custom_fields(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if any(not item or len(item) > 60 for item in cleaned) or len(set(cleaned)) != len(cleaned):
            raise ValueError("Custom field labels must be unique and non-empty.")
        return cleaned


class SaveReportCardTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    configuration: ReportCardConfiguration

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Template name cannot be blank.")
        return value


class GenerateReportCards(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    academic_session_id: UUID
    term: str = Field(min_length=2, max_length=80)
    term_starts_on: date
    term_ends_on: date

    @field_validator("term_ends_on")
    @classmethod
    def validate_term_dates(cls, value: date, info) -> date:
        start = info.data.get("term_starts_on")
        if start and value < start:
            raise ValueError("Term end date cannot be before its start date.")
        return value

    @field_validator("term")
    @classmethod
    def clean_term(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Term cannot be blank.")
        return value




class ReportCardDraftUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attendance: str | None = Field(default=None, max_length=1000)
    class_position: str | None = Field(default=None, max_length=80)
    teacher_comment: str | None = Field(default=None, max_length=2000)
    principal_comment: str | None = Field(default=None, max_length=2000)
    behaviour: dict[str, str] | None = None
    skills: dict[str, str] | None = None
    custom_fields: dict[str, str] | None = None
    next_term_begins: str | None = Field(default=None, max_length=80)


class WithholdReportCard(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=10, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Give a clear reason of at least 10 characters.")
        return value


def _actor(db: Session, roles: tuple[str, ...]) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(401, "Authenticated identity is unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if actor is None or not actor.is_active or actor.role not in roles or actor.institution_id is None:
        raise HTTPException(403, "Your account is not authorised for school report cards.")
    institution = db.query(Institution).filter(
        Institution.id == actor.institution_id, Institution.is_active.is_(True)
    ).one_or_none()
    if institution is None:
        raise HTTPException(403, "Your institution is inactive or unavailable.")
    return actor


def _template(row) -> dict:
    return {"id": str(row["id"]), "name": row["name"],
            "configuration": row["configuration"], "is_default": row["is_default"],
            "updated_at": row["updated_at"].isoformat()}


@router.get("/template")
def get_report_card_template(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    row = db.execute(text("""
      SELECT id,name,configuration,is_default,updated_at
      FROM public.institution_report_card_templates
      WHERE institution_id=:school AND is_default=true
    """), {"school": actor.institution_id}).mappings().first()
    if row is None:
        return {"template": None}
    return {"template": _template(row)}


@router.put("/template")
def save_report_card_template(body: SaveReportCardTemplate,
                              db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    config = body.configuration.model_dump(mode="json")
    db.execute(text("""
      UPDATE public.institution_report_card_templates
      SET is_default=false,updated_at=now()
      WHERE institution_id=:school AND is_default=true
    """), {"school": actor.institution_id})
    row = db.execute(text("""
      INSERT INTO public.institution_report_card_templates
        (institution_id,name,configuration,is_default,created_by_user_id)
      VALUES (:school,:name,CAST(:configuration AS jsonb),true,:actor)
      ON CONFLICT (institution_id,name) DO UPDATE SET
        configuration=EXCLUDED.configuration,is_default=true,
        created_by_user_id=EXCLUDED.created_by_user_id,updated_at=now()
      RETURNING id,name,configuration,is_default,updated_at
    """), {"school": actor.institution_id, "name": body.name,
            "configuration": json.dumps(config), "actor": actor.id}).mappings().one()
    db.commit()
    return {"template": _template(row)}


def _grade_for(score: float, bands: list[dict]) -> dict:
    for band in sorted(bands, key=lambda item: item["minimum_score"], reverse=True):
        if score >= band["minimum_score"]:
            return {"grade": band["grade"], "remark": band["remark"]}
    return {"grade": "F", "remark": "Needs improvement"}


@router.post("/generate")
def generate_report_cards(body: GenerateReportCards,
                          db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    template = db.execute(text("""
      SELECT id,name,configuration FROM public.institution_report_card_templates
      WHERE institution_id=:school AND is_default=true
    """), {"school": actor.institution_id}).mappings().first()
    if template is None:
        raise HTTPException(409, "Customise and save the school's report card template first.")
    class_row = db.execute(text("""
      SELECT c.id,c.name,c.academic_session_id,s.name AS session_name
      FROM public.institution_classes c
      JOIN public.academic_sessions s ON s.id=c.academic_session_id
        AND s.institution_id=c.institution_id
      WHERE c.id=:class_id AND c.institution_id=:school
        AND c.academic_session_id=:session_id AND c.is_active=true
    """), {"class_id": body.class_id, "school": actor.institution_id,
            "session_id": body.academic_session_id}).mappings().first()
    if class_row is None:
        raise HTTPException(404, "Active class in this academic session was not found.")
    learners = db.execute(text("""
      SELECT u.id AS student_id,u.full_name
      FROM public.student_enrolments se
      JOIN public.users u ON u.id=se.student_user_id
      WHERE se.institution_id=:school AND se.class_id=:class_id
        AND se.status='active' AND u.is_active=true AND u.role='student'
        AND u.institution_id=:school
      ORDER BY u.full_name
    """), {"school": actor.institution_id, "class_id": body.class_id}).mappings().all()
    if not learners:
        raise HTTPException(409, "There are no active enrolled learners in this class.")
    assessments = db.execute(text("""
      SELECT a.id,a.subject,a.title,u.id AS student_id,
             max(at.score) AS best_score,count(at.id)::integer AS attempts
      FROM public.institution_assessments a
      JOIN public.institution_classes c ON c.id=a.class_id AND c.institution_id=a.institution_id
      CROSS JOIN public.users u
      LEFT JOIN public.institution_assessment_attempts at
        ON at.assessment_id=a.id AND at.student_user_id=u.id
      WHERE a.institution_id=:school AND a.class_id=:class_id
        AND c.academic_session_id=:session_id AND a.status IN ('published','closed')
        AND a.due_at::date BETWEEN :term_starts_on AND :term_ends_on
        AND u.institution_id=:school AND u.role='student' AND u.is_active=true
        AND EXISTS (SELECT 1 FROM public.student_enrolments se
          WHERE se.institution_id=:school AND se.class_id=:class_id
            AND se.student_user_id=u.id AND se.status='active')
      GROUP BY a.id,a.subject,a.title,u.id
      ORDER BY a.subject,a.title
    """), {"school": actor.institution_id, "class_id": body.class_id,
            "session_id": body.academic_session_id, "term_starts_on": body.term_starts_on,
            "term_ends_on": body.term_ends_on}).mappings().all()
    by_student: dict[str, dict[str, list[float]]] = {str(item["student_id"]): {} for item in learners}
    for result in assessments:
        if result["best_score"] is not None:
            by_student[str(result["student_id"])].setdefault(result["subject"], []).append(float(result["best_score"]))
    config = template["configuration"]
    bands = config.get("grading_scale", [])
    created = []
    for learner in learners:
        subjects = []
        for subject, scores in sorted(by_student[str(learner["student_id"])].items()):
            average = round(sum(scores) / len(scores), 2)
            grade = _grade_for(average, bands)
            subjects.append({"subject": subject, "average_score": average,
                             "grade": grade["grade"], "remark": grade["remark"],
                             "assessments_count": len(scores)})
        overall = None
        if subjects:
            weights = config.get("subject_weights", {})
            weighted_total = sum(item["average_score"] * float(weights.get(item["subject"], 1))
                                 for item in subjects)
            total_weight = sum(float(weights.get(item["subject"], 1)) for item in subjects)
            overall = round(weighted_total / total_weight, 2) if total_weight > 0 else None
        snapshot = {
            "school_name": config.get("school_name"), "school_address": config.get("school_address"),
            "logo_url": config.get("logo_url"), "primary_colour": config.get("primary_colour", "#4b267d"),
            "learner_name": learner["full_name"], "class_name": class_row["name"],
            "academic_session": class_row["session_name"], "term": body.term,
            "term_starts_on": body.term_starts_on.isoformat(),
            "term_ends_on": body.term_ends_on.isoformat(),
            "subjects": subjects, "overall_average": overall,
            "overall_grade": _grade_for(overall, bands) if overall is not None else None,
            "attendance": None, "class_position": None, "teacher_comment": None,
            "principal_comment": None, "behaviour": {}, "skills": {},
            "custom_fields": {label: "" for label in config.get("custom_fields", [])},
            "display": {key: config.get(key) for key in (
                "show_attendance","show_class_position","show_teacher_comment",
                "show_principal_comment","show_behaviour","show_skills","show_next_term_begins"
            )},
        }
        row = db.execute(text("""
          INSERT INTO public.institution_report_cards
            (institution_id,template_id,academic_session_id,class_id,student_user_id,
             term,student_name,class_name,snapshot,generated_by_user_id)
          VALUES (:school,:template,:session,:class_id,:student,:term,:student_name,
             :class_name,CAST(:snapshot AS jsonb),:actor)
          ON CONFLICT (institution_id,academic_session_id,class_id,student_user_id,term)
          DO UPDATE SET template_id=EXCLUDED.template_id,student_name=EXCLUDED.student_name,
             class_name=EXCLUDED.class_name,snapshot=EXCLUDED.snapshot,
             generated_by_user_id=EXCLUDED.generated_by_user_id,
             generated_at=now(),updated_at=now()
          WHERE public.institution_report_cards.status='draft'
          RETURNING id,status
        """), {"school": actor.institution_id, "template": template["id"],
                "session": body.academic_session_id, "class_id": body.class_id,
                "student": learner["student_id"], "term": body.term,
                "student_name": learner["full_name"], "class_name": class_row["name"],
                "snapshot": json.dumps(snapshot), "actor": actor.id}).mappings().first()
        if row is None:
            raise HTTPException(409, "A report card in this class and term has already been published; published records are immutable.")
        created.append({"id": str(row["id"]), "student_name": learner["full_name"], "status": row["status"]})
    db.commit()
    return {"report_cards": created, "count": len(created)}


@router.get("/class")
def list_class_report_cards(class_id: UUID, academic_session_id: UUID, term: str,
                            db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    rows = db.execute(text("""
      SELECT rc.id,rc.student_user_id,rc.student_name,rc.class_name,rc.term,
             rc.status,rc.generated_at,rc.published_at,rc.snapshot,
             rc.withheld_reason,rc.withheld_at,
             (SELECT COALESCE(jsonb_agg(jsonb_build_object(
                'action',event.action,'reason',event.reason,
                'created_at',event.created_at,'actor_user_id',event.actor_user_id,
                'actor_name',actor.full_name
              ) ORDER BY event.created_at DESC),'[]'::jsonb)
              FROM public.institution_report_card_withholding_events event
              LEFT JOIN public.users actor ON actor.id=event.actor_user_id
              WHERE event.report_card_id=rc.id
                AND event.institution_id=rc.institution_id) AS withholding_history
      FROM public.institution_report_cards rc
      WHERE rc.institution_id=:school AND rc.class_id=:class_id
        AND rc.academic_session_id=:session_id AND rc.term=:term
      ORDER BY rc.student_name LIMIT 500
    """), {"school": actor.institution_id, "class_id": class_id,
            "session_id": academic_session_id, "term": term.strip()}).mappings().all()
    return {"report_cards": [{
        "id": str(row["id"]), "student_user_id": str(row["student_user_id"]),
        "student_name": row["student_name"], "class_name": row["class_name"],
        "term": row["term"], "status": row["status"],
        "generated_at": row["generated_at"].isoformat(),
        "published_at": row["published_at"].isoformat() if row["published_at"] else None,
        "snapshot": row["snapshot"], "withheld_reason": row["withheld_reason"],
        "withheld_at": row["withheld_at"].isoformat() if row["withheld_at"] else None,
        "withholding_history": row["withholding_history"],
    } for row in rows]}


@router.post("/publish")
def publish_class_report_cards(class_id: UUID, academic_session_id: UUID, term: str,
                               db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    result = db.execute(text("""
      UPDATE public.institution_report_cards
      SET status='published',published_at=now(),updated_at=now()
      WHERE institution_id=:school AND class_id=:class_id
        AND academic_session_id=:session_id AND term=:term AND status='draft'
    """), {"school": actor.institution_id, "class_id": class_id,
            "session_id": academic_session_id, "term": term.strip()})
    db.commit()
    return {"published_count": result.rowcount}


@router.put("/{report_card_id}/draft")
def update_report_card_draft(report_card_id: UUID, body: ReportCardDraftUpdate,
                             db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "teacher"))
    row = db.execute(text("""
      SELECT snapshot FROM public.institution_report_cards
      WHERE id=:id AND institution_id=:school AND status='draft'
    """), {"id": report_card_id, "school": actor.institution_id}).mappings().first()
    if row is None:
        raise HTTPException(404, "Draft report card not found or no longer editable.")
    changes = body.model_dump(exclude_unset=True)
    if actor.role == "teacher" and any(
        key in changes for key in ("principal_comment", "next_term_begins")
    ):
        raise HTTPException(403, "Only an institution administrator can enter principal comments or next-term dates.")
    snapshot = dict(row["snapshot"])
    if "custom_fields" in changes:
        allowed = set(snapshot.get("custom_fields", {}))
        if not set(changes["custom_fields"] or {}).issubset(allowed):
            raise HTTPException(422, "Only fields configured in the school's template can be updated.")
    for key, value in changes.items():
        snapshot[key] = value
    db.execute(text("""
      UPDATE public.institution_report_cards
      SET snapshot=CAST(:snapshot AS jsonb),updated_at=now()
      WHERE id=:id AND institution_id=:school AND status='draft'
    """), {"snapshot": json.dumps(snapshot), "id": report_card_id,
            "school": actor.institution_id})
    db.commit()
    return {"id": str(report_card_id), "status": "draft", "snapshot": snapshot}


@router.post("/{report_card_id}/withhold")
def withhold_report_card(report_card_id: UUID, body: WithholdReportCard,
                         db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    row = db.execute(text("""
      UPDATE public.institution_report_cards
      SET status='withheld',status_before_withholding=status,
          withheld_reason=:reason,withheld_by_user_id=:actor,
          withheld_at=now(),updated_at=now()
      WHERE id=:id AND institution_id=:school AND status IN ('draft','published')
      RETURNING id,status,status_before_withholding,withheld_reason,withheld_at
    """), {"id": report_card_id, "school": actor.institution_id,
            "actor": actor.id, "reason": body.reason}).mappings().first()
    if row is None:
        raise HTTPException(409, "Report card was not found or is already withheld.")
    db.execute(text("""
      INSERT INTO public.institution_report_card_withholding_events
        (institution_id,report_card_id,action,reason,actor_user_id)
      VALUES (:school,:id,'withheld',:reason,:actor)
    """), {"school": actor.institution_id, "id": row["id"],
            "reason": body.reason, "actor": actor.id})
    db.commit()
    return {"id": str(row["id"]), "status": row["status"],
            "previous_status": row["status_before_withholding"],
            "withheld_reason": row["withheld_reason"],
            "withheld_at": row["withheld_at"].isoformat()}


@router.post("/{report_card_id}/release")
def release_withheld_report_card(report_card_id: UUID,
                                 db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    row = db.execute(text("""
      UPDATE public.institution_report_cards
      SET status=status_before_withholding,status_before_withholding=NULL,
          withheld_reason=NULL,withheld_by_user_id=NULL,withheld_at=NULL,
          updated_at=now()
      WHERE id=:id AND institution_id=:school AND status='withheld'
      RETURNING id,status,withheld_reason
    """), {"id": report_card_id, "school": actor.institution_id}).mappings().first()
    if row is None:
        raise HTTPException(409, "Withheld report card was not found.")
    db.execute(text("""
      INSERT INTO public.institution_report_card_withholding_events
        (institution_id,report_card_id,action,reason,actor_user_id)
      VALUES (:school,:id,'released',:reason,:actor)
    """), {"school": actor.institution_id, "id": row["id"],
            "reason": row["withheld_reason"], "actor": actor.id})
    db.commit()
    return {"id": str(row["id"]), "status": row["status"]}


@router.get("/mine")
def get_my_report_cards(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("student",))
    rows = db.execute(text("""
      SELECT id,snapshot,status,generated_at,published_at
      FROM public.institution_report_cards
      WHERE institution_id=:school AND student_user_id=:student
        AND status='published'
      ORDER BY generated_at DESC LIMIT 50
    """), {"school": actor.institution_id, "student": actor.id}).mappings().all()
    return {"report_cards": [{
        "id": str(row["id"]), "snapshot": row["snapshot"],
        "published_at": row["published_at"].isoformat() if row["published_at"] else None,
    } for row in rows]}


@router.get("/family")
def get_family_report_cards(db: Session = Depends(get_authenticated_db)):
    """Return published report cards for this guardian's actively linked children."""
    rows = db.execute(text("""
      SELECT out_id,out_snapshot,out_published_at
      FROM public.sage_guardian_published_report_cards()
      ORDER BY out_published_at DESC NULLS LAST
      LIMIT 100
    """)).mappings().all()
    return {"report_cards": [{
        "id": str(row["out_id"]),
        "snapshot": row["out_snapshot"],
        "published_at": row["out_published_at"].isoformat() if row["out_published_at"] else None,
    } for row in rows]}
