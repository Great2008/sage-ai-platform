"""Add institution-scoped class assessments and learner attempts.

Revision ID: b3a7d9e1f204
Revises: c9e4b7a1d203
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b3a7d9e1f204"
down_revision: Union[str, Sequence[str], None] = "c9e4b7a1d203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE public.teaching_assignments\n      ADD CONSTRAINT uq_teaching_assignments_scope\n      UNIQUE (id,institution_id,class_id,subject);\n\n    CREATE TABLE public.institution_assessments (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      class_id uuid NOT NULL,
      teaching_assignment_id uuid NOT NULL REFERENCES public.teaching_assignments(id) ON DELETE RESTRICT,
      created_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      title varchar(200) NOT NULL CHECK (length(btrim(title)) BETWEEN 3 AND 200),
      subject varchar(150) NOT NULL CHECK (length(btrim(subject)) BETWEEN 2 AND 150),
      instructions varchar(2000),
      questions jsonb NOT NULL CHECK (CASE WHEN jsonb_typeof(questions) = 'array' THEN jsonb_array_length(questions) BETWEEN 3 AND 50 ELSE false END),
      opens_at timestamptz NOT NULL DEFAULT now(),
      due_at timestamptz NOT NULL,
      max_attempts integer NOT NULL DEFAULT 1 CHECK (max_attempts BETWEEN 1 AND 5),
      status varchar(16) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','closed')),
      published_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT fk_institution_assessment_class
        FOREIGN KEY (class_id, institution_id)
        REFERENCES public.institution_classes(id, institution_id) ON DELETE RESTRICT,
      CONSTRAINT ck_institution_assessment_dates CHECK (due_at > opens_at),
      CONSTRAINT uq_institution_assessment_id_class UNIQUE (id, institution_id, class_id)
    );
    CREATE INDEX institution_assessments_class_status_idx
      ON public.institution_assessments(institution_id, class_id, status, due_at);

    CREATE TABLE public.institution_assessment_attempts (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      assessment_id uuid NOT NULL,
      institution_id uuid NOT NULL,
      class_id uuid NOT NULL,
      student_user_id uuid NOT NULL,
      attempt_number integer NOT NULL CHECK (attempt_number BETWEEN 1 AND 5),
      answers jsonb NOT NULL CHECK (jsonb_typeof(answers) = 'object'),
      score numeric(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
      correct_count integer NOT NULL CHECK (correct_count >= 0),
      total_questions integer NOT NULL CHECK (total_questions BETWEEN 3 AND 50),
      submitted_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (assessment_id, student_user_id, attempt_number),
      FOREIGN KEY (assessment_id, institution_id, class_id)
        REFERENCES public.institution_assessments(id, institution_id, class_id) ON DELETE RESTRICT
    );
    CREATE INDEX institution_assessment_attempts_student_idx
      ON public.institution_assessment_attempts(institution_id, student_user_id, submitted_at DESC);
    CREATE INDEX institution_assessment_attempts_assessment_idx
      ON public.institution_assessment_attempts(assessment_id, submitted_at);

    CREATE FUNCTION public.sage_can_access_institution_assessment(
      target_institution_id uuid, target_class_id uuid, allow_student boolean DEFAULT true
    ) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND actor.is_active = true
          AND actor.institution_id = target_institution_id
          AND (
            actor.role = 'institution_admin'
            OR (actor.role = 'teacher' AND EXISTS (
              SELECT 1 FROM public.teaching_assignments ta
              WHERE ta.institution_id = target_institution_id
                AND ta.class_id = target_class_id
                AND ta.teacher_user_id = actor.id AND ta.is_active = true
            ))
            OR (allow_student AND actor.role = 'student' AND EXISTS (
              SELECT 1 FROM public.student_enrolments se
              WHERE se.institution_id = target_institution_id
                AND se.class_id = target_class_id
                AND se.student_user_id = actor.id AND se.status = 'active'
            ))
          )
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_access_institution_assessment(uuid,uuid,boolean) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_access_institution_assessment(uuid,uuid,boolean) TO sage_app;

    REVOKE ALL PRIVILEGES ON public.institution_assessments FROM PUBLIC, anon, authenticated, service_role;
    REVOKE ALL PRIVILEGES ON public.institution_assessment_attempts FROM PUBLIC, anon, authenticated, service_role;
    GRANT SELECT, INSERT, UPDATE ON public.institution_assessments TO sage_app;
    GRANT SELECT, INSERT ON public.institution_assessment_attempts TO sage_app;
    ALTER TABLE public.institution_assessments ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.institution_assessment_attempts ENABLE ROW LEVEL SECURITY;

    CREATE POLICY institution_assessments_staff_read
      ON public.institution_assessments FOR SELECT TO sage_app
      USING (public.sage_can_access_institution_assessment(institution_id,class_id,false));
    CREATE POLICY institution_assessments_student_published_read
      ON public.institution_assessments FOR SELECT TO sage_app
      USING (status IN ('published','closed')
        AND public.sage_can_access_institution_assessment(institution_id,class_id,true));
    CREATE POLICY institution_assessments_staff_create
      ON public.institution_assessments FOR INSERT TO sage_app
      WITH CHECK (
        created_by_user_id IN (
          SELECT id FROM public.users
          WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND is_active=true AND role IN ('institution_admin','teacher')
        )
        AND public.sage_can_access_institution_assessment(institution_id,class_id,false)
      );
    CREATE POLICY institution_assessments_staff_update
      ON public.institution_assessments FOR UPDATE TO sage_app
      USING (status <> 'closed'
        AND public.sage_can_access_institution_assessment(institution_id,class_id,false))
      WITH CHECK (public.sage_can_access_institution_assessment(institution_id,class_id,false));

    CREATE POLICY institution_assessment_attempts_read
      ON public.institution_assessment_attempts FOR SELECT TO sage_app
      USING (
        student_user_id IN (
          SELECT id FROM public.users
          WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND is_active=true AND role='student'
        )
        OR public.sage_can_access_institution_assessment(institution_id,class_id,false)
      );
    CREATE POLICY institution_assessment_attempts_submit
      ON public.institution_assessment_attempts FOR INSERT TO sage_app
      WITH CHECK (
        student_user_id IN (
          SELECT id FROM public.users
          WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND is_active=true AND role='student'
            AND institution_id=institution_assessment_attempts.institution_id
        )
        AND EXISTS (
          SELECT 1 FROM public.institution_assessments a
          WHERE a.id=assessment_id AND a.institution_id=institution_assessment_attempts.institution_id
            AND a.class_id=institution_assessment_attempts.class_id
            AND a.status='published'
            AND public.sage_can_access_institution_assessment(a.institution_id,a.class_id,true)
        )
        AND EXISTS (
          SELECT 1 FROM public.student_enrolments se
          WHERE se.institution_id=institution_assessment_attempts.institution_id
            AND se.class_id=institution_assessment_attempts.class_id
            AND se.student_user_id=institution_assessment_attempts.student_user_id
            AND se.status='active'
        )
      );
    """)
    
def downgrade() -> None:
    raise RuntimeError(
        "School assessment and learner submission records are academic records; "
        "do not drop them through an automatic downgrade."
    )
