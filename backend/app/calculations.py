"""Pure freshness/range calculation module — no HTTP, no DB, no clock coupling.

This module implements the calculation rules from the TRD:
- Order wait: from queue entry to order acceptance
- Pickup wait: from order acceptance to callout
- Seating check freshness: 15 minutes
- Menu item freshness: 30 minutes
- Min 5 observations in preceding 30 minutes for wait ranges
- Shortest/longest qualifying duration as range, rounded to whole minutes
- Signals use typed state: current, unavailable, or not_recently_confirmed
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import pytz

UTC = timezone.utc


def _ensure_utc(dt: Any) -> datetime:
    """Ensure a datetime is timezone-aware in UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _within_window(dt: datetime, window_minutes: int, now: datetime) -> bool:
    """Check if dt is within window_minutes before now."""
    dt = _ensure_utc(dt)
    now_utc = _ensure_utc(now)
    return now_utc - dt <= timedelta(minutes=window_minutes) and now_utc - dt >= timedelta(0)


def _is_current(freshness_minutes: int, last_update: datetime, now: datetime) -> bool:
    """Check if a signal is still fresh (within freshness window)."""
    return _within_window(last_update, freshness_minutes, now)


def compute_order_wait(
    observations: List[Dict[str, datetime]],
    now: datetime,
    freshness_minutes: int = 15,
    min_observations: int = 5,
    window_minutes: int = 30,
) -> Dict[str, Any]:
    """Compute order wait signal from observations.

    Order wait = queue entry to order acceptance duration.

    Returns dict with:
    - state: "current", "unavailable", or "not_recently_confirmed"
    - min_minutes: int or None
    - max_minutes: int or None
    - updated_at: datetime or None
    - message: user-visible string
    """
    now = _ensure_utc(now)

    # Filter observations: within 30-minute window, in-order timestamps
    qualifying = []
    for obs in observations:
        qe = _ensure_utc(obs.get("queue_entered_at"))
        oa = _ensure_utc(obs.get("order_accepted_at"))

        # Must have both timestamps and be in order
        if qe is None or oa is None:
            continue
        if oa < qe:
            continue  # implausible: acceptance before queue entry

        # Must be within the 30-minute observation window before now
        if not _within_window(qe, window_minutes, now) or not _within_window(oa, window_minutes, now):
            continue

        # Duration = order accepted at - queue entered at
        duration_minutes = (oa - qe).total_seconds() / 60
        qualifying.append({"duration_minutes": duration_minutes, "queue_entered_at": qe, "order_accepted_at": oa})

    if len(qualifying) < min_observations:
        # Check if any observation is fresh
        fresh_obs = [o for o in qualifying if _is_current(freshness_minutes, o["order_accepted_at"], now)]
        if not fresh_obs:
            return {
                "state": "unavailable",
                "min_minutes": None,
                "max_minutes": None,
                "updated_at": None,
                "message": "Order wait unavailable",
            }
        # Some observations exist but none are fresh enough
        return {
            "state": "not_recently_confirmed",
            "min_minutes": None,
            "max_minutes": None,
            "updated_at": max((o["order_accepted_at"] for o in qualifying), default=None),
            "message": "Order wait unavailable",
        }

    # We have enough qualifying observations
    durations = sorted([q["duration_minutes"] for q in qualifying])
    min_duration = int(round(durations[0]))
    max_duration = int(round(durations[-1]))

    # Get the latest qualifying order_accepted_at as updated_at
    updated_at = max((q["order_accepted_at"] for q in qualifying), default=None)

    if not _is_current(freshness_minutes, updated_at, now):
        return {"state": "unavailable", "min_minutes": None, "max_minutes": None,
                "updated_at": updated_at, "message": "Order wait unavailable"}

    return {
        "state": "current",
        "min_minutes": min_duration,
        "max_minutes": max_duration,
        "updated_at": updated_at,
        "message": f"Order wait {min_duration}-{max_duration} min",
    }


def compute_pickup_wait(
    observations: List[Dict[str, datetime]],
    now: datetime,
    freshness_minutes: int = 15,
    min_observations: int = 5,
    window_minutes: int = 30,
) -> Dict[str, Any]:
    """Compute pickup wait signal from observations.

    Pickup wait = order acceptance to callout duration.

    Returns dict with same structure as compute_order_wait.
    """
    now = _ensure_utc(now)

    qualifying = []
    for obs in observations:
        oa = _ensure_utc(obs.get("order_accepted_at"))
        ca = _ensure_utc(obs.get("callout_at"))

        # Must have order acceptance and callout, in order
        if oa is None or ca is None:
            continue
        if ca < oa:
            continue  # implausible: callout before acceptance

        # Must be within the 30-minute observation window before now
        if not _within_window(oa, window_minutes, now) or not _within_window(ca, window_minutes, now):
            continue

        # Duration = callout at - order accepted at
        duration_minutes = (ca - oa).total_seconds() / 60
        qualifying.append({"duration_minutes": duration_minutes, "order_accepted_at": oa, "callout_at": ca})

    if len(qualifying) < min_observations:
        fresh_obs = [o for o in qualifying if _is_current(freshness_minutes, o["callout_at"], now)]
        if not fresh_obs:
            return {
                "state": "unavailable",
                "min_minutes": None,
                "max_minutes": None,
                "updated_at": None,
                "message": "Pickup wait unavailable",
            }
        return {
            "state": "not_recently_confirmed",
            "min_minutes": None,
            "max_minutes": None,
            "updated_at": max((o["callout_at"] for o in qualifying), default=None),
            "message": "Pickup wait unavailable",
        }

    durations = sorted([q["duration_minutes"] for q in qualifying])
    min_duration = int(round(durations[0]))
    max_duration = int(round(durations[-1]))

    updated_at = max((q["callout_at"] for q in qualifying), default=None)

    if not _is_current(freshness_minutes, updated_at, now):
        return {"state": "unavailable", "min_minutes": None, "max_minutes": None,
                "updated_at": updated_at, "message": "Pickup wait unavailable"}

    return {
        "state": "current",
        "min_minutes": min_duration,
        "max_minutes": max_duration,
        "updated_at": updated_at,
        "message": f"Pickup wait {min_duration}-{max_duration} min",
    }


def compute_seating_check(
    checks: List[Dict[str, datetime]],
    now: datetime,
    freshness_minutes: int = 15,
) -> Dict[str, Any]:
    """Compute seating check signal.

    Seating check is current through 15 minutes after the last check.
    After 15 minutes, shows "not_recently_confirmed" then "unavailable".

    Returns dict with:
    - state: "current", "unavailable", or "not_recently_confirmed"
    - busy: bool or None
    - checked_at: datetime or None
    - message: user-visible string
    """
    now = _ensure_utc(now)

    if not checks:
        return {
            "state": "unavailable",
            "busy": None,
            "checked_at": None,
            "message": "Seating not recently checked",
        }

    # Sort by checkedAt descending, take the latest
    sorted_checks = sorted(checks, key=lambda c: c.get("checkedAt", datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
    latest = sorted_checks[0]
    checked_at = _ensure_utc(latest["checkedAt"])
    is_busy = latest.get("busy", None)

    # Check freshness
    age_minutes = (now - checked_at).total_seconds() / 60

    if age_minutes > freshness_minutes:
        return {
            "state": "not_recently_confirmed",
            "busy": None,
            "checked_at": checked_at,
            "message": "Seating not recently checked",
        }

    # Current
    return {
        "state": "current",
        "busy": is_busy,
        "checked_at": checked_at,
        "message": f"Seating {'busy' if is_busy else 'not busy'}",
    }


def compute_menu_item_status(
    items: List[Dict[str, datetime]],
    now: datetime,
    freshness_minutes: int = 30,
) -> Dict[str, Any]:
    """Compute menu item status.

    Each item is current through 30 minutes after its last confirmation.
    After 30 minutes, shows "not_recently_confirmed".

    Returns dict with item status info.
    """
    now = _ensure_utc(now)

    if not items:
        return {
            "state": "unavailable",
            "items": [],
        }

    result_items = []
    for item in items:
        confirmed_at = item.get("confirmedAt")
        status = item.get("status", "Available")

        if confirmed_at is None:
            # No confirmation, show as not recently confirmed
            result_items.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "status": "Not recently confirmed",
                "confirmed_at": None,
            })
            continue

        confirmed_at = _ensure_utc(confirmed_at)
        age_minutes = (now - confirmed_at).total_seconds() / 60

        if age_minutes > freshness_minutes:
            result_items.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "status": "Not recently confirmed",
                "confirmed_at": confirmed_at,
            })
        else:
            # Current - map internal status to display status
            result_items.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "status": status,
                "confirmed_at": confirmed_at,
            })

    return {
        "state": "current" if any(i["status"] in ("Available", "Running low") for i in result_items) else "unavailable",
        "items": result_items,
    }
