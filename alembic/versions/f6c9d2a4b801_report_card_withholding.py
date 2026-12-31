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
