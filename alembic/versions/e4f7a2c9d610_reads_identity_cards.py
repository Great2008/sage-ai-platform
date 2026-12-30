"""Add READS identity credentials, ID cards and school-scoped service controls.

Revision ID: e4f7a2c9d610
Revises: d8f2a6c9b1e4
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op

revision: str = "e4f7a2c9d610"
down_revision: Union[str, Sequence[str], None] = "d8f2a6c9b1e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_identity_credentials (
        auth_user_id uuid PRIMARY KEY,
        reads_user_id varchar(24) NOT NULL UNIQUE,
        pin_hash text,
        pin_failed_attempts integer NOT NULL DEFAULT 0 CHECK (pin_failed_attempts >= 0),
        pin_locked_until timestamptz,
        pin_set_at timestamptz,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE public.reads_id_cards (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        auth_user_id uuid NOT NULL,
        institution_id uuid REFERENCES public.institutions(id),
        category varchar(16) NOT NULL CHECK (category IN ('parent','student','staff')),
        card_number varchar(32) NOT NULL UNIQUE,
        status varchar(16) NOT NULL DEFAULT 'active'
            CHECK (status IN ('active','suspended','revoked','expired','replaced')),
        issued_at timestamptz NOT NULL DEFAULT now(),
        expires_at timestamptz,
        revoked_at timestamptz,
        replaced_by uuid REFERENCES public.reads_id_cards(id),
        created_by uuid,
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK (expires_at IS NULL OR expires_at > issued_at),
        CHECK ((category = 'parent' AND institution_id IS NULL)
            OR (category IN ('student','staff') AND institution_id IS NOT NULL))
    );
    CREATE INDEX reads_id_cards_owner_idx ON public.reads_id_cards(auth_user_id);
    CREATE INDEX reads_id_cards_school_idx ON public.reads_id_cards(institution_id, status);

    CREATE TABLE public.reads_school_service_permissions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id),
        service_code varchar(40) NOT NULL CHECK (service_code IN
            ('attendance','library','examinations','facilities','learning_resources','school_activities','child_pickup')),
        audience varchar(16) NOT NULL CHECK (audience IN ('parent','student','staff')),
        enabled boolean NOT NULL DEFAULT false,
        policy jsonb NOT NULL DEFAULT '{}'::jsonb,
        updated_by uuid,
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (institution_id, service_code, audience)
    );

    CREATE TABLE public.reads_id_card_events (
        id bigserial PRIMARY KEY,
        card_id uuid REFERENCES public.reads_id_cards(id),
        institution_id uuid REFERENCES public.institutions(id),
        actor_auth_user_id uuid,
        event_type varchar(32) NOT NULL CHECK (event_type IN
            ('issued','verified','suspended','reactivated','revoked','replaced','service_denied','permission_changed')),
        service_code varchar(40),
        outcome varchar(16) NOT NULL DEFAULT 'success' CHECK (outcome IN ('success','denied')),
        details jsonb NOT NULL DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX reads_id_card_events_school_time_idx
        ON public.reads_id_card_events(institution_id, created_at DESC);

    CREATE TABLE public.reads_temporary_credentials (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        institution_id uuid NOT NULL REFERENCES public.institutions(id),
        category varchar(24) NOT NULL CHECK (category IN ('temporary_staff','child_collector')),
        subject_auth_user_id uuid,
        subject_name varchar(200),
        child_auth_user_id uuid,
        credential_hash text NOT NULL UNIQUE,
        permissions jsonb NOT NULL DEFAULT '{}'::jsonb,
        valid_from timestamptz NOT NULL,
        valid_until timestamptz NOT NULL,
        max_uses integer CHECK (max_uses IS NULL OR max_uses > 0),
        uses integer NOT NULL DEFAULT 0 CHECK (uses >= 0),
        status varchar(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked','expired','exhausted')),
        created_by uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        revoked_at timestamptz,
        CHECK (valid_until > valid_from),
        CHECK ((category = 'temporary_staff' AND subject_name IS NOT NULL AND length(btrim(subject_name)) BETWEEN 2 AND 200 AND child_auth_user_id IS NULL)
            OR (category = 'child_collector' AND subject_auth_user_id IS NOT NULL AND child_auth_user_id IS NOT NULL))
    );
    CREATE INDEX reads_temporary_credentials_school_idx
        ON public.reads_temporary_credentials(institution_id, status, valid_until);
    """)

    op.execute("""
    GRANT USAGE ON SCHEMA public TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_identity_credentials TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_id_cards TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_school_service_permissions TO sage_app;
    GRANT SELECT, INSERT ON public.reads_id_card_events TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_temporary_credentials TO sage_app;
    GRANT USAGE, SELECT ON SEQUENCE public.reads_id_card_events_id_seq TO sage_app;

    ALTER TABLE public.reads_identity_credentials ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_id_cards ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_school_service_permissions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_id_card_events ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_temporary_credentials ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_identity_self ON public.reads_identity_credentials
      FOR ALL TO sage_app
      USING (auth_user_id::text = current_setting('sage.auth_user_id', true))
      WITH CHECK (auth_user_id::text = current_setting('sage.auth_user_id', true));


    CREATE FUNCTION public.sage_can_manage_identity(target_auth_user_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $$
      SELECT EXISTS (
        SELECT 1 FROM public.users target
        JOIN public.users admin ON admin.institution_id = target.institution_id
        WHERE target.auth_user_id = target_auth_user_id
          AND admin.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND admin.is_active = true AND admin.role = 'institution_admin'
          AND target.is_active = true AND target.role IN ('student','teacher')
      )
    $$;
    REVOKE ALL ON FUNCTION public.sage_can_manage_identity(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_manage_identity(uuid) TO sage_app;

    CREATE POLICY sage_users_select_school_admin ON public.users
      FOR SELECT TO sage_app
      USING (public.sage_can_manage_identity(auth_user_id));

    CREATE POLICY reads_identity_school_admin_select ON public.reads_identity_credentials
      FOR SELECT TO sage_app
      USING (public.sage_can_manage_identity(auth_user_id));
    CREATE POLICY reads_identity_school_admin_insert ON public.reads_identity_credentials
      FOR INSERT TO sage_app
      WITH CHECK (public.sage_can_manage_identity(auth_user_id));

    CREATE POLICY reads_identity_school_admin_update ON public.reads_identity_credentials
      FOR UPDATE TO sage_app
      USING (public.sage_can_manage_identity(auth_user_id))
      WITH CHECK (public.sage_can_manage_identity(auth_user_id));

    CREATE POLICY reads_cards_owner_select ON public.reads_id_cards
      FOR SELECT TO sage_app
      USING (auth_user_id::text = current_setting('sage.auth_user_id', true));

    CREATE POLICY reads_cards_school_admin ON public.reads_id_cards
      FOR ALL TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ))
      WITH CHECK (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ));

    CREATE POLICY reads_services_school_admin ON public.reads_school_service_permissions
      FOR ALL TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ))
      WITH CHECK (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ));


    CREATE FUNCTION public.sage_can_access_school(target_institution_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp AS $$
      SELECT EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND actor.institution_id = target_institution_id
          AND actor.is_active = true AND actor.role IN ('institution_admin','teacher')
      )
    $$;
    REVOKE ALL ON FUNCTION public.sage_can_access_school(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_access_school(uuid) TO sage_app;

    CREATE POLICY reads_cards_school_staff_select ON public.reads_id_cards
      FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));

    CREATE POLICY reads_services_school_staff_select ON public.reads_school_service_permissions
      FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));


    CREATE POLICY reads_events_school_admin ON public.reads_id_card_events
      FOR SELECT TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ));

    CREATE POLICY reads_events_insert_actor ON public.reads_id_card_events
      FOR INSERT TO sage_app
      WITH CHECK (actor_auth_user_id::text = current_setting('sage.auth_user_id', true));

    CREATE POLICY reads_temp_school_admin ON public.reads_temporary_credentials
      FOR ALL TO sage_app
      USING (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ))
      WITH CHECK (institution_id IN (
        SELECT institution_id FROM public.users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND is_active = true AND role = 'institution_admin'
      ));
    """)


def downgrade() -> None:
    raise RuntimeError(
        "READS identity and safeguarding records are retained. Use a reviewed forward migration."
    )
