"""Parent self-service temporary child collector authorisations.

Revision ID: f9d2b6a4c8e1
Revises: f4c6d8e0a213
"""
from typing import Sequence, Union
from alembic import op

revision: str = "f9d2b6a4c8e1"
down_revision: Union[str, Sequence[str], None] = "f4c6d8e0a213"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE POLICY reads_guardian_collector_parent_select
      ON public.reads_guardian_collector_authorizations FOR SELECT TO sage_app
      USING (guardian_auth_user_id::text=current_setting('sage.auth_user_id',true));

    CREATE FUNCTION public.sage_parent_list_collectors(p_school uuid)
    RETURNS TABLE(
      authorization_id uuid,child_auth_user_id uuid,child_name text,
      collector_name text,collector_reads_user_id text,
      valid_from timestamptz,valid_until timestamptz,
      max_uses integer,uses integer,status text,created_at timestamptz
    )
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT a.id,a.child_auth_user_id,child.full_name,collector.full_name,
             identity.reads_user_id,a.valid_from,a.valid_until,a.max_uses,a.uses,a.status,a.created_at
      FROM public.reads_guardian_collector_authorizations a
      JOIN public.users child ON child.auth_user_id=a.child_auth_user_id
      JOIN public.users collector ON collector.auth_user_id=a.collector_auth_user_id
      LEFT JOIN public.reads_identity_credentials identity ON identity.auth_user_id=a.collector_auth_user_id
      WHERE a.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND a.institution_id=p_school
      ORDER BY a.created_at DESC
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_list_collectors(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_list_collectors(uuid) TO sage_app;

    CREATE FUNCTION public.sage_parent_revoke_collector(p_authorization uuid)
    RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_id uuid;
    BEGIN
      UPDATE public.reads_guardian_collector_authorizations
        SET status='revoked',revoked_at=now()
        WHERE id=p_authorization
          AND guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND status IN ('pending_school','active')
        RETURNING id INTO v_id;
      RETURN v_id IS NOT NULL;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_revoke_collector(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_revoke_collector(uuid) TO sage_app;

    CREATE FUNCTION public.sage_revoke_collectors_on_guardian_unlink()
    RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    BEGIN
      IF OLD.status='active' AND NEW.status<>'active' THEN
        UPDATE public.reads_guardian_collector_authorizations
          SET status='revoked',revoked_at=now()
          WHERE guardian_auth_user_id=NEW.guardian_auth_user_id
            AND child_auth_user_id=NEW.child_auth_user_id
            AND institution_id=NEW.institution_id
            AND status IN ('pending_school','active');
      END IF;
      RETURN NEW;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_revoke_collectors_on_guardian_unlink() FROM PUBLIC;
    CREATE TRIGGER reads_revoke_collectors_on_guardian_unlink
      AFTER UPDATE OF status ON public.reads_guardian_school_access
      FOR EACH ROW EXECUTE FUNCTION public.sage_revoke_collectors_on_guardian_unlink();
    """)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER IF EXISTS reads_revoke_collectors_on_guardian_unlink ON public.reads_guardian_school_access;
    DROP FUNCTION IF EXISTS public.sage_revoke_collectors_on_guardian_unlink();
    DROP FUNCTION IF EXISTS public.sage_parent_revoke_collector(uuid);
    DROP FUNCTION IF EXISTS public.sage_parent_list_collectors(uuid);
    DROP POLICY IF EXISTS reads_guardian_collector_parent_select ON public.reads_guardian_collector_authorizations;
    """)
