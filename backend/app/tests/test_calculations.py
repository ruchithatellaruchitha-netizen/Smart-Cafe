"""Deterministic unit tests for TRD calculation rules."""

from datetime import datetime, timedelta, timezone

import pytest

from app.calculations import (
    compute_menu_item_status,
    compute_order_wait,
    compute_pickup_wait,
    compute_seating_check,
)


NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def obs(joined_minutes_ago, accepted_minutes_ago=None, received_minutes_ago=None, **extra):
    data = {
        "joinedQueueAt": NOW - timedelta(minutes=joined_minutes_ago) if joined_minutes_ago is not None else None,
        "orderAcceptedAt": NOW - timedelta(minutes=accepted_minutes_ago) if accepted_minutes_ago is not None else None,
        "foodReceivedAt": NOW - timedelta(minutes=received_minutes_ago) if received_minutes_ago is not None else None,
    }
    data.update(extra)
    return data


def test_order_wait_requires_five_observations():
    four = [obs(10 + i, 8 + i) for i in range(4)]
    result = compute_order_wait(four, NOW)
    assert result["state"] == "unavailable"
    assert result["minMinutes"] is None
    assert result["message"] == "Order wait unavailable"

    five = [obs(10 + i, 8 + i) for i in range(5)]
    result = compute_order_wait(five, NOW)
    assert result["state"] == "current"
    assert (result["minMinutes"], result["maxMinutes"]) == (2, 2)


def test_order_wait_range_and_rounding():
    observations = [
        obs(5, 3),    # 2 min
        obs(9, 5),    # 4 min
        obs(12, 8),   # 4 min
        obs(15, 11),  # 4 min
        obs(20, 13),  # 7 min
    ]
    result = compute_order_wait(observations, NOW)
    assert result["state"] == "current"
    assert (result["minMinutes"], result["maxMinutes"]) == (2, 7)
    assert result["updatedAt"] == NOW - timedelta(minutes=3)


def test_order_wait_window_boundary_inclusive():
    observations = [obs(30, 14) for _ in range(5)]
    assert compute_order_wait(observations, NOW)["state"] == "current"

    outside = [obs(30, 14) for _ in range(4)] + [obs(30 + 1 / 60, 14)]
    assert compute_order_wait(outside, NOW)["state"] == "unavailable"


def test_order_wait_freshness_boundary():
    fresh_boundary = [obs(28, 15) for _ in range(5)]
    assert compute_order_wait(fresh_boundary, NOW)["state"] == "current"

    stale = [obs(28, 15 + 1 / 60) for _ in range(5)]
    result = compute_order_wait(stale, NOW)
    assert result["state"] == "unavailable"
    assert result["minMinutes"] is None


def test_pickup_wait_uses_food_received_not_callout():
    callout_only = [obs(10, 8, None, calloutAt=NOW - timedelta(minutes=1)) for _ in range(5)]
    result = compute_pickup_wait(callout_only, NOW)
    assert result["state"] == "unavailable"
    assert result["message"] == "Pickup wait unavailable"


def test_short_order_and_long_pickup_are_independent():
    observations = []
    # Five fresh short order samples (completed to acceptance only).
    for duration, accepted in zip((2, 3, 3, 4, 5), (1, 2, 3, 4, 5)):
        observations.append(obs(accepted + duration, accepted))
    # Five fresh long pickup samples, accepted 10 minutes ago and received now-ish.
    for i in range(5):
        received = 1 + i
        accepted = received + 10
        observations.append(obs(accepted + 2, accepted, received))

    order = compute_order_wait(observations, NOW)
    pickup = compute_pickup_wait(observations, NOW)
    assert order["state"] == "current"
    assert (order["minMinutes"], order["maxMinutes"]) == (2, 5)
    assert pickup["state"] == "current"
    assert (pickup["minMinutes"], pickup["maxMinutes"]) == (10, 10)


def test_order_and_pickup_expire_independently():
    observations = [obs(10 + i, 8 + i) for i in range(5)]  # fresh order samples
    # Pickup samples completed 16 minutes ago, still inside 30-minute window.
    for i in range(5):
        received = 16 + i
        accepted = received + 8
        observations.append(obs(accepted + 2, accepted, received))

    assert compute_order_wait(observations, NOW)["state"] == "current"
    assert compute_pickup_wait(observations, NOW)["state"] == "unavailable"


def test_pickup_freshness_boundary():
    boundary = [obs(30, 28, 15) for _ in range(5)]
    assert compute_pickup_wait(boundary, NOW)["state"] == "current"

    stale = [obs(30, 28, 15 + 1 / 60) for _ in range(5)]
    assert compute_pickup_wait(stale, NOW)["state"] == "unavailable"


def test_negative_and_implausible_durations_are_ignored():
    negative = [obs(5, 8) for _ in range(5)]
    assert compute_order_wait(negative, NOW)["state"] == "unavailable"

    too_long = [obs(200, 1) for _ in range(5)]
    assert compute_order_wait(too_long, NOW)["state"] == "unavailable"


def test_future_observations_are_ignored():
    future = [{"joinedQueueAt": NOW + timedelta(minutes=1), "orderAcceptedAt": NOW + timedelta(minutes=2)} for _ in range(5)]
    assert compute_order_wait(future, NOW)["state"] == "unavailable"


def test_empty_observations():
    assert compute_order_wait([], NOW)["state"] == "unavailable"
    assert compute_pickup_wait([], NOW)["state"] == "unavailable"


def test_seating_fresh_boundary_and_expiry():
    fresh = compute_seating_check([{"checkedAt": NOW - timedelta(minutes=15), "busy": True}], NOW)
    assert fresh["state"] == "current"
    assert fresh["busy"] is True
    assert fresh["message"] == "Seating busy"

    not_busy = compute_seating_check([{"checkedAt": NOW - timedelta(minutes=1), "busy": False}], NOW)
    assert not_busy["message"] == "Seating not busy"

    expired = compute_seating_check([{"checkedAt": NOW - timedelta(minutes=15, seconds=1), "busy": True}], NOW)
    assert expired["state"] == "not_recently_confirmed"
    assert expired["message"] == "Seating not recently checked"

    empty = compute_seating_check([], NOW)
    assert empty["state"] == "unavailable"
    assert empty["message"] == "Seating not recently checked"


def test_menu_item_freshness_and_boundary():
    items = [
        {"id": 1, "name": "Veg Meal", "status": "Available", "confirmedAt": NOW - timedelta(minutes=30)},
        {"id": 2, "name": "Fruit Bowl", "status": "Sold out", "confirmedAt": NOW - timedelta(minutes=30, seconds=1)},
        {"id": 3, "name": "Pasta", "status": "Running low", "confirmedAt": None},
    ]
    result = compute_menu_item_status(items, NOW)
    assert result["items"][0]["status"] == "Available"
    assert result["items"][0]["state"] == "current"
    assert result["items"][1]["status"] == "Not recently confirmed"
    assert result["items"][1]["state"] == "not_recently_confirmed"
    assert result["items"][2]["status"] == "Not recently confirmed"


def test_menu_empty():
    result = compute_menu_item_status([], NOW)
    assert result["state"] == "unavailable"
    assert result["items"] == []
