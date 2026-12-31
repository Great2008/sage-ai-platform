"""Guardian self-service collector management and KNOVA integration controls.

Revision ID: f2a6c8d3e904
Revises: f1a6c8d3e902
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f2a6c8d3e904"
down_revision: Union[str, Sequence[str], None] = "f1a6c8d3e902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE OR REPLACE FUNCTION public.sage_parent_sms_schools()
    RETURNS TABLE(institution_id uuid, school_name text, child_count bigint)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT i.id,i.name::text,count(DISTINCT ga.child_auth_user_id)
      FROM public.reads_guardian_school_access ga
      JOIN public.institutions i ON i.id=ga.institution_id AND i.is_active=true
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.status='active'
      GROUP BY i.id,i.name
      ORDER BY i.name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_schools() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_schools() TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_parent_sms_children(p_school uuid)
    RETURNS TABLE(out_child_auth_user_id uuid,out_child_name text,out_school_link_ref uuid)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT ga.child_auth_user_id,child.full_name::text,ga.knova_link_ref
      FROM public.reads_guardian_school_access ga
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.institution_id=p_school AND ga.status='active'
      ORDER BY child.full_name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_children(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_children(uuid) TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_parent_list_collectors(p_school uuid)
    RETURNS TABLE(
      authorization_id uuid,child_auth_user_id uuid,child_name text,
      collector_name text,collector_reads_user_id text,
      valid_from timestamptz,valid_until timestamptz,
      max_uses integer,uses integer,status text,created_at timestamptz
    )
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT a.id,a.child_auth_user_id,child.full_name::text,
             collector.full_name::text,identity.reads_user_id,
             a.valid_from,a.valid_until,a.max_uses,a.uses,a.status::text,a.created_at
      FROM public.reads_guardian_collector_authorizations a
      JOIN public.users child ON child.auth_user_id=a.child_auth_user_id
      JOIN public.users collector ON collector.auth_user_id=a.collector_auth_user_id
      LEFT JOIN public.reads_identity_credentials identity
        ON identity.auth_user_id=a.collector_auth_user_id
      WHERE a.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND a.institution_id=p_school
      ORDER BY a.created_at DESC
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_list_collectors(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_list_collectors(uuid) TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_parent_revoke_collector(p_authorization uuid)
    RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_school uuid;
    BEGIN
      UPDATE public.reads_guardian_collector_authorizations
        SET status='revoked',revoked_at=now()
        WHERE id=p_authorization
          AND guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND status IN ('pending_school','active')
        RETURNING institution_id INTO v_school;
      IF v_school IS NULL THEN RETURN false; END IF;
      INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,outcome,details)
      VALUES(v_school,current_setting('sage.auth_user_id',true)::uuid,
        'permission_changed','success',
        jsonb_build_object('action','parent_revoked_collector','authorization_id',p_authorization));
      RETURN true;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_revoke_collector(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_revoke_collector(uuid) TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_list_guardian_collectors(p_guardian uuid)
    RETURNS TABLE(
      out_id uuid,out_institution_id uuid,out_school_name text,
      out_child_name text,out_collector_name text,out_collector_reads_id text,
      out_valid_from timestamptz,out_valid_until timestamptz,
      out_max_uses integer,out_uses integer,out_status text,out_created_at timestamptz
    )
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT a.id,a.institution_id,i.name::text,child.full_name::text,
             collector.full_name::text,ci.reads_user_id,
             a.valid_from,a.valid_until,a.max_uses,a.uses,a.status::text,a.created_at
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

    CREATE OR REPLACE FUNCTION public.sage_revoke_guardian_collector(
      p_guardian uuid,p_authorization uuid
    ) RETURNS TABLE(out_id uuid,out_institution_id uuid)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_id uuid; v_school uuid;
    BEGIN
      UPDATE public.reads_guardian_collector_authorizations a
        SET status='revoked',revoked_at=now()
        WHERE a.id=p_authorization AND a.guardian_auth_user_id=p_guardian
          AND a.status IN ('pending_school','active')
        RETURNING a.id,a.institution_id INTO v_id,v_school;
      IF v_id IS NULL THEN RETURN; END IF;
      INSERT INTO public.reads_id_card_events
        (institution_id,actor_auth_user_id,event_type,outcome,details)
      VALUES(v_school,p_guardian,'permission_changed','success',
        jsonb_build_object('action','guardian_revoked_collector','authorization_id',v_id));
      RETURN QUERY SELECT v_id,v_school;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_revoke_guardian_collector(uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_revoke_guardian_collector(uuid,uuid) TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_confirm_collector_handover(
      p_authorization uuid,p_school uuid,p_child uuid,p_actor uuid
    )
    RETURNS TABLE(guardian_auth_user_id uuid,collector_auth_user_id uuid,
      child_auth_user_id uuid,uses integer,max_uses integer,status text)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM public.users
        WHERE auth_user_id=p_actor AND institution_id=p_school
          AND role IN ('institution_admin','teacher') AND is_active=true) THEN
        RETURN;
      END IF;
      RETURN QUERY
      UPDATE public.reads_guardian_collector_authorizations a
        SET uses=a.uses+1,
            status=CASE WHEN a.uses+1>=a.max_uses THEN 'exhausted' ELSE a.status END
        WHERE a.id=p_authorization AND a.institution_id=p_school
          AND a.child_auth_user_id=p_child AND a.status='active'
          AND a.valid_from<=now() AND a.valid_until>now() AND a.uses<a.max_uses
        RETURNING a.guardian_auth_user_id,a.collector_auth_user_id,
          a.child_auth_user_id,a.uses,a.max_uses,a.status::text;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_confirm_collector_handover(uuid,uuid,uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_confirm_collector_handover(uuid,uuid,uuid,uuid) TO sage_app;

    CREATE OR REPLACE FUNCTION public.sage_revoke_collectors_on_guardian_unlink()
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
    DROP TRIGGER IF EXISTS reads_revoke_collectors_on_guardian_unlink
      ON public.reads_guardian_school_access;
    CREATE TRIGGER reads_revoke_collectors_on_guardian_unlink
      AFTER UPDATE OF status ON public.reads_guardian_school_access
      FOR EACH ROW EXECUTE FUNCTION public.sage_revoke_collectors_on_guardian_unlink();

    CREATE OR REPLACE FUNCTION public.sage_request_guardian_collector(
      p_guardian uuid,p_child uuid,p_school_link uuid,p_collector_reads_id text,
      p_credential_hash text,p_valid_from timestamptz,p_valid_until timestamptz,p_max_uses integer
    )
    RETURNS TABLE(out_authorization_id uuid,out_institution_id uuid)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_school uuid; v_collector uuid; v_id uuid;
    BEGIN
      SELECT institution_id INTO v_school FROM public.knova_link_requests
        WHERE link_ref=p_school_link AND status='active';
      IF v_school IS NULL THEN
        SELECT institution_id INTO v_school FROM public.knova_student_links
          WHERE link_ref=p_school_link AND status='active';
      END IF;
      IF v_school IS NULL OR NOT EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access
        WHERE guardian_auth_user_id=p_guardian AND child_auth_user_id=p_child
          AND institution_id=v_school AND knova_link_ref=p_school_link AND status='active'
      ) THEN
        RAISE EXCEPTION 'guardian_child_school_access_missing' USING ERRCODE='42501';
      END IF;
      SELECT c.auth_user_id INTO v_collector
      FROM public.reads_identity_credentials c
      JOIN public.users u ON u.auth_user_id=c.auth_user_id AND u.is_active
      WHERE c.reads_user_id=p_collector_reads_id;
      IF v_collector IS NULL OR v_collector IN (p_guardian,p_child) THEN
        RAISE EXCEPTION 'collector_identity_invalid' USING ERRCODE='22023';
      END IF;
      IF p_valid_from < now()-interval '5 minutes' OR p_valid_until <= p_valid_from
         OR p_valid_until > p_valid_from + interval '30 days'
         OR p_max_uses NOT BETWEEN 1 AND 20 THEN
        RAISE EXCEPTION 'collector_authorization_window_invalid' USING ERRCODE='22023';
      END IF;
      INSERT INTO public.reads_guardian_collector_authorizations(
        guardian_auth_user_id,child_auth_user_id,collector_auth_user_id,credential_hash,
        institution_id,valid_from,valid_until,max_uses,status
      ) VALUES(p_guardian,p_child,v_collector,p_credential_hash,v_school,
        p_valid_from,p_valid_until,p_max_uses,'pending_school')
      RETURNING id INTO v_id;
      RETURN QUERY SELECT v_id,v_school;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_request_guardian_collector(uuid,uuid,uuid,text,text,timestamptz,timestamptz,integer) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_request_guardian_collector(uuid,uuid,uuid,text,text,timestamptz,timestamptz,integer) TO sage_app;
    """)


def downgrade() -> None:
    # Restore the original collector request validation before removing the new self-service functions.
    op.execute("""
    CREATE OR REPLACE FUNCTION public.sage_request_guardian_collector(
      p_guardian uuid,p_child uuid,p_school_link uuid,p_collector_reads_id text,
      p_credential_hash text,p_valid_from timestamptz,p_valid_until timestamptz,p_max_uses integer
    )
    RETURNS TABLE(out_authorization_id uuid,out_institution_id uuid)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_school uuid; v_collector uuid; v_id uuid;
    BEGIN
      SELECT institution_id INTO v_school FROM public.knova_link_requests
      WHERE link_ref=p_school_link AND status='active';
      IF v_school IS NULL OR NOT EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access
        WHERE guardian_auth_user_id=p_guardian AND child_auth_user_id=p_child
          AND institution_id=v_school AND knova_link_ref=p_school_link AND status='active'
      ) THEN
        RAISE EXCEPTION 'guardian_child_school_access_missing' USING ERRCODE='42501';
      END IF;
      SELECT c.auth_user_id INTO v_collector
      FROM public.reads_identity_credentials c
      JOIN public.users u ON u.auth_user_id=c.auth_user_id AND u.is_active
      WHERE c.reads_user_id=p_collector_reads_id;
      IF v_collector IS NULL OR v_collector IN (p_guardian,p_child) THEN
        RAISE EXCEPTION 'collector_identity_invalid' USING ERRCODE='22023';
      END IF;
      IF p_valid_from < now()-interval '5 minutes' OR p_valid_until <= p_valid_from
         OR p_valid_until > p_valid_from + interval '30 days'
         OR p_max_uses NOT BETWEEN 1 AND 20 THEN
        RAISE EXCEPTION 'collector_authorization_window_invalid' USING ERRCODE='22023';
      END IF;
      INSERT INTO public.reads_guardian_collector_authorizations(
        guardian_auth_user_id,child_auth_user_id,collector_auth_user_id,credential_hash,
        institution_id,valid_from,valid_until,max_uses,status
      ) VALUES(p_guardian,p_child,v_collector,p_credential_hash,v_school,
        p_valid_from,p_valid_until,p_max_uses,'pending_school')
      RETURNING id INTO v_id;
      RETURN QUERY SELECT v_id,v_school;
    END
    $sage$;
    """)
    # Keep authorisation rows intact. Remove only the new management functions and trigger.
    op.execute("""
    DROP TRIGGER IF EXISTS reads_revoke_collectors_on_guardian_unlink
      ON public.reads_guardian_school_access;
    DROP FUNCTION IF EXISTS public.sage_revoke_collectors_on_guardian_unlink();
    DROP FUNCTION IF EXISTS public.sage_confirm_collector_handover(uuid,uuid,uuid,uuid);
    DROP FUNCTION IF EXISTS public.sage_revoke_guardian_collector(uuid,uuid);
    DROP FUNCTION IF EXISTS public.sage_list_guardian_collectors(uuid);
    DROP FUNCTION IF EXISTS public.sage_parent_revoke_collector(uuid);
    DROP FUNCTION IF EXISTS public.sage_parent_list_collectors(uuid);
    DROP FUNCTION IF EXISTS public.sage_parent_sms_children(uuid);
    DROP FUNCTION IF EXISTS public.sage_parent_sms_schools();
    """)
