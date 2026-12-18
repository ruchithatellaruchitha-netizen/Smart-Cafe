# TRD: Smart Campus Cafeteria pilot

**Status:** Draft for technical review; implementation stack selected by product owner  
**Source of truth:** `Smart_Campus_Cafeteria_PRD.md` (including section 4.1 QA acceptance checks)  
**Scope:** One cafeteria, one lunch counter, one dining area. No ordering or payment.

## Context and requirements traceability

The student page helps a student decide whether to visit now or later. It displays independent order wait, pickup wait, seating, and item availability signals. Staff maintain seating, menu, and closure; an observer records anonymous wait timings. No student sign-in is required.

| PRD | Technical behavior | Verification |
|---|---|---|
| FR-01 | Public read-only status route and responsive page; no write capability in the student client | QR/direct link, 375 CSS-pixel viewport, unauthorized write rejection |
| FR-02 | Server calculates order wait from completed queue-entry to acceptance durations | 5 samples in 30 minutes, range, 15-minute expiry, unavailable states |
| FR-03 | Server separately calculates acceptance to callout durations | Independent sample and expiry tests; long pickup with short order |
| FR-04 | Authorized staff record a seating check with busy flag and time | Fresh on/off states, 15-minute expiry, failed write |
| FR-05 | Authorized staff maintain today's item states and confirmation times | Per-item 30-minute expiry and sold-out refresh |
| FR-06 | Service schedule and manual closure produce closed state; independent signal failures | Closed page, no zero-minute wait, page-load and save errors |

## Current repository behavior

The repository contains planning documents only. There is no application code, dependency manifest, database schema, test suite, or deployment configuration. This design starts a new application.

## Proposed design

Build a React frontend and a Python FastAPI backend backed by MySQL. The backend owns authorization, service-hour evaluation, freshness, and wait calculations. The frontend receives a computed snapshot; it never calculates freshness from browser time or sends writes from the public student page. Store instants in UTC, and configure the cafeteria's IANA time zone for service hours and display.

**Selected implementation stack:** React for the frontend, Python FastAPI for the backend, MySQL for persistence, and Podman to build and run OCI container images. Use a Python database migration tool such as Alembic. OIDC for staff and observer sign-in remains a proposal if a campus identity provider is available; the exact hosting service and identity provider are deployment decisions.

## Components and ownership

| Component | Responsibility |
|---|---|
| React public status page | Fetch and render one snapshot, show last update times, closed and unavailable states, and a retry action on load failure |
| React staff page | Set seating, item status, and manual closure; show save success only after backend confirmation |
| React observer page | Record anonymous queue entry, order acceptance, and order-number callout times |
| FastAPI status service | Evaluate schedule and closure, compute independent signals, return one consistent snapshot |
| FastAPI write service | Validate actor role, counter scope, values, and timestamps; persist changes atomically |
| MySQL database | Store configuration, current menu and staff confirmations, seating checks, closure state, and anonymous wait observations |

## Data flow and interfaces

1. The student opens `/status` from a QR code or link. The page requests `GET /api/status`. The server reads the relevant records, applies current server time, and returns the four signals plus `closed` and per-signal `updatedAt` values.
2. Staff sign in and submit seating, item, or closure changes through authenticated write routes. The server validates the request, commits it, and returns the saved state. A failed request leaves the prior state visible with an error.
3. The observer records three timestamps for an anonymous observation. Once acceptance is recorded, that observation contributes to order wait. Once callout is recorded, it also contributes to pickup wait. No student name, contact detail, or order number is stored.

**Proposed API contracts** (routes can be renamed without changing behavior):

| Route | Access | Key input/output |
|---|---|---|
| `GET /api/status` | Public | Returns `closed`, `orderWait`, `pickupWait`, `seating`, `menu`, and server-generated `asOf` |
| `PUT /api/staff/seating` | Staff | Input `busy`; returns persisted state and `checkedAt` |
| `PUT /api/staff/menu/{itemId}` | Staff | Input `Available`, `Running low`, or `Sold out`; returns persisted state and `confirmedAt` |
| `PUT /api/staff/closure` | Staff | Input `closed`; returns persisted state and `changedAt` |
| `POST /api/observer/observations` | Observer | Create anonymous timing record; server validates ordered timestamps |
| `PATCH /api/observer/observations/{id}` | Observer | Complete acceptance or callout timestamp for an existing observation |

Each status signal uses a typed state (`current`, `unavailable`, or `not_recently_confirmed`) rather than a numeric zero to represent missing data. The wait range has integer `minMinutes` and `maxMinutes` only when current. The UI uses the exact PRD messages for unavailable states.

## Data model and migrations

| Entity | Fields and constraints |
|---|---|
| CounterConfig | Counter ID, cafeteria time zone, weekly service hours, effective date; one pilot counter |
| ManualClosure | Counter ID, closed flag, changedAt, actor ID; latest event determines staff closure |
| MenuItem | Item ID, service date, name, status, confirmedAt, actor ID; unique per date and item ID |
| SeatingCheck | Counter ID, busy flag, checkedAt, actor ID; latest check determines seating state |
| WaitObservation | Random ID, counter ID, queueEnteredAt, orderAcceptedAt optional, calloutAt optional, observer ID, createdAt; enforce timestamp order |

Create the MySQL schema through versioned Alembic migrations. Seed only non-sensitive local demo data. No production menu or service hours are assumed until the pilot counter and schedule are confirmed.

## Calculation rules

- Evaluate order and pickup independently from completed durations with endpoints in the preceding 30 minutes. Require at least 5 qualifying observations for each.
- Use the shortest and longest qualifying duration as the displayed range, rounded to whole minutes. The source PRD calls for a 15-minute freshness limit on each wait estimate; its `updatedAt` is the latest qualifying completed observation for that wait type. At exactly 15 minutes it is current; after 15 minutes it is unavailable.
- Seat status is current through 15 minutes after the last check; each menu item is current through 30 minutes after its last confirmation. At the boundary it remains current; after the boundary it expires.
- Server time is authoritative. Reject future or out-of-order observer timestamps and implausible durations according to documented validation limits before they affect estimates. These limits are a technical review item.
- Closed state takes precedence over wait presentation. A staff closure applies immediately; reopening during service hours requires staff action. Outside service hours, the counter is closed regardless of the manual state.

## Failure behavior and security

Public API access is read-only. Enforce staff and observer roles server-side on every write; do not rely on hidden UI controls. If OIDC is selected, use secure, HTTP-only, same-site session cookies and CSRF protection for writes. Keep credentials and identity-provider configuration in deployment secrets. Never place a staff secret in the QR URL. Validate inputs, bound observation submissions, and rate-limit public reads and writes. Store only the observer identity needed for accountability and no student identifiers.

Database transactions make writes all-or-nothing. Return a non-success response on validation or storage failure. The client retains the last confirmed state and shows a retryable error. If a public fetch fails, show an error and retry action rather than presenting stale values as current. If one signal has no data, keep other current signals visible.

## Observability and operations

Record request failures, write failures, status computation errors, and the age and sample count of each signal. Alert the pilot owner when the page is unavailable or updates fail repeatedly. Avoid logging student identifiers or raw session tokens. Provide a simple daily check of menu setup, service schedule, and observer coverage during lunch.

## Rollout and rollback

Build versioned frontend and backend OCI images with Podman, then deploy first to a non-production environment with MySQL, a sample counter, and synthetic observations. Verify all six FRs against the PRD. Configure the real counter, hours, staff roles, and menu before the pilot. Put the QR code in place only after a live status check. Roll back the frontend and backend images if needed; retain database records, and run schema migrations that support the previous backend version until the pilot is stable. Remove the QR sign or replace it with a closed notice during a prolonged outage.

## Implementation slices

1. **Foundation:** Create the FastAPI project, MySQL schema and Alembic migrations, clock abstraction, and pure freshness/range calculation module. Verify boundary times, independent waits, and empty-data behavior with unit tests.
2. **Protected writes:** Add authentication integration, roles, staff and observer FastAPI routes, validation, and atomic persistence. Verify unauthorized requests, invalid timestamps, failed saves, and role limits.
3. **Public status:** Add the FastAPI snapshot route and responsive React student page. Verify FR-01 through FR-06 end to end, including 375 CSS-pixel layout and independent signal expiry.
4. **Pilot operations:** Add service-hour configuration, logging, Podman image builds, deployment configuration, and a controlled rollout checklist. Verify closed precedence, local time-zone boundaries, retry behavior, and rollback.

## Test strategy

Use deterministic clocks and a test database for calculations and API tests. Cover 4 versus 5 wait observations, observations just inside and outside 30 minutes, exact freshness boundaries, independent order and pickup expiry, seating and per-item expiry, closure precedence, failed writes, and unauthorized writes. Run browser checks for QR/direct link, mobile width, status refresh, and network failure. Compare displayed ranges with independently timed pilot observations as a product validation step; that is separate from software test pass/fail.

## Alternatives and decisions

React, FastAPI, MySQL, and Podman are selected by the product owner. Keep the frontend and backend in one repository with separate build contexts and versioned images. Min–max ranges follow the selected PRD default; later baseline evidence may support a more stable range method, but that would be a PRD change. OIDC is still a proposed way to avoid a project-specific password system. If campus OIDC is unavailable, choose a managed authentication provider before protected endpoints go live.

## Risks and open questions

- Confirm pilot counter, lunch hours, cafeteria time zone, update owner and backup, and accuracy and staff-effort targets before running the pilot.
- Choose hosting and the staff identity provider before production deployment.
- Review timestamp validation limits and observer workflow with the pilot observer before implementation of timing entry.
- A small manual sample may produce unstable min–max ranges; baseline observation will show whether the selected default remains useful.

## Readiness

**Technical design readiness: 8/10.** The selected stack, component boundaries, data model, API behavior, calculation rules, failure handling, implementation slices, and test approach are documented. Ready to begin implementation of the foundation and public status logic. Protected writes need the identity-provider decision; production rollout needs the hosting and pilot operating details above. This is an editorial readiness assessment, not a measured test result. No product code is authorized by this design document alone.
