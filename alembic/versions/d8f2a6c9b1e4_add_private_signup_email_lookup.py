"""Add a private, narrowly scoped active-email lookup for signup hooks.

Revision ID: d8f2a6c9b1e4
Revises: c5e7a9b1d3f6
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op

revision: str = "d8f2a6c9b1e4"
down_revision: Union[str, Sequence[str], None] = "c5e7a9b1d3f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep the lookup outside exposed schemas. The SECURITY DEFINER owner is
    # the migration role, while only the least-privilege API role can execute it.
    op.execute("""
        CREATE SCHEMA IF NOT EXISTS private;
        REVOKE ALL ON SCHEMA private FROM PUBLIC;
        GRANT USAGE ON SCHEMA private TO sage_app;

        CREATE OR REPLACE FUNCTION private.sage_is_active_email(p_email text)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
            SELECT EXISTS (
                SELECT 1
                FROM public.users u
                WHERE lower(btrim(u.email)) = lower(btrim(p_email))
                  AND u.is_active IS TRUE
            );
        $function$;

        REVOKE ALL ON FUNCTION private.sage_is_active_email(text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION private.sage_is_active_email(text) TO sage_app;
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS private.sage_is_active_email(text)")
