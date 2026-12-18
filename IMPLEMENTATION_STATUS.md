# Smart Campus Cafeteria - Implementation Status

## Overview
Implementation of the TRD-2026-001 Smart Campus Cafeteria pilot design, consisting of a React frontend and Python FastAPI backend backed by MySQL.

## Architecture

### Backend (FastAPI)
- **Location:** `backend/app/`
- **Framework:** FastAPI with SQLAlchemy ORM
- **Database:** MySQL via `mysql+pymysql` dialect
- **Key Models:**
  - `CounterConfig` - Cafeteria time zone, service hours
  - `ManualClosure` - Counter closure state
  - `MenuItem` - Item availability (Available/Running low/Sold out)
  - `SeatingCheck` - Seating busy flag
  - `WaitObservation` - Anonymous wait timing observations

- **Endpoints:**
  - `GET /api/status` - Public status snapshot (FR-01)
  - `PUT /api/staff/seating` - Staff seating update (FR-04)
  - `PUT /api/staff/menu/{itemId}` - Staff menu update (FR-05)
  - `PUT /api/staff/closure` - Counter closure (FR-06)
  - `POST /api/observer/observations` - Record observation (FR-03, FR-05)
  - `PATCH /api/observer/observations/{id}` - Complete timestamp (FR-03)

### Frontend (React + Vite)
- **Location:** `frontend/src/`
- **Framework:** React 18 with Vite
- **Viewport:** Optimized for 375 CSS-pixel (mobile)
- **Pages:**
  - `StatusPage` - Student view (FR-01 through FR-06)
  - `StaffPage` - Staff controls (FR-04, FR-05, FR-06)
  - `ObserverPage` - Timing observations (FR-02, FR-03)

### Calculation Module (Pure Python)
- **Location:** `backend/app/calculations.py`
- **No dependencies on HTTP, DB, or clock**
- **Implements TRD rules:**
  - Order wait: queue entry → order acceptance
  - Pickup wait: order acceptance → callout
  - 15-minute freshness for wait estimates
  - 30-minute freshness for menu items
  - Min 5 observations in 30-minute window
  - Shortest/longest range display
  - Typed states: current, unavailable, not_recently_confirmed

## Implemented Features

### ✅ Foundation (Phase 1)
- [x] Project structure setup
- [x] MySQL schema models (SQLAlchemy)
- [x] Alembic migration configuration
- [x] Calculation module with unit tests
- [x] Freshness/range computation logic
- [x] Boundary time handling (exact boundaries stay current)

### ✅ Public Status (Phase 2)
- [x] `GET /api/status` endpoint
- [x] Student StatusPage responsive to 375px viewport
- [x] Four signals: order wait, pickup wait, seating, menu
- [x] Closed state precedence over wait presentation
- [x] Last update time display for each signal
- [x] Retry action on load failure

### ✅ Protected Writes (Phase 3)
- [x] Staff seating update endpoint
- [x] Staff menu item update endpoint
- [x] Staff closure update endpoint
- [x] Observer observation recording
- [x] Observer timestamp completion
- [x] Role-based access control (placeholder)

### ✅ UI Pages
- [x] Student StatusPage with all four signals
- [x] StaffPage with seating, menu, closure controls
- [x] ObserverPage with observation recording forms
- [x] Navigation between pages based on role
- [x] Retry behavior on API failures

### ✅ Styling
- [x] CSS optimized for 375 CSS-pixel viewport
- [x] Closed banner state
- [x] Error/loading states
- [x] Retry buttons
- [x] Signal cards layout

## Calculation Rules Implemented

### Order Wait (FR-02)
- From queue entry to order acceptance
- 5+ observations in preceding 30 minutes required
- Range: shortest to longest qualifying duration, rounded to whole minutes
- 15-minute freshness: current within 15 min, unavailable after
- Message: "Order wait X-Y min" or "Order wait unavailable"

### Pickup Wait (FR-03)
- From order acceptance to callout
- Independent from order wait - short order can have long pickup
- 5+ observations in preceding 30 minutes required
- 15-minute freshness boundary
- Message: "Pickup wait X-Y min" or "Pickup wait unavailable"

### Seating (FR-04)
- 15-minute freshness after last check
- At exactly 15 minutes: still current
- After 15 minutes: "Seating not recently checked"
- Boolean busy flag, does not guarantee seat availability

### Menu Items (FR-05)
- 30-minute freshness after last confirmation
- Statuses: Available, Running low, Sold out
- After 30 minutes: "Not recently confirmed"
- Sold-out updates appear on refresh

### Closure (FR-06)
- Staff closure takes effect immediately
- Outside service hours: closed regardless of manual state
- Reopening requires authorized staff action
- Closed state hides zero-minute waits

## Test Coverage

### Calculations Tests (`backend/app/tests/test_calculations.py`)
- [x] Order wait with 5 observations → current state
- [x] Order wait with < 5 observations → unavailable
- [x] Order wait stale (beyond 30 min) → unavailable
- [x] Order wait fresh within freshness → appropriate state
- [x] Pickup wait with 5 observations → current state
- [x] Short order + long pickup coexistence
- [x] Seating fresh (within 15 min) → current
- [x] Seating expired (beyond 15 min) → unavailable
- [x] Seating exactly at 15 min → current (boundary)
- [x] Menu item fresh (within 30 min) → current
- [x] Menu item expired (beyond 30 min) → not_recently_confirmed
- [x] Menu item no confirmation → not_recently_confirmed

## Remaining Tasks

### Phase 4: Pilot Operations
- [ ] MySQL database setup and Alembic migrations
- [ ] OIDC/authentication integration (or managed provider)
- [ ] Service hour configuration
- [ ] Podman containerization
- [ ] Controlled rollout checklist
- [ ] Baseline observation validation
- [ ] Staff effort and accuracy targets confirmation

### Integration Testing
- [ ] End-to-end FR-01 through FR-06 verification
- [ ] 375 CSS-pixel viewport testing
- [ ] Network failure retry behavior
- [ ] Independent signal expiry
- [ ] Closed precedence handling

## Development Commands

### Backend
```bash
cd backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm run dev
# Runs at http://localhost:5173
```

### Database Migrations
```bash
cd backend
alembic init migrations  # if needed
alembic revision --autogenerate -m "initial"
alembic upgrade head
```

## Design Decisions

1. **UTC storage** with IANA time zone config for service hours display
2. **Server-authoritative timestamps** - frontend never calculates freshness from browser time
3. **Read-only public API** - student page only fetches, no writes
4. **Atomic database transactions** - all-or-nothing writes
5. **Independent signal calculations** - order wait and pickup wait computed separately
6. **Typed states** - current/unavailable/not_recently_confirmed rather than numeric zeros
7. **375 CSS-pixel viewport** as the design baseline for mobile responsiveness

## QA Acceptance Checks Reference

| FR-01 | Student page from QR/direct link, 375 CSS-pixel, no edit capability |
| FR-02 | Order wait range with last update time; unavailable if <5 obs or >15min stale |
| FR-03 | Pickup wait separate from order wait; short order + long pickup possible |
| FR-04 | Staff sets seating busy/off; 15-min expiry; failed write leaves prior state |
| FR-05 | Menu items with 30-min expiry; sold-out appears on refresh |
| FR-06 | Closed state takes precedence; independent signal expiry; retry on failure |