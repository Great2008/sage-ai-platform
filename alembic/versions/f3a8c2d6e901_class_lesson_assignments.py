"""Create institution-scoped class lesson assignments with learner read access.

Revision ID: f3a8c2d6e901
Revises: f2a6c8d3e904
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f3a8c2d6e901"
down_revision: Union[str, Sequence[str], None] = "f2a6c8d3e904"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.class_lesson_assignments (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      class_id uuid NOT NULL,
      lesson_id uuid NOT NULL REFERENCES public.lessons(id) ON DELETE RESTRICT,
      lesson_version_id uuid NOT NULL REFERENCES public.lesson_versions(id) ON DELETE RESTRICT,
      assigned_by_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
      due_at timestamptz,
      is_active boolean NOT NULL DEFAULT true,
      assigned_at timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT fk_class_lesson_assignment_class_scope
        FOREIGN KEY (class_id,institution_id)
        REFERENCES public.institution_classes(id,institution_id) ON DELETE RESTRICT,
      CONSTRAINT uq_class_lesson_assignments_class_version
        UNIQUE (class_id,lesson_version_id)
    );
    CREATE INDEX ix_class_lesson_assignments_class_active
      ON public.class_lesson_assignments(class_id,is_active);
    CREATE INDEX ix_class_lesson_assignments_institution
      ON public.class_lesson_assignments(institution_id,assigned_at);

    REVOKE ALL PRIVILEGES ON TABLE public.class_lesson_assignments
      FROM PUBLIC,anon,authenticated,service_role;
    GRANT SELECT,INSERT,UPDATE ON TABLE public.class_lesson_assignments TO sage_app;
    ALTER TABLE public.class_lesson_assignments ENABLE ROW LEVEL SECURITY;

    CREATE POLICY sage_class_lesson_assignments_select
      ON public.class_lesson_assignments FOR SELECT TO sage_app
      USING (
        EXISTS (
          SELECT 1 FROM public.users actor
          WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND actor.is_active=true
            AND actor.institution_id=class_lesson_assignments.institution_id
            AND (
              actor.role='institution_admin'
              OR (actor.role='teacher' AND EXISTS (
                SELECT 1 FROM public.teaching_assignments ta
                JOIN public.lessons l ON l.id=class_lesson_assignments.lesson_id
                WHERE ta.class_id=class_lesson_assignments.class_id
                  AND ta.institution_id=class_lesson_assignments.institution_id
                  AND ta.teacher_user_id=actor.id AND ta.is_active=true
                  AND ta.subject=l.subject
              ))
              OR (actor.role='student' AND EXISTS (
                SELECT 1 FROM public.student_enrolments se
                WHERE se.class_id=class_lesson_assignments.class_id
                  AND se.institution_id=class_lesson_assignments.institution_id
                  AND se.student_user_id=actor.id AND se.status='active'
              ))
            )
        )
      );

    CREATE POLICY sage_class_lesson_assignments_write
      ON public.class_lesson_assignments FOR ALL TO sage_app
      USING (
        EXISTS (
          SELECT 1 FROM public.users actor
          JOIN public.lessons l ON l.id=class_lesson_assignments.lesson_id
          WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND actor.is_active=true
            AND actor.institution_id=class_lesson_assignments.institution_id
            AND actor.role IN ('institution_admin','teacher')
            AND (
              actor.role='institution_admin'
              OR EXISTS (
                SELECT 1 FROM public.teaching_assignments ta
                WHERE ta.class_id=class_lesson_assignments.class_id
                  AND ta.institution_id=class_lesson_assignments.institution_id
                  AND ta.teacher_user_id=actor.id AND ta.is_active=true
                  AND ta.subject=l.subject
              )
            )
        )
      )
      WITH CHECK (
        EXISTS (
          SELECT 1 FROM public.users actor
          JOIN public.institution_classes c
            ON c.id=class_lesson_assignments.class_id
           AND c.institution_id=class_lesson_assignments.institution_id
          JOIN public.lessons l
            ON l.id=class_lesson_assignments.lesson_id
           AND l.institution_id=class_lesson_assignments.institution_id
          JOIN public.lesson_versions lv
            ON lv.id=class_lesson_assignments.lesson_version_id
           AND lv.lesson_id=l.id AND lv.status='published'
          WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND actor.is_active=true
            AND actor.institution_id=class_lesson_assignments.institution_id
            AND actor.id=class_lesson_assignments.assigned_by_user_id
            AND actor.role IN ('institution_admin','teacher')
            AND (
              actor.role='institution_admin'
              OR EXISTS (
                SELECT 1 FROM public.teaching_assignments ta
                WHERE ta.class_id=c.id AND ta.institution_id=c.institution_id
                  AND ta.teacher_user_id=actor.id AND ta.is_active=true
                  AND ta.subject=l.subject
              )
            )
        )
      );

    -- Teachers and school administrators may review progress only for lessons
    -- assigned to their institution's active classes. The SECURITY DEFINER
    -- helper avoids widening student_profiles or lesson_progress self-access.
    CREATE OR REPLACE FUNCTION public.sage_can_view_class_lesson_progress(
      p_student_profile uuid,p_lesson_version uuid
    ) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1
        FROM public.student_profiles sp
        JOIN public.users learner ON learner.id=sp.user_id
          AND learner.role='student' AND learner.is_active=true
        JOIN public.student_enrolments se ON se.student_user_id=learner.id
          AND se.status='active'
        JOIN public.class_lesson_assignments cla ON cla.class_id=se.class_id
          AND cla.institution_id=se.institution_id
          AND cla.lesson_version_id=p_lesson_version AND cla.is_active=true
        JOIN public.lessons l ON l.id=cla.lesson_id AND l.is_active=true
        JOIN public.lesson_versions lv ON lv.id=cla.lesson_version_id
          AND lv.status='published'
        JOIN public.users actor ON actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.institution_id=se.institution_id
        WHERE sp.id=p_student_profile
          AND (
            actor.role='institution_admin'
            OR (actor.role='teacher' AND EXISTS (
              SELECT 1 FROM public.teaching_assignments ta
              WHERE ta.class_id=cla.class_id AND ta.institution_id=cla.institution_id
                AND ta.teacher_user_id=actor.id AND ta.is_active=true
                AND ta.subject=l.subject
            ))
          )
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_view_class_lesson_progress(uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_view_class_lesson_progress(uuid,uuid) TO sage_app;

    CREATE POLICY sage_lesson_progress_class_staff_select
      ON public.lesson_progress FOR SELECT TO sage_app
      USING (public.sage_can_view_class_lesson_progress(student_id,lesson_version_id));
    """)


def downgrade() -> None:
    op.execute("""
      DROP POLICY IF EXISTS sage_lesson_progress_class_staff_select ON public.lesson_progress;
      DROP FUNCTION IF EXISTS public.sage_can_view_class_lesson_progress(uuid,uuid);
      DROP TABLE IF EXISTS public.class_lesson_assignments;
    """)
