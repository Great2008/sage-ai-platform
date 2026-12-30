"""School arrival/departure attendance and SMS notification outbox.

Revision ID: a8d3e1f6b902
Revises: f7c2a9d4e610
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a8d3e1f6b902"
down_revision: Union[str, Sequence[str], None] = "f7c2a9d4e610"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_school_attendance_settings (
      institution_id uuid PRIMARY KEY REFERENCES public.institutions(id) ON DELETE RESTRICT,
      sms_on_arrival boolean NOT NULL DEFAULT false,
      sms_on_departure boolean NOT NULL DEFAULT false,
      timezone_name varchar(64) NOT NULL DEFAULT 'Africa/Lagos',
      updated_by uuid,
      updated_at timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE public.reads_student_attendance_events (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      student_auth_user_id uuid NOT NULL,
      event_type varchar(16) NOT NULL CHECK (event_type IN ('arrived','departed')),
      event_at timestamptz NOT NULL DEFAULT now(),
      recorded_by uuid NOT NULL,
      source varchar(16) NOT NULL DEFAULT 'manual'
        CHECK (source IN ('manual','id_card','bulk')),
      family_batch_id uuid NOT NULL,
      details jsonb NOT NULL DEFAULT '{}'::jsonb
    );
    CREATE INDEX reads_student_attendance_school_time_idx
      ON public.reads_student_attendance_events(institution_id,event_at DESC);
    CREATE INDEX reads_student_attendance_student_time_idx
      ON public.reads_student_attendance_events(student_auth_user_id,event_at DESC);
    CREATE INDEX reads_student_attendance_family_batch_idx
      ON public.reads_student_attendance_events(family_batch_id,event_type);

    CREATE TABLE public.reads_attendance_sms_outbox (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      family_batch_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      guardian_auth_user_id uuid NOT NULL,
      event_type varchar(16) NOT NULL CHECK (event_type IN ('arrived','departed')),
      status varchar(24) NOT NULL DEFAULT 'awaiting_contact'
        CHECK (status IN ('awaiting_contact','queued','sent','failed','skipped')),
      recipient_phone varchar(32),
      provider_message_id varchar(160),
      error_code varchar(80),
      created_at timestamptz NOT NULL DEFAULT now(),
      sent_at timestamptz,
      UNIQUE(family_batch_id,guardian_auth_user_id,event_type)
    );
    CREATE INDEX reads_attendance_sms_pending_idx
      ON public.reads_attendance_sms_outbox(status,created_at);

    GRANT SELECT, INSERT, UPDATE ON public.reads_school_attendance_settings TO sage_app;
    GRANT SELECT, INSERT ON public.reads_student_attendance_events TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_attendance_sms_outbox TO sage_app;

    ALTER TABLE public.reads_school_attendance_settings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_student_attendance_events ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.reads_attendance_sms_outbox ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_attendance_settings_school_admin
      ON public.reads_school_attendance_settings FOR ALL TO sage_app
      USING (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'))
      WITH CHECK (institution_id IN (SELECT institution_id FROM public.users
        WHERE auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND is_active=true AND role='institution_admin'));

    CREATE POLICY reads_attendance_events_school_staff
      ON public.reads_student_attendance_events FOR ALL TO sage_app
      USING (public.sage_can_access_school(institution_id))
      WITH CHECK (public.sage_can_access_school(institution_id));

    CREATE POLICY reads_attendance_sms_school_staff
      ON public.reads_attendance_sms_outbox FOR SELECT TO sage_app
      USING (public.sage_can_access_school(institution_id));
    CREATE POLICY reads_attendance_sms_school_insert
      ON public.reads_attendance_sms_outbox FOR INSERT TO sage_app
      WITH CHECK (public.sage_can_access_school(institution_id)
        AND EXISTS (SELECT 1 FROM public.reads_student_attendance_events ev
          JOIN public.reads_guardian_school_access ga
            ON ga.child_auth_user_id=ev.student_auth_user_id
           AND ga.guardian_auth_user_id=reads_attendance_sms_outbox.guardian_auth_user_id
           AND ga.institution_id=reads_attendance_sms_outbox.institution_id
           AND ga.status='active'
          WHERE ev.family_batch_id=reads_attendance_sms_outbox.family_batch_id
            AND ev.institution_id=reads_attendance_sms_outbox.institution_id
            AND ev.event_type=reads_attendance_sms_outbox.event_type));
    """)
    

def downgrade() -> None:
    raise RuntimeError("Attendance and notification history are retained; use a reviewed forward migration.")
