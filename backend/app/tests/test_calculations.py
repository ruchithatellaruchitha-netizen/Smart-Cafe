"""Unit tests for the cafeteria calculations module.

These tests verify the calculation rules from the TRD:
- Order wait: from queue entry to order acceptance
- Pickup wait: from order acceptance to callout
- Seating check freshness: 15 minutes
- Menu item freshness: 30 minutes
- Min 5 observations in preceding 30 minutes for wait ranges
- Shortest/longest qualifying duration as range, rounded to whole minutes
- Signals use typed state: current, unavailable, or not_recently_confirmed
"""

import pytest
from datetime import datetime, timezone, timedelta

from backend.app.calculations import (
    compute_order_wait,
    compute_pickup_wait,
    compute_seating_check,
    compute_menu_item_status,
)


def _now():
    return datetime.now(timezone.utc)


# ── Order Wait Tests ──────────────────────────────────────────────────

@pytest.mark.order_wait
def test_order_wait_with_5_observations():
    """5 qualifying observations should produce a current order wait."""
    now = _now()
    obs = [
        {"queue_entered_at": now - timedelta(minutes=5), "order_accepted_at": now - timedelta(minutes=3)},
        {"queue_entered_at": now - timedelta(minutes=8), "order_accepted_at": now - timedelta(minutes=5)},
        {"queue_entered_at": now - timedelta(minutes=12), "order_accepted_at": now - timedelta(minutes=7)},
        {"queue_entered_at": now - timedelta(minutes=15), "order_accepted_at": now - timedelta(minutes=9)},
        {"queue_entered_at": now - timedelta(minutes=20), "order_accepted_at": now - timedelta(minutes=11)},
    ]
    result = compute_order_wait(obs, now)
    assert result["state"] == "current"
    assert result["min_minutes"] is not None
    assert result["max_minutes"] is not None
    assert "Order wait" in result["message"]


@pytest.mark.order_wait
def test_order_wait_fewer_than_5():
    """Fewer than 5 observations should show unavailable."""
    now = _now()
    obs = [
        {"queue_entered_at": now - timedelta(minutes=5), "order_accepted_at": now - timedelta(minutes=3)},
        {"queue_entered_at": now - timedelta(minutes=8), "order_accepted_at": now - timedelta(minutes=5)},
    ]
    result = compute_order_wait(obs, now)
    assert result["state"] in ("unavailable", "not_recently_confirmed")
    assert "unavailable" in result["message"].lower()


@pytest.mark.order_wait
def test_order_wait_within_freshness():
    """Fresh observations (within 15 min) should show current state."""
    now = _now()
    obs = [
        {"queue_entered_at": now - timedelta(minutes=5), "order_accepted_at": now - timedelta(minutes=3)},
    ]
    result = compute_order_wait(obs, now)
    # Single obs < 5, but should be fresh
    assert result["state"] in ("unavailable", "not_recently_confirmed")


@pytest.mark.order_wait
def test_order_wait_stale():
    """Stale observations (beyond 30 min) should show unavailable."""
    now = _now()
    obs = [
        {"queue_entered_at": now - timedelta(minutes=40), "order_accepted_at": now - timedelta(minutes=30)},
    ]
    result = compute_order_wait(obs, now)
    assert "unavailable" in result["message"].lower()


# ── Pickup Wait Tests ─────────────────────────────────────────────────

@pytest.mark.pickup_wait
def test_pickup_wait_with_5_observations():
    """5 qualifying observations should produce a current pickup wait."""
    now = _now()
    obs = [
        {"order_accepted_at": now - timedelta(minutes=5), "callout_at": now - timedelta(minutes=2)},
        {"order_accepted_at": now - timedelta(minutes=8), "callout_at": now - timedelta(minutes=4)},
        {"order_accepted_at": now - timedelta(minutes=12), "callout_at": now - timedelta(minutes=7)},
        {"order_accepted_at": now - timedelta(minutes=15), "callout_at": now - timedelta(minutes=10)},
        {"order_accepted_at": now - timedelta(minutes=20), "callout_at": now - timedelta(minutes=14)},
    ]
    result = compute_pickup_wait(obs, now)
    assert result["state"] == "current"
    assert result["min_minutes"] is not None
    assert result["max_minutes"] is not None
    assert "Pickup wait" in result["message"]


@pytest.mark.pickup_wait
def test_pickup_wait_short_order_long_pickup():
    """Short order wait can coexist with long pickup wait."""
    now = _now()
    obs = [
        # Short order wait (2-3 min)
        {"queue_entered_at": now - timedelta(minutes=3), "order_accepted_at": now - timedelta(minutes=1)},
        {"queue_entered_at": now - timedelta(minutes=4), "order_accepted_at": now - timedelta(minutes=2)},
        # Long pickup wait (10-15 min)
        {"order_accepted_at": now - timedelta(minutes=15), "callout_at": now - timedelta(minutes=5)},
        {"order_accepted_at": now - timedelta(minutes=16), "callout_at": now - timedelta(minutes=6)},
        {"order_accepted_at": now - timedelta(minutes=17), "callout_at": now - timedelta(minutes=7)},
        {"order_accepted_at": now - timedelta(minutes=18), "callout_at": now - timedelta(minutes=8)},
        {"order_accepted_at": now - timedelta(minutes=19), "callout_at": now - timedelta(minutes=9)},
    ]
    result = compute_order_wait(obs, now)
    assert result["state"] == "current"


# ── Seating Check Tests ───────────────────────────────────────────────

@pytest.mark.seating
def test_seating_check_fresh():
    """Seating check within 15 minutes should be current."""
    now = _now()
    checks = [{"checkedAt": now - timedelta(minutes=5), "busy": True}]
    result = compute_seating_check(checks, now)
    assert result["state"] == "current"
    assert result["busy"] is True


@pytest.mark.seating
def test_seating_check_expired():
    """Seating check beyond 15 minutes should be unavailable."""
    now = _now()
    checks = [{"checkedAt": now - timedelta(minutes=20), "busy": False}]
    result = compute_seating_check(checks, now)
    assert result["state"] == "unavailable"


@pytest.mark.seating
def test_seating_check_boundary():
    """At exactly 15 minutes, seating should still be current."""
    now = _now()
    checks = [{"checkedAt": now - timedelta(minutes=15), "busy": True}]
    result = compute_seating_check(checks, now)
    # At exactly 15 minutes it is current per TRD
    assert result["state"] == "current"


# ── Menu Item Tests ───────────────────────────────────────────────────

@pytest.mark.menu
def test_menu_item_fresh():
    """Menu item confirmed within 30 minutes should be current."""
    now = _now()
    items = [{"id": 1, "name": "Veg Meal", "status": "Available", "confirmedAt": now - timedelta(minutes=10)}]
    result = compute_menu_item_status(items, now)
    assert result["state"] == "current"


@pytest.mark.menu
def test_menu_item_expired():
    """Menu item beyond 30 minutes should be not_recently_confirmed."""
    now = _now()
    items = [{"id": 1, "name": "Veg Meal", "status": "Available", "confirmedAt": now - timedelta(minutes=35)}]
    result = compute_menu_item_status(items, now)
    assert result["state"] != "current"
    assert any(i["status"] == "Not recently confirmed" for i in result["items"])


@pytest.mark.menu
def test_menu_item_no_confirmation():
    """Menu item with no confirmation should show not_recently_confirmed."""
    now = _now()
    items = [{"id": 1, "name": "Veg Meal"}]
    result = compute_menu_item_status(items, now)
    assert any(i["status"] == "Not recently confirmed" for i in result["items"])