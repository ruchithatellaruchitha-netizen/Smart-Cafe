"""Initial TRD schema.

Revision ID: 0001_trd_schema
Revises:
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_trd_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=80), nullable=False),
        sa.Column("password_hash", sa.String(length=300), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("username", name="uq_app_user_username"),
        sa.CheckConstraint("role IN ('student', 'staff')", name="ck_user_role"),
    )
    op.create_index("ix_app_user_username", "app_user", ["username"], unique=True)

    op.create_table(
        "auth_session",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_token", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("app_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_auth_session_token_hash"),
    )
    op.create_index("ix_auth_session_token_hash", "auth_session", ["token_hash"], unique=True)
    op.create_index("ix_auth_session_user_id", "auth_session", ["user_id"])

    op.create_table(
        "counter_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cafeteria_timezone", sa.String(length=64), nullable=False),
        sa.Column("weekly_service_hours", sa.Text(), nullable=True),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
    )

    op.create_table(
        "manual_closure",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("counter_id", sa.Integer(), sa.ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False),
        sa.Column("closed", sa.Boolean(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("actor_id", sa.String(length=100), nullable=True),
    )
    op.create_index("ix_manual_closure_counter_changed", "manual_closure", ["counter_id", "changed_at"])

    op.create_table(
        "menu_item_draft",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("counter_id", sa.Integer(), sa.ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actor_id", sa.String(length=100), nullable=True),
        sa.UniqueConstraint("counter_id", "service_date", "name", name="uq_draft_menu_per_date"),
        sa.CheckConstraint(
            "status IN ('Available', 'Running low', 'Sold out', 'Not yet confirmed')",
            name="ck_draft_menu_status",
        ),
    )
    op.create_index("ix_draft_menu_counter_date", "menu_item_draft", ["counter_id", "service_date"])

    op.create_table(
        "menu_item_published",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("counter_id", sa.Integer(), sa.ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actor_id", sa.String(length=100), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("counter_id", "service_date", "name", name="uq_published_menu_per_date"),
        sa.CheckConstraint(
            "status IN ('Available', 'Running low', 'Sold out')",
            name="ck_published_menu_status",
        ),
    )
    op.create_index("ix_published_menu_counter_date", "menu_item_published", ["counter_id", "service_date"])

    op.create_table(
        "seating_check",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("counter_id", sa.Integer(), sa.ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False),
        sa.Column("busy", sa.Boolean(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("actor_id", sa.String(length=100), nullable=True),
    )
    op.create_index("ix_seating_counter_checked", "seating_check", ["counter_id", "checked_at"])

    op.create_table(
        "wait_observation",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("counter_id", sa.Integer(), sa.ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False),
        sa.Column("joined_queue_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("order_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("food_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("staff_actor_id", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "order_accepted_at IS NULL OR order_accepted_at >= joined_queue_at",
            name="ck_observation_accept_order",
        ),
        sa.CheckConstraint(
            "food_received_at IS NULL OR order_accepted_at IS NULL OR food_received_at >= order_accepted_at",
            name="ck_observation_receive_order",
        ),
        sa.CheckConstraint(
            "food_received_at IS NULL OR order_accepted_at IS NOT NULL",
            name="ck_observation_receive_requires_accept",
        ),
    )
    op.create_index("ix_observation_counter_created", "wait_observation", ["counter_id", "created_at"])


def downgrade() -> None:
    op.drop_table("wait_observation")
    op.drop_table("seating_check")
    op.drop_table("menu_item_published")
    op.drop_table("menu_item_draft")
    op.drop_table("manual_closure")
    op.drop_table("counter_config")
    op.drop_table("auth_session")
    op.drop_table("app_user")
