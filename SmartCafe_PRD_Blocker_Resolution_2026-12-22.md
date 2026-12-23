## SmartCafe PRD Refinement — Blocker Resolution Transcript
**Date:** 22 December 2026

### Blocker 1: Pickup wait endpoint
**Bro:** Should the pickup wait end when staff calls the order number or when the student physically receives the food? My initial recommendation was the callout.

**Sudhakar:** When the student receives the food, the pickup wait will end.

**Final decision:** Pickup wait = actual food handover time − order acceptance time. Staff records the handover; the callout does not end the wait.

### Blocker 2: Crowd-level reporting
**Bro:** Should the cafeteria report Busy/Not busy, or use three detailed seating levels (Available/Limited/Full)? My initial suggestion was three levels.

**Sudhakar:** Busy or Not busy is the main thing. Seating is the next level.

**Final decision:** Staff reports **Busy / Not busy**. Detailed seating availability is deferred to a later enhancement.

### Blocker 3: Staff timing workflow and validation
**Bro:** Should staff manually enter times or tap buttons as events occur? I recommend timestamp buttons so the system automatically captures the times.

**Sudhakar:** Maximum don't type anything. Just go with the flow.

**Final decision:** For each timing observation, staff taps:
1. Joined Queue
2. Order Accepted
3. Food Received

The system automatically records timestamps, prevents duplicate or out-of-order events, and calculates order wait and pickup wait separately. No manual typing of timestamps is required.

### Blocker 4: TRD alignment
**Sudhakar:** TRD alignment comes after finalizing the three PRD decisions, correct?

**Bro:** Correct. Finalize the PRD first, then coordinate the TRD alignment with the Technical Lead.

**Final decision:** TRD alignment is a follow-up action, not an unresolved product requirement.

**Outcome:** All three product decisions are resolved. Incorporate them into the refined PRD, then coordinate TRD alignment. No code changes were requested.

*This is a cleaned transcript of today's blocker discussion, with the final decisions separated for PRD refinement.*
