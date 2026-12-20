"""Add institution academic sessions, classes, enrolments and assignments.

Revision ID: d9e2f3a4b5c6
Revises: c8d9e1f2a3b4
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d9e2f3a4b5c6"
down_revision: Union[str, Sequence[str], None] = "c8d9e1f2a3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The disposable RLS suite exercises institution, roster and enrolment isolation.
    op.create_table(
        "institution_admin_provisioning_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("action IN ('provisioned', 'revoked')", name="ck_institution_admin_events_action"),
    )
    op.create_index(
        "ix_institution_admin_events_institution_date",
        "institution_admin_provisioning_events",
        ["institution_id", "created_at"],
    )
    op.execute("REVOKE ALL PRIVILEGES ON TABLE institution_admin_provisioning_events FROM PUBLIC, anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT ON TABLE institution_admin_provisioning_events TO sage_app")
    op.execute("ALTER TABLE institution_admin_provisioning_events ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sage_institution_admin_events_superadmin
        ON institution_admin_provisioning_events FOR ALL TO sage_app
        USING (public.sage_is_superadmin())
        WITH CHECK (public.sage_is_superadmin());
    """)

    op.create_table(
        "academic_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institution_id", "name", name="uq_academic_sessions_institution_name"),
        sa.UniqueConstraint("id", "institution_id", name="uq_academic_sessions_id_institution"),
        sa.CheckConstraint("ends_on > starts_on", name="ck_academic_sessions_date_order"),
    )
    op.create_index("ix_academic_sessions_institution_dates", "academic_sessions", ["institution_id", "starts_on", "ends_on"])
    op.execute("CREATE UNIQUE INDEX uq_academic_sessions_one_current ON academic_sessions (institution_id) WHERE is_current = true AND is_active = true")

    op.create_table(
        "institution_classes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("academic_session_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("grade_level", sa.String(80), nullable=False),
        sa.Column("section", sa.String(80), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["academic_session_id", "institution_id"], ["academic_sessions.id", "academic_sessions.institution_id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("id", "institution_id", name="uq_institution_classes_id_institution"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("academic_session_id", "name", name="uq_institution_classes_session_name"),
        sa.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_institution_classes_capacity"),
    )
    op.create_index("ix_institution_classes_institution_session", "institution_classes", ["institution_id", "academic_session_id"])

    op.create_unique_constraint("uq_users_id_institution", "users", ["id", "institution_id"])

    op.create_table(
        "student_enrolments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("class_id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id", "institution_id"], ["institution_classes.id", "institution_classes.institution_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_user_id", "institution_id"], ["users.id", "users.institution_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("status IN ('active', 'transferred', 'withdrawn', 'completed')", name="ck_student_enrolments_status"),
        sa.CheckConstraint("(status = 'active' AND ended_at IS NULL) OR (status <> 'active' AND ended_at IS NOT NULL)", name="ck_student_enrolments_end_state"),
    )
    op.create_index("ix_student_enrolments_class_status", "student_enrolments", ["class_id", "status"])
    op.create_index("ix_student_enrolments_student_status", "student_enrolments", ["student_user_id", "status"])
    op.execute("""
        CREATE UNIQUE INDEX uq_student_enrolments_one_active
        ON student_enrolments (student_user_id)
        WHERE status = 'active'
    """)

    op.create_table(
        "teaching_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("class_id", sa.Uuid(), nullable=False),
        sa.Column("teacher_user_id", sa.Uuid(), nullable=False),
        sa.Column("subject", sa.String(150), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id", "institution_id"], ["institution_classes.id", "institution_classes.institution_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["teacher_user_id", "institution_id"], ["users.id", "users.institution_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("class_id", "teacher_user_id", "subject", name="uq_teaching_assignments_class_teacher_subject"),
    )
    op.create_index("ix_teaching_assignments_teacher_active", "teaching_assignments", ["teacher_user_id", "is_active"])
    op.create_index("ix_teaching_assignments_class_active", "teaching_assignments", ["class_id", "is_active"])

    op.create_table(
        "student_enrolment_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrolment_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("notes", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["enrolment_id"], ["student_enrolments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("event_type IN ('enrolled', 'transferred', 'withdrawn', 'completed', 'reactivated')", name="ck_student_enrolment_events_type"),
    )
    op.create_index("ix_student_enrolment_events_enrolment_date", "student_enrolment_events", ["enrolment_id", "created_at"])

    table_grants = {
        "academic_sessions": "SELECT, INSERT, UPDATE",
        "institution_classes": "SELECT, INSERT, UPDATE",
        "student_enrolments": "SELECT, INSERT, UPDATE",
        "teaching_assignments": "SELECT, INSERT, UPDATE",
        "student_enrolment_events": "SELECT, INSERT",
    }
    for table, grants in table_grants.items():
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {table} FROM PUBLIC, anon, authenticated, service_role")
        op.execute(f"GRANT {grants} ON TABLE {table} TO sage_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


    op.execute("""
        CREATE SCHEMA IF NOT EXISTS sage_private;
        REVOKE ALL ON SCHEMA sage_private FROM PUBLIC;
        GRANT USAGE ON SCHEMA sage_private TO sage_app;

        CREATE FUNCTION sage_private.sage_can_view_institution_user(target_user_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public, sage_private, pg_temp
        AS $sage$
            SELECT EXISTS (
                SELECT 1
                FROM public.users actor
                JOIN public.users target ON target.id = target_user_id
                WHERE actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true
                  AND (
                    (actor.role = 'institution_admin'
                      AND target.institution_id = actor.institution_id)
                    OR
                    (actor.role = 'teacher'
                      AND target.role = 'student'
                      AND target.institution_id = actor.institution_id
                      AND EXISTS (
                        SELECT 1
                        FROM public.student_enrolments se
                        JOIN public.teaching_assignments ta
                          ON ta.class_id = se.class_id
                         AND ta.teacher_user_id = actor.id
                         AND ta.is_active = true
                        WHERE se.student_user_id = target.id
                          AND se.status = 'active'
                      ))
                  )
            )
        $sage$;
        REVOKE ALL ON FUNCTION sage_private.sage_can_view_institution_user(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION sage_private.sage_can_view_institution_user(uuid) TO sage_app;

        CREATE POLICY sage_users_select_institution_roster ON public.users
        FOR SELECT TO sage_app
        USING (sage_private.sage_can_view_institution_user(id));
    """)

    op.execute("""
        CREATE POLICY sage_academic_sessions_select ON academic_sessions
        FOR SELECT TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.institution_id = academic_sessions.institution_id
                  AND u.role IN ('institution_admin', 'teacher', 'student'))
        );
        CREATE POLICY sage_academic_sessions_admin_write ON academic_sessions
        FOR ALL TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = academic_sessions.institution_id)
        ) WITH CHECK (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = academic_sessions.institution_id)
        );

        CREATE POLICY sage_institution_classes_select ON institution_classes
        FOR SELECT TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.institution_id = institution_classes.institution_id
                  AND (u.role = 'institution_admin'
                    OR (u.role = 'teacher' AND EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = institution_classes.id AND ta.teacher_user_id = u.id AND ta.is_active = true
                    ))
                    OR (u.role = 'student' AND EXISTS (
                        SELECT 1 FROM student_enrolments se
                        WHERE se.class_id = institution_classes.id AND se.student_user_id = u.id AND se.status = 'active'
                    ))))
        );
        CREATE POLICY sage_institution_classes_admin_write ON institution_classes
        FOR ALL TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = institution_classes.institution_id)
        ) WITH CHECK (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = institution_classes.institution_id)
        );

        CREATE POLICY sage_student_enrolments_select ON student_enrolments
        FOR SELECT TO sage_app USING (
            student_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true) AND is_active = true)
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.institution_id = student_enrolments.institution_id
                  AND (u.role = 'institution_admin'
                    OR (u.role = 'teacher' AND EXISTS (
                        SELECT 1 FROM teaching_assignments ta
                        WHERE ta.class_id = student_enrolments.class_id AND ta.teacher_user_id = u.id AND ta.is_active = true
                    ))))
        );
        CREATE POLICY sage_student_enrolments_admin_write ON student_enrolments
        FOR ALL TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = student_enrolments.institution_id)
        ) WITH CHECK (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = student_enrolments.institution_id)
            AND EXISTS (SELECT 1 FROM users student
                WHERE student.id = student_enrolments.student_user_id
                  AND student.role = 'student' AND student.is_active = true
                  AND student.institution_id = student_enrolments.institution_id)
        );

        CREATE POLICY sage_teaching_assignments_select ON teaching_assignments
        FOR SELECT TO sage_app USING (
            teacher_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true) AND is_active = true)
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = teaching_assignments.institution_id)
        );
        CREATE POLICY sage_teaching_assignments_admin_write ON teaching_assignments
        FOR ALL TO sage_app USING (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = teaching_assignments.institution_id)
        ) WITH CHECK (
            EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = teaching_assignments.institution_id)
            AND EXISTS (SELECT 1 FROM users teacher
                WHERE teacher.id = teaching_assignments.teacher_user_id
                  AND teacher.role = 'teacher' AND teacher.is_active = true
                  AND teacher.institution_id = teaching_assignments.institution_id)
        );

        CREATE POLICY sage_student_enrolment_events_select ON student_enrolment_events
        FOR SELECT TO sage_app USING (
            EXISTS (SELECT 1 FROM student_enrolments se
                WHERE se.id = student_enrolment_events.enrolment_id
                  AND (se.student_user_id IN (SELECT id FROM users
                        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true))
                    OR EXISTS (SELECT 1 FROM users u
                        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                          AND u.is_active = true AND u.role = 'institution_admin'
                          AND u.institution_id = se.institution_id)))
        );
        CREATE POLICY sage_student_enrolment_events_insert ON student_enrolment_events
        FOR INSERT TO sage_app WITH CHECK (
            actor_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND is_active = true AND role = 'institution_admin')
            AND EXISTS (SELECT 1 FROM student_enrolments se
                JOIN users actor ON actor.id = student_enrolment_events.actor_user_id
                WHERE se.id = student_enrolment_events.enrolment_id
                  AND se.institution_id = actor.institution_id)
        );
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Academic enrolment history is retained. Use a reviewed forward migration."
    )
