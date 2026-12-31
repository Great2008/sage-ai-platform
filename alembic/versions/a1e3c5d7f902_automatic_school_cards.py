"""Automatically issue and revoke student/staff READS ID cards.

Revision ID: a1e3c5d7f902
Revises: f9d2b6a4c8e1
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a1e3c5d7f902"
down_revision: Union[str, Sequence[str], None] = "f4c6d8e0a213"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION public.sage_auto_issue_school_identity_card()
    RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog,public,pg_temp AS $sage$
    DECLARE
      v_category text;
      v_card record;
      v_new_card uuid;
    BEGIN
      IF TG_OP='UPDATE' THEN
        FOR v_card IN
          UPDATE public.reads_id_cards
          SET status='revoked',revoked_at=now()
          WHERE auth_user_id=NEW.auth_user_id AND status='active'
            AND (
              NOT NEW.is_active
              OR institution_id IS DISTINCT FROM NEW.institution_id
              OR category <> CASE
                WHEN NEW.role='student' THEN 'student'
                WHEN NEW.role IN ('teacher','institution_admin') THEN 'staff'
                ELSE ''
              END
            )
          RETURNING id,institution_id
        LOOP
          INSERT INTO public.reads_id_card_events
            (card_id,institution_id,event_type,outcome,details)
          VALUES(v_card.id,v_card.institution_id,'revoked','success',
            jsonb_build_object('source','automatic_user_status_or_school_change'));
        END LOOP;
      END IF;

      IF NEW.is_active AND NEW.institution_id IS NOT NULL
         AND NEW.role IN ('student','teacher','institution_admin')
         AND EXISTS (SELECT 1 FROM public.institutions WHERE id=NEW.institution_id AND is_active=true) THEN
        v_category := CASE WHEN NEW.role='student' THEN 'student' ELSE 'staff' END;

        INSERT INTO public.reads_identity_credentials(auth_user_id,reads_user_id)
        VALUES(NEW.auth_user_id,'RDS-'||upper(substr(md5(gen_random_uuid()::text),1,10)))
        ON CONFLICT(auth_user_id) DO NOTHING;

        IF NOT EXISTS (
          SELECT 1 FROM public.reads_id_cards
          WHERE auth_user_id=NEW.auth_user_id
            AND institution_id=NEW.institution_id
            AND category=v_category
        ) THEN
          INSERT INTO public.reads_id_cards
            (auth_user_id,institution_id,category,card_number,status,issued_at)
          VALUES(NEW.auth_user_id,NEW.institution_id,v_category,
            'ID-'||upper(substr(md5(gen_random_uuid()::text),1,12)),'active',now())
          RETURNING id INTO v_new_card;

          INSERT INTO public.reads_id_card_events
            (card_id,institution_id,event_type,outcome,details)
          VALUES(v_new_card,NEW.institution_id,'issued','success',
            jsonb_build_object('source','automatic_user_provisioning','category',v_category));
        END IF;
      END IF;
      RETURN NEW;
    END
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_auto_issue_school_identity_card() FROM PUBLIC;

    CREATE TRIGGER reads_auto_issue_school_identity_card
      AFTER INSERT OR UPDATE OF institution_id,role,is_active ON public.users
      FOR EACH ROW EXECUTE FUNCTION public.sage_auto_issue_school_identity_card();

    -- Backfill existing active students, teachers and school administrators.
    UPDATE public.users SET is_active=is_active
      WHERE is_active=true AND institution_id IS NOT NULL
        AND role IN ('student','teacher','institution_admin');

    -- Permanent school administrators are also staff-card holders.
    """)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER IF EXISTS reads_auto_issue_school_identity_card ON public.users;
    DROP FUNCTION IF EXISTS public.sage_auto_issue_school_identity_card();
    """)
