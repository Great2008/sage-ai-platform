"""Add private in-app notifications for class lesson assignments.

Revision ID: f4b9d3e7a102
Revises: f3a8c2d6e901
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f4b9d3e7a102"
down_revision: Union[str, Sequence[str], None] = "f3a8c2d6e901"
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
      CONSTRAINT uq_user_notifications_source UNIQUE(user_id,source_key)
    );
    CREATE INDEX ix_user_notifications_user_created
      ON public.user_notifications(user_id,created_at DESC);
    REVOKE ALL PRIVILEGES ON TABLE public.user_notifications
      FROM PUBLIC,anon,authenticated,service_role;
    GRANT SELECT,INSERT,UPDATE ON public.user_notifications TO sage_app;
    ALTER TABLE public.user_notifications ENABLE ROW LEVEL SECURITY;

    CREATE POLICY user_notifications_select_own
      ON public.user_notifications FOR SELECT TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id=user_notifications.user_id
          AND u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true
      ));

    CREATE POLICY user_notifications_update_own
      ON public.user_notifications FOR UPDATE TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id=user_notifications.user_id
          AND u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true
      ))
      WITH CHECK (EXISTS (
        SELECT 1 FROM public.users u
        WHERE u.id=user_notifications.user_id
          AND u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.is_active=true
      ));

    CREATE POLICY user_notifications_insert_class_assignment
      ON public.user_notifications FOR INSERT TO sage_app
      WITH CHECK (
        user_notifications.notification_type='lesson_assigned'
        AND EXISTS (
          SELECT 1
          FROM public.users actor
          JOIN public.class_lesson_assignments cla
            ON cla.id::text=split_part(user_notifications.source_key,':',2)
          JOIN public.lessons l ON l.id=cla.lesson_id
          JOIN public.student_enrolments se
            ON se.class_id=cla.class_id
           AND se.institution_id=cla.institution_id
           AND se.student_user_id=user_notifications.user_id
           AND se.status='active'
          JOIN public.users recipient
            ON recipient.id=se.student_user_id
           AND recipient.role='student' AND recipient.is_active=true
          WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND actor.is_active=true
            AND actor.institution_id=cla.institution_id
            AND actor.role IN ('institution_admin','teacher')
            AND cla.is_active=true
            AND user_notifications.source_key LIKE 'class-lesson:%'
            AND (
              actor.role='institution_admin'
              OR EXISTS (
                SELECT 1 FROM public.teaching_assignments ta
                WHERE ta.class_id=cla.class_id
                  AND ta.institution_id=cla.institution_id
                  AND ta.teacher_user_id=actor.id AND ta.is_active=true
                  AND ta.subject=l.subject
              )
            )
        )
      );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.user_notifications;")
