"""Join the timetable migration head and preserve legacy KNOVA link operations.

Revision ID: f1a6c8d3e902
Revises: c8f3a1d7e205, c2f8a6d1e903
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f1a6c8d3e902"
down_revision: Union[str, Sequence[str], None] = ("c8f3a1d7e205", "c2f8a6d1e903")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The old class-code flow is still represented by live rows in
    # knova_student_links. Keep those links visible and revocable while the
    # newer school-roster flow uses knova_link_requests.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.sage_v2_integration_link_status(p_link_ref uuid)
        RETURNS TABLE (out_institution text, out_class text, out_status text)
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp AS $sage$
            SELECT i.name::text,
                   CASE WHEN r.status = 'active' THEN c.name::text ELSE requested.name::text END,
                   r.status
            FROM public.knova_link_requests r
            JOIN public.institutions i ON i.id = r.institution_id
            LEFT JOIN public.school_students s ON s.id = r.school_student_id
            LEFT JOIN public.institution_classes c ON c.id = s.class_id
            LEFT JOIN public.institution_classes requested ON requested.id = r.requested_class_id
            WHERE r.link_ref = p_link_ref
            UNION ALL
            SELECT i.name::text,
                   CASE WHEN l.status = 'active' THEN c.name::text END,
                   l.status
            FROM public.knova_student_links l
            JOIN public.institutions i ON i.id = l.institution_id
            JOIN public.institution_classes c ON c.id = l.class_id
            WHERE l.link_ref = p_link_ref
              AND NOT EXISTS (
                  SELECT 1 FROM public.knova_link_requests r
                  WHERE r.link_ref = p_link_ref
              )
            LIMIT 1
        $sage$;

        CREATE OR REPLACE FUNCTION public.sage_v2_integration_revoke_link(p_link_ref uuid)
        RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp AS $sage$
        BEGIN
            PERFORM 1 FROM public.knova_link_requests WHERE link_ref = p_link_ref;
            IF FOUND THEN
                UPDATE public.knova_link_requests
                SET status = 'revoked', revoked_at = now()
                WHERE link_ref = p_link_ref AND status IN ('pending_school', 'active');
                RETURN true;
            END IF;

            PERFORM 1 FROM public.knova_student_links WHERE link_ref = p_link_ref;
            IF NOT FOUND THEN
                RETURN false;
            END IF;
            UPDATE public.knova_student_links
            SET status = 'revoked', revoked_at = now()
            WHERE link_ref = p_link_ref AND status <> 'revoked';
            RETURN true;
        END
        $sage$;

        REVOKE ALL ON FUNCTION public.sage_v2_integration_link_status(uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_revoke_link(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_link_status(uuid) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_revoke_link(uuid) TO sage_app;
    """)


def downgrade() -> None:
    # Restore the pre-compatibility implementations without deleting legacy rows.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.sage_v2_integration_link_status(p_link_ref uuid)
        RETURNS TABLE (out_institution text, out_class text, out_status text)
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp AS $sage$
            SELECT i.name::text,
                   CASE WHEN r.status = 'active' THEN c.name::text ELSE requested.name::text END,
                   r.status
            FROM public.knova_link_requests r
            JOIN public.institutions i ON i.id = r.institution_id
            LEFT JOIN public.school_students s ON s.id = r.school_student_id
            LEFT JOIN public.institution_classes c ON c.id = s.class_id
            LEFT JOIN public.institution_classes requested ON requested.id = r.requested_class_id
            WHERE r.link_ref = p_link_ref
        $sage$;

        CREATE OR REPLACE FUNCTION public.sage_v2_integration_revoke_link(p_link_ref uuid)
        RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp AS $sage$
        BEGIN
            PERFORM 1 FROM public.knova_link_requests WHERE link_ref = p_link_ref;
            IF NOT FOUND THEN
                RETURN false;
            END IF;
            UPDATE public.knova_link_requests SET status = 'revoked', revoked_at = now()
            WHERE link_ref = p_link_ref AND status IN ('pending_school', 'active');
            RETURN true;
        END
        $sage$;

        REVOKE ALL ON FUNCTION public.sage_v2_integration_link_status(uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_revoke_link(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_link_status(uuid) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_revoke_link(uuid) TO sage_app;
    """)
