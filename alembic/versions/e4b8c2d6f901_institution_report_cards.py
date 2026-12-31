"""Add school-customisable report card templates and snapshots.

Revision ID: e4b8c2d6f901
Revises: b3a7d9e1f204
"""
from typing import Sequence, Union

from alembic import op

revision: str = "e4b8c2d6f901"
down_revision: Union[str, Sequence[str], None] = "b3a7d9e1f204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.institution_report_card_templates (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      name varchar(120) NOT NULL CHECK (length(btrim(name)) BETWEEN 2 AND 120),
      configuration jsonb NOT NULL CHECK (jsonb_typeof(configuration) = 'object'),
      is_default boolean NOT NULL DEFAULT true,
      created_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (institution_id, name),
      UNIQUE (id, institution_id)
    );
    CREATE UNIQUE INDEX institution_report_card_one_default_template
      ON public.institution_report_card_templates(institution_id) WHERE is_default = true;

    CREATE TABLE public.institution_report_cards (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      template_id uuid NOT NULL,
      academic_session_id uuid NOT NULL REFERENCES public.academic_sessions(id) ON DELETE RESTRICT,
      class_id uuid NOT NULL,
      student_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      term varchar(80) NOT NULL CHECK (length(btrim(term)) BETWEEN 2 AND 80),
      student_name varchar(200) NOT NULL,
      class_name varchar(120) NOT NULL,
      snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot) = 'object'),
      status varchar(16) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
      generated_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      generated_at timestamptz NOT NULL DEFAULT now(),
      published_at timestamptz,
      updated_at timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT fk_report_card_template_scope
        FOREIGN KEY (template_id, institution_id)
        REFERENCES public.institution_report_card_templates(id, institution_id) ON DELETE RESTRICT,
      CONSTRAINT fk_report_card_class_scope
        FOREIGN KEY (class_id, institution_id)
        REFERENCES public.institution_classes(id, institution_id) ON DELETE RESTRICT,
      UNIQUE (institution_id, academic_session_id, class_id, student_user_id, term)
    );
    CREATE INDEX institution_report_cards_student_idx
      ON public.institution_report_cards(institution_id, student_user_id, status, generated_at DESC);

    CREATE FUNCTION public.sage_can_access_institution_report_card(
      target_institution_id uuid, target_class_id uuid, target_student_user_id uuid,
      allow_student boolean DEFAULT true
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
            OR (allow_student AND actor.role = 'student'
              AND actor.id = target_student_user_id)
          )
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_access_institution_report_card(uuid,uuid,uuid,boolean) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_access_institution_report_card(uuid,uuid,uuid,boolean) TO sage_app;

    REVOKE ALL PRIVILEGES ON public.institution_report_card_templates FROM PUBLIC, anon, authenticated, service_role;
    REVOKE ALL PRIVILEGES ON public.institution_report_cards FROM PUBLIC, anon, authenticated, service_role;
    GRANT SELECT, INSERT, UPDATE ON public.institution_report_card_templates TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.institution_report_cards TO sage_app;
    ALTER TABLE public.institution_report_card_templates ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.institution_report_cards ENABLE ROW LEVEL SECURITY;

    CREATE POLICY report_card_templates_staff_read
      ON public.institution_report_card_templates FOR SELECT TO sage_app
      USING (public.sage_can_access_institution_report_card(institution_id,
        (SELECT id FROM public.institution_classes WHERE institution_id=institution_report_card_templates.institution_id LIMIT 1),
        created_by_user_id, false));
    CREATE POLICY report_card_templates_admin_insert
      ON public.institution_report_card_templates FOR INSERT TO sage_app
      WITH CHECK (EXISTS (SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_card_templates.institution_id
          AND actor.id=created_by_user_id));
    CREATE POLICY report_card_templates_admin_update
      ON public.institution_report_card_templates FOR UPDATE TO sage_app
      USING (EXISTS (SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_card_templates.institution_id))
      WITH CHECK (EXISTS (SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_card_templates.institution_id));
    CREATE POLICY report_cards_staff_read
      ON public.institution_report_cards FOR SELECT TO sage_app
      USING (public.sage_can_access_institution_report_card(
        institution_id,class_id,student_user_id,false));
    CREATE POLICY report_cards_student_published_read
      ON public.institution_report_cards FOR SELECT TO sage_app
      USING (status='published' AND public.sage_can_access_institution_report_card(
        institution_id,class_id,student_user_id,true));
    CREATE POLICY report_cards_staff_insert
      ON public.institution_report_cards FOR INSERT TO sage_app
      WITH CHECK (generated_by_user_id IN (
        SELECT id FROM public.users WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'
          AND institution_id=institution_report_cards.institution_id
      ) AND public.sage_can_access_institution_report_card(
        institution_id,class_id,student_user_id,false));
    CREATE POLICY report_cards_admin_update
      ON public.institution_report_cards FOR UPDATE TO sage_app
      USING (EXISTS (SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_cards.institution_id))
      WITH CHECK (EXISTS (SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_cards.institution_id));
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Published report cards are school academic records; do not drop them automatically."
    )
