"""Add persistent, owner-scoped SAGE Tutor conversations.

Revision ID: d2f4c8a91b63
Revises: b91f2a7c4d10
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d2f4c8a91b63"
down_revision: Union[str, Sequence[str], None] = "b91f2a7c4d10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tutor_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("auth_user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_tutor_conversations_owner_updated",
        "tutor_conversations",
        ["auth_user_id", "updated_at"],
    )

    op.create_table(
        "tutor_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "role IN ('user', 'model')", name="ck_tutor_message_role"
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["tutor_conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_tutor_messages_conversation_created",
        "tutor_messages",
        ["conversation_id", "created_at"],
    )

    # Remove Supabase's broad default API grants. These new tables are
    # accessible only through the least-privilege backend application role.
    op.execute(
        "REVOKE ALL PRIVILEGES ON TABLE tutor_conversations, tutor_messages "
        "FROM PUBLIC"
    )
    op.execute("""
        REVOKE ALL PRIVILEGES ON TABLE tutor_conversations, tutor_messages
        FROM anon, authenticated, service_role
    """)

    # Only the least-privilege application role can access these tables.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON tutor_conversations TO sage_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON tutor_messages TO sage_app")
    op.execute("ALTER TABLE tutor_conversations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tutor_messages ENABLE ROW LEVEL SECURITY")

    op.execute("""
        CREATE POLICY sage_tutor_conversations_select_own
        ON tutor_conversations FOR SELECT TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
        );

        CREATE POLICY sage_tutor_conversations_insert_own
        ON tutor_conversations FOR INSERT TO sage_app
        WITH CHECK (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
        );

        CREATE POLICY sage_tutor_conversations_update_own
        ON tutor_conversations FOR UPDATE TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
        )
        WITH CHECK (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
        );

        CREATE POLICY sage_tutor_conversations_delete_own
        ON tutor_conversations FOR DELETE TO sage_app
        USING (
            auth_user_id::text = current_setting('sage.auth_user_id', true)
        );

        CREATE POLICY sage_tutor_messages_select_own
        ON tutor_messages FOR SELECT TO sage_app
        USING (
            EXISTS (
                SELECT 1
                FROM tutor_conversations c
                WHERE c.id = tutor_messages.conversation_id
                  AND c.auth_user_id::text =
                      current_setting('sage.auth_user_id', true)
            )
        );

        CREATE POLICY sage_tutor_messages_insert_own
        ON tutor_messages FOR INSERT TO sage_app
        WITH CHECK (
            EXISTS (
                SELECT 1
                FROM tutor_conversations c
                WHERE c.id = tutor_messages.conversation_id
                  AND c.auth_user_id::text =
                      current_setting('sage.auth_user_id', true)
            )
        );

        CREATE POLICY sage_tutor_messages_delete_own
        ON tutor_messages FOR DELETE TO sage_app
        USING (
            EXISTS (
                SELECT 1
                FROM tutor_conversations c
                WHERE c.id = tutor_messages.conversation_id
                  AND c.auth_user_id::text =
                      current_setting('sage.auth_user_id', true)
            )
        );
    """)


def downgrade() -> None:
    # Conversation history is learner data; never drop it as an automatic
    # rollback side effect. Use a separately reviewed data-retention change.
    raise RuntimeError(
        "This data migration is intentionally irreversible. "
        "Do not drop stored learner conversations automatically."
    )
