"""Pure freshness and range calculations from the TRD.

No HTTP, database, or wall-clock access. Callers pass server time as ``now``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

UTC = timezone.utc


def _ensure_utc(dt: Any) -> Optional[datetime]:
    """Return a UTC-aware datetime. Naive values are treated as UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _age(then: datetime, now: datetime) -> timedelta:
    return _ensure_utc(now) - _ensure_utc(then)


def _within_window(then: Optional[datetime], minutes: int, now: datetime) -> bool:
    if then is None:
        return False
    delta = _age(then, now)
    return timedelta(0) <= delta <= timedelta(minutes=minutes)


def _round_minutes(minutes: float) -> int:
    return int(Decimal(str(minutes)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _wait_result(
    label: str,
    durations: List[float],
    latest_completion: Optional[datetime],
    now: datetime,
    freshness_minutes: int,
    min_observations: int,
) -> Dict[str, Any]:
    updated_at = latest_completion
    if len(durations) < min_observations:
        return {
            "state": "unavailable",
            "minMinutes": None,
            "maxMinutes": None,
            "updatedAt": updated_at,
            "message": f"{label} unavailable",
        }

    if updated_at is None or not _within_window(updated_at, freshness_minutes, now):
        return {
            "state": "unavailable",
            "minMinutes": None,
            "maxMinutes": None,
            "updatedAt": updated_at,
            "message": f"{label} unavailable",
        }

    shortest = _round_minutes(min(durations))
    longest = _round_minutes(max(durations))
    return {
        "state": "current",
        "minMinutes": shortest,
        "maxMinutes": longest,
        "updatedAt": updated_at,
        "message": f"{label} {shortest}-{longest} min",
    }


def _duration(start: Optional[datetime], end: Optional[datetime]) -> Optional[float]:
    if start is None or end is None:
        return None
    minutes = (_ensure_utc(end) - _ensure_utc(start)).total_seconds() / 60.0
    return minutes if minutes >= 0 else None


def compute_order_wait(
    observations: List[Dict[str, Any]],
    now: datetime,
    freshness_minutes: int = 15,
    min_observations: int = 5,
    window_minutes: int = 30,
    max_duration_minutes: int = 120,
) -> Dict[str, Any]:
    """Order wait = order accepted - joined queue."""
    now = _ensure_utc(now)
    durations: List[float] = []
    completions: List[datetime] = []

    for obs in observations:
        joined = _ensure_utc(obs.get("joinedQueueAt"))
        accepted = _ensure_utc(obs.get("orderAcceptedAt"))
        if joined is None or accepted is None:
            continue
        if not (_within_window(joined, window_minutes, now) and _within_window(accepted, window_minutes, now)):
            continue
        duration = _duration(joined, accepted)
        if duration is None or duration > max_duration_minutes:
            continue
        durations.append(duration)
        completions.append(accepted)

    return _wait_result(
        "Order wait",
        durations,
        max(completions, default=None),
        now,
        freshness_minutes,
        min_observations,
    )


def compute_pickup_wait(
    observations: List[Dict[str, Any]],
    now: datetime,
    freshness_minutes: int = 15,
    min_observations: int = 5,
    window_minutes: int = 30,
    max_duration_minutes: int = 180,
) -> Dict[str, Any]:
    """Pickup wait = food handover - order acceptance. Callout never ends it."""
    now = _ensure_utc(now)
    durations: List[float] = []
    completions: List[datetime] = []

    for obs in observations:
        accepted = _ensure_utc(obs.get("orderAcceptedAt"))
        received = _ensure_utc(obs.get("foodReceivedAt"))
        if accepted is None or received is None:
            continue
        if not (_within_window(accepted, window_minutes, now) and _within_window(received, window_minutes, now)):
            continue
        duration = _duration(accepted, received)
        if duration is None or duration > max_duration_minutes:
            continue
        durations.append(duration)
        completions.append(received)

    return _wait_result(
        "Pickup wait",
        durations,
        max(completions, default=None),
        now,
        freshness_minutes,
        min_observations,
    )


def compute_seating_check(
    checks: List[Dict[str, Any]],
    now: datetime,
    freshness_minutes: int = 15,
) -> Dict[str, Any]:
    """Latest binary seating check is current through 15 minutes."""
    now = _ensure_utc(now)
    valid = [c for c in checks if c.get("checkedAt") is not None]
    if not valid:
        return {
            "state": "unavailable",
            "busy": None,
            "updatedAt": None,
            "message": "Seating not recently checked",
        }

    latest = max(valid, key=lambda c: _ensure_utc(c["checkedAt"]))
    checked_at = _ensure_utc(latest["checkedAt"])
    if not _within_window(checked_at, freshness_minutes, now):
        return {
            "state": "not_recently_confirmed",
            "busy": None,
            "updatedAt": checked_at,
            "message": "Seating not recently checked",
        }

    busy = bool(latest.get("busy"))
    return {
        "state": "current",
        "busy": busy,
        "updatedAt": checked_at,
        "message": "Seating busy" if busy else "Seating not busy",
    }


def compute_menu_item_status(
    items: List[Dict[str, Any]],
    now: datetime,
    freshness_minutes: int = 30,
) -> Dict[str, Any]:
    """Each published item is current through 30 minutes after confirmation."""
    now = _ensure_utc(now)
    if not items:
        return {"state": "unavailable", "items": []}

    result_items = []
    for item in items:
        confirmed_at = _ensure_utc(item.get("confirmedAt"))
        status = item.get("status")
        current = (
            confirmed_at is not None
            and _within_window(confirmed_at, freshness_minutes, now)
            and status in ("Available", "Running low", "Sold out")
        )
        result_items.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "status": status if current else "Not recently confirmed",
            "state": "current" if current else "not_recently_confirmed",
            "confirmedAt": confirmed_at,
        })

    overall = "current" if any(i["state"] == "current" for i in result_items) else "not_recently_confirmed"
    return {"state": overall, "items": result_items}
