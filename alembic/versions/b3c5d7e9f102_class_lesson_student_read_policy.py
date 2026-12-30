"""Allow enrolled learners to read their class lesson assignments.

Revision ID: b3c5d7e9f102
Revises: b2f4d6e8a103
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b3c5d7e9f102"
down_revision: Union[str, Sequence[str], None] = "b2f4d6e8a103"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS sage_class_lesson_assignments_select ON class_lesson_assignments")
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
                    OR (actor.role = 'student' AND EXISTS (
                        SELECT 1 FROM student_enrolments se
                        WHERE se.class_id = class_lesson_assignments.class_id
                          AND se.institution_id = class_lesson_assignments.institution_id
                          AND se.student_user_id = actor.id
                          AND se.status = 'active'
                    ))
                  )
            )
        )
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS sage_class_lesson_assignments_select ON class_lesson_assignments")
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
        )
    """)
