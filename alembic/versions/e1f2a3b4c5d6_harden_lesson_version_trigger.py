"""Harden published lesson version trigger function privileges.

Revision ID: e1f2a3b4c5d6
Revises: d8f3a1c6e902
Create Date: 2027-01-02
"""
from alembic import op

revision = "e1f2a3b4c5d6"
down_revision = "d8f3a1c6e902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER FUNCTION public.sage_prevent_published_lesson_version_edit() "
        "SET search_path = pg_catalog"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION "
        "public.sage_prevent_published_lesson_version_edit() "
        "FROM PUBLIC, anon, authenticated"
    )


def downgrade() -> None:
    op.execute(
        "ALTER FUNCTION public.sage_prevent_published_lesson_version_edit() "
        "RESET search_path"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION "
        "public.sage_prevent_published_lesson_version_edit() TO PUBLIC"
    )
