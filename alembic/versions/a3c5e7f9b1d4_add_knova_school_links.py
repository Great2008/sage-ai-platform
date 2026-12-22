"""Add school join codes and KNOVA student links.

Revision ID: a3c5e7f9b1d4
Revises: d9e2f3a4b5c6
Create Date: 2026-12-22
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a3c5e7f9b1d4"
down_revision: Union[str, Sequence[str], None] = "d9e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE public.school_join_codes (
            code text PRIMARY KEY CHECK (code ~ '^[A-HJ-NP-Z2-9]{8}$'),
            institution_id uuid NOT NULL REFERENCES public.institutions (id) ON DELETE CASCADE,
            class_id uuid NOT NULL REFERENCES public.institution_classes (id) ON DELETE CASCADE,
            created_by_user_id uuid REFERENCES public.users (id) ON DELETE SET NULL,
            expires_at timestamptz NOT NULL,
            max_uses integer NOT NULL DEFAULT 100 CHECK (max_uses > 0),
            uses integer NOT NULL DEFAULT 0 CHECK (uses >= 0),
            is_active boolean NOT NULL DEFAULT true,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE public.knova_student_links (
            link_ref uuid PRIMARY KEY,
            institution_id uuid NOT NULL REFERENCES public.institutions (id) ON DELETE RESTRICT,
            class_id uuid NOT NULL REFERENCES public.institution_classes (id) ON DELETE RESTRICT,
            display_name text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 120),
            status text NOT NULL CHECK (status IN ('pending_guardian', 'active', 'revoked')),
            terms_version text NOT NULL,
            linked_at timestamptz NOT NULL DEFAULT now(),
            revoked_at timestamptz
        );
        CREATE INDEX knova_student_links_class ON public.knova_student_links (class_id) WHERE status = 'active';
        ALTER TABLE public.school_join_codes ENABLE ROW LEVEL SECURITY;
        ALTER TABLE public.knova_student_links ENABLE ROW LEVEL SECURITY;
    """)
    # No policies on purpose. Staff views are added with the staff screens. Until then only the functions below can write.
    op.execute("""
        DO $sage$
        DECLARE r text;
        BEGIN
            FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
                    EXECUTE format('REVOKE ALL ON public.school_join_codes, public.knova_student_links FROM %I', r);
                END IF;
            END LOOP;
        END
        $sage$;
    """)
    op.execute("""
        CREATE FUNCTION public.sage_integration_redeem_link(
            p_code text, p_link_ref uuid, p_display_name text, p_guardian_pending boolean, p_terms_version text
        )
        RETURNS TABLE (out_institution text, out_class text, out_status text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp
        AS $sage$
        DECLARE
            v_code public.school_join_codes%ROWTYPE;
            v_rows integer;
        BEGIN
            SELECT jc.* INTO v_code
            FROM public.school_join_codes jc
            JOIN public.institutions i ON i.id = jc.institution_id AND i.is_active
            JOIN public.institution_classes c ON c.id = jc.class_id AND c.is_active
            WHERE jc.code = p_code AND jc.is_active AND jc.expires_at > now() AND jc.uses < jc.max_uses
            FOR UPDATE OF jc;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'invalid_code' USING ERRCODE = 'P0002';
            END IF;
            INSERT INTO public.knova_student_links (link_ref, institution_id, class_id, display_name, status, terms_version)
            VALUES (p_link_ref, v_code.institution_id, v_code.class_id, left(p_display_name, 120),
                    CASE WHEN p_guardian_pending THEN 'pending_guardian' ELSE 'active' END, p_terms_version)
            ON CONFLICT (link_ref) DO NOTHING;
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            IF v_rows = 1 THEN
                UPDATE public.school_join_codes SET uses = uses + 1 WHERE code = p_code;
            END IF;
            RETURN QUERY
                SELECT i.name::text, c.name::text, l.status
                FROM public.knova_student_links l
                JOIN public.institutions i ON i.id = l.institution_id
                JOIN public.institution_classes c ON c.id = l.class_id
                WHERE l.link_ref = p_link_ref;
        END
        $sage$;

        CREATE FUNCTION public.sage_integration_revoke_link(p_link_ref uuid)
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp
        AS $sage$
        BEGIN
            PERFORM 1 FROM public.knova_student_links WHERE link_ref = p_link_ref;
            IF NOT FOUND THEN
                RETURN false;
            END IF;
            UPDATE public.knova_student_links SET status = 'revoked', revoked_at = now()
            WHERE link_ref = p_link_ref AND status <> 'revoked';
            RETURN true;
        END
        $sage$;

        REVOKE ALL ON FUNCTION public.sage_integration_redeem_link(text, uuid, text, boolean, text) FROM PUBLIC;
        REVOKE ALL ON FUNCTION public.sage_integration_revoke_link(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.sage_integration_redeem_link(text, uuid, text, boolean, text) TO sage_app;
        GRANT EXECUTE ON FUNCTION public.sage_integration_revoke_link(uuid) TO sage_app;
    """)


def downgrade() -> None:
    op.execute("""
        DROP FUNCTION IF EXISTS public.sage_integration_revoke_link(uuid);
        DROP FUNCTION IF EXISTS public.sage_integration_redeem_link(text, uuid, text, boolean, text);
        DROP TABLE IF EXISTS public.knova_student_links;
        DROP TABLE IF EXISTS public.school_join_codes;
    """)
