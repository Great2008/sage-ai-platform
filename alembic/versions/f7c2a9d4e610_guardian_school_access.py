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

    CREATE UNIQUE INDEX reads_parent_one_active_family_card
      ON public.reads_id_cards(auth_user_id)
      WHERE category='parent' AND institution_id IS NULL AND status='active';

    GRANT SELECT, INSERT, UPDATE ON public.reads_guardian_school_access TO sage_app;
    GRANT SELECT, INSERT, UPDATE ON public.reads_guardian_collector_authorizations TO sage_app;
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
