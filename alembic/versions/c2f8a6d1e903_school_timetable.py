"""School timetable scheduling with class, teacher and room clash protection."""
from typing import Sequence, Union

from alembic import op

revision: str = "c2f8a6d1e903"
down_revision: Union[str, Sequence[str], None] = "c9e4b7a1d203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE public.teaching_assignments
      ADD CONSTRAINT uq_timetable_teaching_assignment_scope
      UNIQUE (id,institution_id,class_id);

    CREATE TABLE public.academic_timetables (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      academic_session_id uuid NOT NULL,
      class_id uuid NOT NULL,
      title varchar(160) NOT NULL,
      status varchar(20) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','published','archived')),
      created_by uuid NOT NULL,
      published_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      CHECK ((status='published' AND published_at IS NOT NULL)
          OR (status<>'published' AND published_at IS NULL)),
      CONSTRAINT uq_academic_timetables_scope UNIQUE (id,institution_id,academic_session_id,class_id)
    );
    CREATE INDEX academic_timetables_school_session_idx
      ON public.academic_timetables(institution_id,academic_session_id,status);
    CREATE UNIQUE INDEX academic_timetables_one_current_per_class
      ON public.academic_timetables(institution_id,academic_session_id,class_id)
      WHERE status<>'archived';

    CREATE TABLE public.timetable_slots (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      timetable_id uuid NOT NULL,
      institution_id uuid NOT NULL REFERENCES public.institutions(id) ON DELETE RESTRICT,
      academic_session_id uuid NOT NULL REFERENCES public.academic_sessions(id) ON DELETE RESTRICT,
      class_id uuid NOT NULL REFERENCES public.institution_classes(id) ON DELETE RESTRICT,
      teaching_assignment_id uuid NOT NULL,
      day_of_week smallint NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
      starts_at time NOT NULL,
      ends_at time NOT NULL,
      room varchar(100),
      lesson_topic varchar(250),
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      CHECK (ends_at > starts_at),
      CHECK (room IS NULL OR length(trim(room)) > 0),
      CONSTRAINT fk_timetable_slot_timetable_scope\n        FOREIGN KEY (timetable_id,institution_id,academic_session_id,class_id)\n        REFERENCES public.academic_timetables(id,institution_id,academic_session_id,class_id) ON DELETE RESTRICT,\n      CONSTRAINT fk_timetable_slot_session_scope\n        FOREIGN KEY (academic_session_id,institution_id)\n        REFERENCES public.academic_sessions(id,institution_id) ON DELETE RESTRICT,\n      CONSTRAINT fk_timetable_slot_class_scope\n        FOREIGN KEY (class_id,institution_id)\n        REFERENCES public.institution_classes(id,institution_id) ON DELETE RESTRICT,\n      CONSTRAINT fk_timetable_slot_assignment_scope\n        FOREIGN KEY (teaching_assignment_id,institution_id,class_id)\n        REFERENCES public.teaching_assignments(id,institution_id,class_id) ON DELETE RESTRICT
    );
    CREATE INDEX timetable_slots_schedule_idx
      ON public.timetable_slots(institution_id,academic_session_id,day_of_week,starts_at);
    CREATE INDEX timetable_slots_teacher_assignment_idx
      ON public.timetable_slots(teaching_assignment_id);

    CREATE FUNCTION public.sage_is_timetable_admin(target_institution_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog,public,pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.institution_id=target_institution_id
          AND actor.is_active=true AND actor.role='institution_admin'
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_is_timetable_admin(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_is_timetable_admin(uuid) TO sage_app;

    CREATE FUNCTION public.sage_can_view_timetable(
      target_institution_id uuid,target_class_id uuid
    ) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog,public,pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1 FROM public.users actor
        WHERE actor.auth_user_id::text=current_setting('sage.auth_user_id',true)
          AND actor.institution_id=target_institution_id AND actor.is_active=true
          AND (
            actor.role='institution_admin'
            OR (actor.role='teacher' AND EXISTS (
              SELECT 1 FROM public.teaching_assignments ta
              WHERE ta.teacher_user_id=actor.id AND ta.class_id=target_class_id
                AND ta.institution_id=target_institution_id AND ta.is_active=true
            ))
            OR (actor.role='student' AND EXISTS (
              SELECT 1 FROM public.student_enrolments se
              WHERE se.student_user_id=actor.id AND se.class_id=target_class_id
                AND se.institution_id=target_institution_id AND se.status='active'
            ))
          )
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_view_timetable(uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_view_timetable(uuid,uuid) TO sage_app;

    CREATE FUNCTION public.sage_can_view_timetable_teacher(target_teacher_user_id uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog,public,pg_temp AS $sage$
      SELECT EXISTS (
        SELECT 1
        FROM public.teaching_assignments ta
        JOIN public.academic_timetables t
          ON t.institution_id=ta.institution_id AND t.class_id=ta.class_id
        WHERE ta.teacher_user_id=target_teacher_user_id AND ta.is_active=true
          AND t.status='published'
          AND public.sage_can_view_timetable(t.institution_id,t.class_id)
      )
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_can_view_timetable_teacher(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_can_view_timetable_teacher(uuid) TO sage_app;

    CREATE FUNCTION public.sage_get_timetable_slots(p_timetable_id uuid)
    RETURNS TABLE(
      out_slot_id uuid,
      out_teaching_assignment_id uuid,
      out_subject text,
      out_teacher_user_id uuid,
      out_teacher_name text,
      out_day_of_week smallint,
      out_starts_at time,
      out_ends_at time,
      out_room text,
      out_lesson_topic text
    )
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog,public,pg_temp AS $sage$
      SELECT s.id, s.teaching_assignment_id, ta.subject::text,
             ta.teacher_user_id, teacher.full_name::text,
             s.day_of_week, s.starts_at, s.ends_at,
             s.room::text, s.lesson_topic::text
      FROM public.timetable_slots s
      JOIN public.academic_timetables t ON t.id=s.timetable_id
      JOIN public.teaching_assignments ta ON ta.id=s.teaching_assignment_id
      JOIN public.users teacher ON teacher.id=ta.teacher_user_id
      WHERE s.timetable_id=p_timetable_id
        AND (
          public.sage_is_timetable_admin(t.institution_id)
          OR (t.status='published'
              AND public.sage_can_view_timetable(t.institution_id,t.class_id))
        )
      ORDER BY s.day_of_week,s.starts_at
    $sage$;
    REVOKE ALL ON FUNCTION public.sage_get_timetable_slots(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_get_timetable_slots(uuid) TO sage_app;

    ALTER TABLE public.academic_timetables ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.timetable_slots ENABLE ROW LEVEL SECURITY;
    GRANT SELECT,INSERT,UPDATE,DELETE ON public.academic_timetables TO sage_app;
    GRANT SELECT,INSERT,UPDATE,DELETE ON public.timetable_slots TO sage_app;

    CREATE POLICY academic_timetables_select ON public.academic_timetables
      FOR SELECT TO sage_app
      USING (
        public.sage_is_timetable_admin(institution_id)
        OR (status='published' AND public.sage_can_view_timetable(institution_id,class_id))
      );
    CREATE POLICY academic_timetables_insert ON public.academic_timetables
      FOR INSERT TO sage_app
      WITH CHECK (public.sage_is_timetable_admin(institution_id));
    CREATE POLICY academic_timetables_update ON public.academic_timetables
      FOR UPDATE TO sage_app
      USING (public.sage_is_timetable_admin(institution_id))
      WITH CHECK (public.sage_is_timetable_admin(institution_id));
    CREATE POLICY academic_timetables_delete ON public.academic_timetables
      FOR DELETE TO sage_app
      USING (public.sage_is_timetable_admin(institution_id));

    CREATE POLICY timetable_slots_select ON public.timetable_slots
      FOR SELECT TO sage_app
      USING (
        public.sage_is_timetable_admin(institution_id)
        OR (
          public.sage_can_view_timetable(institution_id,class_id)
          AND EXISTS (
            SELECT 1 FROM public.academic_timetables t
            WHERE t.id=timetable_slots.timetable_id AND t.status='published'
          )
        )
      );
    CREATE POLICY timetable_slots_insert ON public.timetable_slots
      FOR INSERT TO sage_app
      WITH CHECK (public.sage_is_timetable_admin(institution_id));
    CREATE POLICY timetable_slots_update ON public.timetable_slots
      FOR UPDATE TO sage_app
      USING (public.sage_is_timetable_admin(institution_id))
      WITH CHECK (public.sage_is_timetable_admin(institution_id));
    CREATE POLICY timetable_slots_delete ON public.timetable_slots
      FOR DELETE TO sage_app
      USING (public.sage_is_timetable_admin(institution_id));

    CREATE FUNCTION public.sage_validate_timetable_slot()
    RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog,public,pg_temp AS $sage$
    DECLARE v_teacher uuid; v_title text; v_conflict text;
    BEGIN
      IF NEW.ends_at<=NEW.starts_at THEN
        RAISE EXCEPTION 'timetable_invalid_period' USING ERRCODE='22023';
      END IF;
      PERFORM pg_advisory_xact_lock(hashtextextended(NEW.institution_id::text||NEW.academic_session_id::text,0));

      SELECT ta.teacher_user_id INTO v_teacher
      FROM public.teaching_assignments ta
      JOIN public.academic_timetables t ON t.id=NEW.timetable_id
      WHERE ta.id=NEW.teaching_assignment_id
        AND ta.institution_id=NEW.institution_id
        AND ta.class_id=NEW.class_id AND ta.is_active=true
        AND t.institution_id=NEW.institution_id
        AND t.academic_session_id=NEW.academic_session_id
        AND t.class_id=NEW.class_id AND t.status='draft';
      IF v_teacher IS NULL THEN
        RAISE EXCEPTION 'timetable_assignment_mismatch' USING ERRCODE='22023';
      END IF;

      SELECT CASE
        WHEN t.class_id=NEW.class_id THEN 'class'
        WHEN ta.teacher_user_id=v_teacher THEN 'teacher'
        WHEN NEW.room IS NOT NULL AND lower(trim(s.room))=lower(trim(NEW.room)) THEN 'room'
      END INTO v_conflict
      FROM public.timetable_slots s
      JOIN public.academic_timetables t ON t.id=s.timetable_id
      JOIN public.teaching_assignments ta ON ta.id=s.teaching_assignment_id
      WHERE s.id IS DISTINCT FROM NEW.id
        AND s.institution_id=NEW.institution_id
        AND s.academic_session_id=NEW.academic_session_id
        AND s.day_of_week=NEW.day_of_week
        AND s.starts_at<NEW.ends_at AND NEW.starts_at<s.ends_at
        AND t.status<>'archived'
        AND (
          t.class_id=NEW.class_id
          OR ta.teacher_user_id=v_teacher
          OR (NEW.room IS NOT NULL AND s.room IS NOT NULL
              AND lower(trim(s.room))=lower(trim(NEW.room)))
        )
      LIMIT 1;
      IF v_conflict IS NOT NULL THEN
        RAISE EXCEPTION 'timetable_%_clash',v_conflict USING ERRCODE='23505';
      END IF;
      RETURN NEW;
    END
    $sage$;

    REVOKE ALL ON FUNCTION public.sage_validate_timetable_slot() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.sage_validate_timetable_slot() TO sage_app;

    CREATE TRIGGER timetable_slots_validate
      BEFORE INSERT OR UPDATE ON public.timetable_slots
      FOR EACH ROW EXECUTE FUNCTION public.sage_validate_timetable_slot();
    """)
    

def downgrade() -> None:
    op.execute("""
    DROP TRIGGER IF EXISTS timetable_slots_validate ON public.timetable_slots;
    DROP FUNCTION IF EXISTS public.sage_validate_timetable_slot();
    DROP POLICY IF EXISTS timetable_slots_delete ON public.timetable_slots;
    DROP POLICY IF EXISTS timetable_slots_update ON public.timetable_slots;
    DROP POLICY IF EXISTS timetable_slots_insert ON public.timetable_slots;
    DROP POLICY IF EXISTS timetable_slots_select ON public.timetable_slots;
    DROP FUNCTION IF EXISTS public.sage_get_timetable_slots(uuid);
    DROP POLICY IF EXISTS academic_timetables_delete ON public.academic_timetables;
    DROP POLICY IF EXISTS academic_timetables_update ON public.academic_timetables;
    DROP POLICY IF EXISTS academic_timetables_insert ON public.academic_timetables;
    DROP POLICY IF EXISTS academic_timetables_select ON public.academic_timetables;
    DROP TABLE IF EXISTS public.timetable_slots;
    DROP TABLE IF EXISTS public.academic_timetables;
    DROP FUNCTION IF EXISTS public.sage_can_view_timetable_teacher(uuid);\n    DROP FUNCTION IF EXISTS public.sage_can_view_timetable(uuid,uuid);
    DROP FUNCTION IF EXISTS public.sage_is_timetable_admin(uuid);\n    ALTER TABLE public.teaching_assignments DROP CONSTRAINT IF EXISTS uq_timetable_teaching_assignment_scope;
    """)
