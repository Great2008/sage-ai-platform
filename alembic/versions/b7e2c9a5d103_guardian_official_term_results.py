"""Expose published official school term results to actively linked guardians.

Revision ID: b7e2c9a5d103
Revises: a6d9c2e5f801
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b7e2c9a5d103"
down_revision: Union[str, Sequence[str], None] = "a6d9c2e5f801"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      CREATE FUNCTION public.sage_guardian_published_term_results()
      RETURNS TABLE(out_id uuid, out_snapshot jsonb, out_published_at timestamptz)
      LANGUAGE sql STABLE SECURITY DEFINER
      SET search_path = pg_catalog, public, pg_temp
      AS $sage$
        SELECT
          md5(ss.id::text || ':' || r.academic_session_id::text || ':' || r.term)::uuid,
          jsonb_build_object(
            'school_name', i.name,
            'learner_name', ss.full_name,
            'class_name', c.name,
            'academic_session', ac.name,
            'term', r.term,
            'official_result', true,
            'subjects', jsonb_agg(jsonb_build_object(
              'subject', r.subject,
              'average_score', round((r.score / r.max_score) * 100, 2),
              'grade', '',
              'remark', coalesce(r.teacher_remark, ''),
              'score', r.score,
              'max_score', r.max_score
            ) ORDER BY r.subject),
            'overall_average', round(avg((r.score / r.max_score) * 100), 2),
            'overall_grade', NULL,
            'display', jsonb_build_object(
              'show_attendance', false,
              'show_class_position', false,
              'show_teacher_comment', false,
              'show_principal_comment', false,
              'show_behaviour', false,
              'show_skills', false,
              'show_next_term_begins', false
            )
          ),
          max(r.published_at)
        FROM public.institution_term_results r
        JOIN public.school_students ss
          ON ss.id = r.school_student_id
         AND ss.institution_id = r.institution_id
        JOIN public.institutions i ON i.id = r.institution_id AND i.is_active = true
        JOIN public.institution_classes c
          ON c.id = r.class_id AND c.institution_id = r.institution_id
        JOIN public.academic_sessions ac
          ON ac.id = r.academic_session_id AND ac.institution_id = r.institution_id
        JOIN public.knova_link_requests school_link
          ON school_link.school_student_id = ss.id
         AND school_link.institution_id = r.institution_id
         AND school_link.status = 'active'
        JOIN public.reads_guardian_school_access ga
          ON ga.knova_link_ref = school_link.link_ref
         AND ga.institution_id = r.institution_id
         AND ga.child_auth_user_id IS NOT NULL
         AND ga.guardian_auth_user_id::text = current_setting('sage.auth_user_id', true)
         AND ga.status = 'active'
        JOIN public.users child
          ON child.auth_user_id = ga.child_auth_user_id
         AND child.institution_id = r.institution_id
         AND child.role = 'student'
         AND child.is_active = true
        WHERE r.status = 'published'
          AND EXISTS (
            SELECT 1 FROM public.users guardian
            WHERE guardian.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND guardian.role = 'guardian'
              AND guardian.is_active = true
              AND guardian.institution_id IS NULL
          )
        GROUP BY ss.id, r.academic_session_id, r.term, c.id, ac.id, i.name, ss.full_name, c.name, ac.name
        ORDER BY max(r.published_at) DESC NULLS LAST
        LIMIT 100
      $sage$;

      REVOKE ALL ON FUNCTION public.sage_guardian_published_term_results() FROM PUBLIC;
      REVOKE ALL ON FUNCTION public.sage_guardian_published_term_results() FROM anon, authenticated, service_role;
      GRANT EXECUTE ON FUNCTION public.sage_guardian_published_term_results() TO sage_app;

      COMMENT ON FUNCTION public.sage_guardian_published_term_results() IS
        'Returns published official term results only for the authenticated guardian current active KNOVA child-school links. Draft, revoked-link and cross-school records are excluded.';
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Guardian academic records are sensitive; remove access only through a reviewed forward migration."
    )
