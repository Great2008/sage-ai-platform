"""Add owner-scoped persistent assessment attempts.
Revision ID: e4a9c6d1b2f0
Revises: d2f4c8a91b63
Create Date: 2026-12-18
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e4a9c6d1b2f0"
down_revision: Union[str, Sequence[str], None] = "d2f4c8a91b63"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "assessment_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("auth_user_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("subject", sa.String(150), nullable=False),
        sa.Column("topic", sa.String(250), nullable=False),
        sa.Column("education_level", sa.String(100), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("evidence_status", sa.String(40), nullable=False),
        sa.Column("mastery_updated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assessment_attempts_owner_created", "assessment_attempts", ["auth_user_id", "created_at"])
    op.create_index("ix_assessment_attempts_student_topic", "assessment_attempts", ["student_id", "subject", "topic"])
    op.execute("REVOKE ALL PRIVILEGES ON TABLE assessment_attempts FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE assessment_attempts FROM anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT, UPDATE ON assessment_attempts TO sage_app")
    op.execute("ALTER TABLE assessment_attempts ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sage_assessment_attempts_select_own
        ON assessment_attempts FOR SELECT TO sage_app
        USING (auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)));
        CREATE POLICY sage_assessment_attempts_insert_own
        ON assessment_attempts FOR INSERT TO sage_app
        WITH CHECK (auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)));
        CREATE POLICY sage_assessment_attempts_update_own
        ON assessment_attempts FOR UPDATE TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
            )
        )
        WITH CHECK (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
            AND student_id IN (
                SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
            )
        );
    """)

def downgrade() -> None:
    raise RuntimeError("Assessment evidence is learner data; do not drop it in an automatic rollback.")
