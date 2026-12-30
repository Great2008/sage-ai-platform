"""Persistent user notifications for learner assignment events.

Revision ID: c7e2a9f4b610
Revises: f9d2b6a4c8e1
"""
from typing import Sequence, Union

from alembic import op

revision: str = "c7e2a9f4b610"
down_revision: Union[str, Sequence[str], None] = "f9d2b6a4c8e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.user_notifications (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
      notification_type varchar(40) NOT NULL,
      title varchar(180) NOT NULL,
      message text NOT NULL,
      action_url varchar(500),
      source_key varchar(240) NOT NULL,
      read_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT uq_user_notifications_source UNIQUE(user_id, source_key)
    );
    CREATE INDEX ix_user_notifications_user_created
      ON public.user_notifications(user_id, created_at DESC);
    GRANT SELECT, INSERT, UPDATE, DELETE ON public.user_notifications TO sage_app;
    ALTER TABLE public.user_notifications ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_notifications_select_own ON public.user_notifications
      FOR SELECT TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id = user_notifications.user_id
          AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND u.is_active = true
      ));
    CREATE POLICY user_notifications_update_own ON public.user_notifications
      FOR UPDATE TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id = user_notifications.user_id
          AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND u.is_active = true
      ))
      WITH CHECK (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id = user_notifications.user_id
          AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND u.is_active = true
      ));
    CREATE POLICY user_notifications_insert_school_assignment ON public.user_notifications
      FOR INSERT TO sage_app
      WITH CHECK (notification_type = 'lesson_assigned' AND EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id = user_notifications.user_id AND u.is_active = true
      ));
    """)
    

def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.user_notifications;")
