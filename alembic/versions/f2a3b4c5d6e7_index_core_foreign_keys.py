"""Add targeted indexes for core SAGE foreign-key joins.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
"""
from alembic import op

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lesson assignment lookups and relationship checks.
    op.execute("CREATE INDEX IF NOT EXISTS ix_class_lesson_assignments_lesson_id ON public.class_lesson_assignments (lesson_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_class_lesson_assignments_lesson_version_id ON public.class_lesson_assignments (lesson_version_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_class_lesson_assignments_assigned_by_user_id ON public.class_lesson_assignments (assigned_by_user_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_class_lesson_assignments_class_institution ON public.class_lesson_assignments (class_id, institution_id)")

    # Invoice/payment and fee-schedule relationship lookups.
    op.execute("CREATE INDEX IF NOT EXISTS ix_institution_student_invoices_school_student_institution ON public.institution_student_invoices (school_student_id, institution_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_institution_fee_payments_invoice_institution ON public.institution_fee_payments (invoice_id, institution_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_institution_fee_items_fee_schedule_institution ON public.institution_fee_items (fee_schedule_id, institution_id)")

    # Lesson creator/reviewer audit relationships.
    op.execute("CREATE INDEX IF NOT EXISTS ix_lesson_versions_created_by_user_id ON public.lesson_versions (created_by_user_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_lesson_versions_reviewed_by_user_id ON public.lesson_versions (reviewed_by_user_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.ix_lesson_versions_reviewed_by_user_id")
    op.execute("DROP INDEX IF EXISTS public.ix_lesson_versions_created_by_user_id")
    op.execute("DROP INDEX IF EXISTS public.ix_institution_fee_items_fee_schedule_institution")
    op.execute("DROP INDEX IF EXISTS public.ix_institution_fee_payments_invoice_institution")
    op.execute("DROP INDEX IF EXISTS public.ix_institution_student_invoices_school_student_institution")
    op.execute("DROP INDEX IF EXISTS public.ix_class_lesson_assignments_class_institution")
    op.execute("DROP INDEX IF EXISTS public.ix_class_lesson_assignments_assigned_by_user_id")
    op.execute("DROP INDEX IF EXISTS public.ix_class_lesson_assignments_lesson_version_id")
    op.execute("DROP INDEX IF EXISTS public.ix_class_lesson_assignments_lesson_id")
