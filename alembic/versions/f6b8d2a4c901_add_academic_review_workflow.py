"""Add academic review workflow and verified mastery evidence.

Revision ID: f6b8d2a4c901
Revises: e4a9c6d1b2f0
Create Date: 2026-12-18
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f6b8d2a4c901"
down_revision: Union[str, Sequence[str], None] = "e4a9c6d1b2f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assessment_attempts", sa.Column("reviewed_by", sa.Uuid(), nullable=True))
    op.add_column("assessment_attempts", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("assessment_attempts", sa.Column("review_notes", sa.String(2000), nullable=True))

    op.execute("""
        GRANT SELECT, UPDATE ON assessment_attempts TO sage_app;
        CREATE POLICY sage_assessment_attempts_reviewer_select
        ON assessment_attempts FOR SELECT TO sage_app
        USING (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
        CREATE POLICY sage_assessment_attempts_reviewer_update
        ON assessment_attempts FOR UPDATE TO sage_app
        USING (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ))
        WITH CHECK (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));

        CREATE POLICY sage_learning_progress_reviewer_select
        ON learning_progress FOR SELECT TO sage_app
        USING (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
        CREATE POLICY sage_learning_progress_reviewer_insert
        ON learning_progress FOR INSERT TO sage_app
        WITH CHECK (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
        CREATE POLICY sage_learning_progress_reviewer_update
        ON learning_progress FOR UPDATE TO sage_app
        USING (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ))
        WITH CHECK (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Academic review decisions and learner mastery are auditable learning records; "
        "do not remove them through an automatic downgrade."
    )
