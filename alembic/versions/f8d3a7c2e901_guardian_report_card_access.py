"""Expose only published, actively linked learner report cards to guardians.

Revision ID: f8d3a7c2e901
Revises: f6c9d2a4b801, f7c2a9d4e610
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f8d3a7c2e901"
down_revision: Union[str, Sequence[str], None] = (
    "f6c9d2a4b801",
    "f7c2a9d4e610",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION public.sage_guardian_published_report_cards()
    RETURNS TABLE(out_id uuid, out_snapshot jsonb, out_published_at timestamptz)
    LANGUAGE sql
    STABLE
    SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp
    AS $sage$
      SELECT rc.id, rc.snapshot, rc.published_at
      FROM public.institution_report_cards rc
      JOIN public.users child
        ON child.id = rc.student_user_id
       AND child.is_active = true
       AND child.role = 'student'
       AND child.institution_id = rc.institution_id
      JOIN public.reads_guardian_school_access ga
        ON ga.child_auth_user_id = child.auth_user_id
       AND ga.institution_id = rc.institution_id
       AND ga.status = 'active'
      JOIN public.knova_link_requests school_link
        ON school_link.link_ref = ga.knova_link_ref
       AND school_link.institution_id = ga.institution_id
       AND school_link.status = 'active'
      WHERE rc.status = 'published'
        AND EXISTS (
          SELECT 1
          FROM public.users guardian
          WHERE guardian.auth_user_id::text =
                current_setting('sage.auth_user_id', true)
            AND guardian.role = 'guardian'
            AND guardian.is_active = true
            AND guardian.institution_id IS NULL
        )
      ORDER BY rc.published_at DESC NULLS LAST, rc.generated_at DESC
      LIMIT 100
    $sage$;

    REVOKE ALL ON FUNCTION public.sage_guardian_published_report_cards() FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.sage_guardian_published_report_cards() FROM anon, authenticated, service_role;
    GRANT EXECUTE ON FUNCTION public.sage_guardian_published_report_cards() TO sage_app;

    COMMENT ON FUNCTION public.sage_guardian_published_report_cards() IS
      'Returns only published report snapshots for the authenticated READS guardian active child-school links. Withheld, draft, revoked-link, inactive-child and cross-school records are excluded.';
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Guardian academic records are sensitive; remove access only through a reviewed forward migration."
    )
