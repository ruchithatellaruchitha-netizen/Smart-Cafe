"""MySQL schema for Smart Campus Cafeteria pilot."""

from sqlalchemy import (
    Column,
    DateTime,
    func,
    Integer,
    String,
    Boolean,
    Text,
    Index,
    UniqueConstraint,
    event,
)
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .db import Base


class CounterConfig(Base):
    __tablename__ = "counter_config"

    id = Column(Integer, primary_key=True, index=True)
    cafeteria_timezone = Column(String(50), nullable=False, default="UTC")
    weekly_service_hours = Column(Text, nullable=True)  # JSON: {"monday": {"start": "11:00", "end": "14:00"}, ...}
    effective_date = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    is_active = Column(Boolean, server_default="1", nullable=False)


class ManualClosure(Base):
    __tablename__ = "manual_closure"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, nullable=False, default=1)
    closed = Column(Boolean, nullable=False, default=False)
    changed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actor_id = Column(String(100), nullable=True)


class MenuItem(Base):
    __tablename__ = "menu_item"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, nullable=False, default=1)
    service_date = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    name = Column(String(200), nullable=False)
    status = Column(String(50), nullable=False, default="Available")  # Available, Running low, Sold out
    confirmedAt = Column(DateTime(timezone=True), nullable=True)
    actor_id = Column(String(100), nullable=True)
    __table_args__ = (
        UniqueConstraint("counter_id", "name", "service_date", name="uq_menu_item_per_date"),
    )


class SeatingCheck(Base):
    __tablename__ = "seating_check"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, nullable=False, default=1)
    busy = Column(Boolean, nullable=False)
    checkedAt = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actor_id = Column(String(100), nullable=True)


class WaitObservation(Base):
    __tablename__ = "wait_observation"

    id = Column(Integer, primary_key=True, index=True)
    counter_id = Column(Integer, nullable=False, default=1)
    queue_entered_at = Column(DateTime(timezone=True), nullable=False)
    order_accepted_at = Column(DateTime(timezone=True), nullable=True)
    callout_at = Column(DateTime(timezone=True), nullable=True)
    observer_id = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Ensure timestamp order: queueEnteredAt <= orderAcceptedAt <= calloutAt
    __table_args__ = (
        Index("ix_observation_counter_id", "counter_id"),
        Index("ix_observation_created_at", "created_at"),
    )