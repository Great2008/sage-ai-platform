"""Add immutable assessment review events.

Revision ID: a72d9e4c61b8
Revises: f6b8d2a4c901
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a72d9e4c61b8"
down_revision: Union[str, Sequence[str], None] = "f6b8d2a4c901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assessment_review_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_auth_user_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("question_decisions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("notes", sa.String(2000), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["assessment_attempts.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attempt_id", name="uq_assessment_review_event_attempt"),
    )
    op.create_index(
        "ix_assessment_review_events_attempt_id",
        "assessment_review_events", ["attempt_id"]
    )
    op.create_index(
        "ix_assessment_review_events_reviewer_auth_user_id",
        "assessment_review_events", ["reviewer_auth_user_id"]
    )

    op.execute("REVOKE ALL PRIVILEGES ON TABLE assessment_review_events FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE assessment_review_events FROM anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT ON assessment_review_events TO sage_app")
    op.execute("ALTER TABLE assessment_review_events ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sage_assessment_review_events_reviewer_select
        ON assessment_review_events FOR SELECT TO sage_app
        USING (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
        CREATE POLICY sage_assessment_review_events_reviewer_insert
        ON assessment_review_events FOR INSERT TO sage_app
        WITH CHECK (EXISTS (
            SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.role = 'sage_superadmin' AND u.is_active = true
        ));
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Academic review history is an audit record; do not remove it through an automatic downgrade."
    )
