"""School fee schedules, invoices, payment records and receipts.

Payments are records of payments collected by the school; this module does not
move money or connect to a wallet or payment processor.
"""
import json
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.institution_academics import _actor
from app.core.security import get_authenticated_db

router = APIRouter()


class FeeItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    label: str = Field(min_length=2, max_length=120)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class FeeScheduleInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    class_id: UUID
    academic_session_id: UUID
    term: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=120)
    due_date: date | None = None
    items: list[FeeItemInput] = Field(min_length=1, max_length=50)

    @field_validator("term", "title")
    @classmethod
    def trim_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("items")
    @classmethod
    def unique_labels(cls, value: list[FeeItemInput]) -> list[FeeItemInput]:
        labels = [item.label.casefold() for item in value]
        if len(labels) != len(set(labels)):
            raise ValueError("Fee item labels must be unique.")
        return value


class RecordPaymentInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    invoice_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: str = Field(pattern=r"^(cash|bank_transfer|pos|cheque|other)$")
    reference: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=500)


def _admin(db: Session):
    return _actor(db, ("institution_admin",))


@router.post("/fee-schedules")
def create_fee_schedule(body: FeeScheduleInput, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    class_row = db.execute(text("""
      SELECT c.id FROM public.institution_classes c
      JOIN public.academic_sessions s ON s.id=c.academic_session_id
        AND s.institution_id=c.institution_id
      WHERE c.id=:class_id AND c.institution_id=:school
        AND c.academic_session_id=:session_id AND c.is_active=true AND s.is_active=true
    """), {"class_id": body.class_id, "school": actor.institution_id,
            "session_id": body.academic_session_id}).first()
    if class_row is None:
        raise HTTPException(404, "Active class and session were not found in your school.")
    try:
        schedule = db.execute(text("""
          INSERT INTO public.institution_fee_schedules
            (institution_id,class_id,academic_session_id,term,title,due_date,created_by_user_id)
          VALUES (:school,:class_id,:session_id,:term,:title,:due_date,:actor)
          RETURNING id,status
        """), {"school": actor.institution_id, "class_id": body.class_id,
                "session_id": body.academic_session_id, "term": body.term,
                "title": body.title, "due_date": body.due_date, "actor": actor.id}).mappings().one()
        total = Decimal("0")
        for item in body.items:
            db.execute(text("""
              INSERT INTO public.institution_fee_items
                (institution_id,fee_schedule_id,label,amount)
              VALUES (:school,:schedule,:label,:amount)
            """), {"school": actor.institution_id, "schedule": schedule["id"],
                    "label": item.label, "amount": item.amount})
            total += item.amount
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A fee schedule with this title already exists for the class, session and term.")
    return {"fee_schedule_id": str(schedule["id"]), "status": schedule["status"],
            "total_amount": str(total)}


@router.get("/fee-schedules")
def list_fee_schedules(db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    rows = db.execute(text("""
      SELECT fs.id,fs.title,fs.term,fs.status,fs.due_date,c.name AS class_name,
        ac.name AS academic_session,
        coalesce(jsonb_agg(jsonb_build_object('label',fi.label,'amount',fi.amount)
          ORDER BY fi.label) FILTER (WHERE fi.id IS NOT NULL),'[]'::jsonb) AS items,
        coalesce(sum(fi.amount),0) AS total_amount
      FROM public.institution_fee_schedules fs
      JOIN public.institution_classes c ON c.id=fs.class_id
      JOIN public.academic_sessions ac ON ac.id=fs.academic_session_id
      LEFT JOIN public.institution_fee_items fi
        ON fi.fee_schedule_id=fs.id AND fi.institution_id=fs.institution_id
      WHERE fs.institution_id=:school
      GROUP BY fs.id,c.name,ac.name
      ORDER BY fs.created_at DESC LIMIT 200
    """), {"school": actor.institution_id}).mappings().all()
    return {"fee_schedules": [{**dict(row), "id": str(row["id"]),
      "total_amount": str(row["total_amount"]),
      "due_date": row["due_date"].isoformat() if row["due_date"] else None} for row in rows]}


@router.post("/fee-schedules/{schedule_id}/publish")
def publish_fee_schedule(schedule_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    row = db.execute(text("""
      UPDATE public.institution_fee_schedules fs
      SET status='published',updated_at=now()
      WHERE fs.id=:id AND fs.institution_id=:school AND fs.status='draft'
        AND EXISTS (SELECT 1 FROM public.institution_fee_items fi
          WHERE fi.fee_schedule_id=fs.id AND fi.institution_id=fs.institution_id)
      RETURNING fs.id
    """), {"id": schedule_id, "school": actor.institution_id}).first()
    if row is None:
        raise HTTPException(404, "Draft fee schedule not found, or it has no fee items.")
    db.commit()
    return {"published": True, "fee_schedule_id": str(row.id)}


@router.post("/fee-schedules/{schedule_id}/issue")
def issue_invoices(schedule_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    schedule = db.execute(text("""
      SELECT fs.*,c.name AS class_name,ac.name AS session_name
      FROM public.institution_fee_schedules fs
      JOIN public.institution_classes c ON c.id=fs.class_id
      JOIN public.academic_sessions ac ON ac.id=fs.academic_session_id
      WHERE fs.id=:id AND fs.institution_id=:school AND fs.status='published'
      FOR UPDATE OF fs
    """), {"id": schedule_id, "school": actor.institution_id}).mappings().first()
    if schedule is None:
        raise HTTPException(404, "Published fee schedule not found.")
    items = db.execute(text("""
      SELECT label,amount FROM public.institution_fee_items
      WHERE institution_id=:school AND fee_schedule_id=:schedule ORDER BY label
    """), {"school": actor.institution_id, "schedule": schedule_id}).mappings().all()
    total = sum((Decimal(item["amount"]) for item in items), Decimal("0"))
    if total <= 0:
        raise HTTPException(409, "Fee schedule has no billable items.")
    roster = db.execute(text("""
      SELECT id,full_name,admission_number FROM public.school_students
      WHERE institution_id=:school AND class_id=:class_id AND status='active'
      ORDER BY full_name FOR UPDATE
    """), {"school": actor.institution_id, "class_id": schedule["class_id"]}).mappings().all()
    issued = 0
    for student in roster:
        invoice_number = "INV-" + uuid4().hex[:12].upper()
        row = db.execute(text("""
          INSERT INTO public.institution_student_invoices
            (institution_id,fee_schedule_id,school_student_id,invoice_number,
             student_name,admission_number,class_name,term,academic_session_name,
             line_items,total_amount)
          VALUES (:school,:schedule,:student,:number,:name,:admission,:class_name,
             :term,:session_name,CAST(:items AS jsonb),:total)
          ON CONFLICT (institution_id,fee_schedule_id,school_student_id) DO NOTHING
          RETURNING id
        """), {"school": actor.institution_id, "schedule": schedule_id,
                "student": student["id"], "number": invoice_number,
                "name": student["full_name"], "admission": student["admission_number"],
                "class_name": schedule["class_name"], "term": schedule["term"],
                "session_name": schedule["session_name"],
                "items": json.dumps([{"label": i["label"], "amount": str(i["amount"])} for i in items]),
                "total": total}).first()
        issued += int(row is not None)
    db.commit()
    return {"issued": issued, "already_issued_or_skipped": len(roster)-issued}


@router.get("/invoices")
def list_invoices(
    status_filter: str | None = Query(default=None, pattern=r"^(unpaid|part_paid|paid|void)$"),
    db: Session = Depends(get_authenticated_db),
):
    actor = _admin(db)
    rows = db.execute(text("""
      SELECT i.id,i.invoice_number,i.student_name,i.admission_number,i.class_name,
        i.term,i.academic_session_name,i.line_items,i.total_amount,i.status,i.issued_at,
        coalesce(sum(p.amount),0) AS amount_paid
      FROM public.institution_student_invoices i
      LEFT JOIN public.institution_fee_payments p
        ON p.invoice_id=i.id AND p.institution_id=i.institution_id
      WHERE i.institution_id=:school
        AND (CAST(:status AS text) IS NULL OR i.status=CAST(:status AS text))
      GROUP BY i.id
      ORDER BY i.issued_at DESC LIMIT 1000
    """), {"school": actor.institution_id, "status": status_filter}).mappings().all()
    return {"invoices": [{**dict(row), "id": str(row["id"]),
      "total_amount": str(row["total_amount"]), "amount_paid": str(row["amount_paid"]),
      "balance": str(Decimal(row["total_amount"])-Decimal(row["amount_paid"])),
      "issued_at": row["issued_at"].isoformat()} for row in rows]}


@router.post("/payments")
def record_payment(body: RecordPaymentInput, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    invoice = db.execute(text("""
      SELECT id,total_amount,status
      FROM public.institution_student_invoices
      WHERE id=:invoice AND institution_id=:school
      FOR UPDATE
    """), {"invoice": body.invoice_id, "school": actor.institution_id}).mappings().first()
    if invoice is None or invoice["status"] == "void":
        raise HTTPException(404, "Active invoice not found.")
    paid = db.execute(text("""
      SELECT coalesce(sum(amount),0) FROM public.institution_fee_payments
      WHERE invoice_id=:invoice AND institution_id=:school
    """), {"invoice": body.invoice_id, "school": actor.institution_id}).scalar()
    balance = Decimal(invoice["total_amount"])-Decimal(paid)
    if body.amount > balance:
        raise HTTPException(422, "Payment exceeds the outstanding invoice balance.")
    receipt_number = "RCT-" + uuid4().hex[:12].upper()
    payment = db.execute(text("""
      INSERT INTO public.institution_fee_payments
        (institution_id,invoice_id,receipt_number,amount,method,reference,note,recorded_by_user_id)
      VALUES (:school,:invoice,:receipt,:amount,:method,:reference,:note,:actor)
      RETURNING id,paid_at
    """), {"school": actor.institution_id, "invoice": body.invoice_id,
            "receipt": receipt_number, "amount": body.amount, "method": body.method,
            "reference": body.reference, "note": body.note, "actor": actor.id}).mappings().one()
    new_paid = Decimal(paid)+body.amount
    new_status = "paid" if new_paid == Decimal(invoice["total_amount"]) else "part_paid"
    db.execute(text("""
      UPDATE public.institution_student_invoices SET status=:status
      WHERE id=:invoice AND institution_id=:school
    """), {"status": new_status, "invoice": body.invoice_id, "school": actor.institution_id})
    db.commit()
    return {"receipt": {"id": str(payment["id"]), "receipt_number": receipt_number,
      "invoice_id": str(body.invoice_id), "amount": str(body.amount),
      "method": body.method, "reference": body.reference,
      "paid_at": payment["paid_at"].isoformat(), "balance": str(balance-body.amount)}}


@router.get("/receipts/{payment_id}")
def get_receipt(payment_id: UUID, db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    row = db.execute(text("""
      SELECT p.id,p.receipt_number,p.amount,p.method,p.reference,p.note,p.paid_at,
        i.invoice_number,i.student_name,i.admission_number,i.class_name,i.term,
        i.academic_session_name,i.total_amount,inst.name AS school_name
      FROM public.institution_fee_payments p
      JOIN public.institution_student_invoices i
        ON i.id=p.invoice_id AND i.institution_id=p.institution_id
      JOIN public.institutions inst ON inst.id=p.institution_id
      WHERE p.id=:payment AND p.institution_id=:school
    """), {"payment": payment_id, "school": actor.institution_id}).mappings().first()
    if row is None:
        raise HTTPException(404, "Receipt not found.")
    return {"receipt": {**dict(row), "id": str(row["id"]),
      "amount": str(row["amount"]), "total_amount": str(row["total_amount"]),
      "paid_at": row["paid_at"].isoformat()}}


@router.get("/summary")
def finance_summary(db: Session = Depends(get_authenticated_db)):
    actor = _admin(db)
    row = db.execute(text("""
      SELECT count(*)::integer AS invoice_count,
        coalesce(sum(i.total_amount),0) AS invoiced,
        coalesce(sum(coalesce(p.paid,0)),0) AS collected,
        coalesce(sum(i.total_amount-coalesce(p.paid,0)),0) AS outstanding
      FROM public.institution_student_invoices i
      LEFT JOIN LATERAL (
        SELECT sum(amount) AS paid FROM public.institution_fee_payments
        WHERE invoice_id=i.id AND institution_id=i.institution_id
      ) p ON true
      WHERE i.institution_id=:school AND i.status<>'void'
    """), {"school": actor.institution_id}).mappings().one()
    return {key: str(value) if key != "invoice_count" else value for key,value in row.items()}
