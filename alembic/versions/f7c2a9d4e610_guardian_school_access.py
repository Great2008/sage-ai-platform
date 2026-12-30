"""Verified KNOVA guardian-to-school access for READS family cards.

Revision ID: f7c2a9d4e610
Revises: e4f7a2c9d610
"""
from typing import Sequence, Union
from alembic import op

revision: str = "f7c2a9d4e610"
down_revision: Union[str, Sequence[str], None] = "e4f7a2c9d610"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_guardian_school_access (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      guardian_auth_user_id uuid NOT NULL,
      child_auth_user_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      knova_link_ref uuid NOT NULL,
      guardian_link_ref uuid NOT NULL,
      status varchar(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked')),
      verified_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (guardian_auth_user_id, child_auth_user_id, institution_id),
      CHECK (guardian_auth_user_id <> child_auth_user_id)
    );
    CREATE INDEX reads_guardian_school_access_child_idx
      ON public.reads_guardian_school_access(institution_id, child_auth_user_id, status);

    CREATE TABLE public.reads_guardian_collector_authorizations (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      guardian_auth_user_id uuid NOT NULL,
      child_auth_user_id uuid NOT NULL,
      collector_auth_user_id uuid NOT NULL,
      credential_hash text NOT NULL UNIQUE,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      valid_from timestamptz NOT NULL,
      valid_until timestamptz NOT NULL,
      max_uses integer NOT NULL DEFAULT 1 CHECK (max_uses BETWEEN 1 AND 20),
      uses integer NOT NULL DEFAULT 0 CHECK (uses >= 0),
      status varchar(20) NOT NULL DEFAULT 'pending_school'
        CHECK (status IN ('pending_school','active','revoked','expired','exhausted','rejected')),
      approved_by uuid,
      approved_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now(),
      revoked_at timestamptz,
      CHECK (valid_until > valid_from),
      CHECK (guardian_auth_user_id <> child_auth_user_id),
      CHECK (collector_auth_user_id <> child_auth_user_id)
    );
    CREATE INDEX reads_guardian_collector_school_idx
      ON public.reads_guardian_collector_authorizations(institution_id,status,valid_until);

    CREATE TABLE public.reads_pickup_verification_challenges (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      authorization_id uuid REFERENCES public.reads_guardian_collector_authorizations(id) ON DELETE RESTRICT,
      guardian_auth_user_id uuid,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      child_auth_user_id uuid NOT NULL,
      actor_auth_user_id uuid NOT NULL,
      expires_at timestamptz NOT NULL,
      consumed_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX reads_pickup_challenges_lookup
      ON public.reads_pickup_verification_challenges(institution_id,actor_auth_user_id,expires_at);

    CREATE UNIQUE INDEX reads_parent_one_active_family_card
      ON public.reads_id_cards(auth_user_id)
      WHERE category='parent' AND institution_id IS NULL AND status='active';

    GRANT SELECT, INSERT, UPDATE ON public.reads_guardian_school_access TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_guardian_collector_authorizations TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_pickup_verification_challenges TO sage_app;
    ALTER TABLE public.reads_pickup_verification_challenges ENABLE ROW LEVEL SECURITY;
    CREATE POLICY reads_pickup_challenges_school_staff
      ON public.reads_pickup_verification_challenges FOR ALL TO sage_app
      USING (public.sage_can_access_school(institution_id))
      WITH CHECK (public.sage_can_access_school(institution_id));

    ALTER TABLE public.reads_guardian_school_access ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_guardian_collector_authorizations ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_guardian_access_school_staff_select
      ON public.reads_guardian_school_access FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));
    CREATE POLICY reads_guardian_access_school_admin_manage
      ON public.reads_guardian_school_access FOR ALL TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'
      ))
      WITH CHECK (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'
      ));
    CREATE POLICY reads_guardian_collector_school_admin_manage
      ON public.reads_guardian_collector_authorizations FOR ALL TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'
      ))
      WITH CHECK (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'
      ));

    CREATE FUNCTION public.sage_can_view_guardian_identity(target_auth_user_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access ga
        JOIN public.users actor ON actor.institution_id=ga.institution_id
        WHERE ga.guardian_auth_user_id=target_auth_user_id AND ga.status='active'
          AND actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role IN ('institution_admin','teacher')
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_view_guardian_identity(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_view_guardian_identity(uuid) TO sage_app;
    CREATE POLICY sage_users_select_guardian_identity ON public.users
      FOR SELECT TO sage_app USING (public.sage_can_view_guardian_identity(auth_user_id));

    CREATE FUNCTION public.sage_can_view_collector_identity(target_auth_user_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.reads_guardian_collector_authorizations a
        JOIN public.users actor ON actor.institution_id=a.institution_id
        WHERE a.collector_auth_user_id=target_auth_user_id
          AND a.status IN ('pending_school','active')
          AND actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role IN ('institution_admin','teacher')
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_view_collector_identity(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_view_collector_identity(uuid) TO sage_app;
    CREATE POLICY sage_users_select_collector_identity ON public.users
      FOR SELECT TO sage_app USING (public.sage_can_view_collector_identity(auth_user_id));

    CREATE FUNCTION public.sage_can_verify_identity(target_auth_user_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.users target
        JOIN public.users actor ON actor.institution_id=target.institution_id
        WHERE target.auth_user_id=target_auth_user_id
          AND actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.is_active=true AND actor.role IN ('institution_admin','teacher')
          AND target.is_active=true AND target.role IN ('student','teacher')
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_verify_identity(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_verify_identity(uuid) TO sage_app;
    CREATE POLICY sage_users_select_school_staff_identity ON public.users
      FOR SELECT TO sage_app USING (public.sage_can_verify_identity(auth_user_id));
    CREATE POLICY reads_identity_school_staff_select
      ON public.reads_identity_credentials FOR SELECT TO sage_app
      USING (public.sage_can_verify_identity(auth_user_id));
    CREATE POLICY reads_identity_school_staff_update
      ON public.reads_identity_credentials FOR UPDATE TO sage_app
      USING (public.sage_can_verify_identity(auth_user_id))
      WITH CHECK (public.sage_can_verify_identity(auth_user_id));

    CREATE POLICY reads_identity_guardian_school_staff_select
      ON public.reads_identity_credentials FOR SELECT TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access ga
        WHERE ga.guardian_auth_user_id=reads_identity_credentials.auth_user_id
          AND ga.institution_id IN (
            SELECT institution_id FROM public.users
            WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND is_active=true AND role IN ('institution_admin','teacher')
          ) AND ga.status='active'
      ));
    CREATE POLICY reads_identity_guardian_school_staff_update
      ON public.reads_identity_credentials FOR UPDATE TO sage_app
      USING (EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access ga
        WHERE ga.guardian_auth_user_id=reads_identity_credentials.auth_user_id
          AND ga.institution_id IN (
            SELECT institution_id FROM public.users
            WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND is_active=true AND role IN ('institution_admin','teacher')
          ) AND ga.status='active'
      ))
      WITH CHECK (EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access ga
        WHERE ga.guardian_auth_user_id=reads_identity_credentials.auth_user_id
          AND ga.institution_id IN (
            SELECT institution_id FROM public.users
            WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND is_active=true AND role IN ('institution_admin','teacher')
          ) AND ga.status='active'
      ));

    CREATE POLICY reads_temporary_school_staff_select
      ON public.reads_temporary_credentials FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));
    CREATE POLICY reads_temporary_school_staff_update
      ON public.reads_temporary_credentials FOR UPDATE TO sage_app
      USING (public.sage_can_access_school(institution_id))
      WITH CHECK (public.sage_can_access_school(institution_id));

    CREATE POLICY reads_guardian_collector_school_staff_select
      ON public.reads_guardian_collector_authorizations FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));
    CREATE POLICY reads_guardian_collector_school_staff_update
      ON public.reads_guardian_collector_authorizations FOR UPDATE TO sage_app
      USING (public.sage_can_access_school(institution_id))
      WITH CHECK (public.sage_can_access_school(institution_id));

    CREATE FUNCTION public.sage_request_guardian_collector(
      p_guardian uuid,p_child uuid,p_school_link uuid,p_collector_reads_id text,
      p_credential_hash text,p_valid_from timestamptz,p_valid_until timestamptz,p_max_uses integer
    ) RETURNS TABLE(out_authorization_id uuid,out_institution_id uuid)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp AS $sage$
    DECLARE
      v_school uuid;
      v_collector uuid;
      v_id uuid;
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
    REVOKE ALL ON FUNCTION public.sage_request_guardian_collector(uuid,uuid,uuid,text,text,timestamptz,timestamptz,integer) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_request_guardian_collector(uuid,uuid,uuid,text,text,timestamptz,timestamptz,integer) TO sage_app;

    CREATE FUNCTION public.sage_sync_guardian_identity(
      p_auth_user_id uuid, p_email text, p_full_name text, p_links jsonb
    ) RETURNS TABLE(out_reads_user_id text,out_card_id uuid,out_card_number text)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp AS $sage$
    DECLARE
      v_user public.users%ROWTYPE;
      v_reads_id text;
      v_card_id uuid;
      v_card_number text;
      v_item jsonb;
      v_school uuid;
      v_guardian_link uuid;
      v_school_link uuid;
      v_active_guardian_links uuid[] := ARRAY[]::uuid[];
    BEGIN
      INSERT INTO public.users(id,auth_user_id,institution_id,full_name,email,role,is_active)
      VALUES(gen_random_uuid(),p_auth_user_id,NULL,coalesce(nullif(btrim(p_full_name),''),'READS Parent'),
             lower(btrim(p_email)),'guardian',true)
      ON CONFLICT(auth_user_id) DO NOTHING;

      SELECT * INTO v_user FROM public.users WHERE auth_user_id=p_auth_user_id FOR UPDATE;
      IF NOT FOUND OR v_user.institution_id IS NOT NULL OR v_user.role NOT IN ('guardian','student') THEN
        RAISE EXCEPTION 'guardian_identity_conflict' USING ERRCODE='23514';
      END IF;
      IF v_user.role <> 'guardian' THEN
        UPDATE public.users SET role='guardian',
          full_name=coalesce(nullif(btrim(p_full_name),''),full_name),
          email=lower(btrim(p_email)),is_active=true
        WHERE auth_user_id=p_auth_user_id;
      END IF;

      INSERT INTO public.reads_identity_credentials(auth_user_id,reads_user_id)
      VALUES(p_auth_user_id,'RDS-' || upper(substr(md5(random()::text || clock_timestamp()::text),1,10)))
      ON CONFLICT(auth_user_id) DO NOTHING;
      SELECT reads_user_id INTO v_reads_id FROM public.reads_identity_credentials
      WHERE auth_user_id=p_auth_user_id;

      SELECT id,card_number INTO v_card_id,v_card_number
      FROM public.reads_id_cards
      WHERE auth_user_id=p_auth_user_id AND category='parent'
        AND institution_id IS NULL AND status='active'
        AND (expires_at IS NULL OR expires_at>now())
      ORDER BY issued_at DESC LIMIT 1;
      IF v_card_id IS NULL THEN
        v_card_id := gen_random_uuid();
        v_card_number := 'FAM-' || upper(substr(md5(random()::text || clock_timestamp()::text),1,12));
        INSERT INTO public.reads_id_cards(id,auth_user_id,institution_id,category,card_number,created_by)
        VALUES(v_card_id,p_auth_user_id,NULL,'parent',v_card_number,p_auth_user_id);
      END IF;

      FOR v_item IN SELECT value FROM jsonb_array_elements(coalesce(p_links,'[]'::jsonb))
      LOOP
        v_guardian_link := (v_item->>'guardian_link_ref')::uuid;
        v_school_link := (v_item->>'school_link_ref')::uuid;
        SELECT institution_id INTO v_school FROM public.knova_link_requests
        WHERE link_ref=v_school_link AND status='active';
        IF v_school IS NOT NULL THEN
          UPDATE public.users SET institution_id=v_school
          WHERE auth_user_id=(v_item->>'child_auth_user_id')::uuid
            AND role='student' AND is_active=true;
          UPDATE public.reads_id_cards SET status='revoked',revoked_at=now()
          WHERE auth_user_id=(v_item->>'child_auth_user_id')::uuid
            AND category='student' AND institution_id IS DISTINCT FROM v_school
            AND status='active';
          INSERT INTO public.reads_guardian_school_access
            (guardian_auth_user_id,child_auth_user_id,institution_id,knova_link_ref,guardian_link_ref,status,verified_at,updated_at)
          VALUES(p_auth_user_id,(v_item->>'child_auth_user_id')::uuid,v_school,v_school_link,v_guardian_link,'active',now(),now())
          ON CONFLICT(guardian_auth_user_id,child_auth_user_id,institution_id)
          DO UPDATE SET knova_link_ref=EXCLUDED.knova_link_ref,
            guardian_link_ref=EXCLUDED.guardian_link_ref,status='active',
            verified_at=now(),updated_at=now();
          INSERT INTO public.reads_identity_credentials(auth_user_id,reads_user_id)
          VALUES((v_item->>'child_auth_user_id')::uuid,
            'RDS-' || upper(substr(md5(random()::text || clock_timestamp()::text),1,10)))
          ON CONFLICT(auth_user_id) DO NOTHING;
          IF NOT (v_guardian_link = ANY(v_active_guardian_links)) THEN
            v_active_guardian_links := array_append(v_active_guardian_links,v_guardian_link);
          END IF;
        END IF;
        v_school := NULL;
      END LOOP;

      UPDATE public.reads_guardian_school_access ga
      SET status='revoked',updated_at=now()
      WHERE ga.guardian_auth_user_id=p_auth_user_id AND ga.status='active'
        AND (
          NOT (ga.guardian_link_ref = ANY(v_active_guardian_links))
          OR NOT EXISTS (SELECT 1 FROM public.knova_link_requests lr
                         WHERE lr.link_ref=ga.knova_link_ref AND lr.status='active')
        );

      RETURN QUERY SELECT v_reads_id,v_card_id,v_card_number;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_sync_guardian_identity(uuid,text,text,jsonb) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_sync_guardian_identity(uuid,text,text,jsonb) TO sage_app;

    CREATE FUNCTION public.sage_report_lost_card(target_card_id uuid)
    RETURNS TABLE(out_card_id uuid,out_institution_id uuid,out_category text,out_card_number text)
    LANGUAGE sql SECURITY DEFINER
    SET search_path = public, pg_temp AS $sage$
      UPDATE public.reads_id_cards
      SET status='revoked',revoked_at=now()
      WHERE id=target_card_id
        AND auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND status='active'
      RETURNING id,institution_id,category::text,card_number
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_report_lost_card(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_report_lost_card(uuid) TO sage_app;

    CREATE POLICY reads_cards_parent_school_staff_select
      ON public.reads_id_cards FOR SELECT TO sage_app
      USING (category='parent' AND institution_id IS NULL AND EXISTS (
        SELECT 1 FROM public.reads_guardian_school_access ga
        WHERE ga.guardian_auth_user_id=reads_id_cards.auth_user_id
          AND ga.institution_id IN (
            SELECT institution_id FROM public.users
            WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
              AND is_active=true AND role IN ('institution_admin','teacher')
          )
          AND ga.status='active'
      ));
    """)
    
def downgrade() -> None:
    raise RuntimeError("Guardian authorisation records are retained; use a reviewed forward migration.")
