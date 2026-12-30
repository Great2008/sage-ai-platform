"""Add class-level published lesson assignments.

Revision ID: b2f4d6e8a103
Revises: a1e3c5d7f902
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2f4d6e8a103"
down_revision: Union[str, Sequence[str], None] = "a1e3c5d7f902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_lesson_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("class_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_version_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id", "institution_id"], ["institution_classes.id", "institution_classes.institution_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lesson_version_id"], ["lesson_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("class_id", "lesson_version_id", name="uq_class_lesson_assignments_class_version"),
    )
    op.create_index("ix_class_lesson_assignments_class_active", "class_lesson_assignments", ["class_id", "is_active"])
    op.create_index("ix_class_lesson_assignments_institution", "class_lesson_assignments", ["institution_id", "assigned_at"])
    op.execute("REVOKE ALL PRIVILEGES ON TABLE class_lesson_assignments FROM PUBLIC, anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT, UPDATE ON TABLE class_lesson_assignments TO sage_app")
    op.execute("ALTER TABLE class_lesson_assignments ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sage_class_lesson_assignments_select
        ON class_lesson_assignments FOR SELECT TO sage_app
        USING (
            EXISTS (
                SELECT 1 FROM users actor
                WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true
                  AND actor.institution_id = class_lesson_assignments.institution_id
                  AND (
                    actor.role = 'institution_admin'
                    OR (actor.role = 'teacher' AND EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = class_lesson_assignments.class_id
                          AND ta.teacher_user_id = actor.id AND ta.is_active = true
                    ))
                  )
            )
        );
        CREATE POLICY sage_class_lesson_assignments_write
        ON class_lesson_assignments FOR ALL TO sage_app
        USING (
            EXISTS (
                SELECT 1 FROM users actor
                WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true
                  AND actor.role IN ('institution_admin', 'teacher')
                  AND actor.institution_id = class_lesson_assignments.institution_id
                  AND (
                    actor.role = 'institution_admin'
                    OR EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = class_lesson_assignments.class_id
                          AND ta.teacher_user_id = actor.id AND ta.is_active = true
                    )
                  )
            )
        )
        WITH CHECK (
            EXISTS (
                SELECT 1 FROM users actor
                JOIN institution_classes c ON c.id = class_lesson_assignments.class_id
                    AND c.institution_id = class_lesson_assignments.institution_id
                JOIN lessons l ON l.id = class_lesson_assignments.lesson_id
                    AND l.institution_id = class_lesson_assignments.institution_id
                JOIN lesson_versions lv ON lv.id = class_lesson_assignments.lesson_version_id
                    AND lv.lesson_id = l.id AND lv.status = 'published'
                WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true
                  AND actor.institution_id = class_lesson_assignments.institution_id
                  AND actor.role IN ('institution_admin', 'teacher')
                  AND (
                    actor.role = 'institution_admin'
                    OR EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = c.id AND ta.teacher_user_id = actor.id
                          AND ta.is_active = true AND ta.subject = l.subject
                    )
                  )
            )
        );
    """)


def downgrade() -> None:
    op.drop_table("class_lesson_assignments")
