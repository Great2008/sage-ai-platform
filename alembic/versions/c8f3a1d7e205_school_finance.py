"""School fee schedules, student invoices and auditable payment receipts.

Revision ID: c8f3a1d7e205
Revises: b7e2c9a5d103
"""
from typing import Sequence, Union
from alembic import op

revision: str = "c8f3a1d7e205"
down_revision: Union[str, Sequence[str], None] = "b7e2c9a5d103"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      ALTER TABLE public.school_students
        ADD CONSTRAINT school_students_id_institution_key UNIQUE (id,institution_id);

      CREATE TABLE public.institution_fee_schedules (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
        class_id uuid NOT NULL,
        academic_session_id uuid NOT NULL,
        term text NOT NULL CHECK (char_length(btrim(term)) BETWEEN 2 AND 80),
        title text NOT NULL CHECK (char_length(btrim(title)) BETWEEN 2 AND 120),
        due_date date,
        status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','archived')),
        created_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (id,institution_id),
        UNIQUE (institution_id,class_id,academic_session_id,term,title),
        FOREIGN KEY (class_id,institution_id)
          REFERENCES public.institution_classes(id,institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (academic_session_id,institution_id)
          REFERENCES public.academic_sessions(id,institution_id) ON DELETE RESTRICT
      );
      CREATE TABLE public.institution_fee_items (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL,
        fee_schedule_id uuid NOT NULL,
        label text NOT NULL CHECK (char_length(btrim(label)) BETWEEN 2 AND 120),
        amount numeric(12,2) NOT NULL CHECK (amount > 0),
        created_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY (fee_schedule_id,institution_id)
          REFERENCES public.institution_fee_schedules(id,institution_id) ON DELETE RESTRICT
      );
      CREATE TABLE public.institution_student_invoices (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
        fee_schedule_id uuid NOT NULL,
        school_student_id uuid NOT NULL REFERENCES public.school_students(id) ON DELETE RESTRICT,
        invoice_number text NOT NULL,
        student_name text NOT NULL,
        admission_number text NOT NULL,
        class_name text NOT NULL,
        term text NOT NULL,
        academic_session_name text NOT NULL,
        line_items jsonb NOT NULL CHECK (jsonb_typeof(line_items)='array'),
        total_amount numeric(12,2) NOT NULL CHECK (total_amount > 0),
        status text NOT NULL DEFAULT 'unpaid' CHECK (status IN ('unpaid','part_paid','paid','void')),
        issued_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (id,institution_id),
        UNIQUE (institution_id,fee_schedule_id,school_student_id),
        UNIQUE (institution_id,invoice_number),
        FOREIGN KEY (fee_schedule_id,institution_id)
          REFERENCES public.institution_fee_schedules(id,institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (school_student_id,institution_id)
          REFERENCES public.school_students(id,institution_id) ON DELETE RESTRICT
      );
      CREATE TABLE public.institution_fee_payments (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL,
        invoice_id uuid NOT NULL,
        receipt_number text NOT NULL,
        amount numeric(12,2) NOT NULL CHECK (amount > 0),
        method text NOT NULL CHECK (method IN ('cash','bank_transfer','pos','cheque','other')),
        reference text CHECK (reference IS NULL OR char_length(reference) <= 120),
        note text CHECK (note IS NULL OR char_length(note) <= 500),
        recorded_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
        paid_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (institution_id,receipt_number),
        FOREIGN KEY (invoice_id,institution_id)
          REFERENCES public.institution_student_invoices(id,institution_id) ON DELETE RESTRICT
      );
      CREATE INDEX institution_fee_schedules_school ON public.institution_fee_schedules(institution_id,status,term);
      CREATE INDEX institution_invoices_school ON public.institution_student_invoices(institution_id,status,issued_at DESC);
      CREATE INDEX institution_fee_payments_invoice ON public.institution_fee_payments(institution_id,invoice_id,paid_at DESC);

      ALTER TABLE public.institution_fee_schedules ENABLE ROW LEVEL SECURITY;
      ALTER TABLE public.institution_fee_items ENABLE ROW LEVEL SECURITY;
      ALTER TABLE public.institution_student_invoices ENABLE ROW LEVEL SECURITY;
      ALTER TABLE public.institution_fee_payments ENABLE ROW LEVEL SECURITY;
      GRANT SELECT,INSERT,UPDATE ON public.institution_fee_schedules TO sage_app;
      GRANT SELECT,INSERT,UPDATE ON public.institution_fee_items TO sage_app;
      GRANT SELECT,INSERT,UPDATE ON public.institution_student_invoices TO sage_app;
      GRANT SELECT,INSERT ON public.institution_fee_payments TO sage_app;

      CREATE POLICY sage_fee_schedules_admin ON public.institution_fee_schedules
        FOR ALL TO sage_app USING (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_schedules.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_schedules.institution_id));
      CREATE POLICY sage_fee_items_admin ON public.institution_fee_items
        FOR ALL TO sage_app USING (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_items.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_items.institution_id));
      CREATE POLICY sage_student_invoices_admin ON public.institution_student_invoices
        FOR ALL TO sage_app USING (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_student_invoices.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_student_invoices.institution_id));
      CREATE POLICY sage_fee_payments_admin ON public.institution_fee_payments
        FOR ALL TO sage_app USING (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_payments.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='institution_admin'
            AND u.institution_id=institution_fee_payments.institution_id));

      CREATE FUNCTION public.sage_prevent_fee_payment_mutation()
      RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $sage$
      BEGIN
        RAISE EXCEPTION 'fee_payment_receipts_are_immutable' USING ERRCODE='55000';
      END
      $sage$;
      CREATE TRIGGER institution_fee_payments_immutable
        BEFORE UPDATE OR DELETE ON public.institution_fee_payments
        FOR EACH ROW EXECUTE FUNCTION public.sage_prevent_fee_payment_mutation();

      DO $sage$
      DECLARE r text;
      BEGIN
        FOREACH r IN ARRAY ARRAY['anon','authenticated'] LOOP
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
            EXECUTE format('REVOKE ALL ON public.institution_fee_schedules, public.institution_fee_items, public.institution_student_invoices, public.institution_fee_payments FROM %I',r);
          END IF;
        END LOOP;
      END
      $sage$;
    """)


def downgrade() -> None:
    raise RuntimeError("Financial records and receipts are retained; remove them only through a reviewed forward migration.")
