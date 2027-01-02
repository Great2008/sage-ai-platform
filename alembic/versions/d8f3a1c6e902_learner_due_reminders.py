"""Generate idempotent in-app reminders for upcoming learner deadlines.

Revision ID: d8f3a1c6e902
Revises: a1e3c5d7f902
"""
from typing import Sequence, Union

from alembic import op

revision: str = "d8f3a1c6e902"
down_revision: Union[str, Sequence[str], None] = "a1e3c5d7f902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION public.sage_create_due_soon_notifications()
    RETURNS integer
    LANGUAGE plpgsql
    SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp
    AS $sage$
    DECLARE
      inserted_count integer;
    BEGIN
      INSERT INTO public.user_notifications (
        user_id, notification_type, title, message, action_url, source_key
      )
      SELECT
        student.id,
        'lesson_due_soon',
        'Lesson due soon',
        lesson.title || ' is due ' ||
          to_char(assignment.due_at AT TIME ZONE 'UTC', 'DD Mon YYYY at HH24:MI') ||
          ' UTC. Make time to complete it.',
        '/learning/lessons/' || lesson.id::text,
        'class-lesson:' || assignment.id::text || chr(58) || 'due-soon' || chr(58) ||
          to_char(assignment.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD')
      FROM public.class_lesson_assignments assignment
      JOIN public.institution_classes class
        ON class.id = assignment.class_id
       AND class.institution_id = assignment.institution_id
       AND class.is_active = true
      JOIN public.lessons lesson
        ON lesson.id = assignment.lesson_id
       AND lesson.institution_id = assignment.institution_id
       AND lesson.is_active = true
      JOIN public.student_enrolments enrolment
        ON enrolment.class_id = assignment.class_id
       AND enrolment.institution_id = assignment.institution_id
       AND enrolment.status = 'active'
      JOIN public.users student
        ON student.id = enrolment.student_user_id
       AND student.is_active = true
       AND student.role = 'student'
      LEFT JOIN public.student_profiles profile
        ON profile.user_id = student.id
      WHERE assignment.is_active = true
        AND assignment.due_at > now()
        AND assignment.due_at <= now() + interval '24 hours'
        AND (
          profile.id IS NULL
          OR NOT EXISTS (
            SELECT 1 FROM public.lesson_progress progress
            WHERE progress.student_id = profile.id
              AND progress.lesson_version_id = assignment.lesson_version_id
              AND progress.status = 'completed'
          )
        )
      ON CONFLICT (user_id, source_key) DO NOTHING;

      GET DIAGNOSTICS inserted_count = ROW_COUNT;
      RETURN inserted_count;
    END
    $sage$;

    REVOKE ALL ON FUNCTION public.sage_create_due_soon_notifications() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_create_due_soon_notifications() TO sage_app;
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.sage_create_due_soon_notifications();")
