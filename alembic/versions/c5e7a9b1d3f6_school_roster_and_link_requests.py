"""School codes, school-managed student lists and KNOVA link requests.

Adds the school-roster linking flow alongside the legacy class-code flow.
Legacy tables and functions are intentionally retained during the transition.

Revision ID: c5e7a9b1d3f6
Revises: b4d6f8a0c2e5
Create Date: 2026-12-25
"""
from typing import Sequence, Union
from alembic import op

revision: str = "c5e7a9b1d3f6"
down_revision: Union[str, Sequence[str], None] = "b4d6f8a0c2e5"
branch_labels = None
depends_on = None

ADMIN_OF = """EXISTS (SELECT 1 FROM users u
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND u.is_active = true AND u.role = 'institution_admin'
          AND u.institution_id = {table}.institution_id)"""

TEACHER_OF_CLASS = """EXISTS (SELECT 1 FROM users u
        JOIN teaching_assignments ta ON ta.teacher_user_id = u.id AND ta.is_active = true
        WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
          AND u.is_active = true AND u.role = 'teacher'
          AND u.institution_id = {table}.institution_id AND ta.class_id = {class_ref})"""


def upgrade() -> None:
    # Preserve the legacy class-code tables and functions. Existing KNOVA links
    # and join codes remain available while the school-roster flow is introduced.

    op.execute("""
        CREATE FUNCTION public.sage_generate_school_code() RETURNS text
        LANGUAGE plpgsql VOLATILE SET search_path = pg_catalog, public AS $sage$
        DECLARE
            alphabet constant text := 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
            bytes bytea := decode(replace(gen_random_uuid()::text, '-', ''), 'hex');
            result text := '';
            i integer;
        BEGIN
            FOR i IN 0..7 LOOP
                result := result || substr(alphabet, (get_byte(bytes, i) % 32) + 1, 1);
            END LOOP;
            RETURN result;
        END
        $sage$;

        ALTER TABLE public.institutions ADD COLUMN school_code text;
        CREATE UNIQUE INDEX institutions_school_code_key ON public.institutions (school_code);
    """)
    op.execute("""
        DO $sage$
        DECLARE r record;
        BEGIN
            FOR r IN SELECT id FROM public.institutions WHERE school_code IS NULL LOOP
                LOOP
                    BEGIN
                        UPDATE public.institutions SET school_code = public.sage_generate_school_code() WHERE id = r.id;
                        EXIT;
                    EXCEPTION WHEN unique_violation THEN
                        NULL;
                    END;
                END LOOP;
            END LOOP;
        END
        $sage$;
        ALTER TABLE public.institutions
            ALTER COLUMN school_code SET DEFAULT public.sage_generate_school_code(),
            ALTER COLUMN school_code SET NOT NULL,
            ADD CONSTRAINT institutions_school_code_format CHECK (school_code ~ '^[A-HJ-NP-Z2-9]{8}$');
    """)

    op.execute("""
        CREATE TABLE public.school_students (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            institution_id uuid NOT NULL REFERENCES public.institutions (id) ON DELETE RESTRICT,
            admission_number text NOT NULL CHECK (char_length(admission_number) BETWEEN 1 AND 40),
            full_name text NOT NULL CHECK (char_length(full_name) BETWEEN 1 AND 120),
            class_id uuid REFERENCES public.institution_classes (id) ON DELETE SET NULL,
            guardian_name text CHECK (guardian_name IS NULL OR char_length(guardian_name) <= 120),
            guardian_phone text CHECK (guardian_phone IS NULL OR char_length(guardian_phone) <= 30),
            status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'left')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX school_students_admission_key
            ON public.school_students (institution_id, lower(admission_number));
        CREATE INDEX school_students_class ON public.school_students (class_id);

        CREATE TABLE public.knova_link_requests (
            link_ref uuid PRIMARY KEY,
            institution_id uuid NOT NULL REFERENCES public.institutions (id) ON DELETE RESTRICT,
            school_student_id uuid REFERENCES public.school_students (id) ON DELETE RESTRICT,
            claimed_admission_number text CHECK (claimed_admission_number IS NULL OR char_length(claimed_admission_number) BETWEEN 1 AND 40),
            requested_class_id uuid REFERENCES public.institution_classes (id) ON DELETE RESTRICT,
            display_name text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 120),
            status text NOT NULL CHECK (status IN ('pending_school', 'active', 'rejected', 'revoked')),
            terms_version text NOT NULL,
            requested_at timestamptz NOT NULL DEFAULT now(),
            decided_at timestamptz,
            decided_by_user_id uuid REFERENCES public.users (id) ON DELETE SET NULL,
            revoked_at timestamptz,
            CHECK (status <> 'active' OR school_student_id IS NOT NULL)
        );
        CREATE UNIQUE INDEX knova_link_requests_one_active
            ON public.knova_link_requests (school_student_id) WHERE status = 'active';
        CREATE INDEX knova_link_requests_pending
            ON public.knova_link_requests (institution_id) WHERE status = 'pending_school';

        ALTER TABLE public.school_students ENABLE ROW LEVEL SECURITY;
        ALTER TABLE public.knova_link_requests ENABLE ROW LEVEL SECURITY;
        GRANT SELECT, INSERT, UPDATE ON public.school_students TO sage_app;
        GRANT SELECT, UPDATE ON public.knova_link_requests TO sage_app;
    """)

    admin_students = ADMIN_OF.format(table="school_students")
    teacher_students = TEACHER_OF_CLASS.format(table="school_students", class_ref="school_students.class_id")
    admin_requests = ADMIN_OF.format(table="knova_link_requests")
    op.execute(f"""
        CREATE POLICY sage_school_students_admin ON public.school_students
        FOR ALL TO sage_app USING ({admin_students})
        WITH CHECK ({admin_students} AND (class_id IS NULL OR EXISTS (
            SELECT 1 FROM institution_classes c
            WHERE c.id = school_students.class_id AND c.institution_id = school_students.institution_id AND c.is_active)));

        CREATE POLICY sage_school_students_teacher ON public.school_students
        FOR SELECT TO sage_app USING (status = 'active' AND {teacher_students});

        CREATE POLICY sage_knova_link_requests_admin ON public.knova_link_requests
        FOR SELECT TO sage_app USING ({admin_requests});

        CREATE POLICY sage_knova_link_requests_admin_update ON public.knova_link_requests
        FOR UPDATE TO sage_app USING ({admin_requests}) WITH CHECK ({admin_requests});

        CREATE POLICY sage_knova_link_requests_teacher ON public.knova_link_requests
        FOR SELECT TO sage_app USING (status = 'active' AND EXISTS (
            SELECT 1 FROM school_students s WHERE s.id = knova_link_requests.school_student_id
              AND {TEACHER_OF_CLASS.format(table="s", class_ref="s.class_id")}));
    """)

    op.execute("""
        DO $sage$
        DECLARE r text;
        BEGIN
            FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
                    EXECUTE format('REVOKE ALL ON public.school_students, public.knova_link_requests FROM %I', r);
                END IF;
            END LOOP;
        END
        $sage$;
    """)

    # Staff-facing school code functions. They run as the owner but check who is calling.
    op.execute("""
        CREATE FUNCTION public.sage_my_school_code() RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
            SELECT i.school_code FROM public.institutions i
            JOIN public.users u ON u.institution_id = i.id
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true AND u.role = 'institution_admin' AND i.is_active = true
        $sage$;

        CREATE FUNCTION public.sage_rotate_school_code() RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
        DECLARE
            v_institution uuid;
            v_code text;
        BEGIN
            SELECT u.institution_id INTO v_institution FROM public.users u
            WHERE u.auth_user_id::text = current_setting('sage.auth_user_id', true)
              AND u.is_active = true AND u.role = 'institution_admin';
            IF v_institution IS NULL THEN
                RAISE EXCEPTION 'not_allowed' USING ERRCODE = '42501';
            END IF;
            LOOP
                BEGIN
                    UPDATE public.institutions SET school_code = public.sage_generate_school_code()
                    WHERE id = v_institution RETURNING school_code INTO v_code;
                    RETURN v_code;
                EXCEPTION WHEN unique_violation THEN
                    NULL;
                END;
            END LOOP;
        END
        $sage$;
    """)

    # Server-to-server functions used by KNOVA through signed requests.
    op.execute("""
        CREATE FUNCTION public.sage_v2_integration_link_status(p_link_ref uuid)
        RETURNS TABLE (out_institution text, out_class text, out_status text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
            SELECT i.name::text,
                   CASE WHEN r.status = 'active' THEN c.name::text ELSE requested.name::text END,
                   r.status
            FROM public.knova_link_requests r
            JOIN public.institutions i ON i.id = r.institution_id
            LEFT JOIN public.school_students s ON s.id = r.school_student_id
            LEFT JOIN public.institution_classes c ON c.id = s.class_id
            LEFT JOIN public.institution_classes requested ON requested.id = r.requested_class_id
            WHERE r.link_ref = p_link_ref
        $sage$;

        CREATE FUNCTION public.sage_v2_integration_school_classes(p_school_code text)
        RETURNS TABLE (out_institution text, out_class_id uuid, out_class text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
            SELECT i.name::text, c.id, c.name::text
            FROM public.institutions i
            JOIN public.institution_classes c ON c.institution_id = i.id
            WHERE i.school_code = upper(btrim(p_school_code))
              AND i.is_active = true AND c.is_active = true
            ORDER BY c.name
        $sage$;

        CREATE FUNCTION public.sage_v2_integration_request_link(
            p_school_code text, p_link_ref uuid, p_display_name text, p_class_id uuid, p_admission_number text, p_terms_version text
        )
        RETURNS TABLE (out_institution text, out_class text, out_status text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
        DECLARE
            v_institution uuid;
            v_requested_class uuid;
            v_legacy_code public.school_join_codes%ROWTYPE;
            v_rows integer;
        BEGIN
            IF p_class_id IS NOT NULL THEN
                SELECT i.id INTO v_institution FROM public.institutions i
                WHERE i.school_code = upper(btrim(p_school_code)) AND i.is_active;
                IF NOT FOUND THEN
                    RAISE EXCEPTION 'invalid_code' USING ERRCODE = 'P0002';
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM public.institution_classes c
                    WHERE c.id = p_class_id AND c.institution_id = v_institution AND c.is_active = true
                ) THEN
                    RAISE EXCEPTION 'invalid_class' USING ERRCODE = '22023';
                END IF;
                v_requested_class := p_class_id;
            ELSE
                -- Older KNOVA builds use a class-specific join code plus an admission number.
                -- Keep that flow working while newer builds use the school-wide code and class picker.
                SELECT jc.* INTO v_legacy_code
                FROM public.school_join_codes jc
                JOIN public.institutions i ON i.id = jc.institution_id AND i.is_active
                JOIN public.institution_classes c ON c.id = jc.class_id AND c.is_active
                WHERE jc.code = upper(btrim(p_school_code))
                  AND jc.is_active AND jc.expires_at > now() AND jc.uses < jc.max_uses
                FOR UPDATE OF jc;
                IF FOUND THEN
                    v_institution := v_legacy_code.institution_id;
                    v_requested_class := v_legacy_code.class_id;
                ELSE
                    SELECT i.id INTO v_institution FROM public.institutions i
                    WHERE i.school_code = upper(btrim(p_school_code)) AND i.is_active;
                    IF NOT FOUND THEN
                        RAISE EXCEPTION 'invalid_code' USING ERRCODE = 'P0002';
                    END IF;
                    IF nullif(btrim(p_admission_number), '') IS NULL THEN
                        RAISE EXCEPTION 'missing_student_reference' USING ERRCODE = '22023';
                    END IF;
                END IF;
            END IF;
            INSERT INTO public.knova_link_requests
                (link_ref, institution_id, requested_class_id, claimed_admission_number, display_name, status, terms_version)
            VALUES (p_link_ref, v_institution, v_requested_class, nullif(left(btrim(p_admission_number), 40), ''),
                    left(btrim(p_display_name), 120), 'pending_school', p_terms_version)
            ON CONFLICT (link_ref) DO NOTHING;
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            IF v_rows = 1 AND v_legacy_code.code IS NOT NULL THEN
                UPDATE public.school_join_codes SET uses = uses + 1 WHERE code = v_legacy_code.code;
            END IF;
            RETURN QUERY SELECT * FROM public.sage_v2_integration_link_status(p_link_ref);
        END
        $sage$;

        CREATE FUNCTION public.sage_v2_integration_revoke_link(p_link_ref uuid) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $sage$
        BEGIN
            PERFORM 1 FROM public.knova_link_requests WHERE link_ref = p_link_ref;
            IF NOT FOUND THEN
                RETURN false;
            END IF;
            UPDATE public.knova_link_requests SET status = 'revoked', revoked_at = now()
            WHERE link_ref = p_link_ref AND status IN ('pending_school', 'active');
            RETURN true;
        END
        $sage$;

        REVOKE ALL ON FUNCTION public.sage_generate_school_code() FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_my_school_code() FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_rotate_school_code() FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_link_status(uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_school_classes(text) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_request_link(text, uuid, text, uuid, text, text) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_v2_integration_revoke_link(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.sage_my_school_code() TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_rotate_school_code() TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_link_status(uuid) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_school_classes(text) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_request_link(text, uuid, text, uuid, text, text) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_v2_integration_revoke_link(uuid) TO sage_app;
    """)


def downgrade() -> None:
    op.execute("""
        DROP FUNCTION IF EXISTS public.sage_v2_integration_revoke_link(uuid);
        DROP FUNCTION IF EXISTS public.sage_v2_integration_request_link(text, uuid, text, uuid, text, text);
        DROP FUNCTION IF EXISTS public.sage_v2_integration_school_classes(text);
        DROP FUNCTION IF EXISTS public.sage_v2_integration_link_status(uuid);
        DROP FUNCTION IF EXISTS public.sage_rotate_school_code();
        DROP FUNCTION IF EXISTS public.sage_my_school_code();
        DROP TABLE IF EXISTS public.knova_link_requests;
        DROP TABLE IF EXISTS public.school_students;
        ALTER TABLE public.institutions DROP CONSTRAINT IF EXISTS institutions_school_code_format;
        ALTER TABLE public.institutions DROP COLUMN IF EXISTS school_code;
        DROP FUNCTION IF EXISTS public.sage_generate_school_code();
    """)
