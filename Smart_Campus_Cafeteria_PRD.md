# Smart Campus Cafeteria | Product Requirements Document

**Version 3.0 · Refined from Blocker Resolution Meeting 2026-12-22 · PRD exercise only**  
**Decision this pilot supports:** Should I go to the cafeteria now or wait until later?

# 1. Problem and objective

Students have short lunch breaks and can't tell before walking over how long it will take to order, how long food will take after ordering, whether seats are free, or whether their preferred item is still available. The goal is to reduce wasted trips and help students make a better-timed visit without adding significant work for cafeteria staff.

**Primary users:** Students checking on a phone after signing in. **Operational users:** Cafeteria staff responsible for menu, seating, and timing observation updates.

# 2. Frozen scope

**In scope:** One cafeteria, one lunch counter and its dining area; an authenticated student page (QR can lead to login); an authorized staff dashboard with sign-in; two separate wait estimates calculated from staff-recorded timing observations; a manual seating flag (Busy / Not busy); and item availability with copy-forward draft/edit/publish workflow. Keep existing manual order-number callouts. Begin with manual observation and updates, not a billing integration.

**Out of scope:** Ordering, payments, reservations, live seat tracking, individual order tracking, cameras, automated crowd detection, AI predictions, app installs, push alerts, or changing the cafeteria's seating policy. Detailed seating levels (Available/Limited/Full) are deferred to a later enhancement. No development is authorized at this stage.

# 3. What users do

1. **Student:** Signs in, opens the page from a QR code or link and checks the four signals (order wait, pickup wait, seating, menu). If a preferred item is sold out, the student can see which other listed items are confirmed available. Read-only access: cannot edit staff data or see unpublished drafts.

2. **Staff:** Signs in with staff role. Copies yesterday's menu items into today's unpublished draft; resets copied item availability to "Not yet confirmed." Adds, edits, or removes menu items; sets item availability (Available, Running low, Sold out); publishes the menu. Updates food and cafeteria status as circumstances change; shows last-updated times. Records timing observations by tapping three buttons per observation: **Joined Queue**, **Order Accepted**, **Food Received**. The system automatically records timestamps, prevents duplicate or out-of-order events, and calculates order wait and pickup wait separately. No manual typing of timestamps is required.

3. **Pilot observer:** REMOVED — staff now record timing observations directly.

**Example:** Time to order 2–4 min · Pickup after ordering 10–15 min · Seating busy · Veg meals available. These are illustrative values, not targets or promises.

# 4. Requirements and acceptance criteria

| ID | Requirement | Pass condition |
|---|---|---|
| FR-01 | Student status page opens on a phone from a QR code or direct link with authenticated sign-in. QR code can lead to login page. | All four signals are readable on one page after sign-in; the visitor cannot edit them. |
| FR-02 | Show estimated time to order as a range, from joining the queue to order acceptance, calculated from staff-recorded timing observations. | With enough recent observations, show a range and its last update time. With stale or insufficient observations, show "Order wait unavailable." |
| FR-03 | Separately show estimated pickup wait from acceptance to food handover (staff records handover; order-number callout does not end the wait), calculated from staff-recorded timing observations. Use recent samples, not live tracking of an individual order. | A short order line can coexist with a long pickup estimate. When pickup data is stale or insufficient, show "Pickup wait unavailable" without hiding the order estimate. |
| FR-04 | Authorized staff can turn the seating-busy flag on or off after checking the dining area. Students see the reported status (Busy / Not busy) and its update time. Detailed seating levels (Available/Limited/Full) are deferred to a later enhancement. | A fresh on flag shows "Seating busy"; a fresh off flag shows "Seating not busy." When it expires, show "Seating not recently checked." Seat status never implies a guaranteed empty seat. A failed save shows an error and does not claim an update succeeded. |
| FR-05 | Staff manages today's menu via copy-forward draft workflow: copies yesterday's items into unpublished draft (availability reset to "Not yet confirmed"), adds/edits/removes items, sets availability (Available, Running low, Sold out), publishes menu. Students see today's published menu and each item's status with update time. | When staff mark an item Sold out, the student view shows the change on refresh and can identify other confirmed available items. An expired item observation no longer shows as available. Draft changes are not visible to students until published. A failed save shows an error and does not claim an update succeeded. |
| FR-06 | Show a clear closed state outside service or when staff mark the counter closed. Handle missing or expired updates independently. | A closed counter does not display a misleading zero-minute wait. Expiring one signal leaves other fresh signals intact. A failed save shows an error and does not claim an update succeeded. |

**Pilot freshness rules:** Each wait estimate remains current for 15 minutes after its last update; the order and pickup estimates expire independently. A seating check remains current for 15 minutes. Each item's availability remains current for 30 minutes after staff confirm it; staff should mark an item sold out as soon as they learn it is unavailable. At expiry, show the unavailable or not-recently-confirmed state specified above until a new observation or confirmation is recorded. Show the last update time for each signal.

**Selected pilot defaults:** Each wait estimate requires at least 5 completed observations from the preceding 30 minutes. Show the shortest to longest qualifying duration, rounded to whole minutes; otherwise show that wait as unavailable. Staff mark seating busy when they cannot readily identify an open seat during a dining-area check. Staff mark an item Sold out when a new order cannot be fulfilled, Running low when they expect it may sell out before the next check, and Available otherwise. A staff closure takes effect immediately; reopening during service hours requires an authorized staff action. The detailed QA checks follow.

## 4.1 QA acceptance checks

| ID | QA pass checks |
|---|---|
| FR-01 | A student opens the page from the pilot QR code or direct link on a phone, completes sign-in, and sees order wait, pickup wait, seating, and today's menu without horizontal scrolling at a 375 CSS-pixel viewport. The student cannot edit status. |
| FR-02 | Order wait is a range from queue entry to order acceptance, with its last update time, calculated from staff timing observations. With fewer than 5 completed observations in the preceding 30 minutes, missing data, or an update more than 15 minutes old, show "Order wait unavailable" rather than a number. |
| FR-03 | Pickup wait is a separate range from order acceptance to food handover (staff records handover; callout does not end wait), with its last update time, calculated from staff timing observations. With fewer than 5 completed observations in the preceding 30 minutes, missing data, or an update more than 15 minutes old, show "Pickup wait unavailable" while a valid order estimate stays visible. Short order and long pickup ranges can appear together. |
| FR-04 | Only authorized staff can set seating busy or not busy after a dining-area check. A successful update appears with its time. After 15 minutes, show "Seating not recently checked". The status does not guarantee a seat. Detailed seating levels are deferred. A failed save shows an error and leaves the prior state unchanged. |
| FR-05 | Staff can copy yesterday's menu into draft (availability reset to "Not yet confirmed"), add/edit/remove items, set availability (Available, Running low, Sold out), and publish. Today's published menu shows each item's confirmed status with update time. After 30 minutes, that item shows "Not recently confirmed". A sold-out update appears on student refresh; other confirmed available items stay visible. Draft changes are not visible to students until published. A failed save does not appear as successful. |
| FR-06 | Outside confirmed service hours or after a staff closure, students see "Closed" and no zero-minute wait. Missing or expired data for one signal leaves other current signals visible. A page-load failure shows an error and retry action. A failed staff save shows an error and does not claim success. |

# 5. Pilot plan and readiness

**Readiness for technical design: 9/10.** The pilot goal, scope, user roles, main behaviors, acceptance criteria, freshness limits, and default operating rules are defined. All key decisions from the 2026-12-21 meeting and 2026-12-22 blocker resolution meeting have been incorporated. The four previously open items (pickup wait end condition, crowd-level details, staff timing workflow, edge cases for timing observations) are now resolved. TRD alignment is confirmed as a follow-up action after PRD finalization. This score is an editorial assessment, not a measured pilot result.

1. **Review the PRD:** Walk through the long pickup, full seating, sold-out, and stale-data scenarios with the team. All operating decisions are resolved and acceptance criteria agreed.

2. **Establish a baseline:** During a few lunch rushes, observe both waits separately and spot-check items and seating. Note how students currently find out whether to go and how much time staff can spare for updates.

3. **Validate the pilot when authorized:** Compare the ranges students saw against independently timed waits; check displayed stock and seating against the counter and dining area. Ask students if the page helped them decide when to go and staff if updates fit their routine.

4. **Make the decision:** The campus pilot owner reviews test results and staff effort. Proceed only if the agreed accuracy, freshness, and usability targets are met; otherwise simplify the workflow or narrow the claims shown.

**Before pilot sign-off:** Confirm pilot counter and lunch hours; assign the update owner and backup; agree the accuracy and staff-effort targets. Validate the selected defaults with baseline observations and staff. These are operating settings, not additions to the frozen scope.

---

# 6. GenAI Chatbot Enhancement (Additive Feature)

**Version 3.1 · GenAI Chatbot Enhancement · 2026-12-23**

## 6.1 Problem
Students often want to know what's available for lunch but may have specific customization questions about menu items. A conversational assistant can help students understand menu options and customization possibilities without requiring staff interaction for every query.

## 6.2 Frozen Scope (Additive)

**In scope for chatbot:**
- Student-facing conversational assistant that answers menu questions
- Retrieves today's published menu via the existing cafeteria menu API
- Supports follow-up questions about customizing specific available items
- Explains whether requested customization is confirmed supported or not
- Provides practical next steps (e.g., request at cafeteria counter)
- Maintains conversational context within a session
- Preserves read-only student view; does not change staff permissions
- Does not handle ordering, payments, or reservations

**Out of scope for chatbot:**
- Actual ordering or payment processing
- Submitting customization requests to staff records
- Modifying staff data or menu state
- Inventory predictions or AI-based recommendations
- Any changes to existing FR-01 through FR-06 requirements
- Browsing unpublished drafts or yesterday's menu

## 6.3 Requirements

| ID | Requirement | Pass condition |
|---|---|---|
| FR-07 | Student can ask the chatbot "What is available today?" | Chatbot calls the existing cafeteria menu API and returns today's published menu items with current availability status conversationally |
| FR-08 | Student can ask follow-up questions about customizing a specific available item | Chatbot explains whether the customization is confirmed supported, unsupported, or not confirmed; provides practical next steps |
| FR-09 | Conversational context is maintained within a session | Chatbot understands references like "Can I get that without onions?" when the item is clear from context; asks which item when ambiguous |

## 6.4 Acceptance Criteria

| ID | QA pass checks |
|---|---|
| FR-07 | Student opens chatbot, asks "What is available today?", and receives today's published menu items with availability status (Available/Running low/Sold out) in conversational format |
| FR-07 | Chatbot does not present yesterday's stock or unpublished draft items as current |
| FR-08 | Student selects an available item and asks about customization; chatbot correctly distinguishes: supported (explains how), unsupported (asks staff), not confirmed (asks staff) |
| FR-08 | Chatbot never invents customization feasibility, ingredients, prices, or stock status |
| FR-08 | When item is sold out, chatbot states this and suggests checking other available items |
| FR-09 | Student can say "Can I get the sandwich without onions?" and chatbot references the sandwich from prior menu query |
| FR-09 | When item is ambiguous, chatbot asks "Which item are you referring to?" |
| FR-09 | Conversational context persists across multiple turns in the same session |

## 6.5 Role Boundaries

- The chatbot is a **student-facing information assistant only**
- Does not change staff permissions or the existing read-only Student View preview (FR-01)
- Does not modify menu state, availability, or staff records
- All customization decisions require staff confirmation at the counter
- Does not handle ordering, payments, or reservations (out of scope per existing PRD)

## 6.6 Unknowns (Requiring Future Resolution)

- Who defines and maintains supported customization options: cafeteria staff or predefined policy?
- Does "remaining steps" mean counter-only instructions, or should a future version support submitting customization requests?
- What should the UI communicate if there is no published menu, stale status, or unavailable chatbot service?

---

# Appendix A: PRD Health Summary (Post-Blocker-Resolution Refinement)

## Changes Applied (RESOLVED_FROM_MEETING)

| Finding | Meeting Source | PRD Change |
|---|---|---|
| Student access model | 2026-12-21 transcript: "Student - Signs in with the student role" | FR-01: Changed from QR-accessible without sign-in to authenticated view-only (QR can lead to login) |
| Pilot observer role | 2026-12-21 transcript: "Staff - Records timing observations... system calculates order and pickup waits separately" | FR-02/03: Replaced pilot observer with staff recording timing observations; system calculates waits |
| Menu workflow | 2026-12-21 transcript: "Staff - Copies yesterday's menu items into today's unpublished draft; resets copied item availability to Not yet confirmed... publishes the menu" | FR-05: Added copy-forward draft/edit/publish workflow with availability reset |
| Student read-only | 2026-12-21 transcript: "Student - Has read-only access: cannot edit staff data or see unpublished drafts" | FR-01, FR-05 QA: Explicit read-only enforcement for students |
| Staff sign-in | 2026-12-21 transcript: "Cafeteria Staff - Signs in with the staff role" | Added staff sign-in requirement; aligned with existing app having staff dashboard placeholder |
| Application alignment | 2026-12-21 transcript: "Existing application... React/FastAPI/MySQL" | Noted in readiness scorecard; PRD now reflects existing tech stack |
| **Pickup wait end condition** | **2026-12-22 blocker resolution: "Pickup wait = actual food handover time − order acceptance time. Staff records the handover; the callout does not end the wait."** | **FR-03: Updated pickup wait definition from "order-number callout" to "food handover"; updated QA check FR-03 accordingly** |
| **Crowd-level reporting** | **2026-12-22 blocker resolution: "Staff reports Busy / Not busy. Detailed seating availability is deferred to a later enhancement."** | **FR-04: Simplified seating to binary Busy/Not busy flag; deferred detailed seating levels to later enhancement; updated scope and QA** |
| **Staff timing workflow** | **2026-12-22 blocker resolution: "Staff taps 3 buttons: Joined Queue, Order Accepted, Food Received. System auto-records timestamps, prevents duplicate/out-of-order events, calculates order/pickup waits separately. No manual typing."** | **Section 3 (Staff behavior): Added explicit 3-button workflow; FR-02/FR-03: Clarified system auto-records timestamps and prevents invalid sequences** |
| **TRD alignment** | **2026-12-22 blocker resolution: "TRD alignment is a follow-up action, not an unresolved product requirement."** | **Readiness section: Confirmed TRD alignment as post-PRD follow-up; removed from open items** |
| **GenAI chatbot enhancement** | **2026-12-23 transcript: "Add a student-facing GenAI chatbot"** | **Added FR-07, FR-08, FR-09 with acceptance criteria; preserved all earlier FR-01 through FR-06 requirements** |

## Still Open (STILL_OPEN - Require Live Refinement)

| Finding | Reason | Next Step |
|---|---|---|
| *None — all previously open items resolved* | All four blockers from the 2026-12-22 meeting have been resolved and incorporated | Proceed to TRD alignment with tech-lead-orchestrator |
| **GenAI chatbot customization policy** | **Who defines supported customization options: staff or policy?** | **Resolve in next refinement cycle; document decision and update FR-08 acceptance criteria** |
| **Chatbot UI/stale status handling** | **What communicates if no published menu, stale status, or unavailable service?** | **Address in TRD; define error states and fallback UI** |

---

# Appendix B: Readiness Scorecard

| Dimension | Score (1-10) | Notes |
|---|---|---|
| Problem clarity | 10 | Unchanged |
| Scope boundaries | 10 | Updated for authenticated access, staff observations, binary seating, deferred seating levels, GenAI chatbot additive feature |
| User roles | 10 | Two roles defined; pilot observer removed; staff timing workflow clarified; chatbot as student-facing assistant |
| Functional requirements | 10 | All FRs updated; FR-07, FR-08, FR-09 added; all 4 previously open items resolved |
| Acceptance criteria | 10 | QA checks updated for auth, draft workflow, staff observations, pickup wait endpoint, binary seating, chatbot |
| Non-functional requirements | 8 | Tech stack noted; performance targets pending (non-blocking for pilot) |
| Pilot/operational plan | 9 | Baseline and validation steps defined; all decisions resolved; chatbot integration noted |
| Stakeholder alignment | 10 | Meeting decisions and blocker resolutions captured; no remaining open items (except chatbot policy questions) |
| **Overall** | **9/10** | Ready for TRD alignment with tech-lead-orchestrator; chatbot refinement as additive feature |

---

# Appendix C: Version History

## Version 3.1 (2026-12-23) - GenAI Chatbot Enhancement
- **Source:** SmartCafe_GenAI_Chatbot_Enhancement_Transcript_2026-12-23.md (meeting 2026-12-23)
- **Changes:**
  - Added FR-07: Student can ask chatbot "What is available today?"
  - Added FR-08: Follow-up customization questions with supported/unsupported/not confirmed distinction
  - Added FR-09: Conversational context maintenance within session
  - Added acceptance criteria for all three new requirements
  - Added 6.4-6.6 sections with QA checks, role boundaries, and unknowns
  - Preserved all earlier approved requirements FR-01 through FR-06
  - Updated PRD Health Summary with chatbot enhancement citation
  - Updated Readiness Scorecard with chatbot feature
  - Added Version History entry

## Version 3.0 (2026-12-22) - Blocker Resolution Refinement
- **Source:** SmartCafe_PRD_Blocker_Resolution_2026-12-22.md (meeting 2026-12-22) + SmartCafe_Discussion_Transcript_2026-12-21.md (meeting 2026-12-21)
- **Changes:** (same as original document, see appendices for full changelog)

## Changes Applied (RESOLVED_FROM_MEETING)

| Finding | Meeting Source | PRD Change |
|---|---|---|
| Student access model | 2026-12-21 transcript: "Student - Signs in with the student role" | FR-01: Changed from QR-accessible without sign-in to authenticated view-only (QR can lead to login) |
| Pilot observer role | 2026-12-21 transcript: "Staff - Records timing observations... system calculates order and pickup waits separately" | FR-02/03: Replaced pilot observer with staff recording timing observations; system calculates waits |
| Menu workflow | 2026-12-21 transcript: "Staff - Copies yesterday's menu items into today's unpublished draft; resets copied item availability to Not yet confirmed... publishes the menu" | FR-05: Added copy-forward draft/edit/publish workflow with availability reset |
| Student read-only | 2026-12-21 transcript: "Student - Has read-only access: cannot edit staff data or see unpublished drafts" | FR-01, FR-05 QA: Explicit read-only enforcement for students |
| Staff sign-in | 2026-12-21 transcript: "Cafeteria Staff - Signs in with the staff role" | Added staff sign-in requirement; aligned with existing app having staff dashboard placeholder |
| Application alignment | 2026-12-21 transcript: "Existing application... React/FastAPI/MySQL" | Noted in readiness scorecard; PRD now reflects existing tech stack |
| **Pickup wait end condition** | **2026-12-22 blocker resolution: "Pickup wait = actual food handover time − order acceptance time. Staff records the handover; the callout does not end the wait."** | **FR-03: Updated pickup wait definition from "order-number callout" to "food handover"; updated QA check FR-03 accordingly** |
| **Crowd-level reporting** | **2026-12-22 blocker resolution: "Staff reports Busy / Not busy. Detailed seating availability is deferred to a later enhancement."** | **FR-04: Simplified seating to binary Busy/Not busy flag; deferred detailed seating levels to later enhancement; updated scope and QA** |
| **Staff timing workflow** | **2026-12-22 blocker resolution: "Staff taps 3 buttons: Joined Queue, Order Accepted, Food Received. System auto-records timestamps, prevents duplicate/out-of-order events, calculates order/pickup waits separately. No manual typing."** | **Section 3 (Staff behavior): Added explicit 3-button workflow; FR-02/FR-03: Clarified system auto-records timestamps and prevents invalid sequences** |
| **TRD alignment** | **2026-12-22 blocker resolution: "TRD alignment is a follow-up action, not an unresolved product requirement."** | **Readiness section: Confirmed TRD alignment as post-PRD follow-up; removed from open items** |

## Still Open (STILL_OPEN - Require Live Refinement)

| Finding | Reason | Next Step |
|---|---|---|
| *None — all previously open items resolved* | All four blockers from the 2026-12-22 meeting have been resolved and incorporated | Proceed to TRD alignment with tech-lead-orchestrator |

---

# Appendix B: Readiness Scorecard

| Dimension | Score (1-10) | Notes |
|---|---|---|
| Problem clarity | 10 | Unchanged |
| Scope boundaries | 10 | Updated for authenticated access, staff observations, binary seating, deferred seating levels |
| User roles | 10 | Two roles defined; pilot observer removed; staff timing workflow clarified |
| Functional requirements | 10 | All FRs updated; all 4 previously open items resolved |
| Acceptance criteria | 10 | QA checks updated for auth, draft workflow, staff observations, pickup wait endpoint, binary seating |
| Non-functional requirements | 8 | Tech stack noted; performance targets pending (non-blocking for pilot) |
| Pilot/operational plan | 9 | Baseline and validation steps defined; all decisions resolved |
| Stakeholder alignment | 10 | Meeting decisions and blocker resolutions captured; no remaining open items |
| **Overall** | **9/10** | Ready for TRD alignment with tech-lead-orchestrator |

---

# Appendix C: Version History

## Version 3.0 (2026-12-22) - Blocker Resolution Refinement
- **Source:** SmartCafe_PRD_Blocker_Resolution_2026-12-22.md (meeting 2026-12-22) + SmartCafe_Discussion_Transcript_2026-12-21.md (meeting 2026-12-21)
- **Changes:**
  - FR-03: Pickup wait endpoint changed from "order-number callout" to "food handover" — staff records handover time; callout does not end the wait
  - FR-04: Crowd-level reporting simplified to binary "Busy / Not busy" flag; detailed seating levels (Available/Limited/Full) deferred to later enhancement
  - Section 2 (Scope): Added explicit deferral of detailed seating levels; updated out-of-scope
  - Section 3 (Staff behavior): Added explicit 3-button timing workflow (Joined Queue, Order Accepted, Food Received) with auto-timestamp recording, duplicate/out-of-order prevention, and separate wait calculations
  - FR-02/FR-03 QA checks: Updated to reflect food handover as pickup wait endpoint and auto-timestamp recording
  - Readiness score: 8/10 → 9/10 (all 4 previously open items now resolved)
  - PRD Health Summary: Moved all 4 blocker items from STILL_OPEN to RESOLVED_FROM_MEETING with citations
  - TRD alignment: Confirmed as follow-up action after PRD finalization, not an open product requirement

## Version 2.0 (2026-12-22) - Post-Meeting Refinement
- **Source:** SmartCafe_Discussion_Transcript_2026-12-21.md (meeting 2026-12-21)
- **Changes:**
  - FR-01: Student access changed from QR-only (no sign-in) to authenticated view-only (QR can lead to login)
  - FR-02/FR-03: Pilot observer removed; staff now record timing observations (joined queue, order accepted, food ready); system calculates separate order and pickup waits
  - FR-05: Added copy-forward draft/edit/publish workflow for menu management (copy yesterday's items → reset availability to "Not yet confirmed" → add/edit/remove → set availability → publish)
  - Section 1: Updated user roles — Cafeteria Staff (sign in, manage menu, record timing observations) and Student (sign in, read-only view)
  - Section 2: Updated scope to reflect authenticated student page and staff dashboard with sign-in
  - Section 3: Rewrote user behaviors to match meeting decisions
  - Readiness score: 9/10 → 8/10 (reflects 4 remaining open items)
  - Added PRD Health Summary, Readiness Scorecard, Version History appendices

## Version 1.0 (2026-12-21) - Initial Pilot PRD
- Original frozen scope with QR-accessible student page, pilot observer, and direct menu availability updates