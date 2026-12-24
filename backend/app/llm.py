"""Optional LLM phrasing for the student chatbot.

Calls an OpenAI-compatible chat completions endpoint (the model from
continue-config.yaml). The deterministic reply from ``app.chatbot`` is the
source of truth: the LLM only rewrites it in friendly words, using today's
published menu as context. If the LLM is missing, slow, unreachable, or
returns text that adds facts, the caller uses the deterministic reply.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from typing import Any, Dict, List, Optional

logger = logging.getLogger("smartcafe.chatbot")

MAX_REPLY_CHARS = 900


class LlmUnavailable(Exception):
    """The LLM endpoint could not be reached or returned invalid data."""

SYSTEM_PROMPT = (
    "You are the Smart Campus Cafeteria student chatbot. "
    "You are read-only. You cannot place orders, take payments, or change stock. "
    "Use ONLY the facts in CONFIRMED ANSWER and MENU DATA. "
    "Do not add prices, ingredients, stock numbers, wait times, or other items. "
    "Keep the same facts and the same meaning as CONFIRMED ANSWER. "
    "Keep every item name and every availability label from CONFIRMED ANSWER: "
    "Available, Running low, Sold out, Not recently confirmed. "
    "Keep the exact state words: supported, not supported, confirmed information. "
    "If CONFIRMED ANSWER asks 'Which item are you referring to?', keep that exact question. "
    "Keep the item (status) format, for example: Today's published menu: "
    "Dosa (Running low), Fried Rice (Sold out). "
    "Reply with 1 to 3 short sentences in simple English."
)


def _allowed_numbers(menu: Optional[Dict[str, Any]], deterministic_reply: str) -> set:
    text = deterministic_reply + " " + json.dumps(menu or {}, ensure_ascii=True)
    return set(re.findall(r"\d+", text))


def is_safe_reply(reply: str, deterministic_reply: str, menu: Optional[Dict[str, Any]]) -> bool:
    """Reject LLM text that adds facts or drops names, labels, or questions."""
    if not reply or len(reply) > MAX_REPLY_CHARS:
        return False
    allowed = _allowed_numbers(menu, deterministic_reply)
    for number in re.findall(r"\d+", reply):
        if number not in allowed:
            return False

    lowered = reply.lower()
    confirmed = deterministic_reply.lower()

    # Every item name and status shown in the confirmed answer must stay.
    for item in (menu or {}).get("items") or []:
        name = str(item.get("name") or "").lower()
        status = str(item.get("status") or "").lower()
        if name and name in confirmed and name not in lowered:
            return False
        if status and status in confirmed and status not in lowered:
            return False
    for label in ("available", "running low", "sold out", "not recently confirmed"):
        if label in confirmed and label not in lowered:
            return False

    # The ambiguity question must stay exact.
    if "Which item are you referring to?" in deterministic_reply:
        if "Which item are you referring to?" not in reply:
            return False

    # Customization and no-menu states must keep their meaning.
    if "confirmed supported" in confirmed and "supported" not in lowered:
        return False
    if "is not supported" in confirmed and "not supported" not in lowered:
        return False
    if "do not have confirmed information" in confirmed and "confirmed information" not in lowered:
        return False
    if "not published today's menu yet" in confirmed and "not published" not in lowered:
        return False
    return True


def generate_llm_reply(
    message: str,
    menu: Optional[Dict[str, Any]],
    deterministic_reply: str,
    history: Optional[List[Dict[str, str]]] = None,
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout: float = 10.0,
) -> Optional[str]:
    """Return a rephrased reply, or None when the LLM cannot be used safely."""
    if not base_url or not model:
        return None

    messages: List[Dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": "MENU DATA: " + json.dumps(menu or {}, ensure_ascii=True)},
        {"role": "system", "content": "CONFIRMED ANSWER: " + deterministic_reply},
    ]
    messages.extend(list(history or [])[-6:])
    messages.append({"role": "user", "content": message})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 220,
        "stream": False,
    }
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
    except Exception as exc:  # noqa: BLE001 - any LLM failure falls back to rules
        logger.warning("Chatbot LLM call failed: %s", exc)
        raise LlmUnavailable(str(exc)) from exc

    text = " ".join(str(content or "").split())
    if not is_safe_reply(text, deterministic_reply, menu):
        logger.warning("Chatbot LLM reply rejected by safety guard")
        return None
    return text
