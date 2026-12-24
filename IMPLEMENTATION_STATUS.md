# Smart Campus Cafeteria - Implementation Status

## Overview
Implementation of TRD-2026-001 using React, FastAPI, MySQL, Alembic, and Podman.
The current build covers the core pilot vertical slice: calculations, local
sign-in, read-only student status, staff menu draft/publish, seating, closure,
three-button timing observations, and the student menu chatbot (TRD slice 6).

## Backend (`backend/app/`)

- **Framework:** FastAPI with SQLAlchemy ORM and Pydantic request validation.
- **Migrations:** Alembic (`backend/migrations/versions/0001_trd_schema.py`).
- **Clock:** `app/clock.py` provides server time as a dependency; tests inject a
  deterministic clock.
- **Auth:** `app/auth.py` uses local accounts with PBKDF2 password hashes,
  HTTP-only session cookies, server-side session records, and CSRF tokens on
  writes. Staff-only routes enforce the role on the server.
- **Services:** `app/services.py` evaluates the weekly service schedule in the
  counter's IANA time zone. A missing schedule means the counter is open unless
  manually closed.

### Endpoints

| Route | Access | Behavior |
|---|---|---|
| `POST /api/auth/login` | Public | Session cookie, user role, CSRF token |
| `GET /api/auth/session` | Authenticated | Current user and CSRF token |
| `POST /api/auth/logout` | Authenticated + CSRF | Invalidates session |
| `GET /api/status` | Student or staff | Closed state, independent waits, seating, published menu, `asOf` |
| `GET /api/chatbot/status` | Student or staff | Today's published menu with freshness, `serviceDate`, `asOf`; never drafts or other dates |
| `POST /api/chatbot/message` | Student or staff + CSRF | Read-only reply from today's published menu with session context; optional LLM phrasing with rule fallback |
| `GET /api/staff/menu/draft` | Staff | Today's draft with Not yet confirmed state |
| `POST /api/staff/menu/draft/copy-from-yesterday` | Staff + CSRF | Copies yesterday's published items; resets availability |
| `POST /api/staff/menu/draft` | Staff + CSRF | Adds a draft item |
| `PUT /api/staff/menu/draft/{itemId}` | Staff + CSRF | Edits name/availability and confirmation time |
| `DELETE /api/staff/menu/draft/{itemId}` | Staff + CSRF | Removes a draft item |
| `POST /api/staff/menu/publish` | Staff + CSRF | Replaces today's published menu atomically |
| `PUT /api/staff/seating` | Staff + CSRF | Records binary Busy/Not busy check |
| `PUT /api/staff/closure` | Staff + CSRF | Records manual closure state |
| `POST /api/staff/observations` | Staff + CSRF | Starts observation and records queue-join time |
| `PATCH /api/staff/observations/{id}/accepted` | Staff + CSRF | Records order acceptance; rejects duplicates/out-of-order |
| `PATCH /api/staff/observations/{id}/received` | Staff + CSRF | Records food handover; rejects duplicates/out-of-order |

### Data model

- `app_user`, `auth_session`: local authentication and CSRF tokens.
- `counter_config`: time zone, weekly service hours, effective date.
- `manual_closure`: manual closure events; latest event wins.
- `menu_item_draft`: draft items and confirmation time, unique per date and name.
- `menu_item_published`: published items only; students never read drafts.
- `seating_check`: binary busy flag with check time.
- `wait_observation`: queue join, optional order acceptance, optional food
  handover, staff actor, and timestamp-order constraints.

## Calculation rules implemented

- **Order wait:** joined queue to order accepted; five completed samples in the
  preceding 30 minutes; shortest and longest rounded to whole minutes; current
  through 15 minutes after the latest completion, otherwise unavailable.
- **Pickup wait:** order accepted to food received; independent samples, window,
  range, and freshness from order wait. The order-number callout is not used.
- **Seating:** current through 15 minutes after the latest check; after that
  `Seating not recently checked`; binary Busy/Not busy only.
- **Menu:** each published item is current through 30 minutes after staff
  confirmation; after that `Not recently confirmed`; Sold out is a current state.
- **Closure:** manual closure takes precedence; outside configured service hours
  the counter is closed regardless of the manual flag. Closed output hides wait
  numbers in the student page.
- **Inputs:** negative, future, and over-limit durations are ignored. Technical
  limits are 120 minutes for order wait and 180 minutes for pickup wait.

## Frontend (`frontend/src/`)

- **Sign-in:** `LoginPage` handles username/password and redirects by role.
- **Student page:** `StatusPage` is authenticated and read-only. It shows the
  four signals, closed state, last update times, exact unavailable messages, a
  refresh action, and a retry action after load failure. A failed fetch clears
  old values instead of showing them as current.
- **Staff page:** `StaffPage` has Busy/Not busy seating buttons, Close/Reopen
  buttons, the three-button observation workflow, and the copy-forward menu
  draft editor with add, edit, remove, availability select, and publish.
  Success messages appear only after the server confirms a save; failed saves
  keep the prior confirmed state and show an error.
- **Chatbot:** `ChatbotPage` at `/chatbot` for students. It shows today's published
  menu with confirmation times, the no-menu message, a conversation thread, a
  send-error state with retry, and a read-only note. Replies come from the
  backend (`app/chatbot.py` rules; optional LLM phrasing from `app/llm.py`).
- **Layout:** responsive down to a 375 CSS-pixel viewport without horizontal scroll.
- **Removed:** the old observer page and placeholder local-storage role hook are
  gone.

## Tests

- `backend/app/tests/test_calculations.py`: deterministic boundary, range,
  independence, window, freshness, seating, and menu tests.
- `backend/app/tests/test_api.py`: auth, CSRF, role limits, draft invisibility,
  copy/edit/remove/publish, observation sequence, independent expiry, seating,
  closure, schedule precedence, and read-only enforcement with an in-memory
  SQLite test database and fake clock.

- `backend/app/tests/test_chatbot.py`: chatbot auth, published-only menu, stale
  items, no-menu reply, menu and follow-up context, ambiguity prompt, sold-out
  alternatives, policy states, read-only check, LLM use, and LLM fallback.
  The LLM endpoint configuration is `CHATBOT_LLM_BASE_URL`, `CHATBOT_LLM_MODEL`,
  and `CHATBOT_LLM_API_KEY`; `Start-Podman.ps1` fills them from
  `continue-config.yaml` when that file exists.

Run:

```bash
cd backend
python -m pytest app/tests -q
```

## Demo seed (`backend/app/seed_demo.py`)

Seeds local demo accounts, a counter configuration, yesterday's published menu,
and one of six scenarios: `live`, `seating-open`, `mixed`, `stale`, `closed`, or
`empty`. Run only against the disposable local database.

## Remaining work

- Replace local session auth with campus OIDC or the chosen managed identity
  provider before production (and keep CSRF protection).
- Add a service-hours configuration screen or seed step for the real counter.
- Add authenticated read/write rate limiting.
- Add alerting for repeated page/API failures and the daily pre-lunch check.
- Run browser checks for QR/direct link, mobile width, sign-in, refresh, and
  network-failure behavior in the Podman stack.
- Confirm pilot counter, lunch hours, update owner/backup, and baseline
  observation targets with the cafeteria team.

## Run with Podman

See `PODMAN.md`. Local demo accounts are `staff / staff-demo-pass` and
`student / student-demo-pass`.
