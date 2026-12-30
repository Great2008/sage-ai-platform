"""Durable, prepaid attendance SMS dispatch lifecycle.

Revision ID: d4a7c9e2f601
Revises: c9e4b7a1d203
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d4a7c9e2f601"
down_revision: Union[str, Sequence[str], None] = "c9e4b7a1d203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE public.reads_attendance_sms_outbox
      DROP CONSTRAINT IF EXISTS reads_attendance_sms_outbox_status_check;
    ALTER TABLE public.reads_attendance_sms_outbox
      ADD CONSTRAINT reads_attendance_sms_outbox_status_check
      CHECK (status IN (
        'awaiting_contact','queued','processing','submitting',
        'awaiting_funds','sent','failed','skipped','uncertain'
      ));
    ALTER TABLE public.reads_attendance_sms_outbox
      ADD COLUMN attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
      ADD COLUMN next_attempt_at timestamptz,
      ADD COLUMN locked_until timestamptz,
      ADD COLUMN last_attempt_at timestamptz,
      ADD COLUMN completed_at timestamptz;
    CREATE INDEX reads_attendance_sms_dispatch_idx
      ON public.reads_attendance_sms_outbox(status, next_attempt_at, created_at)
      WHERE status IN ('queued','awaiting_funds');

    CREATE FUNCTION public.sage_claim_attendance_sms(p_limit integer DEFAULT 20)
    RETURNS TABLE(
      out_id uuid, out_institution_id uuid, out_phone text, out_event_type text,
      out_school_name text, out_timezone text, out_recipient_name text, out_children jsonb, out_attempts integer
    )
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    BEGIN
      IF p_limit < 1 OR p_limit > 50 THEN
        RAISE EXCEPTION 'invalid_sms_batch_size' USING ERRCODE='22023';
      END IF;
      RETURN QUERY
      WITH candidates AS (
        SELECT o.id
        FROM public.reads_attendance_sms_outbox o
        JOIN public.reads_school_sms_wallets w
          ON w.institution_id=o.institution_id AND w.balance_units>0
        WHERE o.status IN ('queued','awaiting_funds')
          AND (o.next_attempt_at IS NULL OR o.next_attempt_at<=now())
          AND (o.locked_until IS NULL OR o.locked_until<=now())
          AND EXISTS (
            SELECT 1 FROM public.reads_school_attendance_settings cfg
            WHERE cfg.institution_id=o.institution_id
              AND ((o.event_type='arrived' AND cfg.sms_on_arrival)
                OR (o.event_type='departed' AND cfg.sms_on_departure))
          )
        ORDER BY o.created_at
        FOR UPDATE OF o SKIP LOCKED
        LIMIT p_limit
      ), claimed AS (
        UPDATE public.reads_attendance_sms_outbox o
        SET status='processing', attempts=o.attempts+1,
            last_attempt_at=now(), locked_until=now()+interval '3 minutes'
        FROM candidates c
        WHERE o.id=c.id
        RETURNING o.id,o.institution_id,o.recipient_phone,o.event_type,o.family_batch_id,o.attempts
      )
      SELECT c.id,c.institution_id,c.recipient_phone,c.event_type,
        i.name,coalesce(s.timezone_name,'Africa/Lagos'),
        guardian.full_name,
        coalesce((
          SELECT jsonb_agg(jsonb_build_object('name',u.full_name,'event_at',ev.event_at)
                           ORDER BY ev.event_at)
          FROM public.reads_student_attendance_events ev
          JOIN public.users u ON u.auth_user_id=ev.student_auth_user_id
          JOIN public.reads_guardian_school_access ga
            ON ga.institution_id=c.institution_id
           AND ga.child_auth_user_id=ev.student_auth_user_id
           AND ga.guardian_auth_user_id=c.guardian_auth_user_id
           AND ga.status='active'
          JOIN public.reads_school_sms_recipients sr
            ON sr.institution_id=c.institution_id
           AND sr.child_auth_user_id=ev.student_auth_user_id
           AND sr.guardian_auth_user_id=c.guardian_auth_user_id
           AND sr.event_type=c.event_type AND sr.phone_number=c.recipient_phone
           AND sr.enabled=true AND sr.consent_confirmed=true
          WHERE ev.family_batch_id=c.family_batch_id
            AND ev.institution_id=c.institution_id AND ev.event_type=c.event_type
        ),'[]'::jsonb),
        c.attempts
      FROM claimed c
      JOIN public.institutions i ON i.id=c.institution_id
      LEFT JOIN public.reads_school_attendance_settings s ON s.institution_id=c.institution_id
      LEFT JOIN public.users guardian ON guardian.auth_user_id=c.guardian_auth_user_id;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_claim_attendance_sms(integer) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_claim_attendance_sms(integer) TO sage_app;

    CREATE FUNCTION public.sage_prepare_attendance_sms(
      p_id uuid,p_message text,p_segments integer
    ) RETURNS boolean
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_school uuid; v_status text; v_debited boolean; v_attempts integer;
    BEGIN
      IF p_segments < 1 OR p_segments > 20 OR length(p_message)=0 OR length(p_message)>5000 THEN
        RAISE EXCEPTION 'invalid_sms_payload' USING ERRCODE='22023';
      END IF;
      SELECT institution_id,status,attempts INTO v_school,v_status,v_attempts
      FROM public.reads_attendance_sms_outbox
      WHERE id=p_id FOR UPDATE;
      IF NOT FOUND OR v_status<>'processing' THEN RETURN false; END IF;
      v_debited := public.sage_debit_sms_wallet(
        v_school,p_segments,'sms:'||p_id::text||':'||v_attempts::text,'Attendance SMS dispatch'
      );
      IF NOT v_debited THEN
        UPDATE public.reads_attendance_sms_outbox
          SET status='awaiting_funds',locked_until=NULL,next_attempt_at=NULL,
              error_code='sms_wallet_exhausted'
          WHERE id=p_id;
        RETURN false;
      END IF;
      UPDATE public.reads_attendance_sms_outbox
        SET status='submitting',message_text=p_message,sms_segments=p_segments,
            charged_units=p_segments,error_code=NULL
        WHERE id=p_id;
      RETURN true;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_prepare_attendance_sms(uuid,text,integer) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_prepare_attendance_sms(uuid,text,integer) TO sage_app;

    CREATE FUNCTION public.sage_finish_attendance_sms(
      p_id uuid,p_outcome text,p_provider_message_id text DEFAULT NULL,
      p_error_code text DEFAULT NULL
    ) RETURNS text
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_row public.reads_attendance_sms_outbox%ROWTYPE;
            v_refund_id uuid;
    BEGIN
      SELECT * INTO v_row FROM public.reads_attendance_sms_outbox
        WHERE id=p_id FOR UPDATE;
      IF NOT FOUND THEN RAISE EXCEPTION 'sms_outbox_not_found' USING ERRCODE='P0002'; END IF;
      IF v_row.status IN ('sent','failed','uncertain') THEN RETURN v_row.status; END IF;
      IF v_row.status<>'submitting' THEN
        RAISE EXCEPTION 'sms_outbox_not_submitting' USING ERRCODE='55000';
      END IF;
      IF p_outcome='accepted' THEN
        UPDATE public.reads_attendance_sms_outbox
          SET status='sent',provider_message_id=p_provider_message_id,
              sent_at=now(),completed_at=now(),locked_until=NULL,error_code=NULL
          WHERE id=p_id;
        RETURN 'sent';
      ELSIF p_outcome='uncertain' THEN
        UPDATE public.reads_attendance_sms_outbox
          SET status='uncertain',completed_at=now(),locked_until=NULL,
              error_code=coalesce(p_error_code,'provider_result_uncertain')
          WHERE id=p_id;
        RETURN 'uncertain';
      ELSIF p_outcome='rejected' THEN
        IF v_row.charged_units>0 THEN
          INSERT INTO public.reads_school_sms_wallet_ledger
            (institution_id,entry_type,units,unit_price_kobo,reference,description)
          VALUES(v_row.institution_id,'refund',v_row.charged_units,800,
            'refund:sms:'||p_id::text||':'||v_row.attempts::text,'Refund for rejected attendance SMS')
          ON CONFLICT(reference) DO NOTHING
          RETURNING id INTO v_refund_id;
          IF v_refund_id IS NOT NULL THEN
            UPDATE public.reads_school_sms_wallets
              SET balance_units=balance_units+v_row.charged_units,updated_at=now()
              WHERE institution_id=v_row.institution_id;
          END IF;
        END IF;
        UPDATE public.reads_attendance_sms_outbox
          SET status=CASE WHEN attempts<3 THEN 'queued' ELSE 'failed' END,
              next_attempt_at=CASE WHEN attempts<3
                THEN now()+make_interval(secs=>power(2,attempts)::integer*30) ELSE NULL END,
              completed_at=CASE WHEN attempts<3 THEN NULL ELSE now() END,
              locked_until=NULL,charged_units=0,error_code=coalesce(p_error_code,'provider_rejected')
          WHERE id=p_id;
        RETURN CASE WHEN v_row.attempts<3 THEN 'queued' ELSE 'failed' END;
      ELSE
        RAISE EXCEPTION 'invalid_sms_outcome' USING ERRCODE='22023';
      END IF;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_finish_attendance_sms(uuid,text,text,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_finish_attendance_sms(uuid,text,text,text) TO sage_app;

    CREATE FUNCTION public.sage_fail_sms_preparation(p_id uuid,p_error_code text)
    RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    BEGIN
      UPDATE public.reads_attendance_sms_outbox
      SET status='failed',error_code=left(coalesce(p_error_code,'invalid_sms_payload'),80),
          completed_at=now(),locked_until=NULL,next_attempt_at=NULL
      WHERE id=p_id AND status='processing';
      RETURN FOUND;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_fail_sms_preparation(uuid,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_fail_sms_preparation(uuid,text) TO sage_app;

    CREATE FUNCTION public.sage_recover_stale_attendance_sms()
    RETURNS integer LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE v_count integer;
    BEGIN
      UPDATE public.reads_attendance_sms_outbox
      SET status=CASE WHEN status='submitting' THEN 'uncertain' ELSE 'queued' END,
          error_code=CASE WHEN status='submitting'
            THEN 'worker_lost_during_provider_submission' ELSE 'worker_lease_expired' END,
          locked_until=NULL,
          next_attempt_at=CASE WHEN status='submitting' THEN NULL ELSE now() END,
          completed_at=CASE WHEN status='submitting' THEN now() ELSE NULL END
      WHERE status IN ('processing','submitting')
        AND locked_until IS NOT NULL AND locked_until<now();
      GET DIAGNOSTICS v_count=ROW_COUNT;
      RETURN v_count;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_recover_stale_attendance_sms() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_recover_stale_attendance_sms() TO sage_app;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION IF EXISTS public.sage_recover_stale_attendance_sms();
    DROP FUNCTION IF EXISTS public.sage_fail_sms_preparation(uuid,text);
    DROP FUNCTION IF EXISTS public.sage_finish_attendance_sms(uuid,text,text,text);
    DROP FUNCTION IF EXISTS public.sage_prepare_attendance_sms(uuid,text,integer);
    DROP FUNCTION IF EXISTS public.sage_claim_attendance_sms(integer);
    DROP INDEX IF EXISTS public.reads_attendance_sms_dispatch_idx;
    ALTER TABLE public.reads_attendance_sms_outbox
      DROP COLUMN IF EXISTS completed_at,DROP COLUMN IF EXISTS last_attempt_at,
      DROP COLUMN IF EXISTS locked_until,DROP COLUMN IF EXISTS next_attempt_at,
      DROP COLUMN IF EXISTS attempts;
    ALTER TABLE public.reads_attendance_sms_outbox
      DROP CONSTRAINT IF EXISTS reads_attendance_sms_outbox_status_check;
    ALTER TABLE public.reads_attendance_sms_outbox
      ADD CONSTRAINT reads_attendance_sms_outbox_status_check
      CHECK (status IN ('awaiting_contact','queued','sent','failed','skipped'));
    """)
