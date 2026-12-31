"""Official school term results and auditable student promotion.

Revision ID: a6d9c2e5f801
Revises: f8d3a7c2e901
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a6d9c2e5f801"
down_revision: Union[str, Sequence[str], None] = "f8d3a7c2e901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      CREATE TABLE public.institution_term_results (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
        school_student_id uuid NOT NULL REFERENCES public.school_students(id) ON DELETE RESTRICT,
        class_id uuid NOT NULL REFERENCES public.institution_classes(id) ON DELETE RESTRICT,
        academic_session_id uuid NOT NULL REFERENCES public.academic_sessions(id) ON DELETE RESTRICT,
        term text NOT NULL CHECK (char_length(btrim(term)) BETWEEN 2 AND 80),
        subject text NOT NULL CHECK (char_length(btrim(subject)) BETWEEN 2 AND 150),
        score numeric(7,2) NOT NULL CHECK (score >= 0),
        max_score numeric(7,2) NOT NULL CHECK (max_score > 0 AND score <= max_score),
        teacher_remark text CHECK (teacher_remark IS NULL OR char_length(teacher_remark) <= 1000),
        status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
        entered_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
        published_by_user_id uuid REFERENCES public.users(id) ON DELETE RESTRICT,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        published_at timestamptz,
        UNIQUE (institution_id, school_student_id, academic_session_id, term, subject),
        FOREIGN KEY (class_id, institution_id)
          REFERENCES public.institution_classes(id, institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (academic_session_id, institution_id)
          REFERENCES public.academic_sessions(id, institution_id) ON DELETE RESTRICT
      );
      CREATE INDEX institution_term_results_class_term
        ON public.institution_term_results(institution_id, class_id, academic_session_id, term, status);
      CREATE INDEX institution_term_results_student
        ON public.institution_term_results(institution_id, school_student_id, academic_session_id);

      CREATE TABLE public.school_student_class_history (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
        school_student_id uuid NOT NULL REFERENCES public.school_students(id) ON DELETE RESTRICT,
        from_class_id uuid REFERENCES public.institution_classes(id) ON DELETE RESTRICT,
        to_class_id uuid NOT NULL REFERENCES public.institution_classes(id) ON DELETE RESTRICT,
        from_session_id uuid REFERENCES public.academic_sessions(id) ON DELETE RESTRICT,
        to_session_id uuid NOT NULL REFERENCES public.academic_sessions(id) ON DELETE RESTRICT,
        reason text NOT NULL CHECK (char_length(btrim(reason)) BETWEEN 5 AND 500),
        promoted_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
        promoted_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY (from_class_id, institution_id)
          REFERENCES public.institution_classes(id, institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (to_class_id, institution_id)
          REFERENCES public.institution_classes(id, institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (from_session_id, institution_id)
          REFERENCES public.academic_sessions(id, institution_id) ON DELETE RESTRICT,
        FOREIGN KEY (to_session_id, institution_id)
          REFERENCES public.academic_sessions(id, institution_id) ON DELETE RESTRICT
      );
      CREATE INDEX school_student_class_history_student
        ON public.school_student_class_history(institution_id, school_student_id, promoted_at DESC);

      ALTER TABLE public.institution_term_results ENABLE ROW LEVEL SECURITY;
      ALTER TABLE public.school_student_class_history ENABLE ROW LEVEL SECURITY;
      GRANT SELECT, INSERT, UPDATE ON public.institution_term_results TO sage_app;
      GRANT SELECT, INSERT ON public.school_student_class_history TO sage_app;

      CREATE POLICY sage_term_results_admin ON public.institution_term_results
        FOR ALL TO sage_app
        USING (EXISTS (SELECT 1 FROM public.users u WHERE
          u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true AND u.role='institution_admin'
          AND u.institution_id=institution_term_results.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u WHERE
          u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true AND u.role='institution_admin'
          AND u.institution_id=institution_term_results.institution_id));

      CREATE POLICY sage_term_results_teacher ON public.institution_term_results
        FOR SELECT TO sage_app USING (
          EXISTS (SELECT 1 FROM public.users u
            JOIN public.teaching_assignments ta ON ta.teacher_user_id=u.id AND ta.is_active=true
            WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND u.is_active=true AND u.role='teacher'
              AND u.institution_id=institution_term_results.institution_id
              AND ta.institution_id=institution_term_results.institution_id
              AND ta.class_id=institution_term_results.class_id
              AND lower(ta.subject)=lower(institution_term_results.subject))
        );
      CREATE POLICY sage_term_results_teacher_insert ON public.institution_term_results
        FOR INSERT TO sage_app WITH CHECK (
          status='draft' AND entered_by_user_id=(SELECT u.id FROM public.users u
            WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND u.is_active=true AND u.role='teacher'
              AND u.institution_id=institution_term_results.institution_id)
          AND EXISTS (SELECT 1 FROM public.teaching_assignments ta
            JOIN public.users u ON u.id=ta.teacher_user_id
            WHERE ta.teacher_user_id=entered_by_user_id AND ta.class_id=institution_term_results.class_id
              AND ta.institution_id=institution_term_results.institution_id
              AND ta.is_active=true AND lower(ta.subject)=lower(institution_term_results.subject))
          AND EXISTS (SELECT 1 FROM public.school_students ss
            WHERE ss.id=institution_term_results.school_student_id
              AND ss.institution_id=institution_term_results.institution_id
              AND ss.class_id=institution_term_results.class_id AND ss.status='active')
        );

      CREATE POLICY sage_term_results_teacher_update ON public.institution_term_results
        FOR UPDATE TO sage_app
        USING (status='draft' AND EXISTS (SELECT 1 FROM public.teaching_assignments ta
          JOIN public.users u ON u.id=ta.teacher_user_id
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='teacher'
            AND ta.teacher_user_id=entered_by_user_id
            AND ta.institution_id=institution_term_results.institution_id
            AND ta.class_id=institution_term_results.class_id AND ta.is_active=true
            AND lower(ta.subject)=lower(institution_term_results.subject)))
        WITH CHECK (status='draft' AND EXISTS (SELECT 1 FROM public.teaching_assignments ta
          JOIN public.users u ON u.id=ta.teacher_user_id
          WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND u.is_active=true AND u.role='teacher'
            AND ta.teacher_user_id=entered_by_user_id
            AND ta.institution_id=institution_term_results.institution_id
            AND ta.class_id=institution_term_results.class_id AND ta.is_active=true
            AND lower(ta.subject)=lower(institution_term_results.subject)));

      CREATE FUNCTION public.sage_prevent_published_term_result_mutation()
      RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $sage$
      BEGIN
        IF OLD.status='published' THEN
          RAISE EXCEPTION 'published_term_result_is_immutable' USING ERRCODE='55000';
        END IF;
        RETURN NEW;
      END
      $sage$;
      CREATE TRIGGER institution_term_results_immutable
        BEFORE UPDATE OR DELETE ON public.institution_term_results
        FOR EACH ROW EXECUTE FUNCTION public.sage_prevent_published_term_result_mutation();

      CREATE POLICY sage_promotion_history_admin ON public.school_student_class_history
        FOR ALL TO sage_app
        USING (EXISTS (SELECT 1 FROM public.users u WHERE
          u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true AND u.role='institution_admin'
          AND u.institution_id=school_student_class_history.institution_id))
        WITH CHECK (EXISTS (SELECT 1 FROM public.users u WHERE
          u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true AND u.role='institution_admin'
          AND u.institution_id=school_student_class_history.institution_id));

      DO $sage$
      DECLARE r text;
      BEGIN
        FOREACH r IN ARRAY ARRAY['anon','authenticated'] LOOP
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
            EXECUTE format('REVOKE ALL ON public.institution_term_results, public.school_student_class_history FROM %I',r);
          END IF;
        END LOOP;
      END
      $sage$;
    """)


def downgrade() -> None:
    raise RuntimeError("Official academic records are retained; remove them only through a reviewed forward migration.")
