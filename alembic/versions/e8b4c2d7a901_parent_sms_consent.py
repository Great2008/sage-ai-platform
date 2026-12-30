"""Parent-controlled SMS phone verification and consent.

Revision ID: e8b4c2d7a901
Revises: d4a7c9e2f601
"""
from typing import Sequence, Union
from alembic import op

revision: str = "e8b4c2d7a901"
down_revision: Union[str, Sequence[str], None] = "d4a7c9e2f601"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_parent_sms_verifications (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      guardian_auth_user_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      phone_number varchar(24) NOT NULL,
      code_hash char(64) NOT NULL,
      expires_at timestamptz NOT NULL,
      attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
      last_sent_at timestamptz NOT NULL DEFAULT now(),
      verified_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX reads_parent_sms_verification_lookup
      ON public.reads_parent_sms_verifications(guardian_auth_user_id,institution_id,created_at DESC);

    CREATE TABLE public.reads_parent_sms_consents (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      guardian_auth_user_id uuid NOT NULL,
      child_auth_user_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      phone_number varchar(24) NOT NULL,
      event_type varchar(16) NOT NULL CHECK (event_type IN ('arrived','departed')),
      consented_at timestamptz NOT NULL DEFAULT now(),
      withdrawn_at timestamptz,
      updated_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(institution_id,guardian_auth_user_id,child_auth_user_id,event_type)
    );
    CREATE INDEX reads_parent_sms_consents_guardian
      ON public.reads_parent_sms_consents(guardian_auth_user_id,institution_id);

    CREATE TABLE public.reads_parent_sms_consent_events (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      guardian_auth_user_id uuid NOT NULL,
      child_auth_user_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      event_type varchar(16) NOT NULL CHECK (event_type IN ('arrived','departed')),
      action varchar(24) NOT NULL CHECK (action IN ('consented','withdrawn','phone_changed')),
      phone_suffix char(4) NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX reads_parent_sms_consent_events_lookup
      ON public.reads_parent_sms_consent_events(guardian_auth_user_id,institution_id,created_at DESC);

    GRANT SELECT, INSERT, UPDATE ON public.reads_parent_sms_verifications TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_parent_sms_consents TO sage_app;
    GRANT SELECT, INSERT ON public.reads_parent_sms_consent_events TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_school_sms_recipients TO sage_app;
    ALTER TABLE public.reads_parent_sms_verifications ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_parent_sms_consents ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_parent_sms_consent_events ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_parent_sms_consent_school_staff_select ON public.reads_parent_sms_consents
      FOR SELECT TO sage_app USING (public.sage_can_access_school(institution_id));

    CREATE POLICY reads_parent_sms_verification_owner ON public.reads_parent_sms_verifications
      FOR ALL TO sage_app
      USING (guardian_auth_user_id::text=current_setting('sage.auth_user_id',true))
      WITH CHECK (guardian_auth_user_id::text=current_setting('sage.auth_user_id',true));

    CREATE POLICY reads_parent_sms_consent_events_owner ON public.reads_parent_sms_consent_events
      FOR SELECT TO sage_app
      USING (guardian_auth_user_id::text=current_setting('sage.auth_user_id',true));
    CREATE POLICY reads_parent_sms_consent_events_insert ON public.reads_parent_sms_consent_events
      FOR INSERT TO sage_app
      WITH CHECK (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_parent_sms_consent_events.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_parent_sms_consent_events.child_auth_user_id
            AND ga.institution_id=reads_parent_sms_consent_events.institution_id
            AND ga.status='active')
      );

    CREATE POLICY reads_parent_sms_recipients_owner ON public.reads_school_sms_recipients
      FOR ALL TO sage_app
      USING (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_school_sms_recipients.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_school_sms_recipients.child_auth_user_id
            AND ga.institution_id=reads_school_sms_recipients.institution_id
            AND ga.status='active')
      )
      WITH CHECK (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_school_sms_recipients.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_school_sms_recipients.child_auth_user_id
            AND ga.institution_id=reads_school_sms_recipients.institution_id
            AND ga.status='active')
      );

    CREATE POLICY reads_guardian_school_access_parent_self ON public.reads_guardian_school_access
      FOR SELECT TO sage_app
      USING (guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND status='active');

    CREATE FUNCTION public.sage_refund_parent_verification_sms(p_school uuid,p_reference text)
    RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_inserted uuid;
    BEGIN
      IF p_reference !~ '^parent-otp:[0-9a-f-]{36}
      ON CONFLICT(reference) DO NOTHING
      RETURNING id INTO v_inserted;
      IF v_inserted IS NULL THEN RETURN false; END IF;
      UPDATE public.reads_school_sms_wallets
        SET balance_units=balance_units+1,updated_at=now()
        WHERE institution_id=p_school;
      RETURN FOUND;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_refund_parent_verification_sms(uuid,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_refund_parent_verification_sms(uuid,text) TO sage_app;

    CREATE FUNCTION public.sage_parent_sms_schools()
    RETURNS TABLE(institution_id uuid, school_name text, child_count bigint)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT ga.institution_id,i.name,count(DISTINCT ga.child_auth_user_id)
      FROM public.reads_guardian_school_access ga
      JOIN public.institutions i ON i.id=ga.institution_id
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.status='active' AND child.is_active=true AND child.role='student'
      GROUP BY ga.institution_id,i.name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_schools() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_schools() TO sage_app;

    CREATE FUNCTION public.sage_parent_sms_children(p_school uuid)
    RETURNS TABLE(child_auth_user_id uuid, child_name text)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT ga.child_auth_user_id,child.full_name
      FROM public.reads_guardian_school_access ga
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.institution_id=p_school AND ga.status='active'
        AND child.is_active=true AND child.role='student'
      ORDER BY child.full_name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_children(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_children(uuid) TO sage_app;

    CREATE POLICY reads_parent_sms_consent_owner ON public.reads_parent_sms_consents
      FOR ALL TO sage_app
      USING (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_parent_sms_consents.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_parent_sms_consents.child_auth_user_id
            AND ga.institution_id=reads_parent_sms_consents.institution_id
            AND ga.status='active')
      )
      WITH CHECK (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_parent_sms_consents.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_parent_sms_consents.child_auth_user_id
            AND ga.institution_id=reads_parent_sms_consents.institution_id
            AND ga.status='active')
      );
    """)


def downgrade() -> None:
    op.execute("""
    DROP TABLE IF EXISTS public.reads_parent_sms_consent_events;
    DROP TABLE IF EXISTS public.reads_parent_sms_consents;
    DROP TABLE IF EXISTS public.reads_parent_sms_verifications;
    """)
 OR NOT EXISTS (
        SELECT 1 FROM public.reads_school_sms_wallet_ledger
        WHERE institution_id=p_school AND reference=p_reference
          AND entry_type='debit' AND units=1
      ) THEN
        RETURN false;
      END IF;
      INSERT INTO public.reads_school_sms_wallet_ledger
        (institution_id,entry_type,units,unit_price_kobo,reference,description)
      VALUES(p_school,'refund',1,800,'refund:'||p_reference,'Refund for rejected parent verification SMS')
      ON CONFLICT(reference) DO NOTHING
      RETURNING id INTO v_inserted;
      IF v_inserted IS NULL THEN RETURN false; END IF;
      UPDATE public.reads_school_sms_wallets
        SET balance_units=balance_units+1,updated_at=now()
        WHERE institution_id=p_school;
      RETURN FOUND;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_refund_parent_verification_sms(uuid,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_refund_parent_verification_sms(uuid,text) TO sage_app;

    CREATE FUNCTION public.sage_parent_sms_schools()
    RETURNS TABLE(institution_id uuid, school_name text, child_count bigint)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT ga.institution_id,i.name,count(DISTINCT ga.child_auth_user_id)
      FROM public.reads_guardian_school_access ga
      JOIN public.institutions i ON i.id=ga.institution_id
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.status='active' AND child.is_active=true AND child.role='student'
      GROUP BY ga.institution_id,i.name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_schools() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_schools() TO sage_app;

    CREATE FUNCTION public.sage_parent_sms_children(p_school uuid)
    RETURNS TABLE(child_auth_user_id uuid, child_name text)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
      SELECT ga.child_auth_user_id,child.full_name
      FROM public.reads_guardian_school_access ga
      JOIN public.users child ON child.auth_user_id=ga.child_auth_user_id
      WHERE ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND ga.institution_id=p_school AND ga.status='active'
        AND child.is_active=true AND child.role='student'
      ORDER BY child.full_name
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_parent_sms_children(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_parent_sms_children(uuid) TO sage_app;

    CREATE POLICY reads_parent_sms_consent_owner ON public.reads_parent_sms_consents
      FOR ALL TO sage_app
      USING (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_parent_sms_consents.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_parent_sms_consents.child_auth_user_id
            AND ga.institution_id=reads_parent_sms_consents.institution_id
            AND ga.status='active')
      )
      WITH CHECK (
        guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
        AND EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.guardian_auth_user_id=reads_parent_sms_consents.guardian_auth_user_id
            AND ga.child_auth_user_id=reads_parent_sms_consents.child_auth_user_id
            AND ga.institution_id=reads_parent_sms_consents.institution_id
            AND ga.status='active')
      );
    """)


def downgrade() -> None:
    op.execute("""
    DROP TABLE IF EXISTS public.reads_parent_sms_consent_events;
    DROP TABLE IF EXISTS public.reads_parent_sms_consents;
    DROP TABLE IF EXISTS public.reads_parent_sms_verifications;
    """)
