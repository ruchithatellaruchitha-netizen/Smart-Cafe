from datetime import datetime, timedelta

import pytest

from app import main as main_module
from app.chatbot import build_chat_reply, extract_requested_change
from app.llm import is_safe_reply
from app.models import CounterConfig, MenuItemDraft, MenuItemPublished

from .conftest import login, staff_headers


@pytest.fixture(autouse=True)
def rule_mode(monkeypatch):
    """Run chatbot API tests in rule mode and clear in-memory state."""
    monkeypatch.setattr(main_module, "CHATBOT_LLM_BASE_URL", "")
    main_module._CHAT_SESSIONS.clear()
    main_module._LLM_RETRY_AFTER["until"] = 0.0


def _counter(db_factory):
    db = db_factory()
    counter = CounterConfig(
        cafeteria_timezone="Asia/Kolkata",
        weekly_service_hours=None,
        effective_date=datetime(2026, 12, 22),
        is_active=True,
    )
    db.add(counter)
    db.commit()
    db.refresh(counter)
    counter_id = counter.id
    db.close()
    return counter_id


def _publish(db_factory, counter_id, items, service_date=datetime(2026, 12, 22).date()):
    """items: list of (name, status, confirmed_at)."""
    db = db_factory()
    for name, status, confirmed_at in items:
        db.add(
            MenuItemPublished(
                counter_id=counter_id,
                service_date=service_date,
                name=name,
                status=status,
                confirmed_at=confirmed_at,
                actor_id="staff",
            )
        )
    db.commit()
    db.close()


def _menu_dict(items, state="current"):
    return {"state": state, "items": items}


def _item(name, status="Available", item_id=1, state="current"):
    return {"id": item_id, "name": name, "status": status, "state": state, "confirmedAt": None}


# ── Pure reply logic ─────────────────────────────────────────────────


def test_extract_requested_change_from_natural_sentence():
    assert extract_requested_change("Can I get that without onions?") == "without onions"
    assert extract_requested_change("Extra cheese please") == "extra cheese"
    assert extract_requested_change("What is available today?") is None


def test_customization_defaults_to_not_confirmed():
    menu = _menu_dict([_item("Veg Sandwich")])
    reply, context = build_chat_reply("Can I get the veg sandwich without onions?", menu)
    assert "do not have confirmed information" in reply
    assert "without onions" in reply
    assert "ask cafeteria staff" in reply.lower()
    assert context["focusedItemId"] == 1


def test_customization_supported_and_unsupported_from_policy():
    menu = _menu_dict([_item("Dosa")])
    policy = {"dosa": {"without onions": "supported", "extra cheese": "unsupported"}}

    supported, _ = build_chat_reply("Can I get the dosa without onions?", menu, policy=policy)
    assert "confirmed supported" in supported
    assert "request it at the cafeteria counter" in supported

    unsupported, _ = build_chat_reply("Can I get extra cheese on the dosa?", menu, policy=policy)
    assert "is not supported" in unsupported
    assert "ask cafeteria staff" in unsupported.lower()

    unknown, _ = build_chat_reply("Can I get the dosa with less salt?", menu, policy=policy)
    assert "do not have confirmed information" in unknown


def test_menu_reply_lists_items_with_status():
    menu = _menu_dict(
        [
            _item("Veg Sandwich", "Available", 1),
            _item("Dosa", "Running low", 2),
            _item("Fried Rice", "Sold out", 3),
        ]
    )
    reply, _ = build_chat_reply("What is available today?", menu)
    assert "Veg Sandwich (Available)" in reply
    assert "Dosa (Running low)" in reply
    assert "Fried Rice (Sold out)" in reply


def test_followup_uses_focused_item_context():
    menu = _menu_dict([_item("Veg Sandwich"), _item("Dosa", item_id=2)])
    _, context = build_chat_reply("Is the veg sandwich available?", menu)
    assert context["focusedItemId"] == 1

    reply, _ = build_chat_reply("Can I get that without onions?", menu, context=context)
    assert "Veg Sandwich" in reply


def test_ambiguous_item_asks_which_item():
    menu = _menu_dict([_item("Veg Sandwich"), _item("Dosa", item_id=2)])
    reply, _ = build_chat_reply("Can I get it without onions?", menu)
    assert reply.startswith("Which item are you referring to?")


def test_sold_out_item_suggests_other_available_items():
    menu = _menu_dict(
        [
            _item("Fried Rice", "Sold out", 1),
            _item("Dosa", "Available", 2),
        ]
    )
    reply, _ = build_chat_reply("Is fried rice available today?", menu)
    assert "sold out" in reply
    assert "Dosa (Available)" in reply


def test_stale_item_is_not_presented_as_current():
    menu = _menu_dict([_item("Veg Sandwich", "Not recently confirmed", 1, state="not_recently_confirmed")])
    reply, _ = build_chat_reply("Is the veg sandwich available?", menu)
    assert "not recently confirmed" in reply
    assert "currently available" not in reply


def test_no_published_menu_reply():
    reply, _ = build_chat_reply("What is available today?", {"state": "unavailable", "items": []})
    assert "not published today's menu yet" in reply


def test_llm_safety_guard_rejects_new_numbers_and_lost_question():
    menu = _menu_dict([_item("Dosa")])
    base = "Dosa is currently available."
    assert is_safe_reply("Yes, Dosa is available right now.", base, menu)
    assert not is_safe_reply("Dosa is available for 50 rupees.", base, menu)
    question = "Which item are you referring to? Today's published items are: Dosa (Available)."
    assert is_safe_reply(question, question, menu)
    assert not is_safe_reply("Tell me the item name.", question, menu)


def test_llm_safety_guard_keeps_status_labels_and_customization_state():
    menu = _menu_dict([_item("Dosa", "Running low", 1), _item("Fried Rice", "Sold out", 2)])
    base = "Today's published menu: Dosa (Running low), Fried Rice (Sold out)."
    assert is_safe_reply("Today: Dosa (Running low) and Fried Rice (Sold out).", base, menu)
    assert not is_safe_reply("Today: Dosa (Available) and Fried Rice (Sold out).", base, menu)
    assert not is_safe_reply("Today: Dosa (Running low).", base, menu)

    available = "Dosa is currently running low."
    assert not is_safe_reply("Yes, Dosa is available today.", available, menu)

    unsupported = "No. 'extra cheese' is not supported for Dosa. Please ask cafeteria staff about other options."
    assert is_safe_reply(
        "No, extra cheese is not supported for Dosa. Please ask cafeteria staff.", unsupported, menu
    )
    assert not is_safe_reply("Maybe extra cheese is fine for Dosa.", unsupported, menu)

    supported = (
        "Yes. 'without onions' is confirmed supported for Dosa. "
        "Next step: request it at the cafeteria counter when you place your order."
    )
    assert not is_safe_reply("Yes, just ask for Dosa without onions.", supported, menu)

    unconfirmed = (
        "I do not have confirmed information about 'without onions' for Dosa. "
        "Please ask cafeteria staff at the counter before you order."
    )
    assert not is_safe_reply("Yes, you can get Dosa without onions.", unconfirmed, menu)


# ── API behavior ─────────────────────────────────────────────────────


def test_chatbot_endpoints_require_authentication(client):
    test_client, _, _ = client
    assert test_client.get("/api/chatbot/status").status_code == 401
    assert test_client.post("/api/chatbot/message", json={"message": "menu?"}).status_code == 401


def test_chatbot_status_shows_only_today_published_menu(client):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    now = datetime(2026, 12, 22, 5, 30)
    _publish(db_factory, counter_id, [("Veg Sandwich", "Available", now)])
    _publish(
        db_factory,
        counter_id,
        [("Old Dosa", "Available", now - timedelta(days=1))],
        service_date=datetime(2026, 12, 21).date(),
    )
    db = db_factory()
    db.add(
        MenuItemDraft(
            counter_id=counter_id,
            service_date=datetime(2026, 12, 22).date(),
            name="Draft Pasta",
            status="Available",
            confirmed_at=now,
            actor_id="staff",
        )
    )
    db.commit()
    db.close()

    login(test_client, "student", "student-pass")
    response = test_client.get("/api/chatbot/status")
    assert response.status_code == 200
    data = response.json()
    assert data["serviceDate"] == "2026-12-22"
    assert data["asOf"] is not None
    assert [item["name"] for item in data["items"]] == ["Veg Sandwich"]
    assert data["items"][0]["state"] == "current"
    assert data["items"][0]["confirmedAt"] is not None
    assert "Old Dosa" not in response.text
    assert "Draft Pasta" not in response.text


def test_chatbot_status_marks_stale_items(client):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(
        db_factory,
        counter_id,
        [("Veg Sandwich", "Available", datetime(2026, 12, 22, 5, 30) - timedelta(minutes=31))],
    )
    login(test_client, "student", "student-pass")
    data = test_client.get("/api/chatbot/status").json()
    assert data["state"] == "not_recently_confirmed"
    assert data["items"][0]["status"] == "Not recently confirmed"
    assert data["items"][0]["state"] == "not_recently_confirmed"


def test_chatbot_message_requires_csrf_and_returns_no_menu_reply(client):
    test_client, _, _ = client
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    missing = test_client.post("/api/chatbot/message", json={"message": "What is available today?"})
    assert missing.status_code == 403

    response = test_client.post(
        "/api/chatbot/message",
        json={"message": "What is available today?"},
        headers=staff_headers(csrf),
    )
    assert response.status_code == 200
    data = response.json()
    assert "not published today's menu yet" in data["reply"]
    assert data["menu"]["items"] == []
    assert data["source"] == "rules"


def test_chatbot_blank_message_is_rejected(client):
    test_client, _, _ = client
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    response = test_client.post(
        "/api/chatbot/message", json={"message": "   "}, headers=staff_headers(csrf)
    )
    assert response.status_code == 422


def test_chatbot_conversation_context_and_menu_reply(client):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    now = datetime(2026, 12, 22, 5, 30)
    _publish(
        db_factory,
        counter_id,
        [
            ("Veg Sandwich", "Available", now),
            ("Dosa", "Running low", now),
            ("Fried Rice", "Sold out", now),
        ],
    )
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    headers = staff_headers(csrf)

    first = test_client.post("/api/chatbot/message", json={"message": "What is available today?"}, headers=headers)
    assert first.status_code == 200
    assert "Veg Sandwich (Available)" in first.json()["reply"]
    assert "Fried Rice (Sold out)" in first.json()["reply"]

    second = test_client.post("/api/chatbot/message", json={"message": "Is the veg sandwich available?"}, headers=headers)
    assert "Veg Sandwich is currently available" in second.json()["reply"]

    third = test_client.post("/api/chatbot/message", json={"message": "Can I get that without onions?"}, headers=headers)
    assert "Veg Sandwich" in third.json()["reply"]
    assert "do not have confirmed information" in third.json()["reply"]
    assert third.json()["menu"]["items"][0]["name"] == "Veg Sandwich"


def test_chatbot_api_uses_confirmed_customization_policy(client, monkeypatch):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(db_factory, counter_id, [("Dosa", "Available", datetime(2026, 12, 22, 5, 30))])
    monkeypatch.setattr(
        main_module,
        "CHATBOT_CUSTOMIZATION_POLICY",
        {"dosa": {"without onions": "supported"}},
    )
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    response = test_client.post(
        "/api/chatbot/message",
        json={"message": "Can I get the dosa without onions?"},
        headers=staff_headers(csrf),
    )
    assert response.status_code == 200
    assert "confirmed supported" in response.json()["reply"]


def test_chatbot_message_is_read_only(client):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(db_factory, counter_id, [("Dosa", "Available", datetime(2026, 12, 22, 5, 30))])
    csrf = login(test_client, "student", "student-pass")["csrfToken"]

    def counts():
        db = db_factory()
        result = (db.query(MenuItemPublished).count(), db.query(MenuItemDraft).count())
        db.close()
        return result

    before = counts()
    response = test_client.post(
        "/api/chatbot/message",
        json={"message": "Is the dosa available today?"},
        headers=staff_headers(csrf),
    )
    assert response.status_code == 200
    assert counts() == before


def test_chatbot_uses_llm_reply_when_available(client, monkeypatch):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(db_factory, counter_id, [("Dosa", "Available", datetime(2026, 12, 22, 5, 30))])
    monkeypatch.setattr(main_module, "CHATBOT_LLM_BASE_URL", "http://llm.test/v1")
    monkeypatch.setattr(main_module, "CHATBOT_LLM_MODEL", "test-model")
    monkeypatch.setattr(
        main_module,
        "generate_llm_reply",
        lambda *args, **kwargs: "Yes, the Dosa is available right now.",
    )
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    response = test_client.post(
        "/api/chatbot/message",
        json={"message": "Is the dosa available today?"},
        headers=staff_headers(csrf),
    )
    assert response.status_code == 200
    assert response.json()["source"] == "llm"
    assert response.json()["reply"] == "Yes, the Dosa is available right now."


def test_chatbot_rejected_llm_reply_does_not_skip_next_call(client, monkeypatch):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(db_factory, counter_id, [("Dosa", "Available", datetime(2026, 12, 22, 5, 30))])
    monkeypatch.setattr(main_module, "CHATBOT_LLM_BASE_URL", "http://llm.test/v1")
    monkeypatch.setattr(main_module, "CHATBOT_LLM_MODEL", "test-model")
    calls = []

    def fake(*args, **kwargs):
        calls.append(1)
        return None

    monkeypatch.setattr(main_module, "generate_llm_reply", fake)
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    headers = staff_headers(csrf)
    for _ in range(2):
        response = test_client.post(
            "/api/chatbot/message",
            json={"message": "Is the dosa available today?"},
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["source"] == "rules"
    assert len(calls) == 2


def test_chatbot_falls_back_to_rules_when_llm_is_down(client, monkeypatch):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    _publish(db_factory, counter_id, [("Dosa", "Available", datetime(2026, 12, 22, 5, 30))])
    monkeypatch.setattr(main_module, "CHATBOT_LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(main_module, "CHATBOT_LLM_MODEL", "test-model")
    monkeypatch.setattr(main_module, "CHATBOT_LLM_TIMEOUT_SECONDS", 0.5)
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    response = test_client.post(
        "/api/chatbot/message",
        json={"message": "Is the dosa available today?"},
        headers=staff_headers(csrf),
    )
    assert response.status_code == 200
    assert response.json()["source"] == "rules"
    assert "Dosa is currently available" in response.json()["reply"]
