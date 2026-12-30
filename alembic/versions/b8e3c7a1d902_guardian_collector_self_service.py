"""Parent-side collector visibility and revocation for READS safeguarding."""
from typing import Sequence, Union

from alembic import op

revision: str = "b8e3c7a1d902"
down_revision: Union[str, Sequence[str], None] = "d4a7c9e2f601"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION public.sage_list_guardian_collectors(p_guardian uuid)
    RETURNS TABLE(
      out_id uuid,
      out_institution_id uuid,
      out_school_name text,
      out_child_name text,
      out_collector_name text,
      out_collector_reads_id text,
      out_valid_from timestamptz,
      out_valid_until timestamptz,
      out_max_uses integer,
      out_uses integer,
      out_status text,
      out_created_at timestamptz
    )
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp AS $sage$
      SELECT a.id, a.institution_id, i.name::text, child.full_name::text,
             collector.full_name::text, ci.reads_user_id,
             a.valid_from, a.valid_until, a.max_uses, a.uses,
             a.status::text, a.created_at
      FROM public.reads_guardian_collector_authorizations a
      JOIN public.institutions i ON i.id=a.institution_id
      LEFT JOIN public.users child ON child.auth_user_id=a.child_auth_user_id
      LEFT JOIN public.users collector ON collector.auth_user_id=a.collector_auth_user_id
      LEFT JOIN public.reads_identity_credentials ci ON ci.auth_user_id=a.collector_auth_user_id
      WHERE a.guardian_auth_user_id=p_guardian
      ORDER BY a.created_at DESC
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_list_guardian_collectors(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_list_guardian_collectors(uuid) TO sage_app;

    CREATE FUNCTION public.sage_revoke_guardian_collector(
      p_guardian uuid, p_authorization uuid
    ) RETURNS TABLE(out_id uuid,out_institution_id uuid)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp AS $sage$
    BEGIN
      RETURN QUERY
      UPDATE public.reads_guardian_collector_authorizations a
      SET status='revoked', revoked_at=now()
      WHERE a.id=p_authorization AND a.guardian_auth_user_id=p_guardian
        AND a.status IN ('pending_school','active')
      RETURNING a.id,a.institution_id;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_revoke_guardian_collector(uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_revoke_guardian_collector(uuid,uuid) TO sage_app;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION IF EXISTS public.sage_revoke_guardian_collector(uuid,uuid);
    DROP FUNCTION IF EXISTS public.sage_list_guardian_collectors(uuid);
    """)
