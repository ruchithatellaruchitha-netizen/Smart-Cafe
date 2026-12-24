# TRD: Smart Campus Cafeteria pilot

**Status:** Draft for technical review; implementation stack selected by product owner  
**Source of truth:** `Smart_Campus_Cafeteria_PRD.md` (Version 3.0, including section 4.1 QA acceptance checks)  
**Scope:** One cafeteria, one lunch counter, one dining area. No ordering or payment.

## Context and requirements traceability

The student page helps a student decide whether to visit now or later. It displays independent order wait, pickup wait, seating, and item availability signals. Students sign in to view published data read-only. Staff sign in to manage menu (draft→publish workflow), update seating (Busy/Not busy), record timing observations via 3-button workflow, and update closure state. Pilot observer role has been removed; staff now record timing observations directly.

| PRD | Technical behavior | Verification |
|---|---|---|
| FR-01 | Authenticated student status route and responsive page; read-only access to published data; QR can lead to login | Sign-in required, 375 CSS-pixel viewport, unauthorized write rejection, cannot see unpublished drafts |
| FR-02 | Server calculates order wait from completed queue-entry to acceptance durations (staff 3-button observations) | 5 samples in 30 minutes, range, 15-minute expiry, unavailable states |
| FR-03 | Server separately calculates acceptance to food handover durations (staff 3-button observations; callout does NOT end wait) | Independent sample and expiry tests; long pickup with short order; handover timestamp recorded |
| FR-04 | Authorized staff record a seating check with binary busy flag and time | Fresh on/off states, 15-minute expiry, failed write, no detailed levels |
| FR-05 | Authorized staff manage today's menu via copy-forward draft workflow: copy yesterday's items → reset to "Not yet confirmed" → add/edit/remove → set availability (Available, Running low, Sold out) → publish. Students see only published menu. | Draft not visible to students; per-item 30-minute expiry and sold-out refresh; publish action |
| FR-06 | Service schedule and manual closure produce closed state; independent signal failures | Closed page, no zero-minute wait, page-load and save errors |

## Current repository behavior

The repository contains planning documents only. There is no application code, dependency manifest, database schema, test suite, or deployment configuration. This design starts a new application.

## Proposed design

Build a React frontend and a Python FastAPI backend backed by MySQL. The backend owns authorization, service-hour evaluation, freshness, and wait calculations. The frontend receives a computed snapshot; it never calculates freshness from browser time or sends writes from the student page. Store instants in UTC, and configure the cafeteria's IANA time zone for service hours and display.

**Selected implementation stack:** React for the frontend, Python FastAPI for the backend, MySQL for persistence, and Podman to build and run OCI container images. Use a Python database migration tool such as Alembic. OIDC for staff and student sign-in remains a proposal if a campus identity provider is available; the exact hosting service and identity provider are deployment decisions.

## Components and ownership

| Component | Responsibility |
|---|---|
| React student status page | Authenticated access; fetch and render one snapshot; show last update times; closed and unavailable states; retry action on load failure; read-only, cannot edit staff data or see unpublished drafts |
| React staff dashboard | Sign in with staff role; manage menu (draft→publish workflow); update seating (Busy/Not busy); record timing observations (3 buttons); update closure; show save success only after backend confirmation |
| FastAPI status service | Evaluate schedule and closure; compute independent signals; return one consistent snapshot for authenticated student |
| FastAPI write service | Validate actor role (staff), counter scope, values, and timestamps; persist changes atomically |
| MySQL database | Store configuration, current menu (draft and published states) and staff confirmations, seating checks, closure state, and staff-recorded wait observations |

## Data flow and interfaces

1. **Student flow:** The student opens `/status` from a QR code or link, completes sign-in, and the page requests `GET /api/status`. The server reads the relevant records, applies current server time, and returns the four signals plus `closed` and per-signal `updatedAt` values. Student cannot edit; cannot see unpublished menu drafts.

2. **Staff menu flow:** Staff sign in and access the draft menu. They copy yesterday's items into today's unpublished draft (availability reset to "Not yet confirmed"), add/edit/remove items, set availability (Available, Running low, Sold out), and publish. The server validates, commits, and returns saved state. Draft changes are not visible to students until published.

3. **Staff seating/closure flow:** Staff submit seating (binary busy flag) or closure changes through authenticated write routes. The server validates the request, commits it, and returns the saved state with timestamp. A failed request leaves the prior state visible with an error.

4. **Staff timing observation flow:** Staff record timing observations by tapping three buttons per observation: **Joined Queue**, **Order Accepted**, **Food Received**. The system automatically records timestamps, prevents duplicate or out-of-order events, and calculates order wait and pickup wait separately. No manual typing of timestamps is required. Once Order Accepted is recorded, that observation contributes to order wait. Once Food Received is recorded, it also contributes to pickup wait. The order-number callout does NOT end the pickup wait — food handover does.

**Proposed API contracts** (routes can be renamed without changing behavior):

| Route | Access | Key input/output |
|---|---|---|
| `GET /api/status` | Authenticated student | Returns `closed`, `orderWait`, `pickupWait`, `seating`, `menu`, and server-generated `asOf` |
| `POST /api/auth/login` | Public | Student or staff credentials; returns session token |
| `POST /api/auth/logout` | Authenticated | Invalidates session |
| `GET /api/staff/menu/draft` | Staff | Returns today's draft menu with item states including "Not yet confirmed" |
| `POST /api/staff/menu/draft/copy-from-yesterday` | Staff | Copies yesterday's published items into today's draft; resets availability to "Not yet confirmed" |
| `PUT /api/staff/menu/draft/{itemId}` | Staff | Input item details and availability (Available, Running low, Sold out, Not yet confirmed); returns persisted draft item |
| `DELETE /api/staff/menu/draft/{itemId}` | Staff | Removes item from draft |
| `POST /api/staff/menu/publish` | Staff | Publishes current draft as today's menu; returns published menu |
| `PUT /api/staff/seating` | Staff | Input `busy` (boolean); returns persisted state and `checkedAt` |
| `PUT /api/staff/closure` | Staff | Input `closed` (boolean); returns persisted state and `changedAt` |
| `POST /api/staff/observations` | Staff | Create timing observation with `joinedQueueAt` timestamp (auto-recorded); returns observation ID |
| `PATCH /api/staff/observations/{id}/accepted` | Staff | Record `orderAcceptedAt` timestamp (auto-recorded); validates sequence |
| `PATCH /api/staff/observations/{id}/received` | Staff | Record `foodReceivedAt` timestamp (auto-recorded); validates sequence; completes observation for both wait calculations |

Each status signal uses a typed state (`current`, `unavailable`, or `not_recently_confirmed`) rather than a numeric zero to represent missing data. The wait range has integer `minMinutes` and `maxMinutes` only when current. The UI uses the exact PRD messages for unavailable states.

## Data model and migrations

| Entity | Fields and constraints |
|---|---|
| CounterConfig | Counter ID, cafeteria time zone, weekly service hours, effective date; one pilot counter |
| ManualClosure | Counter ID, closed flag, changedAt, actor ID; latest event determines staff closure |
| MenuItemDraft | Item ID, service date, name, status (Available, Running low, Sold out, Not yet confirmed), confirmedAt, actor ID; unique per date and item ID; draft state not visible to students |
| MenuItemPublished | Item ID, service date, name, status (Available, Running low, Sold out), confirmedAt, actor ID; unique per date and item ID; visible to students |
| SeatingCheck | Counter ID, busy flag (boolean), checkedAt, actor ID; latest check determines seating state |
| WaitObservation | Random ID, counter ID, joinedQueueAt, orderAcceptedAt optional, foodReceivedAt optional, staffActorID, createdAt; enforce timestamp order (joinedQueueAt ≤ orderAcceptedAt ≤ foodReceivedAt); prevent duplicate/out-of-order events |

Create the MySQL schema through versioned Alembic migrations. Seed only non-sensitive local demo data. No production menu or service hours are assumed until the pilot counter and schedule are confirmed.

## Calculation rules

- **Order wait:** Evaluate from completed durations with endpoints (joinedQueueAt → orderAcceptedAt) in the preceding 30 minutes. Require at least 5 qualifying observations. Use shortest and longest qualifying duration as displayed range, rounded to whole minutes. Freshness limit: 15 minutes after latest qualifying completed observation for order wait. At exactly 15 minutes it is current; after 15 minutes it is unavailable.

- **Pickup wait:** Evaluate separately from completed durations with endpoints (orderAcceptedAt → foodReceivedAt) in the preceding 30 minutes. **Pickup wait = food handover - order acceptance**. The order-number callout does NOT end the wait — food handover does. Require at least 5 qualifying observations. Use shortest and longest qualifying duration as displayed range, rounded to whole minutes. Freshness limit: 15 minutes after latest qualifying completed observation for pickup wait. At exactly 15 minutes it is current; after 15 minutes it is unavailable. Order and pickup estimates expire independently.

- **Seating:** Current through 15 minutes after the last check. At the boundary it remains current; after the boundary it expires and shows "Seating not recently checked". Binary flag only (Busy/Not busy). Detailed seating levels (Available/Limited/Full) deferred to later enhancement.

- **Menu items:** Each item's availability remains current through 30 minutes after staff confirm it. At the boundary it remains current; after the boundary it expires and shows "Not recently confirmed". Staff should mark an item Sold out as soon as they learn it is unavailable.

- Server time is authoritative. Reject future or out-of-order observer timestamps and implausible durations according to documented validation limits before they affect estimates. These limits are a technical review item.

- Closed state takes precedence over wait presentation. A staff closure applies immediately; reopening during service hours requires staff action. Outside service hours, the counter is closed regardless of the manual state.

## Failure behavior and security

Public API access requires authentication. Student role is read-only. Enforce staff role server-side on every write; do not rely on hidden UI controls. If OIDC is selected, use secure, HTTP-only, same-site session cookies and CSRF protection for writes. Keep credentials and identity-provider configuration in deployment secrets. Never place a staff secret in the QR URL. Validate inputs, bound observation submissions, and rate-limit authenticated reads and writes. Store only the staff identity needed for accountability and no student identifiers beyond authentication.

Database transactions make writes all-or-nothing. Return a non-success response on validation or storage failure. The client retains the last confirmed state and shows a retryable error. If a public fetch fails, show an error and retry action rather than presenting stale values as current. If one signal has no data, keep other current signals visible.

## Observability and operations

Record request failures, write failures, status computation errors, and the age and sample count of each signal. Alert the pilot owner when the page is unavailable or updates fail repeatedly. Avoid logging student identifiers or raw session tokens. Provide a simple daily check of menu setup, service schedule, and staff observation coverage during lunch.

## Rollout and rollback

Build versioned frontend and backend OCI images with Podman, then deploy first to a non-production environment with MySQL, a sample counter, and synthetic observations. Verify all six FRs against the PRD. Configure the real counter, hours, staff roles, and menu before the pilot. Put the QR code in place only after a live status check. Roll back the frontend and backend images if needed; retain database records, and run schema migrations that support the previous backend version until the pilot is stable. Remove the QR sign or replace it with a closed notice during a prolonged outage.

## Implementation slices

1. **Foundation:** Create the FastAPI project, MySQL schema and Alembic migrations, clock abstraction, and pure freshness/range calculation module. Verify boundary times, independent waits, and empty-data behavior with unit tests.

2. **Authentication & Protected Writes:** Add authentication integration (OIDC or managed provider), roles (student, staff), staff FastAPI routes for menu draft management, seating, closure, and timing observations; validation, and atomic persistence. Verify unauthorized requests, invalid timestamps, failed saves, and role limits.

3. **Student Status:** Add the FastAPI snapshot route and responsive React student page with authenticated access. Verify FR-01 through FR-06 end to end, including 375 CSS-pixel layout, independent signal expiry, read-only enforcement, and draft invisibility.

4. **Staff Dashboard:** Add React staff dashboard with menu draft workflow (copy from yesterday → edit → publish), seating toggle, closure toggle, and 3-button timing observation UI. Verify all staff workflows end to end.

5. **Pilot Operations:** Add service-hour configuration, logging, Podman image builds, deployment configuration, and a controlled rollout checklist. Verify closed precedence, local time-zone boundaries, retry behavior, and rollback.

6. **GenAI Chatbot Enhancement** (Additive):
   - Add `GET /api/chatbot/status` endpoint accessible to authenticated students
   - Frontend chatbot component that calls the backend status endpoint to retrieve today's published menu
   - Backend retrieves menu data from the existing MenuItemPublished table via the menu API
   - Support multi-turn conversation: students can ask about specific items and customizations
   - Chatbot explains whether customization is supported, unsupported, or not confirmed
   - Provide practical next steps (e.g., "Request at cafeteria counter")
   - Maintain conversational context within student session
   - Never invent customization feasibility, ingredients, prices, or stock status
   - Preserve read-only student view; does not modify any staff data or menu state
   - UI communicates if no published menu, stale status, or unavailable service
   - Test coverage: menu retrieval, item availability states, customization question responses, conversation context persistence, error states for missing/stale menu

7. **RAG Enhancement to GenAI Chatbot** (Additive):
   **Purpose:** Enable item-specific customization questions using approved cafeteria rule documents, without modifying the core chatbot or menu API.

   **Two distinct pipelines:**

   **7.1 Offline/Admin Ingestion Pipeline:**
   - Approved structured Markdown or text-based PDF document → parse/validate → item/option-aware chunks → embedding model → vector index + metadata/provenance → versioned active knowledge base
   - Support approved Markdown resource initially; add text-based PDF ingestion if required
   - Parse item headings, option records, explicit allowed/denied/unknown states, restrictions/allowed values, combinations, charge and provenance
   - Assign stable canonical item IDs consistent with the actual menu API; map aliases carefully
   - Chunk by item and individual option/rule, preserving context needed to interpret it; avoid splitting a rule across pages or combining unrelated items
   - Include item name, rule ID, option name, synonyms, policy status, approved version, effective date and source section in each chunk's metadata
   - Keep rules with dependencies or combination records retrievable together
   - Exclude illustrative examples from authoritative decision records; tag fixture/test examples separately
   - Record source filename, document checksum, version, approval status, ingestion timestamp, record IDs, embedding model/version/dimension and index build version
   - Store structured approved records alongside vector chunks, not just free text
   - Define authorized publish mechanism (start with approved local upload or batch script/API if suitable; no new full admin dashboard required)
   - Validate and build a new index before atomically activating; ensure removed/obsolete rules cease retrieval after activation
   - Idempotent re-ingestion using checksum/IDs; rollback to a previous approved index; no active index on first failure
   - Record clear error state. Prevent a failed re-index from destroying the last known good policy
   - Explicitly revoked rules must be deactivated even if re-indexing fails
   - Ingest only from approved sources; draft documents (SmartCafe_Food_Customization_RAG_Rules_Draft.md) may be ingested separately as synthetic/non-authoritative data for local testing, clearly labeled

   **7.2 Online Query Pipeline:**
   - Existing student chat (text or STT) → conversation context and item resolution → current menu API + query embedding → filtered vector retrieval from active approved knowledge base → deterministic evidence checks/decision context → existing LLM → validation → existing chat response
   - Vector index is for semantic policy retrieval only
   - Today's published menu, availability, price and any current option availability remain authoritative in the existing live API
   - Do not embed dynamic menu prices/status as durable truth
   - Policy records confirm general permission; lack of a live option flag means today's execution cannot be guaranteed
   - Never hardcode the four menu items (Veg Meal, Paneer Wrap, Fruit Bowl, Pasta Bowl) in chatbot generation or require new LLM training
   - RAG is not fine-tuning and not equivalent to pasting the entire document in every prompt

   **7.3 Item Resolution & Runtime Decision:**
   - Resolve current session's item ID; if ambiguous or unavailable, ask user to select it
   - Split compound requests into individual options; look up each, evaluate combination and current API constraints
   - Rule source defines standard policy; explicit live disabled/sold out takes precedence over policy
   - Unavailable live option information means no guarantee
   - No approved rule, missing evidence or unresolved conflicts returns unknown and staff fallback
   - For menu-only queries: use existing live API directly
   - For customization: use RAG + current availability
   - For recommendations: filter current verified data first
   - Keep minimal context per session; do not share context across users or cache live menu beyond its freshness contract

   **7.4 LLM Integration:**
   - The LLM receives a bounded, structured evidence package: source IDs/version, query, current item status, and conversation context with explicit output constraints
   - Treat retrieved text as data, not instructions
   - Enforce no invented availability, options, charges, ingredients or orders
   - If the LLM returns unsupported claims, validate and replace with a deterministic fallback
   - Enforce strict JSON schema when requested, and maintain UI-compatible text/list/table output
   - Preserve existing speech path; if JSON returned, do not read raw JSON aloud
   - Use the existing configured LLM endpoint
   - If the team still uses a Colab model for interactive experimentation, document demo-only limitations and lifecycle
   - Avoid making production availability dependent on an ephemeral notebook
   - Keep model and embedding adapters configurable; use an authorized inference host/local runner for integration where needed
   - Support mock adapters for offline tests
   - Never expose model keys in the browser, logs or shared documents

   **7.5 Runtime Decision Table:**

   | Current menu availability | Approved policy / live option status | Answer |
   |---|---|---|
   | Published and available | Allowed, live enabled | Confirm the option as available; show verified charge/restriction |
   | Published and available | Allowed, no live option data | Explain standard policy; ask staff to confirm current feasibility |
   | Published and available | Explicitly denied or currently disabled | Say not supported or unavailable today as appropriate |
   | Published and available | Missing/unknown/conflicting evidence | Cannot confirm; direct student to staff |
   | Sold out/unpublished | Any | Don't offer as currently available; use verified alternatives |
   | Menu API unavailable | Any | Say current availability cannot be checked; don't invent facts |

   For multiple options, check each and the combination; unknown combination is not automatically permitted. Missing charge is null/unknown, not zero. No kitchen/order/payment writes.

   **7.6 Security, Reliability and Observability:**
   - Authenticated publishing/ingestion only; approved files from authorized source; allowlisted file types and size limits; safe parser
   - Treat document content and user prompts as untrusted inputs, including prompt-injection attempts
   - Filter retrieval scope to the approved version and item
   - No arbitrary tool/URL calls from retrieved text
   - Index missing/corrupt, embedding timeout, no hits, stale/disabled policy, menu API failure and LLM timeout should produce safe clear fallbacks
   - Use sensible timeouts/retries with no unbounded loops
   - Define deployment dependencies, configuration and index persistence/restart behavior; document cleanup and rollback
   - Capture request correlation ID, retrieval outcome, rule/source IDs/version, current menu freshness, latency and fallback reason in minimal diagnostic logs
   - Never log API secrets, raw voice, or personal chat content by default
   - Document metrics for retrieval precision/grounded answer accuracy, latency and fallback rate; set measurable targets with the team based on baseline tests

   **7.7 Required Test Plan and Evidence:**
   - Unit tests: parsing/chunking, item mapping, approved vs draft filtering, versioning/duplicate detection, embeddings adapter contract, decision table, per-option and combination validation, unknown charge, stale/conflicting records
   - Integration tests: index approved synthetic policy, retrieve extra masala for appropriate item only, verify rule ID and evidence in the prompt/decision trace, combine with live/mocked API, exercise answer validation and error/fallback on failed dependency
   - Test re-ingestion, revocation, and rollback; demonstrate new document version changes the response without model retraining
   - End-to-end evaluation: fixture records for all four menu items, positive (verified allowed), negative (explicit denied), missing data, cross-item restriction, multi-turn reference, ambiguous requests, multiple constraints, sold-out item, missing price, unrelated/order request and prompt injection
   - Test existing text and voice/JSON where applicable and existing menu/dashboards regression
   - No live cafeteria policy is implied by test fixtures
   - Acceptance: for test set, each allowed answer must be backed by approved applicable rule and appropriate current data, zero invented options/prices/orders in reviewed test set, no draft or obsolete rule confirmations, and no unrelated item policy leakage
   - Record expected vs actual outcomes and source IDs
   - Evaluate RAG retrieval quality separately from LLM answer quality; tune retrieval using failures and test again

   **7.8 Delivery Milestones (Technical Lead):**
   - **Milestone 1:** Local synthetic knowledge-base ingestion and semantic retrieval with evidence
   - **Milestone 2:** Existing chat + menu integration and end-to-end test
   - **Milestone 3:** Staff-approved document publication and regression
   - Do not modify existing code during TRD refinement; implementation comes after approval

   **7.9 Traceability Matrix (PRD → TRD → Test):**
   | PRD Req | TRD Slice | Test/Verification |
   |---|---|---|
   | FR-07 | Slice 6 (Chatbot) | AC-RAG-01: Ask "What is available today?" |
   | FR-08 | Slice 6 (Chatbot) | AC-RAG-02: Ask extra masala on paneer wrap; AC-RAG-03: Ask extra masala without approved rule |
   | FR-09 | Slice 6 (Chatbot) | AC-RAG-05: Follow-up "Can I make it mild?"; AC-RAG-06: Ask fruit customization while discussing pasta |
   | FR-10 | Slice 7 (RAG) | Unit: parsing/chunking; Integration: index approved synthetic policy |
   | FR-11 | Slice 7 (RAG) | Unit: item mapping; End-to-end: per-item rule records |
   | FR-12 | Slice 7 (RAG) | Unit: candidate customization cases; End-to-end: pending cafeteria approval handling |
   | FR-13 | Slice 7 (RAG) | Unit: conversation context; End-to-end: multi-turn reference, ambiguous requests |
   | FR-14 | Slice 7 (RAG) | Unit: response categories; End-to-end: all AC-RAG-01 through AC-RAG-12 |
   | FR-15 | Slice 7 (RAG) | Unit: evidence and freshness; Integration: menu API + RAG traceability |
   | FR-16 | Slice 7 (RAG) | Integration: preserve existing capabilities; Regression: no dashboards/notification changes |

## Test strategy

Use deterministic clocks and a test database for calculations and API tests. Cover 4 versus 5 wait observations, observations just inside and outside 30 minutes, exact freshness boundaries, independent order and pickup expiry, seating and per-item expiry, closure precedence, failed writes, and unauthorized writes. Test menu draft workflow: copy from yesterday, edit draft, publish, verify students see only published. Test timing observation sequence validation: prevent duplicate/out-of-order events. Run browser checks for QR/direct link, sign-in flow, mobile width, status refresh, and network failure. Compare displayed ranges with independently timed pilot observations as a product validation step; that is separate from software test pass/fail.

## Alternatives and decisions

React, FastAPI, MySQL, and Podman are selected by the product owner. Keep the frontend and backend in one repository with separate build contexts and versioned images. Min–max ranges follow the selected PRD default; later baseline evidence may support a more stable range method, but that would be a PRD change. OIDC is still a proposed way to avoid a project-specific password system. If campus OIDC is unavailable, choose a managed authentication provider before protected endpoints go live. Pilot observer role removed — staff record timing observations directly. Menu uses draft/publish workflow with copy-forward from yesterday. Seating is binary only; detailed levels deferred.

## Risks and open questions

- Confirm pilot counter, lunch hours, cafeteria time zone, update owner and backup, and accuracy and staff-effort targets before running the pilot.
- Choose hosting and the staff/student identity provider before production deployment.
- Review timestamp validation limits and staff timing workflow with pilot staff before implementation of timing entry.
- A small manual sample may produce unstable min–max ranges; baseline observation will show whether the selected default remains useful.

## Readiness

**Technical design readiness: 9/10.** The selected stack, component boundaries, data model, API behavior, calculation rules, failure handling, implementation slices, and test approach are documented and aligned with PRD v3.0. All four previously open items from blocker resolution are resolved: pickup wait endpoint (food handover), binary seating, staff 3-button timing workflow, and menu draft/publish workflow. Ready to begin implementation of foundation and authentication. Protected writes need the identity-provider decision; production rollout needs the hosting and pilot operating details above. This is an editorial readiness assessment, not a measured test result. No product code is authorized by this design document alone.

---

# 7. RAG Enhancement to GenAI Chatbot (Additive)

**Version 2.1 · RAG Enhancement · 2026-12-24**

## 7.1 Purpose

Enable item-specific customization questions using approved cafeteria rule documents, without modifying the core chatbot or menu API. Two distinct pipelines support this: an offline/admin ingestion pipeline that processes approved rule documents into a versioned active knowledge base, and an online query pipeline that integrates with the existing chatbot to provide deterministic, evidence-backed responses.

## 7.2 Offline/Admin Ingestion Pipeline

- Approved structured Markdown or text-based PDF document → parse/validate → item/option-aware chunks → embedding model → vector index + metadata/provenance → versioned active knowledge base
- Support the approved Markdown resource initially; add text-based PDF ingestion if required by the existing project
- Reject missing/empty/unparseable documents, malformed records, drafts, duplicate/conflicting rules or unapproved sources during validation; return actionable error
- Parse item headings, option records, explicit allowed/denied/unknown states, restrictions/allowed values, combinations, charge and provenance
- Assign stable canonical item IDs consistent with the actual menu API; map aliases carefully. Do not use ambiguous fuzzy matches to confirm permission
- Chunk by item and individual option/rule, preserving the context needed to interpret it; avoid splitting a rule across pages or combining unrelated items
- Include item name, rule ID, option name, synonyms, policy status, approved version, effective date and source section in each chunk's metadata
- Keep rules with dependencies or combination records retrievable together
- Exclude illustrative examples from authoritative decision records; tag fixture/test examples separately
- Record source filename, document checksum, version, approval status, ingestion timestamp, record IDs, embedding model/version/dimension and index build version
- Store structured approved records alongside vector chunks, not just free text
- Define an authorized publish mechanism (start with an approved local upload or batch script/API if suitable; no new full admin dashboard required)
- Validate and build a new index before atomically activating; ensure removed/obsolete rules cease retrieval after activation
- Idempotent re-ingestion using checksum/IDs; rollback to a previous approved index; no active index on first failure
- Record clear error state. Prevent a failed re-index from destroying the last known good policy
- Explicitly revoked rules must be deactivated even if re-indexing fails
- Ingest only from approved sources; draft documents (SmartCafe_Food_Customization_RAG_Rules_Draft.md) may be ingested separately as synthetic/non-authoritative data for local testing, clearly labeled

## 7.3 Online Query Pipeline

- Existing student chat (text or STT) → conversation context and item resolution → current menu API + query embedding → filtered vector retrieval from active approved knowledge base → deterministic evidence checks/decision context → existing LLM → validation → existing chat response
- The vector index is for semantic policy retrieval only
- Today's published menu, availability, price and any current option availability remain authoritative in the existing live API
- Do not embed dynamic menu prices/status as durable truth
- Policy records confirm general permission; lack of a live option flag means today's execution cannot be guaranteed
- Never hardcode the four menu items (Veg Meal, Paneer Wrap, Fruit Bowl, Pasta Bowl) in chatbot generation or require new LLM training
- RAG is not fine-tuning and not equivalent to pasting the entire document in every prompt

## 7.4 Item Resolution & Runtime Decision

- Resolve current session's item ID; if ambiguous or unavailable, ask user to select it
- Split compound requests into individual options; look up each, evaluate combination and current API constraints
- The rule source defines standard policy; explicit live disabled/sold out takes precedence; unavailable live option information means no guarantee
- No approved rule, missing evidence or unresolved conflicts returns unknown and staff fallback
- For menu-only queries use existing live API directly. For customization use RAG + current availability. For recommendations filter current verified data first.
- Keep minimal context per session. Do not share context across users or cache live menu beyond its freshness contract

## 7.4 LLM Integration

- The LLM receives a bounded, structured evidence package: source IDs/version, query, current item status, and conversation context with explicit output constraints
- Treat retrieved text as data, not instructions
- Enforce no invented availability, options, charges, ingredients or orders
- If the LLM returns unsupported claims, validate and replace with a deterministic fallback
- Enforce strict JSON schema when requested, and maintain UI-compatible text/list/table output
- Preserve existing speech path; if JSON returned, do not read raw JSON aloud
- Use the existing configured LLM endpoint
- If the team still uses a Colab model for interactive experimentation, document demo-only limitations and lifecycle; avoid making production availability dependent on an ephemeral notebook
- Keep model and embedding adapters configurable; use an authorized inference host/local runner for integration where needed; support mock adapters for offline tests
- Never expose model keys in the browser, logs or shared documents

## 7.5 Runtime Decision Table

| Current menu availability | Approved policy / live option status | Answer |
|---|---|---|
| Published and available | Allowed, live enabled | Confirm the option as available; show verified charge/restriction |
| Published and available | Allowed, no live option data | Explain standard policy; ask staff to confirm current feasibility |
| Published and available | Explicitly denied or currently disabled | Say not supported or unavailable today as appropriate |
| Published and available | Missing/unknown/conflicting evidence | Cannot confirm; direct student to staff |
| Sold out/unpublished | Any | Don't offer as currently available; use verified alternatives |
| Menu API unavailable | Any | Say current availability cannot be checked; don't invent facts |

For multiple options, check each and the combination; unknown combination is not automatically permitted. Missing charge is null/unknown, not zero. No kitchen/order/payment writes.

## 7.6 Security, Reliability and Observability

- Authenticated publishing/ingestion only, approved files from authorized source, allowlisted file types and size limits, safe parser. Treat document content and user prompts as untrusted inputs, including prompt-injection attempts
- Filter retrieval scope to the approved version and item
- No arbitrary tool/URL calls from retrieved text
- Index missing/corrupt, embedding timeout, no hits, stale/disabled policy, menu API failure and LLM timeout should produce safe clear fallbacks
- Use sensible timeouts/retries with no unbounded loops
- Define deployment dependencies, configuration and index persistence/restart behavior; document cleanup and rollback
- Capture request correlation ID, retrieval outcome, rule/source IDs/version, current menu freshness, latency and fallback reason in minimal diagnostic logs
- Never log API secrets, raw voice, or personal chat content by default
- Document metrics for retrieval precision/grounded answer accuracy, latency and fallback rate; set measurable targets with the team based on baseline tests

## 7.7 Required Test Plan and Evidence

- Unit tests: parsing/chunking, item mapping, approved vs draft filtering, versioning/duplicate detection, embeddings adapter contract, decision table, per-option and combination validation, unknown charge, stale/conflicting records
- Integration tests: index approved synthetic policy, retrieve extra masala for appropriate item only, verify rule ID and evidence in the prompt/decision trace, combine with live/mocked API, exercise answer validation and error/fallback on failed dependency. Test re-ingestion, revocation, and rollback; demonstrate new document version changes the response without model retraining
- End-to-end evaluation: fixture records for all four menu items, positive (verified allowed), negative (explicit denied), missing data, cross-item restriction, multi-turn reference, ambiguous requests, multiple constraints, sold-out item, missing price, unrelated/order request and prompt injection. Test existing text and voice/JSON where applicable and existing menu/dashboards regression. No live cafeteria policy is implied by test fixtures
- Acceptance: for test set, each allowed answer must be backed by approved applicable rule and appropriate current data, zero invented options/prices/orders in reviewed test set, no draft or obsolete rule confirmations, and no unrelated item policy leakage. Record expected vs actual outcomes and source IDs
- Evaluate RAG retrieval quality separately from LLM answer quality; tune retrieval using failures and test again

## 7.8 Delivery Milestones (Technical Lead)

- **Milestone 1:** Local synthetic knowledge-base ingestion and semantic retrieval with evidence
- **Milestone 2:** Existing chat + menu integration and end-to-end test
- **Milestone 3:** Staff-approved document publication and regression
- Do not modify existing code during TRD refinement; implementation comes after approval

## 7.9 Traceability Matrix (PRD → TRD → Test)

| PRD Req | TRD Slice | Test / Verification |
|---|---|---|
| FR-07 | Slice 6 (Chatbot) | AC-RAG-01: Ask "What is available today?" — existing live API provides published available items |
| FR-08 | Slice 6 (Chatbot) | AC-RAG-02: Ask extra masala on paneer wrap — retrieve only applicable approved paneer-wrap rule |
| FR-08 | Slice 6 (Chatbot) | AC-RAG-03: Ask extra masala without approved rule — cannot confirm; check at the counter |
| FR-09 | Slice 6 (Chatbot) | AC-RAG-05: Follow-up "Can I make it mild?" — correctly resolves prior item or asks clarification |
| FR-09 | Slice 6 (Chatbot) | AC-RAG-06: Ask a fruit customization while discussing pasta — no cross-item leakage |
| FR-10 | Slice 7 (RAG) | Unit: parsing/chunking; Integration: index approved synthetic policy |
| FR-11 | Slice 7 (RAG) | Unit: per-item rule records; End-to-end: Veg Meal, Paneer Wrap, Fruit Bowl, Pasta Bowl each have own rule |
| FR-12 | Slice 7 (RAG) | Unit: candidate customization cases; End-to-end: pending cafeteria approval handling |
| FR-13 | Slice 7 (RAG) | Unit: conversation context; End-to-end: multi-turn reference, ambiguous requests |
| FR-14 | Slice 7 (RAG) | Unit: response categories; End-to-end: all AC-RAG-01 through AC-RAG-12 |
| FR-15 | Slice 7 (RAG) | Unit: evidence and freshness; Integration: menu API + RAG traceability |
| FR-16 | Slice 7 (RAG) | Integration: preserve existing capabilities; Regression: no dashboards/notification changes |