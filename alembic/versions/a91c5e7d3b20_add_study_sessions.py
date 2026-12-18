"""Add owner-scoped persistent study planner sessions.

Revision ID: a91c5e7d3b20
Revises: f6b8d2a4c901
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a91c5e7d3b20"
down_revision: Union[str, Sequence[str], None] = "f6b8d2a4c901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("auth_user_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("subject", sa.String(length=150), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="planned"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("duration_minutes >= 5 AND duration_minutes <= 480", name="ck_study_sessions_duration"),
        sa.CheckConstraint("status IN ('planned', 'completed')", name="ck_study_sessions_status"),
    )
    op.create_index("ix_study_sessions_owner_date", "study_sessions", ["auth_user_id", "scheduled_date"])
    op.create_index("ix_study_sessions_student_date", "study_sessions", ["student_id", "scheduled_date"])

    op.execute("REVOKE ALL PRIVILEGES ON TABLE study_sessions FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE study_sessions FROM anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON study_sessions TO sage_app")
    op.execute("ALTER TABLE study_sessions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sage_study_sessions_select_own
        ON study_sessions FOR SELECT TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp
                JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student'
                  AND u.institution_id IS NULL
            )
        );
        CREATE POLICY sage_study_sessions_insert_own
        ON study_sessions FOR INSERT TO sage_app
        WITH CHECK (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp
                JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student'
                  AND u.institution_id IS NULL
            )
        );
        CREATE POLICY sage_study_sessions_update_own
        ON study_sessions FOR UPDATE TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp
                JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student'
                  AND u.institution_id IS NULL
            )
        )
        WITH CHECK (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp
                JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student'
                  AND u.institution_id IS NULL
            )
        );
        CREATE POLICY sage_study_sessions_delete_own
        ON study_sessions FOR DELETE TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp
                JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student'
                  AND u.institution_id IS NULL
            )
        );
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Study plans are learner records; preserve them and use a forward migration instead."
    )
