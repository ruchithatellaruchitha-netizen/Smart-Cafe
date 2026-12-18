"""FastAPI status service for Smart Campus Cafeteria pilot."""

from datetime import datetime, timezone
from typing import Any, Dict
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.status import HTTP_422_UNPROCESSABLE_ENTITY

from .calculations import (
    compute_order_wait,
    compute_pickup_wait,
    compute_seating_check,
    compute_menu_item_status,
)
from .db import get_db
from .models import (
    CounterConfig,
    ManualClosure,
    MenuItem,
    SeatingCheck,
    WaitObservation,
)
from .config import (
    MIN_OBSERVATIONS,
    OBSERVATION_WINDOW_MINUTES,
    ORDER_WAIT_FRESHNESS_MINUTES,
    PICKUP_WAIT_FRESHNESS_MINUTES,
    SEATING_CHECK_FRESHNESS_MINUTES,
    MENU_ITEM_FRESHNESS_MINUTES,
)

import sqlalchemy
from sqlalchemy.orm import Session

app = FastAPI(
    title="Smart Campus Cafeteria Status Service",
    description="Backend for Smart Campus Cafeteria pilot - provides status snapshots and write endpoints",
    version="0.1.0",
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with a consistent format."""
    return JSONResponse(
        status_code=HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Invalid request data", "errors": exc.errors()},
    )


@app.get("/api/status", response_model=Dict[str, Any])
async def get_status(request: Request):
    """GET /api/status - Public endpoint returning one consistent snapshot.

    Returns closed, orderWait, pickupWait, seating, menu, and server-generated asOf.
    """
    db = next(get_db())
    now = datetime.now(timezone.utc)

    try:
        # Get the latest observations
        observations = db.query(WaitObservation).order_by(WaitObservation.created_at.desc()).all()

        # Get the latest seating check
        latest_seating = db.query(SeatingCheck).order_by(SeatingCheck.checkedAt.desc()).first()

        # Get the latest menu items
        menu_items = db.query(MenuItem).all()

        # Get the latest closure
        closure = db.query(ManualClosure).order_by(ManualClosure.changed_at.desc()).first()

        # Get counter config
        counter = db.query(CounterConfig).first()
        if not counter:
            counter = CounterConfig(cafeteria_timezone="UTC")

        # Compute signals
        # Order wait: from queue entry to order acceptance
        obs_list = [
            {
                "queue_entered_at": o.queue_entered_at,
                "order_accepted_at": o.order_accepted_at,
                "callout_at": o.callout_at,
            }
            for o in observations
        ]

        order_wait = compute_order_wait(
            obs_list,
            now,
            freshness_minutes=ORDER_WAIT_FRESHNESS_MINUTES,
            min_observations=MIN_OBSERVATIONS,
            window_minutes=OBSERVATION_WINDOW_MINUTES,
        )

        pickup_wait = compute_pickup_wait(
            obs_list,
            now,
            freshness_minutes=PICKUP_WAIT_FRESHNESS_MINUTES,
            min_observations=MIN_OBSERVATIONS,
            window_minutes=OBSERVATION_WINDOW_MINUTES,
        )

        # Seating check
        seating_checks_list = [
            {
                "checkedAt": sc.checkedAt,
                "busy": sc.busy,
            }
            for sc in [latest_seating] if latest_seating
        ]
        seating = compute_seating_check(seating_checks_list, now, freshness_minutes=SEATING_CHECK_FRESHNESS_MINUTES)

        # Menu items
        menu_list = [
            {
                "id": m.id,
                "name": m.name,
                "status": m.status,
                "confirmedAt": m.confirmedAt,
            }
            for m in menu_items
        ]
        menu = compute_menu_item_status(menu_list, now, freshness_minutes=MENU_ITEM_FRESHNESS_MINUTES)

        # Closure state
        is_closed = False
        if closure:
            is_closed = closure.closed
        # Outside service hours, counter is closed regardless of manual state
        # (Service hours evaluation would go here if weekly_service_hours is set)

        as_of = now

        return {
            "demo": os.getenv("DEMO_MODE") == "1",
            "closed": is_closed,
            "orderWait": order_wait,
            "pickupWait": pickup_wait,
            "seating": seating,
            "menu": menu,
            "asOf": as_of,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")
