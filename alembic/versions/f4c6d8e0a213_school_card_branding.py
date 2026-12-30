"""Per-school READS identity card branding and approved fields.

Revision ID: f4c6d8e0a213
Revises: e8b4c2d7a901
"""
from typing import Sequence, Union
from alembic import op

revision: str = "f4c6d8e0a213"
down_revision: Union[str, Sequence[str], None] = "e8b4c2d7a901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public.reads_school_card_branding (
      institution_id uuid PRIMARY KEY REFERENCES public.institutions(id) ON DELETE CASCADE,
      display_name varchar(120),
      logo_url text CHECK (logo_url IS NULL OR logo_url ~ '^https://[^[:space:]]+      primary_color varchar(7) NOT NULL DEFAULT '#593D72' CHECK (primary_color ~ '^#[0-9A-Fa-f]{6}$'),
      accent_color varchar(7) NOT NULL DEFAULT '#B8A5C9' CHECK (accent_color ~ '^#[0-9A-Fa-f]{6}$'),
      show_reads_user_id boolean NOT NULL DEFAULT true,
      show_card_number boolean NOT NULL DEFAULT true,
      show_expiry boolean NOT NULL DEFAULT true,
      updated_by uuid,
      updated_at timestamptz NOT NULL DEFAULT now()
    );
    GRANT SELECT, INSERT, UPDATE ON public.reads_school_card_branding TO sage_app;
    ALTER TABLE public.reads_school_card_branding ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_school_card_branding_select
      ON public.reads_school_card_branding FOR SELECT TO sage_app
      USING (
        public.sage_can_access_school(institution_id)
        OR EXISTS (SELECT 1 FROM public.reads_id_cards c
          WHERE c.institution_id=reads_school_card_branding.institution_id
            AND c.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND c.status='active')
        OR EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.institution_id=reads_school_card_branding.institution_id
            AND ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND ga.status='active')
      );

    CREATE POLICY reads_school_card_branding_admin_write
      ON public.reads_school_card_branding FOR ALL TO sage_app
      USING (EXISTS (SELECT 1 FROM public.users u
        WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.institution_id=reads_school_card_branding.institution_id
          AND u.role='institution_admin' AND u.is_active=true))
      WITH CHECK (EXISTS (SELECT 1 FROM public.users u
        WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.institution_id=reads_school_card_branding.institution_id
          AND u.role='institution_admin' AND u.is_active=true));
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.reads_school_card_branding;")
),
      primary_color varchar(7) NOT NULL DEFAULT '#593D72' CHECK (primary_color ~ '^#[0-9A-Fa-f]{6}$'),
      accent_color varchar(7) NOT NULL DEFAULT '#B8A5C9' CHECK (accent_color ~ '^#[0-9A-Fa-f]{6}$'),
      show_reads_user_id boolean NOT NULL DEFAULT true,
      show_card_number boolean NOT NULL DEFAULT true,
      show_expiry boolean NOT NULL DEFAULT true,
      updated_by uuid,
      updated_at timestamptz NOT NULL DEFAULT now()
    );
    GRANT SELECT, INSERT, UPDATE ON public.reads_school_card_branding TO sage_app;
    ALTER TABLE public.reads_school_card_branding ENABLE ROW LEVEL SECURITY;

    CREATE POLICY reads_school_card_branding_select
      ON public.reads_school_card_branding FOR SELECT TO sage_app
      USING (
        public.sage_can_access_school(institution_id)
        OR EXISTS (SELECT 1 FROM public.reads_id_cards c
          WHERE c.institution_id=reads_school_card_branding.institution_id
            AND c.auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND c.status='active')
        OR EXISTS (SELECT 1 FROM public.reads_guardian_school_access ga
          WHERE ga.institution_id=reads_school_card_branding.institution_id
            AND ga.guardian_auth_user_id::text=current_setting('sage.auth_user_id',true)
            AND ga.status='active')
      );

    CREATE POLICY reads_school_card_branding_admin_write
      ON public.reads_school_card_branding FOR ALL TO sage_app
      USING (EXISTS (SELECT 1 FROM public.users u
        WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.institution_id=reads_school_card_branding.institution_id
          AND u.role='institution_admin' AND u.is_active=true))
      WITH CHECK (EXISTS (SELECT 1 FROM public.users u
        WHERE u.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND u.institution_id=reads_school_card_branding.institution_id
          AND u.role='institution_admin' AND u.is_active=true));
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.reads_school_card_branding;")
