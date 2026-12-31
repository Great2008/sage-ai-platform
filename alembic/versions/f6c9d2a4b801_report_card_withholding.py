"""Allow schools to withhold report cards with an auditable reason.

Revision ID: f6c9d2a4b801
Revises: e4b8c2d6f901
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f6c9d2a4b801"
down_revision: Union[str, Sequence[str], None] = "e4b8c2d6f901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE public.institution_report_cards
      ADD COLUMN withheld_reason varchar(500),
      ADD COLUMN withheld_by_user_id uuid REFERENCES public.users(id) ON DELETE RESTRICT,
      ADD COLUMN withheld_at timestamptz,
      ADD COLUMN status_before_withholding varchar(16);

    ALTER TABLE public.institution_report_cards
      DROP CONSTRAINT IF EXISTS institution_report_cards_status_check;
    ALTER TABLE public.institution_report_cards
      ADD CONSTRAINT institution_report_cards_status_check
      CHECK (status IN ('draft','published','withheld'));

    ALTER TABLE public.institution_report_cards
      ADD CONSTRAINT institution_report_cards_withholding_state_check
      CHECK (
        (status = 'withheld'
          AND status_before_withholding IN ('draft','published')
          AND withheld_reason IS NOT NULL
          AND length(btrim(withheld_reason)) BETWEEN 10 AND 500
          AND withheld_by_user_id IS NOT NULL
          AND withheld_at IS NOT NULL)
        OR
        (status <> 'withheld'
          AND status_before_withholding IS NULL
          AND withheld_reason IS NULL
          AND withheld_by_user_id IS NULL
          AND withheld_at IS NULL)
      );


    ALTER TABLE public.institution_report_cards
      ADD CONSTRAINT uq_report_card_id_institution UNIQUE (id,institution_id);

    CREATE TABLE public.institution_report_card_withholding_events (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      report_card_id uuid NOT NULL,
      action varchar(16) NOT NULL CHECK (action IN ('withheld','released')),
      reason varchar(500) NOT NULL CHECK (length(btrim(reason)) BETWEEN 10 AND 500),
      actor_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      created_at timestamptz NOT NULL DEFAULT now(),
      FOREIGN KEY (report_card_id,institution_id)
        REFERENCES public.institution_report_cards(id,institution_id) ON DELETE RESTRICT
    );
    CREATE INDEX institution_report_card_withholding_history_idx
      ON public.institution_report_card_withholding_events(
        institution_id,report_card_id,created_at DESC
      );
    REVOKE ALL PRIVILEGES ON public.institution_report_card_withholding_events
      FROM PUBLIC, anon, authenticated, service_role;
    GRANT SELECT, INSERT ON public.institution_report_card_withholding_events TO sage_app;
    ALTER TABLE public.institution_report_card_withholding_events ENABLE ROW LEVEL SECURITY;
    CREATE POLICY report_card_withholding_events_admin_read
      ON public.institution_report_card_withholding_events FOR SELECT TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_card_withholding_events.institution_id
      ));
    CREATE POLICY report_card_withholding_events_admin_insert
      ON public.institution_report_card_withholding_events FOR INSERT TO sage_app
      WITH CHECK (EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role='institution_admin'
          AND actor.institution_id=institution_report_card_withholding_events.institution_id
          AND actor.id=actor_user_id
      ));


    CREATE FUNCTION public.sage_guard_report_card_teacher_update()
    RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
    SET search_path = public, pg_temp AS $sage$
    DECLARE actor_role text;
    BEGIN
      SELECT actor.role INTO actor_role
      FROM public.users actor
      WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND actor.is_active=true
        AND actor.institution_id=OLD.institution_id;

      IF actor_role='teacher' AND (
        NEW.id IS DISTINCT FROM OLD.id
        OR NEW.institution_id IS DISTINCT FROM OLD.institution_id
        OR NEW.template_id IS DISTINCT FROM OLD.template_id
        OR NEW.academic_session_id IS DISTINCT FROM OLD.academic_session_id
        OR NEW.class_id IS DISTINCT FROM OLD.class_id
        OR NEW.student_user_id IS DISTINCT FROM OLD.student_user_id
        OR NEW.term IS DISTINCT FROM OLD.term
        OR NEW.student_name IS DISTINCT FROM OLD.student_name
        OR NEW.class_name IS DISTINCT FROM OLD.class_name
        OR NEW.status IS DISTINCT FROM OLD.status
        OR NEW.generated_by_user_id IS DISTINCT FROM OLD.generated_by_user_id
        OR NEW.generated_at IS DISTINCT FROM OLD.generated_at
        OR NEW.published_at IS DISTINCT FROM OLD.published_at
        OR NEW.withheld_reason IS DISTINCT FROM OLD.withheld_reason
        OR NEW.withheld_by_user_id IS DISTINCT FROM OLD.withheld_by_user_id
        OR NEW.withheld_at IS DISTINCT FROM OLD.withheld_at
        OR NEW.status_before_withholding IS DISTINCT FROM OLD.status_before_withholding
      ) THEN
        RAISE EXCEPTION 'Teachers may only edit draft report-card content.';
      END IF;
      RETURN NEW;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_guard_report_card_teacher_update() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_guard_report_card_teacher_update() TO sage_app;
    CREATE TRIGGER institution_report_card_teacher_update_guard
      BEFORE UPDATE ON public.institution_report_cards
      FOR EACH ROW EXECUTE FUNCTION public.sage_guard_report_card_teacher_update();

    DROP POLICY IF EXISTS report_cards_admin_update ON public.institution_report_cards;
    CREATE POLICY report_cards_staff_draft_or_admin_update
      ON public.institution_report_cards FOR UPDATE TO sage_app
      USING (
        public.sage_can_access_institution_report_card(
          institution_id,class_id,student_user_id,false
        )
        AND (
          status = 'draft'
          OR EXISTS (
            SELECT 1 FROM public.users actor
            WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND actor.is_active=true AND actor.role='institution_admin'
              AND actor.institution_id=institution_report_cards.institution_id
          )
        )
      )
      WITH CHECK (
        public.sage_can_access_institution_report_card(
          institution_id,class_id,student_user_id,false
        )
        AND (
          (status = 'draft' AND EXISTS (
            SELECT 1 FROM public.users actor
            WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND actor.is_active=true AND actor.role IN ('institution_admin','teacher')
              AND actor.institution_id=institution_report_cards.institution_id
          ))
          OR
          (status IN ('published','withheld') AND EXISTS (
            SELECT 1 FROM public.users actor
            WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND actor.is_active=true AND actor.role='institution_admin'
              AND actor.institution_id=institution_report_cards.institution_id
          ))
        )
      );
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Withholding decisions are auditable school records; do not remove them automatically."
    )
