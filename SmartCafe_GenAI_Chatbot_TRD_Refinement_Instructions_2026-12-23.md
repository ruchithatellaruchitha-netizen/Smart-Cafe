# SmartCafe — GenAI Chatbot TRD Refinement Instructions
**Date:** 2026-12-23  
**Input:** Latest approved SmartCafe PRD, existing TRD, codebase, and GenAI chatbot enhancement transcript.

## Paste-ready instruction for Ensemble

Refine the existing SmartCafe TRD to support the new student-facing GenAI chatbot.

1. For the POC, deploy the LLM in Google Colab and expose a configurable, authenticated inference endpoint. Do not assume Colab is permanent production hosting.
2. Reuse the existing FastAPI backend and menu API. Retrieve today's published menu and current availability from the existing API. Supply that information to the LLM as context; do not invent menu data.
3. Integrate the student chatbot UI with the FastAPI backend, which communicates with the Colab-hosted LLM. Keep model credentials and endpoint configuration on the server.
4. Support multi-turn conversation so students can ask follow-up questions about specific menu items.
5. No customization API or rules currently exist. Understand the requested customization, explain that it is unconfirmed, and ask the student to confirm at the cafeteria counter. Do not guarantee it or submit orders.
6. Define model selection criteria, inference API contract, prompt/context management, timeout and error handling, access control, logging, and acceptance tests. Account for Colab runtime or endpoint changes.
7. Reuse existing application capabilities and preserve all approved requirements. Review the existing code and approved PRD before proposing changes. Highlight assumptions and unresolved decisions; do not implement code during TRD refinement.

Deliver the updated TRD with an architecture diagram, request/response sequence, integration contracts, deployment approach, and test scenarios.

