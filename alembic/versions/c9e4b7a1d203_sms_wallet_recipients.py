"""READS school SMS recipients and prepaid wallet.

Revision ID: c9e4b7a1d203
Revises: a8d3e1f6b902
"""
from typing import Sequence, Union
from alembic import op

revision: str = "c9e4b7a1d203"
down_revision: Union[str, Sequence[str], None] = "a8d3e1f6b902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_school_sms_recipients (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      child_auth_user_id uuid NOT NULL,
      guardian_auth_user_id uuid NOT NULL,
      event_type varchar(16) NOT NULL CHECK (event_type IN ('arrived','departed')),
      phone_number varchar(24) NOT NULL,
      enabled boolean NOT NULL DEFAULT true,
      consent_confirmed boolean NOT NULL DEFAULT false,
      updated_by uuid NOT NULL,
      updated_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(institution_id,child_auth_user_id,guardian_auth_user_id,event_type),
      CHECK (child_auth_user_id <> guardian_auth_user_id)
    );
    CREATE INDEX reads_school_sms_recipients_lookup
      ON public.reads_school_sms_recipients(institution_id,child_auth_user_id,event_type,enabled);

    CREATE TABLE public.reads_school_sms_wallets (
      institution_id uuid PRIMARY KEY REFERENCES public.institutions(id) ON DELETE RESTRICT,
      balance_units bigint NOT NULL DEFAULT 0 CHECK (balance_units >= 0),
      updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.reads_school_sms_wallet_ledger (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      entry_type varchar(16) NOT NULL CHECK (entry_type IN ('purchase','debit','refund','adjustment')),
      units bigint NOT NULL CHECK (units > 0),
      unit_price_kobo integer NOT NULL DEFAULT 800 CHECK (unit_price_kobo >= 0),
      reference varchar(160) NOT NULL UNIQUE,
      description text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX reads_school_sms_wallet_ledger_school_time
      ON public.reads_school_sms_wallet_ledger(institution_id,created_at DESC);

    ALTER TABLE public.reads_attendance_sms_outbox
      ADD COLUMN sms_segments integer NOT NULL DEFAULT 1 CHECK (sms_segments BETWEEN 1 AND 20),
      ADD COLUMN charged_units integer NOT NULL DEFAULT 0 CHECK (charged_units >= 0),
      ADD COLUMN message_text text,
      ADD COLUMN recipient_name text;

    GRANT SELECT, INSERT, UPDATE ON public.reads_school_sms_recipients TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_school_sms_wallets TO sage_app;
    GRANT SELECT, INSERT ON public.reads_school_sms_wallet_ledger TO sage_app;

    ALTER TABLE public.reads_school_sms_recipients ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_school_sms_wallets ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_school_sms_wallet_ledger ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_sms_recipients_school_admin ON public.reads_school_sms_recipients
      FOR ALL TO sage_app
      USING (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'))
      WITH CHECK (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'));
    CREATE POLICY reads_sms_wallet_school_admin ON public.reads_school_sms_wallets
      FOR SELECT TO sage_app
      USING (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'));
    CREATE POLICY reads_sms_wallet_ledger_school_admin ON public.reads_school_sms_wallet_ledger
      FOR SELECT TO sage_app
      USING (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'));

    CREATE FUNCTION public.sage_debit_sms_wallet(
      p_school uuid,p_units bigint,p_reference text,p_description text
    ) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_balance bigint;
    BEGIN
      IF p_units < 1 OR p_units > 1000 OR length(p_reference) < 8 THEN
        RAISE EXCEPTION 'invalid_sms_debit' USING ERRCODE='22023';
      END IF;
      IF EXISTS(SELECT 1 FROM public.reads_school_sms_wallet_ledger WHERE reference=p_reference) THEN
        RETURN true;
      END IF;
      SELECT balance_units INTO v_balance FROM public.reads_school_sms_wallets
        WHERE institution_id=p_school FOR UPDATE;
      IF coalesce(v_balance,0) < p_units THEN RETURN false; END IF;
      UPDATE public.reads_school_sms_wallets
        SET balance_units=balance_units-p_units,updated_at=now()
        WHERE institution_id=p_school;
      INSERT INTO public.reads_school_sms_wallet_ledger
        (institution_id,entry_type,units,unit_price_kobo,reference,description)
        VALUES(p_school,'debit',p_units,800,p_reference,p_description);
      RETURN true;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_debit_sms_wallet(uuid,bigint,text,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_debit_sms_wallet(uuid,bigint,text,text) TO sage_app;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION IF EXISTS public.sage_debit_sms_wallet(uuid,bigint,text,text);
    ALTER TABLE public.reads_attendance_sms_outbox
      DROP COLUMN IF EXISTS recipient_name,DROP COLUMN IF EXISTS message_text,
      DROP COLUMN IF EXISTS charged_units,DROP COLUMN IF EXISTS sms_segments;
    DROP TABLE IF EXISTS public.reads_school_sms_wallet_ledger;
    DROP TABLE IF EXISTS public.reads_school_sms_wallets;
    DROP TABLE IF EXISTS public.reads_school_sms_recipients;
    """)
