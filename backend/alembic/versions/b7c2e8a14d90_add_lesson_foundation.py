"""Add the SAGE structured lesson content foundation.

Revision ID: b7c2e8a14d90
Revises: a91c5e7d3b20
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b7c2e8a14d90"
down_revision: Union[str, Sequence[str], None] = "a91c5e7d3b20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lessons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=True),
        sa.Column("curriculum", sa.String(150), nullable=False),
        sa.Column("education_level", sa.String(100), nullable=False),
        sa.Column("subject", sa.String(150), nullable=False),
        sa.Column("topic", sa.String(200), nullable=False),
        sa.Column("subtopic", sa.String(200), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("slug", sa.String(260), nullable=False),
        sa.Column("summary", sa.String(2000), nullable=False),
        sa.Column("learning_objectives", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("content_source", sa.String(20), nullable=False, server_default="teacher"),
        sa.Column("access_type", sa.String(30), nullable=False, server_default="free"),
        sa.Column("publication_scope", sa.String(30), nullable=False, server_default="institution"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("content_source IN ('teacher', 'ai')", name="ck_lessons_content_source"),
        sa.CheckConstraint("access_type IN ('free', 'subscription', 'institution')", name="ck_lessons_access_type"),
        sa.CheckConstraint("publication_scope IN ('institution', 'platform')", name="ck_lessons_publication_scope"),
        sa.CheckConstraint("estimated_minutes BETWEEN 1 AND 600", name="ck_lessons_estimated_minutes"),
    )
    op.create_index("ix_lessons_owner_user_id", "lessons", ["owner_user_id"])
    op.create_index("ix_lessons_institution_id", "lessons", ["institution_id"])
    op.create_index("ix_lessons_institution_status", "lessons", ["institution_id", "updated_at"])
    op.create_index("ix_lessons_subject_topic", "lessons", ["subject", "topic"])

    op.create_table(
        "lesson_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("requested_publication_scope", sa.String(30), nullable=False, server_default="institution"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.String(2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id", "version_number", name="uq_lesson_versions_number"),
        sa.CheckConstraint("status IN ('draft', 'submitted', 'changes_requested', 'approved', 'published', 'rejected', 'archived')", name="ck_lesson_versions_status"),
        sa.CheckConstraint("requested_publication_scope IN ('institution', 'platform')", name="ck_lesson_versions_publication_scope"),
    )
    op.create_index("ix_lesson_versions_lesson_id", "lesson_versions", ["lesson_id"])
    op.create_index("ix_lesson_versions_review_queue", "lesson_versions", ["status", "submitted_at"])

    op.create_table(
        "lesson_review_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_version_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_user_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_role", sa.String(30), nullable=False),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("notes", sa.String(2000), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_version_id"], ["lesson_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("decision IN ('approved', 'rejected', 'changes_requested')", name="ck_lesson_review_events_decision"),
        sa.CheckConstraint("reviewer_role IN ('institution_admin', 'sage_superadmin')", name="ck_lesson_review_events_reviewer_role"),
    )
    op.create_index("ix_lesson_review_events_version_date", "lesson_review_events", ["lesson_version_id", "reviewed_at"])

    op.create_table(
        "lesson_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_version_id", sa.Uuid(), nullable=False),
        sa.Column("current_section_key", sa.String(120), nullable=True),
        sa.Column("completed_sections", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(30), nullable=False, server_default="in_progress"),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lesson_version_id"], ["lesson_versions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "lesson_version_id", name="uq_lesson_progress_student_version"),
        sa.CheckConstraint("status IN ('in_progress', 'completed')", name="ck_lesson_progress_status"),
    )
    op.create_index("ix_lesson_progress_student_activity", "lesson_progress", ["student_id", "last_activity_at"])

    op.create_table(
        "lesson_access_grants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(30), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("source IN ('subscription', 'manual_grant')", name="ck_lesson_access_grants_source"),
    )
    op.create_index("ix_lesson_access_grants_user_validity", "lesson_access_grants", ["user_id", "valid_until"])

    # Application access is restricted to the least-privilege runtime role.
    for table, grants in {
        "lessons": "SELECT, INSERT, UPDATE",
        "lesson_versions": "SELECT, INSERT, UPDATE",
        "lesson_review_events": "SELECT, INSERT",
        "lesson_progress": "SELECT, INSERT, UPDATE",
        "lesson_access_grants": "SELECT, INSERT, UPDATE, DELETE",
    }.items():
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {table} FROM PUBLIC")
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {table} FROM anon, authenticated, service_role")
        op.execute(f"GRANT {grants} ON TABLE {table} TO sage_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")

    op.execute("""
        CREATE FUNCTION sage_can_access_lesson(target_lesson_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM lessons l
                JOIN users viewer
                  ON viewer.auth_user_id::text = current_setting('sage.auth_user_id', true)
                WHERE l.id = target_lesson_id
                  AND l.is_active = true
                  AND viewer.is_active = true
                  AND viewer.role = 'student'
                  AND EXISTS (
                      SELECT 1 FROM lesson_versions lv
                      WHERE lv.lesson_id = l.id AND lv.status = 'published'
                  )
                  AND (
                      (l.access_type = 'free' AND (
                          l.publication_scope = 'platform'
                          OR viewer.institution_id = l.institution_id
                      ))
                      OR (l.access_type = 'institution' AND viewer.institution_id = l.institution_id)
                      OR (l.access_type = 'subscription'
                          AND (l.publication_scope = 'platform' OR viewer.institution_id = l.institution_id)
                          AND EXISTS (
                          SELECT 1 FROM lesson_access_grants g
                          WHERE g.lesson_id = l.id AND g.user_id = viewer.id
                            AND g.valid_from <= now()
                            AND (g.valid_until IS NULL OR g.valid_until > now())
                      ))
                  )
            )
        $$;
        REVOKE ALL ON FUNCTION sage_can_access_lesson(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION sage_can_access_lesson(uuid) TO sage_app;

        CREATE POLICY sage_lessons_select ON lessons FOR SELECT TO sage_app
        USING (
            owner_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true) AND is_active = true)
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin')
            OR (institution_id IS NOT NULL AND EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = lessons.institution_id))
            OR sage_can_access_lesson(id)
        );
        CREATE POLICY sage_lessons_insert ON lessons FOR INSERT TO sage_app
        WITH CHECK (EXISTS (SELECT 1 FROM users u
            WHERE u.id = lessons.owner_user_id
              AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true
              AND u.role IN ('teacher', 'institution_admin', 'sage_superadmin')
              AND (u.role = 'sage_superadmin' OR u.institution_id IS NOT DISTINCT FROM lessons.institution_id)));
        CREATE POLICY sage_lessons_update ON lessons FOR UPDATE TO sage_app
        USING (
            owner_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND is_active = true AND role IN ('teacher', 'institution_admin'))
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin')
            OR (institution_id IS NOT NULL AND EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND u.institution_id = lessons.institution_id))
        )
        WITH CHECK (
            EXISTS (SELECT 1 FROM users owner WHERE owner.id = lessons.owner_user_id
                AND owner.is_active = true
                AND (owner.role = 'sage_superadmin' OR owner.institution_id IS NOT DISTINCT FROM lessons.institution_id))
            AND (
                owner_user_id IN (SELECT id FROM users
                    WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
                      AND is_active = true)
                OR EXISTS (SELECT 1 FROM users admin
                    WHERE admin.auth_user_id::text = current_setting('sage.auth_user_id', true)
                      AND admin.is_active = true AND admin.role = 'sage_superadmin')
                OR (institution_id IS NOT NULL AND EXISTS (SELECT 1 FROM users admin
                    WHERE admin.auth_user_id::text = current_setting('sage.auth_user_id', true)
                      AND admin.is_active = true AND admin.role = 'institution_admin'
                      AND admin.institution_id = lessons.institution_id))
            )
        );

        CREATE POLICY sage_lesson_versions_select ON lesson_versions FOR SELECT TO sage_app
        USING (
            EXISTS (SELECT 1 FROM lessons l WHERE l.id = lesson_versions.lesson_id
                AND (l.owner_user_id IN (SELECT id FROM users
                        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true) AND is_active = true)
                  OR EXISTS (SELECT 1 FROM users u
                        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                          AND u.is_active = true AND u.role = 'sage_superadmin')
                  OR (l.institution_id IS NOT NULL AND EXISTS (SELECT 1 FROM users u
                        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                          AND u.is_active = true AND u.role = 'institution_admin'
                          AND u.institution_id = l.institution_id)))
            )
            OR (status = 'published' AND sage_can_access_lesson(lesson_id))
        );
        CREATE POLICY sage_lesson_versions_insert ON lesson_versions FOR INSERT TO sage_app
        WITH CHECK (
            created_by_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND is_active = true AND role IN ('teacher', 'institution_admin', 'sage_superadmin'))
            AND EXISTS (SELECT 1 FROM lessons l JOIN users actor
                ON actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                WHERE l.id = lesson_versions.lesson_id AND actor.is_active = true
                  AND (actor.role = 'sage_superadmin'
                    OR (actor.id = l.owner_user_id AND actor.institution_id IS NOT DISTINCT FROM l.institution_id)
                    OR (actor.role = 'institution_admin' AND actor.institution_id = l.institution_id)))
        );
        CREATE FUNCTION sage_prevent_published_lesson_version_edit()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $sage$
        BEGIN
            IF OLD.status = 'published' THEN
                RAISE EXCEPTION 'Published lesson versions are immutable; create a new version.';
            END IF;
            RETURN NEW;
        END;
        $sage$;
        CREATE TRIGGER trg_sage_immutable_published_lesson_version
        BEFORE UPDATE ON lesson_versions
        FOR EACH ROW EXECUTE FUNCTION sage_prevent_published_lesson_version_edit();

        CREATE POLICY sage_lesson_versions_update ON lesson_versions FOR UPDATE TO sage_app
        USING (
            (status IN ('draft', 'changes_requested') AND EXISTS (
                SELECT 1 FROM lessons l JOIN users actor ON actor.id = l.owner_user_id
                WHERE l.id = lesson_versions.lesson_id
                  AND actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true AND actor.role = 'teacher'
            ))
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin')
            OR EXISTS (SELECT 1 FROM lessons l JOIN users u ON u.institution_id = l.institution_id
                WHERE l.id = lesson_versions.lesson_id
                  AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND lesson_versions.requested_publication_scope = 'institution')
        )
        WITH CHECK (
            (status IN ('draft', 'changes_requested', 'submitted') AND EXISTS (
                SELECT 1 FROM lessons l JOIN users actor ON actor.id = l.owner_user_id
                WHERE l.id = lesson_versions.lesson_id
                  AND actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true AND actor.role = 'teacher'
            ))
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin')
            OR EXISTS (SELECT 1 FROM lessons l JOIN users u ON u.institution_id = l.institution_id
                WHERE l.id = lesson_versions.lesson_id
                  AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin'
                  AND lesson_versions.requested_publication_scope = 'institution'
                  AND lesson_versions.status IN ('draft', 'changes_requested', 'submitted', 'published', 'rejected'))
        );

        CREATE POLICY sage_lesson_review_events_select ON lesson_review_events FOR SELECT TO sage_app
        USING (
            reviewer_user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true))
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin')
            OR EXISTS (SELECT 1 FROM lesson_versions lv JOIN lessons l ON l.id = lv.lesson_id
                JOIN users u ON u.institution_id = l.institution_id
                WHERE lv.id = lesson_review_events.lesson_version_id
                  AND u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'institution_admin')
        );
        CREATE POLICY sage_lesson_review_events_insert ON lesson_review_events FOR INSERT TO sage_app
        WITH CHECK (
            reviewer_user_id IN (SELECT id FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND (
                    u.role = 'sage_superadmin'
                    OR (u.role = 'institution_admin' AND EXISTS (
                        SELECT 1 FROM lesson_versions lv JOIN lessons l ON l.id = lv.lesson_id
                        WHERE lv.id = lesson_review_events.lesson_version_id
                          AND lv.requested_publication_scope = 'institution'
                          AND l.institution_id = u.institution_id
                    ))
                  ))
        );

        CREATE POLICY sage_lesson_progress_select ON lesson_progress FOR SELECT TO sage_app
        USING (student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true) AND u.is_active = true));
        CREATE POLICY sage_lesson_progress_insert ON lesson_progress FOR INSERT TO sage_app
        WITH CHECK (
            student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student')
            AND EXISTS (SELECT 1 FROM lesson_versions lv
                WHERE lv.id = lesson_progress.lesson_version_id AND lv.status = 'published'
                  AND sage_can_access_lesson(lv.lesson_id))
        );
        CREATE POLICY sage_lesson_progress_update ON lesson_progress FOR UPDATE TO sage_app
        USING (student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true AND u.role = 'student'))
        WITH CHECK (
            student_id IN (SELECT sp.id FROM student_profiles sp JOIN users u ON u.id = sp.user_id
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'student')
            AND EXISTS (SELECT 1 FROM lesson_versions lv
                WHERE lv.id = lesson_progress.lesson_version_id AND lv.status = 'published'
                  AND sage_can_access_lesson(lv.lesson_id))
        );

        CREATE POLICY sage_lesson_access_grants_select ON lesson_access_grants FOR SELECT TO sage_app
        USING (user_id IN (SELECT id FROM users
                WHERE auth_user_id::text = current_setting('sage.auth_user_id', true))
            OR EXISTS (SELECT 1 FROM users u
                WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND u.is_active = true AND u.role = 'sage_superadmin'));
        CREATE POLICY sage_lesson_access_grants_insert ON lesson_access_grants FOR INSERT TO sage_app
        WITH CHECK (
            EXISTS (SELECT 1 FROM users actor
                WHERE actor.id = lesson_access_grants.granted_by_user_id
                  AND actor.auth_user_id::text = current_setting('sage.auth_user_id', true)
                  AND actor.is_active = true
                  AND (actor.role = 'sage_superadmin'
                    OR (actor.role = 'institution_admin' AND EXISTS (
                        SELECT 1 FROM lessons l JOIN users target ON target.id = lesson_access_grants.user_id
                        WHERE l.id = lesson_access_grants.lesson_id
                          AND l.institution_id = actor.institution_id
                          AND target.institution_id = actor.institution_id
                    ))))
        );
        CREATE POLICY sage_lesson_access_grants_update ON lesson_access_grants FOR UPDATE TO sage_app
        USING (EXISTS (SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true AND u.role = 'sage_superadmin'));
        CREATE POLICY sage_lesson_access_grants_delete ON lesson_access_grants FOR DELETE TO sage_app
        USING (EXISTS (SELECT 1 FROM users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true AND u.role = 'sage_superadmin'));
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Lesson content, review history and learner progress must be preserved. Use a forward migration."
    )
