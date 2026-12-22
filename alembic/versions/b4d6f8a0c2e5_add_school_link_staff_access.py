"""Let institution staff manage class codes and see linked KNOVA students.

Revision ID: b4d6f8a0c2e5
Revises: a3c5e7f9b1d4
Create Date: 2026-12-22
"""
from typing import Sequence, Union
from alembic import op

revision: str = "b4d6f8a0c2e5"
down_revision: Union[str, Sequence[str], None] = "a3c5e7f9b1d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        GRANT SELECT, INSERT, UPDATE ON public.school_join_codes TO sage_app;
        GRANT SELECT ON public.knova_student_links TO sage_app;

        CREATE POLICY sage_school_join_codes_admin ON public.school_join_codes
        FOR ALL TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = school_join_codes.institution_id)
        ) WITH CHECK (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = school_join_codes.institution_id)
            AND EXISTS (SELECT 1 FROM institution_classes c
                WHERE c.id = school_join_codes.class_id
                  AND c.institution_id = school_join_codes.institution_id AND c.is_active = true)
        );

        -- Staff only ever see students whose link is active. Students waiting for a guardian stay hidden.
        CREATE POLICY sage_knova_student_links_select ON public.knova_student_links
        FOR SELECT TO sage_app USING (
            status = 'active'
            AND EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.institution_id = knova_student_links.institution_id
                  AND (u.role = 'institution_admin'
                    OR (u.role = 'teacher' AND EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = knova_student_links.class_id
                          AND ta.teacher_user_id = u.id AND ta.is_active = true))))
        );
    """)


def downgrade() -> None:
    op.execute("""
        DROP POLICY IF EXISTS sage_knova_student_links_select ON public.knova_student_links;
        DROP POLICY IF EXISTS sage_school_join_codes_admin ON public.school_join_codes;
        REVOKE ALL ON public.knova_student_links FROM sage_app;
        REVOKE ALL ON public.school_join_codes FROM sage_app;
    """)
