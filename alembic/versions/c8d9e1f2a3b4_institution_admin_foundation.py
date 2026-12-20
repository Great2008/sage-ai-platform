"""Add the secure institution administration foundation.

Revision ID: c8d9e1f2a3b4
Revises: b7c2e8a14d90
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op

revision: str = "c8d9e1f2a3b4"
down_revision: Union[str, Sequence[str], None] = "b7c2e8a14d90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A narrowly scoped helper lets RLS policies identify the authenticated
    # Superadmin without recursively querying the RLS-protected users table.
    op.execute("""
        CREATE FUNCTION public.sage_is_superadmin()
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT EXISTS (
                SELECT 1 FROM public.users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true
                  AND u.role = 'sage_superadmin'
            )
        $$;
        REVOKE ALL ON FUNCTION public.sage_is_superadmin() FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.sage_is_superadmin() TO sage_app;
    """)

    op.execute("""
        GRANT SELECT, INSERT, UPDATE ON public.institutions TO sage_app;
        GRANT SELECT ON public.users TO sage_app;
        GRANT UPDATE (role, institution_id, updated_at) ON public.users TO sage_app;

        CREATE POLICY sage_users_select_superadmin
            ON public.users FOR SELECT TO sage_app
            USING (public.sage_is_superadmin());
        CREATE POLICY sage_users_update_superadmin
            ON public.users FOR UPDATE TO sage_app
            USING (public.sage_is_superadmin())
            WITH CHECK (public.sage_is_superadmin());
        CREATE POLICY sage_institutions_select_superadmin
            ON public.institutions FOR SELECT TO sage_app
            USING (public.sage_is_superadmin());
        CREATE POLICY sage_institutions_insert_superadmin
            ON public.institutions FOR INSERT TO sage_app
            WITH CHECK (public.sage_is_superadmin());
        CREATE POLICY sage_institutions_update_superadmin
            ON public.institutions FOR UPDATE TO sage_app
            USING (public.sage_is_superadmin())
            WITH CHECK (public.sage_is_superadmin());
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Institution administration security is intentionally irreversible. "
        "Use a separately reviewed forward migration for policy changes."
    )
