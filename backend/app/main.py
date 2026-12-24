"""FastAPI backend for the Smart Campus Cafeteria pilot."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .chatbot import build_chat_reply
from .llm import LlmUnavailable, generate_llm_reply
from .auth import (
    clear_session_cookie,
    create_session,
    get_current_user,
    require_authenticated_csrf,
    require_staff,
    require_staff_csrf,
    set_session_cookie,
    verify_password,
)
from .calculations import (
    compute_menu_item_status,
    compute_order_wait,
    compute_pickup_wait,
    compute_seating_check,
)
from .clock import get_now
from .config import (
    CHATBOT_CUSTOMIZATION_POLICY,
    CHATBOT_LLM_API_KEY,
    CHATBOT_LLM_BASE_URL,
    CHATBOT_LLM_MODEL,
    CHATBOT_LLM_TIMEOUT_SECONDS,
    DATABASE_URL,
    DEMO_MODE,
    MAX_ORDER_WAIT_MINUTES,
    MAX_PICKUP_WAIT_MINUTES,
    MENU_ITEM_FRESHNESS_MINUTES,
    MIN_OBSERVATIONS,
    OBSERVATION_WINDOW_MINUTES,
    ORDER_WAIT_FRESHNESS_MINUTES,
    PICKUP_WAIT_FRESHNESS_MINUTES,
    SEATING_CHECK_FRESHNESS_MINUTES,
    TIMEZONE,
)
from .db import get_db
from .models import (
    AuthSession,
    CounterConfig,
    ManualClosure,
    MenuItemDraft,
    MenuItemPublished,
    SeatingCheck,
    User,
    WaitObservation,
)
from .schemas import (
    ChatMessageRequest,
    ClosureUpdate,
    DraftItemCreate,
    DraftItemUpdate,
    LoginRequest,
    SeatingUpdate,
)
from .services import is_open_by_schedule, local_date

logger = logging.getLogger("smartcafe")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(
    title="Smart Campus Cafeteria Status Service",
    description="TRD-2026-001 pilot backend",
    version="0.2.0",
)

DRAFT_FINAL_STATUSES = ("Available", "Running low", "Sold out")


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _to_db(value: datetime) -> datetime:
    """Store UTC instants as naive UTC at whole-second precision.

    MySQL DATETIME without fractional precision rounds microseconds. Truncating
    prevents a stored click time from appearing slightly after the next click.
    """
    return _as_utc(value).replace(tzinfo=None, microsecond=0)


def _iso(value: Optional[datetime]) -> Optional[str]:
    value = _as_utc(value)
    return value.isoformat() if value else None


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database write failed")
        raise HTTPException(status_code=503, detail="Could not save changes. Try again.")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Invalid request data", "errors": json_safe_errors(exc.errors())},
    )


def json_safe_errors(errors):
    safe = []
    for error in errors:
        item = dict(error)
        if "ctx" in item:
            item["ctx"] = {k: str(v) for k, v in item["ctx"].items()}
        safe.append(item)
    return safe


def _user_payload(user: User) -> Dict[str, Any]:
    return {"username": user.username, "role": user.role, "displayName": user.display_name}


def _find_counter(db: Session) -> Optional[CounterConfig]:
    return db.query(CounterConfig).filter(CounterConfig.is_active.is_(True)).order_by(CounterConfig.id).first()


def _ensure_counter(db: Session, now: datetime) -> CounterConfig:
    counter = _find_counter(db)
    if counter is None:
        counter = CounterConfig(
            cafeteria_timezone=TIMEZONE,
            weekly_service_hours=None,
            effective_date=_to_db(now),
            is_active=True,
        )
        db.add(counter)
        db.flush()
    return counter


def _timezone(counter: Optional[CounterConfig]) -> str:
    return counter.cafeteria_timezone if counter and counter.cafeteria_timezone else TIMEZONE


def _signal_json(signal: Dict[str, Any]) -> Dict[str, Any]:
    result = dict(signal)
    result["updatedAt"] = _iso(result.get("updatedAt"))
    return result


def _menu_json(menu: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "state": menu["state"],
        "items": [
            {
                "id": item["id"],
                "name": item["name"],
                "status": item["status"],
                "state": item["state"],
                "confirmedAt": _iso(item.get("confirmedAt")),
            }
            for item in menu["items"]
        ],
    }


def _draft_item_json(item: MenuItemDraft) -> Dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "status": item.status,
        "confirmedAt": _iso(item.confirmed_at),
        "actorId": item.actor_id,
    }


def _published_item_json(item: MenuItemPublished) -> Dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "status": item.status,
        "confirmedAt": _iso(item.confirmed_at),
        "actorId": item.actor_id,
    }


# ── Authentication ───────────────────────────────────────────────────


@app.post("/api/auth/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    username = payload.username.strip().lower()
    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    now = datetime.now(timezone.utc)
    # Remove this user's expired sessions.
    expired = db.query(AuthSession).filter(AuthSession.expires_at <= _to_db(now)).all()
    for old in expired:
        db.delete(old)

    raw_token, session = create_session(db, user, now)
    _commit(db)
    set_session_cookie(response, raw_token)
    return {"user": _user_payload(user), "csrfToken": session.csrf_token}


@app.get("/api/auth/session")
def get_session(request: Request, user: User = Depends(get_current_user)):
    session = request.state.auth_session
    return {"user": _user_payload(user), "csrfToken": session.csrf_token}


@app.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(require_authenticated_csrf),
    db: Session = Depends(get_db),
):
    session = request.state.auth_session
    db.delete(session)
    _commit(db)
    clear_session_cookie(response)
    return {"ok": True}


# ── Student status ───────────────────────────────────────────────────


@app.get("/api/status")
def get_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
):
    """Return one consistent, read-only snapshot for a signed-in user."""
    try:
        counter = _find_counter(db)
        timezone_name = _timezone(counter)
        today = local_date(now, timezone_name)

        observations = []
        closure = None
        latest_seating = None
        menu_items = []
        weekly_hours = None

        if counter is not None:
            weekly_hours = counter.weekly_service_hours
            since = _to_db(now - timedelta(minutes=OBSERVATION_WINDOW_MINUTES))
            observations = (
                db.query(WaitObservation)
                .filter(
                    WaitObservation.counter_id == counter.id,
                    WaitObservation.joined_queue_at >= since,
                )
                .all()
            )
            latest_seating = (
                db.query(SeatingCheck)
                .filter(SeatingCheck.counter_id == counter.id)
                .order_by(SeatingCheck.checked_at.desc(), SeatingCheck.id.desc())
                .first()
            )
            menu_items = (
                db.query(MenuItemPublished)
                .filter(
                    MenuItemPublished.counter_id == counter.id,
                    MenuItemPublished.service_date == today,
                )
                .order_by(MenuItemPublished.id)
                .all()
            )
            closure = (
                db.query(ManualClosure)
                .filter(ManualClosure.counter_id == counter.id)
                .order_by(ManualClosure.changed_at.desc(), ManualClosure.id.desc())
                .first()
            )

        obs_list = [
            {
                "joinedQueueAt": o.joined_queue_at,
                "orderAcceptedAt": o.order_accepted_at,
                "foodReceivedAt": o.food_received_at,
            }
            for o in observations
        ]
        order_wait = compute_order_wait(
            obs_list,
            now,
            freshness_minutes=ORDER_WAIT_FRESHNESS_MINUTES,
            min_observations=MIN_OBSERVATIONS,
            window_minutes=OBSERVATION_WINDOW_MINUTES,
            max_duration_minutes=MAX_ORDER_WAIT_MINUTES,
        )
        pickup_wait = compute_pickup_wait(
            obs_list,
            now,
            freshness_minutes=PICKUP_WAIT_FRESHNESS_MINUTES,
            min_observations=MIN_OBSERVATIONS,
            window_minutes=OBSERVATION_WINDOW_MINUTES,
            max_duration_minutes=MAX_PICKUP_WAIT_MINUTES,
        )

        seating = compute_seating_check(
            [{"checkedAt": latest_seating.checked_at, "busy": latest_seating.busy}] if latest_seating else [],
            now,
            freshness_minutes=SEATING_CHECK_FRESHNESS_MINUTES,
        )

        menu = compute_menu_item_status(
            [
                {
                    "id": item.id,
                    "name": item.name,
                    "status": item.status,
                    "confirmedAt": item.confirmed_at,
                }
                for item in menu_items
            ],
            now,
            freshness_minutes=MENU_ITEM_FRESHNESS_MINUTES,
        )

        manual_closed = bool(closure.closed) if closure else False
        schedule_open = is_open_by_schedule(weekly_hours, timezone_name, now)
        closed = manual_closed or not schedule_open
        closed_reason = "manual" if manual_closed else ("schedule" if not schedule_open else None)

        return {
            "demo": DEMO_MODE,
            "closed": closed,
            "closedReason": closed_reason,
            "orderWait": _signal_json(order_wait),
            "pickupWait": _signal_json(pickup_wait),
            "seating": _signal_json(seating),
            "menu": _menu_json(menu),
            "asOf": _iso(now),
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Status computation failed")
        raise HTTPException(status_code=500, detail="Could not calculate cafeteria status")


# ── Student chatbot ─────────────────────────────────────────────────

_CHAT_SESSIONS: Dict[Any, Dict[str, Any]] = {}
_CHAT_SESSION_LIMIT = 500
_CHAT_HISTORY_LIMIT = 10
_LLM_RETRY_AFTER = {"until": 0.0}
_LLM_COOLDOWN_SECONDS = 60.0


def _chat_session(session_key: Any) -> Dict[str, Any]:
    state = _CHAT_SESSIONS.get(session_key)
    if state is None:
        if len(_CHAT_SESSIONS) >= _CHAT_SESSION_LIMIT:
            _CHAT_SESSIONS.pop(next(iter(_CHAT_SESSIONS)), None)
        state = {"context": {}, "history": []}
        _CHAT_SESSIONS[session_key] = state
    return state


def _published_menu_for_chat(db: Session, now: datetime) -> Dict[str, Any]:
    """Return today's published menu with server freshness applied."""
    counter = _find_counter(db)
    if counter is None:
        return {
            "serviceDate": local_date(now, TIMEZONE).isoformat(),
            "menu": {"state": "unavailable", "items": []},
        }
    timezone_name = _timezone(counter)
    today = local_date(now, timezone_name)
    menu_items = (
        db.query(MenuItemPublished)
        .filter(
            MenuItemPublished.counter_id == counter.id,
            MenuItemPublished.service_date == today,
        )
        .order_by(MenuItemPublished.id)
        .all()
    )
    menu = compute_menu_item_status(
        [
            {
                "id": item.id,
                "name": item.name,
                "status": item.status,
                "confirmedAt": item.confirmed_at,
            }
            for item in menu_items
        ],
        now,
        freshness_minutes=MENU_ITEM_FRESHNESS_MINUTES,
    )
    return {"serviceDate": today.isoformat(), "menu": _menu_json(menu)}


@app.get("/api/chatbot/status")
def get_chatbot_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
):
    """Return today's published menu and freshness for the student chatbot."""
    try:
        snapshot = _published_menu_for_chat(db, now)
        return {
            "serviceDate": snapshot["serviceDate"],
            "asOf": _iso(now),
            "state": snapshot["menu"]["state"],
            "items": snapshot["menu"]["items"],
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Chatbot status failed")
        raise HTTPException(status_code=500, detail="Could not load the chatbot menu")


@app.post("/api/chatbot/message")
def send_chatbot_message(
    payload: ChatMessageRequest,
    request: Request,
    _user: User = Depends(require_authenticated_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    """Reply to one student message. Read-only: never writes to the database."""
    try:
        snapshot = _published_menu_for_chat(db, now)
        menu = snapshot["menu"]
        state = _chat_session(getattr(request.state.auth_session, "id", None))
        reply, updated_context = build_chat_reply(
            payload.message, menu, state["context"], CHATBOT_CUSTOMIZATION_POLICY
        )
        source = "rules"
        if (
            CHATBOT_LLM_BASE_URL
            and CHATBOT_LLM_MODEL
            and time.monotonic() >= _LLM_RETRY_AFTER["until"]
        ):
            try:
                llm_reply = generate_llm_reply(
                    payload.message,
                    menu,
                    reply,
                    state["history"],
                    base_url=CHATBOT_LLM_BASE_URL,
                    api_key=CHATBOT_LLM_API_KEY,
                    model=CHATBOT_LLM_MODEL,
                    timeout=CHATBOT_LLM_TIMEOUT_SECONDS,
                )
            except LlmUnavailable:
                # Skip the LLM for a short time so each message stays fast.
                llm_reply = None
                _LLM_RETRY_AFTER["until"] = time.monotonic() + _LLM_COOLDOWN_SECONDS
            if llm_reply:
                reply = llm_reply
                source = "llm"
        state["context"] = updated_context
        state["history"] = (
            state["history"]
            + [
                {"role": "user", "content": payload.message},
                {"role": "assistant", "content": reply},
            ]
        )[-_CHAT_HISTORY_LIMIT:]
        return {
            "reply": reply,
            "source": source,
            "asOf": _iso(now),
            "serviceDate": snapshot["serviceDate"],
            "menu": menu,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Chatbot reply failed")
        raise HTTPException(status_code=500, detail="Chatbot service is unavailable. Try again.")


# ── Staff menu draft and publish ─────────────────────────────────────


def _today_and_counter(db: Session, now: datetime) -> tuple[CounterConfig, Any]:
    counter = _ensure_counter(db, now)
    return counter, local_date(now, _timezone(counter))


def _draft_query(db: Session, counter_id: int, service_date):
    return db.query(MenuItemDraft).filter(
        MenuItemDraft.counter_id == counter_id,
        MenuItemDraft.service_date == service_date,
    )


def _draft_response(service_date, items):
    return {
        "serviceDate": service_date.isoformat(),
        "items": [_draft_item_json(item) for item in items],
    }


@app.get("/api/staff/menu/draft")
def get_menu_draft(
    _user: User = Depends(require_staff),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter, today = _today_and_counter(db, now)
    _commit(db)
    items = _draft_query(db, counter.id, today).order_by(MenuItemDraft.id).all()
    return _draft_response(today, items)


@app.post("/api/staff/menu/draft/copy-from-yesterday", status_code=201)
def copy_menu_from_yesterday(
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter, today = _today_and_counter(db, now)
    existing = _draft_query(db, counter.id, today).first()
    if existing is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail="Today's draft already has items")

    yesterday = today - timedelta(days=1)
    previous_items = (
        db.query(MenuItemPublished)
        .filter(
            MenuItemPublished.counter_id == counter.id,
            MenuItemPublished.service_date == yesterday,
        )
        .order_by(MenuItemPublished.id)
        .all()
    )
    if not previous_items:
        db.rollback()
        raise HTTPException(status_code=404, detail="No published menu from yesterday to copy")

    for previous in previous_items:
        db.add(
            MenuItemDraft(
                counter_id=counter.id,
                service_date=today,
                name=previous.name,
                status="Not yet confirmed",
                confirmed_at=None,
                actor_id=user.username,
            )
        )
    _commit(db)
    items = _draft_query(db, counter.id, today).order_by(MenuItemDraft.id).all()
    return _draft_response(today, items)


@app.post("/api/staff/menu/draft", status_code=201)
def add_menu_draft_item(
    payload: DraftItemCreate,
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter, today = _today_and_counter(db, now)
    duplicate = _draft_query(db, counter.id, today).filter(MenuItemDraft.name == payload.name).first()
    if duplicate is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail="An item with this name already exists in today's draft")

    confirmed_at = _to_db(now) if payload.status in DRAFT_FINAL_STATUSES else None
    item = MenuItemDraft(
        counter_id=counter.id,
        service_date=today,
        name=payload.name,
        status=payload.status,
        confirmed_at=confirmed_at,
        actor_id=user.username,
    )
    db.add(item)
    _commit(db)
    return _draft_item_json(item)


@app.put("/api/staff/menu/draft/{item_id}")
def update_menu_draft_item(
    item_id: int,
    payload: DraftItemUpdate,
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    if payload.name is None and payload.status is None:
        raise HTTPException(status_code=422, detail="Provide a name or status to update")

    counter, today = _today_and_counter(db, now)
    item = _draft_query(db, counter.id, today).filter(MenuItemDraft.id == item_id).first()
    if item is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Draft item not found")

    if payload.name is not None and payload.name != item.name:
        duplicate = (
            _draft_query(db, counter.id, today)
            .filter(MenuItemDraft.name == payload.name, MenuItemDraft.id != item.id)
            .first()
        )
        if duplicate is not None:
            db.rollback()
            raise HTTPException(status_code=409, detail="An item with this name already exists in today's draft")
        item.name = payload.name

    if payload.status is not None:
        item.status = payload.status
        if payload.status in DRAFT_FINAL_STATUSES:
            item.confirmed_at = _to_db(now)
        else:
            item.confirmed_at = None

    item.actor_id = user.username
    _commit(db)
    return _draft_item_json(item)


@app.delete("/api/staff/menu/draft/{item_id}")
def delete_menu_draft_item(
    item_id: int,
    _user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter, today = _today_and_counter(db, now)
    item = _draft_query(db, counter.id, today).filter(MenuItemDraft.id == item_id).first()
    if item is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Draft item not found")
    db.delete(item)
    _commit(db)
    return {"deleted": True, "id": item_id}


@app.post("/api/staff/menu/publish")
def publish_menu(
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter, today = _today_and_counter(db, now)
    draft_items = _draft_query(db, counter.id, today).order_by(MenuItemDraft.id).all()
    if not draft_items:
        db.rollback()
        raise HTTPException(status_code=422, detail="Add at least one item before publishing")
    unconfirmed = [item.name for item in draft_items if item.status not in DRAFT_FINAL_STATUSES]
    if unconfirmed:
        db.rollback()
        raise HTTPException(
            status_code=422,
            detail="Set availability for every item before publishing: " + ", ".join(unconfirmed),
        )

    (
        db.query(MenuItemPublished)
        .filter(
            MenuItemPublished.counter_id == counter.id,
            MenuItemPublished.service_date == today,
        )
        .delete(synchronize_session=False)
    )
    published = []
    for draft in draft_items:
        published_item = MenuItemPublished(
            counter_id=counter.id,
            service_date=today,
            name=draft.name,
            status=draft.status,
            confirmed_at=draft.confirmed_at or _to_db(now),
            actor_id=user.username,
            published_at=_to_db(now),
        )
        db.add(published_item)
        published.append(published_item)
    _commit(db)
    return {
        "serviceDate": today.isoformat(),
        "publishedAt": _iso(now),
        "items": [_published_item_json(item) for item in published],
    }


# ── Staff seating and closure ────────────────────────────────────────


@app.put("/api/staff/seating")
def set_seating(
    payload: SeatingUpdate,
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter = _ensure_counter(db, now)
    check = SeatingCheck(
        counter_id=counter.id,
        busy=payload.busy,
        checked_at=_to_db(now),
        actor_id=user.username,
    )
    db.add(check)
    _commit(db)
    return {
        "busy": check.busy,
        "checkedAt": _iso(now),
        "message": "Seating busy" if check.busy else "Seating not busy",
    }


@app.put("/api/staff/closure")
def set_closure(
    payload: ClosureUpdate,
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter = _ensure_counter(db, now)
    event = ManualClosure(
        counter_id=counter.id,
        closed=payload.closed,
        changed_at=_to_db(now),
        actor_id=user.username,
    )
    db.add(event)
    _commit(db)
    return {"closed": event.closed, "changedAt": _iso(now)}


# ── Staff timing observations (3-button workflow) ────────────────────


def _observation_json(observation: WaitObservation) -> Dict[str, Any]:
    return {
        "id": observation.id,
        "joinedQueueAt": _iso(observation.joined_queue_at),
        "orderAcceptedAt": _iso(observation.order_accepted_at),
        "foodReceivedAt": _iso(observation.food_received_at),
    }


def _load_observation(db: Session, observation_id: str) -> WaitObservation:
    observation = db.get(WaitObservation, observation_id)
    if observation is None:
        raise HTTPException(status_code=404, detail="Observation not found")
    return observation


@app.post("/api/staff/observations", status_code=201)
def start_observation(
    user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    counter = _ensure_counter(db, now)
    observation = WaitObservation(
        id=str(uuid.uuid4()),
        counter_id=counter.id,
        joined_queue_at=_to_db(now),
        order_accepted_at=None,
        food_received_at=None,
        staff_actor_id=user.username,
        created_at=_to_db(now),
    )
    db.add(observation)
    _commit(db)
    return _observation_json(observation)


@app.patch("/api/staff/observations/{observation_id}/accepted")
def record_order_accepted(
    observation_id: str,
    _user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    observation = _load_observation(db, observation_id)
    if observation.order_accepted_at is not None:
        raise HTTPException(status_code=409, detail="Order acceptance is already recorded")
    if observation.food_received_at is not None:
        raise HTTPException(status_code=409, detail="Observation is already complete")

    joined = _as_utc(observation.joined_queue_at)
    if now < joined:
        raise HTTPException(status_code=409, detail="Order acceptance cannot be before joining the queue")
    if (now - joined).total_seconds() / 60 > MAX_ORDER_WAIT_MINUTES:
        raise HTTPException(status_code=422, detail="Order wait duration exceeds the allowed limit")

    observation.order_accepted_at = _to_db(now)
    _commit(db)
    return _observation_json(observation)


@app.patch("/api/staff/observations/{observation_id}/received")
def record_food_received(
    observation_id: str,
    _user: User = Depends(require_staff_csrf),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
):
    observation = _load_observation(db, observation_id)
    if observation.order_accepted_at is None:
        raise HTTPException(status_code=409, detail="Record order acceptance first")
    if observation.food_received_at is not None:
        raise HTTPException(status_code=409, detail="Food handover is already recorded")

    accepted = _as_utc(observation.order_accepted_at)
    joined = _as_utc(observation.joined_queue_at)
    if now < accepted:
        raise HTTPException(status_code=409, detail="Food handover cannot be before order acceptance")
    if (accepted - joined).total_seconds() / 60 > MAX_ORDER_WAIT_MINUTES:
        raise HTTPException(status_code=422, detail="Order wait duration exceeds the allowed limit")
    if (now - accepted).total_seconds() / 60 > MAX_PICKUP_WAIT_MINUTES:
        raise HTTPException(status_code=422, detail="Pickup wait duration exceeds the allowed limit")

    observation.food_received_at = _to_db(now)
    _commit(db)
    return _observation_json(observation)


@app.get("/api/health")
def health():
    return {"status": "ok", "database": DATABASE_URL.split(":", 1)[0]}
