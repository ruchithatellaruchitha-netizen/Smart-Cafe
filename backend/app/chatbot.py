"""Deterministic reply logic for the student-facing menu chatbot.

Implements TRD slice 6 (GenAI Chatbot Enhancement) and PRD FR-07 to FR-09.
Replies use only today's published menu items (with server freshness applied)
and an optional confirmed-customization policy. The helper never invents
ingredients, prices, stock, or customization feasibility.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

MENU_KEYWORDS = (
    "menu",
    "available",
    "availability",
    "today",
    "what do you have",
    "what is there",
    "dishes",
    "items",
    "food",
    "lunch",
    "eat",
)

AVAILABILITY_PHRASES = (
    "available",
    "availability",
    "sold out",
    "still have",
    "in stock",
    "what about",
    "is there",
)

CUSTOMIZATION_KEYWORDS = (
    "without",
    "no ",
    "extra",
    "less ",
    "more ",
    "custom",
    "add ",
    "remove",
    "instead",
    "substitute",
    "replace",
    "allergy",
    "allergic",
    "ingredient",
    "option",
    "spicy",
    "onion",
    "cheese",
    "sugar",
    "salt",
    "modify",
)

FOLLOWUP_WORDS = {"that", "it", "this", "those", "them"}

CHANGE_PATTERNS = (
    r"\b(without\s+[a-z0-9 ]+)",
    r"\b(no\s+[a-z0-9 ]+)",
    r"\b(extra\s+[a-z0-9 ]+)",
    r"\b(less\s+[a-z0-9 ]+)",
    r"\b(more\s+[a-z0-9 ]+)",
    r"\b(add\s+[a-z0-9 ]+)",
    r"\b(remove\s+[a-z0-9 ]+)",
    r"\b(substitute\s+[a-z0-9 ]+)",
    r"\b(replace\s+[a-z0-9 ]+)",
    r"\b(instead of\s+[a-z0-9 ]+)",
)

TRAILING_FILLERS = (" please", " for me", " on the side", " on it", " from it", " today")


def _normalise(text: str) -> str:
    lowered = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
    return " ".join(lowered.split())


def _words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _contains_phrase(text: str, phrases) -> bool:
    padded = f" {text} "
    return any(phrase in padded for phrase in phrases)


def match_items(message: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    words = set(_words(message))
    if not words:
        return []
    matched: List[Dict[str, Any]] = []
    for item in items:
        name_words = [w for w in _words(item.get("name", "")) if len(w) >= 2]
        if name_words and all(w in words for w in name_words):
            matched.append(item)
    if matched:
        return matched
    for item in items:
        name_words = [w for w in _words(item.get("name", "")) if len(w) >= 4]
        if any(w in words for w in name_words):
            matched.append(item)
    return matched


def extract_requested_change(message: str) -> Optional[str]:
    text = _normalise(message)
    for pattern in CHANGE_PATTERNS:
        match = re.search(pattern, text)
        if not match:
            continue
        phrase = match.group(1).strip()
        changed = True
        while changed:
            changed = False
            for filler in TRAILING_FILLERS:
                if phrase.endswith(filler):
                    phrase = phrase[: -len(filler)].strip()
                    changed = True
        if phrase:
            return phrase
    return None


def _policy_state(policy: Optional[Dict[str, Any]], item_name: str, option: Optional[str]) -> str:
    if not policy or not option:
        return "not_confirmed"
    item_policy = policy.get(item_name.lower()) or policy.get("*") or {}
    if not isinstance(item_policy, dict):
        return "not_confirmed"
    for key, value in item_policy.items():
        key_norm = _normalise(str(key))
        if key_norm and (key_norm in option or option in key_norm):
            if value in ("supported", "unsupported", "not_confirmed"):
                return value
    return "not_confirmed"


def _join_items(items: List[Dict[str, Any]]) -> str:
    return ", ".join(f"{item['name']} ({item['status']})" for item in items)


def _menu_reply(items: List[Dict[str, Any]]) -> str:
    if not items:
        return (
            "Staff have not published today's menu yet. "
            "Please check back later or ask cafeteria staff."
        )
    reply = f"Today's published menu: {_join_items(items)}."
    if any(item.get("state") != "current" for item in items):
        reply += (
            " Some item statuses are not recently confirmed. "
            "Please check with cafeteria staff before you go."
        )
    return reply


def _other_available(items: List[Dict[str, Any]], exclude_id: Any) -> str:
    alternatives = [
        item for item in items
        if item.get("id") != exclude_id
        and item.get("state") == "current"
        and item.get("status") in ("Available", "Running low")
    ]
    if not alternatives:
        return "No other items are listed as available right now."
    return "You can check these other available items: " + _join_items(alternatives) + "."


def _availability_reply(item: Dict[str, Any], items: List[Dict[str, Any]]) -> str:
    name = item["name"]
    if item.get("state") != "current":
        return (
            f"The availability of {name} is not recently confirmed. "
            "Please check with cafeteria staff before you go."
        )
    status = item.get("status")
    if status == "Sold out":
        return f"{name} is sold out right now. {_other_available(items, item.get('id'))}"
    return f"{name} is currently {str(status).lower()}."


def _customization_reply(
    item: Dict[str, Any],
    items: List[Dict[str, Any]],
    message: str,
    policy: Optional[Dict[str, Any]],
) -> str:
    name = item["name"]
    if item.get("state") != "current":
        return (
            f"The availability of {name} is not recently confirmed, so I cannot confirm "
            "customization options for it. Please check with cafeteria staff."
        )
    if item.get("status") == "Sold out":
        return (
            f"{name} is sold out right now, so customization is not possible today. "
            f"{_other_available(items, item.get('id'))}"
        )

    option = extract_requested_change(message)
    state = _policy_state(policy, name, option)
    label = f"'{option}'" if option else "that customization"
    if state == "supported":
        return (
            f"Yes. {label} is confirmed supported for {name}. "
            "Next step: request it at the cafeteria counter when you place your order. "
            "I cannot place orders or record requests."
        )
    if state == "unsupported":
        return (
            f"No. {label} is not supported for {name}. "
            "Please ask cafeteria staff about other options."
        )
    return (
        f"I do not have confirmed information about {label} for {name}. "
        "Please ask cafeteria staff at the counter before you order. "
        "I cannot place orders or record requests."
    )


def _help_reply() -> str:
    return (
        "Ask me what is available today, or ask about customizing an item on today's "
        "published menu. I cannot place orders or answer for other days."
    )


def build_chat_reply(
    message: str,
    menu: Optional[Dict[str, Any]],
    context: Optional[Dict[str, Any]] = None,
    policy: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Return (reply_text, updated_context) for one student message.

    ``menu`` is the computed menu object from ``compute_menu_item_status`` and
    ``_menu_json``: ``{"state": ..., "items": [...]}``.
    """
    context = dict(context or {})
    items = list((menu or {}).get("items") or [])
    text = _normalise(message)
    words = set(_words(message))

    matched = match_items(message, items)
    target = matched[0] if len(matched) == 1 else None

    if not items:
        return (
            "Staff have not published today's menu yet. "
            "Please check back later or ask cafeteria staff."
        ), {}

    is_customization = any(kw in f" {text} " for kw in CUSTOMIZATION_KEYWORDS)
    is_menu = _contains_phrase(text, MENU_KEYWORDS)
    is_available_question = _contains_phrase(text, AVAILABILITY_PHRASES)

    if is_customization:
        resolved = target
        if resolved is None and len(matched) > 1:
            context.pop("focusedItemId", None)
            return (
                f"Which item are you referring to? Today's published items are: {_join_items(items)}.",
                context,
            )
        if resolved is None and (words & FOLLOWUP_WORDS):
            focused_id = context.get("focusedItemId")
            resolved = next((i for i in items if i.get("id") == focused_id), None)
        if resolved is None and len(items) == 1:
            resolved = items[0]
        if resolved is None:
            return (
                f"Which item are you referring to? Today's published items are: {_join_items(items)}.",
                context,
            )
        context["focusedItemId"] = resolved.get("id")
        return _customization_reply(resolved, items, message, policy), context

    if target is not None and (is_available_question or is_menu):
        context["focusedItemId"] = target.get("id")
        return _availability_reply(target, items), context

    if is_menu:
        if len(matched) == 1:
            context["focusedItemId"] = matched[0].get("id")
        elif len(matched) > 1:
            context.pop("focusedItemId", None)
        return _menu_reply(items), context

    if target is not None:
        context["focusedItemId"] = target.get("id")
        return _availability_reply(target, items), context

    if len(matched) > 1:
        context.pop("focusedItemId", None)
        return (
            f"Which item are you referring to? Today's published items are: {_join_items(items)}.",
            context,
        )

    return _help_reply(), context
