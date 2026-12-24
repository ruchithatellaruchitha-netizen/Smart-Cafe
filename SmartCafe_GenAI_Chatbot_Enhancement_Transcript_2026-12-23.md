# SmartCafe — Generative AI Chatbot Enhancement
**Discussion date:** 2026-12-23  
**Purpose:** Input to the existing SmartCafe PRD refinement. This is a new feature delta, not a replacement PRD.

## 1. Discussion transcript (cleaned for readability)

**Sudhakar (Product stakeholder):** I want to add a GenAI chatbot to the SmartCafe application. We already enhanced the PRD this morning. If a student asks for the menu, the chatbot should give them the menu.

**Sudhakar:** After the chatbot provides the menu, the student may ask for a customization to an available food item. The chatbot should tell them whether the customization is possible or not and explain the remaining steps.

**Sudhakar:** I want this discussion captured in a transcript and a file so I can use it with the requirements refinement process, followed by TRD and implementation.

**Assistant — interpretation:** Add a student-facing conversational assistant to the existing application. It should answer menu questions, maintain context within a conversation, check whether requested customizations are supported and explain appropriate next steps. It should rely on the cafeteria's published information rather than inventing answers.

**Assistant:** Where will the chatbot get the menu items?

**Sudhakar:** We already created an API. The chatbot should call the existing API and retrieve the menu items.

## 2. Confirmed product scope

- Add a GenAI chatbot to SmartCafe for students.
- When a student requests the menu in natural language, retrieve the currently published menu using the existing cafeteria menu API and return it conversationally.
- Support follow-up questions about customizing a specific available item.
- Explain whether the requested customization is possible and what the student should do next.
- Preserve the existing PRD requirements and approved workflows; this is an additive enhancement.

## 3. Recommended refinements for product review

These are proposed clarifications and acceptance criteria, not previously approved product decisions.

| Requirement | Expected behavior |
|---|---|
| Current menu | Call the existing cafeteria API for today's staff-published menu and current item availability; do not present yesterday's stock or an unpublished draft as current. |
| Conversational context | Understand references such as “Can I get that without onions?” when the item is clear; ask which item when ambiguous. |
| Customization decision | Use confirmed cafeteria-specific rules or staff-provided options. Distinguish supported, unsupported and not confirmed. Never invent customization feasibility, ingredients, prices or stock. |
| Next steps | Offer practical guidance based on the published process, such as requesting the customization at the counter. If staff confirmation is necessary, say so. |
| Unknowns | If the published menu, availability or customization data cannot be confirmed, explain the limitation rather than guessing. |
| Role boundaries | The chatbot is a student-facing information assistant. Do not change staff permissions or the existing read-only Student View preview. |
| Scope control | Ordering, payments, reservations and automatic modifications to staff records are not approved by this discussion. Do not add them without a separate product decision. |

## 4. Example conversations (illustrative sample data only)

**Student:** What is available today?  
**Chatbot:** Today's menu includes vegetable sandwich (available), dosa (available), and fried rice (sold out).

**Student:** Can I have the sandwich without onions?  
**Chatbot:** Yes, if “no onions” is a confirmed supported option. Request it at the cafeteria counter when placing your order.

**Student:** Can I get extra cheese instead?  
**Chatbot:** Extra cheese is not confirmed for this item. Please check with cafeteria staff before ordering.

**Student:** Can I customize the fried rice?  
**Chatbot:** Fried rice is currently marked sold out. You can check the other available items.

The examples do not define actual menus or customization rules.

## 5. Questions for PRD refinement

- Who defines and maintains supported customization options and their availability: cafeteria staff, or a predefined cafeteria policy?
- Does “remaining steps” mean instructions for ordering at the counter, or should a future version support submitting an actual customization request? The latter is not approved yet.
- What should the UI communicate if there is no published menu, a stale status or unavailable chatbot service?

## 6. Handoff instruction for Claude Code / Ensemble

Use this Markdown transcript with the latest existing SmartCafe PRD and run the PRD refinement workflow. Add the student-facing GenAI chatbot as a separate feature and turn the confirmed scope into testable requirements. Review the proposed behavior and resolve genuinely open product decisions, without inventing additional requirements. Preserve all earlier approved requirements, including Busy/Not busy, student notifications, handover-based pickup wait, tap-based staff timings, and the existing read-only Student View.

After the PRD is refined and approved, use OpenDesign to prototype the student chatbot alongside the full existing experience. Review the prototype before aligning the TRD with the Technical Lead. Reuse the existing menu API as the confirmed data source. Leave LLM/model choice, prompts, API integration details, customization data design, storage, security, latency, and testing architecture to the TRD. Do not implement production code as part of PRD refinement.

