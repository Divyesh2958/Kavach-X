"""Add persistent authenticated user support messages.

Revision ID: 003_support_messages
Revises: 002_ncrb_crime_data
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "003_support_messages"
down_revision: Union[str, None] = "002_ncrb_crime_data"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "support_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reference_number", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="Pending", nullable=False),
        sa.Column("admin_response", sa.Text(), nullable=True),
        sa.Column("responded_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('Pending', 'Under Review', 'Answered')",
            name="ck_support_messages_status",
        ),
        sa.ForeignKeyConstraint(["responded_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reference_number", name="uq_support_messages_reference_number"),
    )
    op.create_index("ix_support_messages_id", "support_messages", ["id"], unique=False)
    op.create_index(
        "ix_support_messages_user_created_at",
        "support_messages",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_support_messages_status_created_at",
        "support_messages",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_support_messages_responded_by",
        "support_messages",
        ["responded_by"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("support_messages")
