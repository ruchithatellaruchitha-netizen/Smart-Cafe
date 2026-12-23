"""Database schema for the Smart Campus Cafeteria pilot."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)

from .db import Base


class User(Base):
    __tablename__ = "app_user"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), nullable=False, unique=True, index=True)
    password_hash = Column(String(300), nullable=False)
    role = Column(String(20), nullable=False)  # student or staff
    display_name = Column(String(120), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("role IN ('student', 'staff')", name="ck_user_role"),
    )


class AuthSession(Base):
    __tablename__ = "auth_session"

    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    csrf_token = Column(String(64), nullable=False)
    user_id = Column(Integer, ForeignKey("app_user.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)


class CounterConfig(Base):
    __tablename__ = "counter_config"

    id = Column(Integer, primary_key=True, index=True)
    cafeteria_timezone = Column(String(64), nullable=False, default="UTC")
    # JSON: {"monday": {"start": "11:00", "end": "14:00"}, ...}. Null means open.
    weekly_service_hours = Column(Text, nullable=True)
    effective_date = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    is_active = Column(Boolean, nullable=False, default=True)


class ManualClosure(Base):
    __tablename__ = "manual_closure"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False, default=1)
    closed = Column(Boolean, nullable=False, default=False)
    changed_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actor_id = Column(String(100), nullable=True)

    __table_args__ = (Index("ix_manual_closure_counter_changed", "counter_id", "changed_at"),)


class MenuItemDraft(Base):
    __tablename__ = "menu_item_draft"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False, default=1)
    service_date = Column(Date, nullable=False)
    name = Column(String(200), nullable=False)
    status = Column(String(40), nullable=False, default="Not yet confirmed")
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    actor_id = Column(String(100), nullable=True)

    __table_args__ = (
        UniqueConstraint("counter_id", "service_date", "name", name="uq_draft_menu_per_date"),
        Index("ix_draft_menu_counter_date", "counter_id", "service_date"),
        CheckConstraint(
            "status IN ('Available', 'Running low', 'Sold out', 'Not yet confirmed')",
            name="ck_draft_menu_status",
        ),
    )


class MenuItemPublished(Base):
    __tablename__ = "menu_item_published"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False, default=1)
    service_date = Column(Date, nullable=False)
    name = Column(String(200), nullable=False)
    status = Column(String(40), nullable=False)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    actor_id = Column(String(100), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("counter_id", "service_date", "name", name="uq_published_menu_per_date"),
        Index("ix_published_menu_counter_date", "counter_id", "service_date"),
        CheckConstraint(
            "status IN ('Available', 'Running low', 'Sold out')",
            name="ck_published_menu_status",
        ),
    )


class SeatingCheck(Base):
    __tablename__ = "seating_check"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False, default=1)
    busy = Column(Boolean, nullable=False)
    checked_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actor_id = Column(String(100), nullable=True)

    __table_args__ = (Index("ix_seating_counter_checked", "counter_id", "checked_at"),)


class WaitObservation(Base):
    __tablename__ = "wait_observation"

    id = Column(String(36), primary_key=True)
    counter_id = Column(Integer, ForeignKey("counter_config.id", ondelete="CASCADE"), nullable=False, default=1)
    joined_queue_at = Column(DateTime(timezone=True), nullable=False)
    order_accepted_at = Column(DateTime(timezone=True), nullable=True)
    food_received_at = Column(DateTime(timezone=True), nullable=True)
    staff_actor_id = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("ix_observation_counter_created", "counter_id", "created_at"),
        CheckConstraint(
            "order_accepted_at IS NULL OR order_accepted_at >= joined_queue_at",
            name="ck_observation_accept_order",
        ),
        CheckConstraint(
            "food_received_at IS NULL OR order_accepted_at IS NULL OR food_received_at >= order_accepted_at",
            name="ck_observation_receive_order",
        ),
        CheckConstraint(
            "food_received_at IS NULL OR order_accepted_at IS NOT NULL",
            name="ck_observation_receive_requires_accept",
        ),
    )
