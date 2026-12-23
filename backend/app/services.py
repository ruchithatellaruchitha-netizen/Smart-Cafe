"""Service-hour and date helpers."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def get_zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def local_date(now: datetime, timezone_name: str) -> date:
    return now.astimezone(get_zone(timezone_name)).date()


def _parse_clock(value: Any) -> Optional[time]:
    if not isinstance(value, str):
        return None
    try:
        hours, minutes = value.split(":", 1)
        return time(int(hours), int(minutes))
    except (ValueError, TypeError):
        return None


def _day_range(day_config: Any) -> Optional[tuple[time, time]]:
    if day_config is None or day_config is False:
        return None
    if isinstance(day_config, dict):
        start = _parse_clock(day_config.get("start"))
        end = _parse_clock(day_config.get("end"))
        if start is None or end is None:
            return None
        return start, end
    if isinstance(day_config, (list, tuple)) and len(day_config) == 2:
        start, end = _parse_clock(day_config[0]), _parse_clock(day_config[1])
        if start is not None and end is not None:
            return start, end
    return None


def is_open_by_schedule(weekly_service_hours: Optional[str], timezone_name: str, now: datetime) -> bool:
    """Return True when the local time falls inside configured service hours.

    A null or empty schedule means the schedule is not configured, so the
    counter is treated as open and only manual closure can close it.
    """
    if not weekly_service_hours:
        return True
    try:
        schedule = json.loads(weekly_service_hours)
    except (ValueError, TypeError):
        return False
    if not isinstance(schedule, dict) or not schedule:
        return True

    local_now = now.astimezone(get_zone(timezone_name))
    current_time = local_now.time().replace(second=0, microsecond=0)
    today_name = local_now.strftime("%A").lower()
    yesterday_name = (local_now - timedelta(days=1)).strftime("%A").lower()

    today_range = _day_range(schedule.get(today_name, schedule.get(today_name[:3])))
    if today_range is not None:
        start, end = today_range
        if start < end:
            if start <= current_time < end:
                return True
        elif start > end:
            # Overnight service, for example 22:00 to 02:00.
            if current_time >= start:
                return True
        elif start == end:
            return True

    yesterday_range = _day_range(schedule.get(yesterday_name, schedule.get(yesterday_name[:3])))
    if yesterday_range is not None:
        start, end = yesterday_range
        if start > end and current_time < end:
            return True

    return False
