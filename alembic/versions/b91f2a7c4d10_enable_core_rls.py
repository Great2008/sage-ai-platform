"""Enable tenant-aware RLS for SAGE core learning tables.

Revision ID: b91f2a7c4d10
Revises: 67d443bff504
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b91f2a7c4d10"
down_revision: Union[str, Sequence[str], None] = "67d443bff504"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NOLOGIN group role. Create a separate LOGIN role in Supabase and grant
    # it membership in sage_app. Never use postgres/service_role at runtime.
    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sage_app') THEN
            CREATE ROLE sage_app NOLOGIN INHERIT NOSUPERUSER NOCREATEDB
                NOCREATEROLE NOREPLICATION NOBYPASSRLS;
        END IF;
    END
    $$;
    """)
    op.execute("ALTER ROLE sage_app NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
    # Remove the broad table privileges present on existing Supabase projects.
    # RLS does not protect TRUNCATE, so revoke every direct privilege first.
    op.execute("""
        REVOKE ALL PRIVILEGES ON TABLE
            institutions, users, student_profiles, learning_progress, alembic_version
        FROM PUBLIC;
    """)
    op.execute("""
    DO $$
    DECLARE role_name text;
    BEGIN
        FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated', 'service_role']
        LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
                EXECUTE format(
                    'REVOKE ALL PRIVILEGES ON TABLE institutions, users, student_profiles, learning_progress, alembic_version FROM %I',
                    role_name
                );
            END IF;
        END LOOP;
    END
    $$;
    """)
    # Table-level REVOKE does not remove separately granted column privileges.
    # Remove those too (the hosted database currently has REFERENCES grants).
    op.execute("""
    DO $
    DECLARE table_name text; role_name text; column_name text;
    BEGIN
        FOREACH table_name IN ARRAY ARRAY[
            'institutions', 'users', 'student_profiles',
            'learning_progress', 'alembic_version'
        ] LOOP
            FOREACH role_name IN ARRAY ARRAY[
                'PUBLIC', 'anon', 'authenticated', 'service_role'
            ] LOOP
                IF role_name = 'PUBLIC' OR EXISTS (
                    SELECT 1 FROM pg_roles WHERE rolname = role_name
                ) THEN
                    FOR column_name IN
                        SELECT attname FROM pg_attribute
                        WHERE attrelid = format('public.%I', table_name)::regclass
                          AND attnum > 0 AND NOT attisdropped
                    LOOP
                        EXECUTE format(
                            'REVOKE ALL PRIVILEGES (%I) ON TABLE public.%I FROM %s',
                            column_name, table_name,
                            CASE WHEN role_name = 'PUBLIC' THEN 'PUBLIC'
                                 ELSE quote_ident(role_name) END
                        );
                    END LOOP;
                END IF;
            END LOOP;
        END LOOP;
    END
    $;
    """)
    # Future tables created by the migration owner must not become public by default.
    op.execute("""
        ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
        REVOKE ALL ON TABLES FROM PUBLIC;
    """)
    op.execute("""
    DO $$
    DECLARE role_name text;
    BEGIN
        FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated', 'service_role']
        LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
                EXECUTE format(
                    'ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON TABLES FROM %I',
                    role_name
                );
            END IF;
        END LOOP;
    END
    $$;
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO sage_app")
    op.execute("""
        GRANT SELECT ON institutions TO sage_app;
        GRANT SELECT, INSERT ON users TO sage_app;
        GRANT UPDATE (full_name, email) ON users TO sage_app;
        GRANT SELECT, INSERT, UPDATE ON student_profiles TO sage_app;
        GRANT SELECT, INSERT, UPDATE ON learning_progress TO sage_app;
    """)

    # RLS is enabled (not forced) so the migration owner can perform
    # controlled schema changes. sage_app itself is explicitly NOBYPASSRLS.
    for table in ("institutions", "users", "student_profiles", "learning_progress", "alembic_version"):
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')

    op.execute("""
    CREATE POLICY sage_users_select_own ON users
      FOR SELECT TO sage_app
      USING (auth_user_id::text = current_setting('sage.auth_user_id', true));

    CREATE POLICY sage_users_insert_self_student ON users
      FOR INSERT TO sage_app
      WITH CHECK (
        auth_user_id::text = current_setting('sage.auth_user_id', true)
        AND role = 'student'
        AND institution_id IS NULL
      );

    CREATE POLICY sage_users_update_own ON users
      FOR UPDATE TO sage_app
      USING (
        auth_user_id::text = current_setting('sage.auth_user_id', true)
        AND role = 'student'
        AND institution_id IS NULL
      )
      WITH CHECK (
        auth_user_id::text = current_setting('sage.auth_user_id', true)
        AND role = 'student'
        AND institution_id IS NULL
      );

    CREATE POLICY sage_student_profiles_select_own ON student_profiles
      FOR SELECT TO sage_app
      USING (user_id IN (
        SELECT id FROM users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_student_profiles_insert_own ON student_profiles
      FOR INSERT TO sage_app
      WITH CHECK (user_id IN (
        SELECT id FROM users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_student_profiles_update_own ON student_profiles
      FOR UPDATE TO sage_app
      USING (user_id IN (
        SELECT id FROM users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
      ))
      WITH CHECK (user_id IN (
        SELECT id FROM users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_learning_progress_select_own ON learning_progress
      FOR SELECT TO sage_app
      USING (student_id IN (
        SELECT sp.id FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_learning_progress_insert_own ON learning_progress
      FOR INSERT TO sage_app
      WITH CHECK (student_id IN (
        SELECT sp.id FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_learning_progress_update_own ON learning_progress
      FOR UPDATE TO sage_app
      USING (student_id IN (
        SELECT sp.id FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
      ))
      WITH CHECK (student_id IN (
        SELECT sp.id FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
      ));

    CREATE POLICY sage_institutions_select_member ON institutions
      FOR SELECT TO sage_app
      USING (id IN (
        SELECT institution_id FROM users
        WHERE auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND institution_id IS NOT NULL
      ));
    """)


def downgrade() -> None:
    # Disabling RLS during an automated rollback could expose student records.
    raise RuntimeError(
        "This security migration is intentionally irreversible. "
        "Use a separately reviewed forward migration for policy changes."
    )
