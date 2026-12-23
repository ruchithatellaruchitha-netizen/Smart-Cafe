from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.models import (
    CounterConfig,
    ManualClosure,
    MenuItemPublished,
    SeatingCheck,
    WaitObservation,
)

from .conftest import login, staff_headers


def _counter(db_factory, weekly_hours=None):
    db = db_factory()
    counter = CounterConfig(
        cafeteria_timezone="Asia/Kolkata",
        weekly_service_hours=weekly_hours,
        effective_date=datetime(2026, 12, 22),
        is_active=True,
    )
    db.add(counter)
    db.commit()
    db.refresh(counter)
    counter_id = counter.id
    db.close()
    return counter_id


def test_status_requires_authentication(client):
    test_client, _, _ = client
    response = test_client.get("/api/status")
    assert response.status_code == 401


def test_login_rejects_bad_password_and_student_cannot_write(client):
    test_client, _, _ = client
    assert test_client.post("/api/auth/login", json={"username": "student", "password": "wrong"}).status_code == 401

    data = login(test_client, "student", "student-pass")
    assert data["user"]["role"] == "student"
    session = test_client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json()["user"]["username"] == "student"

    response = test_client.put(
        "/api/staff/seating",
        json={"busy": True},
        headers={"X-CSRF-Token": data["csrfToken"]},
    )
    assert response.status_code == 403

    assert test_client.get("/api/staff/menu/draft").status_code == 403


def test_staff_writes_require_csrf(client):
    test_client, _, db_factory = client
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    missing = test_client.put("/api/staff/seating", json={"busy": True})
    assert missing.status_code == 403

    bad = test_client.put("/api/staff/seating", json={"busy": True}, headers={"X-CSRF-Token": "wrong"})
    assert bad.status_code == 403

    good = test_client.put("/api/staff/seating", json={"busy": True}, headers=staff_headers(csrf))
    assert good.status_code == 200


def test_logout_clears_session(client):
    test_client, _, _ = client
    csrf = login(test_client, "student", "student-pass")["csrfToken"]
    assert test_client.post("/api/auth/logout", headers=staff_headers(csrf)).status_code == 200
    assert test_client.get("/api/status").status_code == 401


def test_empty_status_has_typed_unavailable_states(client):
    test_client, _, _ = client
    login(test_client, "student", "student-pass")
    response = test_client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["closed"] is False
    assert data["orderWait"]["state"] == "unavailable"
    assert data["orderWait"]["minMinutes"] is None
    assert data["orderWait"]["message"] == "Order wait unavailable"
    assert data["pickupWait"]["message"] == "Pickup wait unavailable"
    assert data["seating"]["message"] == "Seating not recently checked"
    assert data["menu"]["state"] == "unavailable"
    assert data["menu"]["items"] == []
    assert data["asOf"] is not None


def test_menu_draft_copy_edit_publish_and_student_visibility(client):
    test_client, _, db_factory = client
    counter_id = _counter(db_factory)
    db = db_factory()
    db.add(
        MenuItemPublished(
            counter_id=counter_id,
            service_date=datetime(2026, 12, 21).date(),
            name="Veg Meal",
            status="Available",
            confirmed_at=datetime(2026, 12, 21, 5, 0),
            actor_id="staff",
        )
    )
    db.add(
        MenuItemPublished(
            counter_id=counter_id,
            service_date=datetime(2026, 12, 21).date(),
            name="Fruit Bowl",
            status="Sold out",
            confirmed_at=datetime(2026, 12, 21, 5, 0),
            actor_id="staff",
        )
    )
    db.commit()
    db.close()

    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]

    draft = test_client.get("/api/staff/menu/draft").json()
    assert draft["serviceDate"] == "2026-12-22"
    assert draft["items"] == []

    copied = test_client.post("/api/staff/menu/draft/copy-from-yesterday", headers=staff_headers(csrf))
    assert copied.status_code == 201, copied.text
    items = copied.json()["items"]
    assert [item["name"] for item in items] == ["Veg Meal", "Fruit Bowl"]
    assert all(item["status"] == "Not yet confirmed" for item in items)
    assert all(item["confirmedAt"] is None for item in items)

    # Unconfirmed items cannot be published.
    blocked = test_client.post("/api/staff/menu/publish", headers=staff_headers(csrf))
    assert blocked.status_code == 422

    # Draft is not visible to students before publish.
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["menu"]["items"] == []

    # Staff login again for writes because the client now holds the student cookie.
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    first_id = items[0]["id"]
    updated = test_client.put(
        f"/api/staff/menu/draft/{first_id}",
        json={"name": "Veg Thali", "status": "Available"},
        headers=staff_headers(csrf),
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Veg Thali"
    assert updated.json()["confirmedAt"] is not None

    second_id = items[1]["id"]
    assert test_client.put(
        f"/api/staff/menu/draft/{second_id}",
        json={"status": "Running low"},
        headers=staff_headers(csrf),
    ).status_code == 200

    added = test_client.post(
        "/api/staff/menu/draft",
        json={"name": "Pasta Bowl", "status": "Sold out"},
        headers=staff_headers(csrf),
    )
    assert added.status_code == 201

    published = test_client.post("/api/staff/menu/publish", headers=staff_headers(csrf))
    assert published.status_code == 200, published.text
    assert [i["status"] for i in published.json()["items"]] == ["Available", "Running low", "Sold out"]

    # Student sees published menu.
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert [i["name"] for i in status["menu"]["items"]] == ["Veg Thali", "Fruit Bowl", "Pasta Bowl"]
    assert [i["status"] for i in status["menu"]["items"]] == ["Available", "Running low", "Sold out"]

    # Editing the draft after publish does not change the student view.
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    test_client.put(
        f"/api/staff/menu/draft/{first_id}",
        json={"status": "Sold out"},
        headers=staff_headers(csrf),
    )
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["menu"]["items"][0]["status"] == "Available"

    # Removing a draft item and publishing updates the student view.
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    assert test_client.delete(f"/api/staff/menu/draft/{second_id}", headers=staff_headers(csrf)).status_code == 200
    assert test_client.post("/api/staff/menu/publish", headers=staff_headers(csrf)).status_code == 200
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert [i["name"] for i in status["menu"]["items"]] == ["Veg Thali", "Pasta Bowl"]
    assert status["menu"]["items"][0]["status"] == "Sold out"


def test_menu_copy_requires_yesterday_published_menu(client):
    test_client, _, _ = client
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    response = test_client.post("/api/staff/menu/draft/copy-from-yesterday", headers=staff_headers(csrf))
    assert response.status_code == 404


def test_menu_item_expiry_boundary(client):
    test_client, clock, db_factory = client
    counter_id = _counter(db_factory)
    db = db_factory()
    db.add(
        MenuItemPublished(
            counter_id=counter_id,
            service_date=datetime(2026, 12, 22).date(),
            name="Veg Meal",
            status="Available",
            confirmed_at=clock.now.replace(tzinfo=None) - timedelta(minutes=30),
            actor_id="staff",
        )
    )
    db.commit()
    db.close()
    login(test_client, "student", "student-pass")
    assert test_client.get("/api/status").json()["menu"]["items"][0]["status"] == "Available"

    clock.advance(seconds=1)
    assert test_client.get("/api/status").json()["menu"]["items"][0]["status"] == "Not recently confirmed"


def test_seating_expiry_and_failed_write_keeps_previous_state(client):
    test_client, clock, _ = client
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    response = test_client.put("/api/staff/seating", json={"busy": True}, headers=staff_headers(csrf))
    assert response.status_code == 200
    assert response.json()["busy"] is True

    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["seating"]["state"] == "current"
    assert status["seating"]["message"] == "Seating busy"

    # Invalid write is rejected and does not replace the previous confirmed state.
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    invalid = test_client.put("/api/staff/seating", json={"busy": "maybe"}, headers=staff_headers(csrf))
    assert invalid.status_code == 422
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["seating"]["busy"] is True

    # Exactly 15 minutes stays current; after that it expires.
    clock.advance(minutes=15)
    assert test_client.get("/api/status").json()["seating"]["state"] == "current"
    clock.advance(seconds=1)
    status = test_client.get("/api/status").json()
    assert status["seating"]["state"] == "not_recently_confirmed"
    assert status["seating"]["message"] == "Seating not recently checked"


def test_observation_three_button_sequence(client):
    test_client, clock, _ = client
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    headers = staff_headers(csrf)

    started = test_client.post("/api/staff/observations", headers=headers)
    assert started.status_code == 201
    observation = started.json()
    obs_id = observation["id"]
    assert observation["joinedQueueAt"] is not None
    assert observation["orderAcceptedAt"] is None
    assert observation["foodReceivedAt"] is None

    # Food cannot be recorded before acceptance.
    early = test_client.patch(f"/api/staff/observations/{obs_id}/received", headers=headers)
    assert early.status_code == 409

    clock.advance(minutes=2)
    accepted = test_client.patch(f"/api/staff/observations/{obs_id}/accepted", headers=headers)
    assert accepted.status_code == 200
    assert accepted.json()["orderAcceptedAt"] is not None

    # Duplicate acceptance is rejected.
    duplicate = test_client.patch(f"/api/staff/observations/{obs_id}/accepted", headers=headers)
    assert duplicate.status_code == 409

    clock.advance(minutes=7)
    received = test_client.patch(f"/api/staff/observations/{obs_id}/received", headers=headers)
    assert received.status_code == 200
    assert received.json()["foodReceivedAt"] is not None

    duplicate_received = test_client.patch(f"/api/staff/observations/{obs_id}/received", headers=headers)
    assert duplicate_received.status_code == 409

    # Unknown or student attempts fail.
    assert test_client.patch("/api/staff/observations/missing/received", headers=headers).status_code == 404
    login(test_client, "student", "student-pass")
    assert test_client.post("/api/staff/observations").status_code == 403


def test_independent_wait_expiry_and_order_wait_current(client):
    test_client, clock, db_factory = client
    counter_id = _counter(db_factory)
    now = clock.now
    db = db_factory()
    # Five fresh order samples with durations 2..6 minutes.
    for duration in (2, 3, 4, 5, 6):
        accepted = now - timedelta(minutes=2)
        db.add(
            WaitObservation(
                id=f"order-{duration}",
                counter_id=counter_id,
                joined_queue_at=(accepted - timedelta(minutes=duration)).replace(tzinfo=None),
                order_accepted_at=accepted.replace(tzinfo=None),
                food_received_at=None,
                staff_actor_id="staff",
                created_at=now.replace(tzinfo=None),
            )
        )
    # Five pickup samples completed 16..20 minutes ago (stale), each pickup 10 min.
    for index, age in enumerate((16, 17, 18, 19, 19)):
        received = now - timedelta(minutes=age)
        accepted = received - timedelta(minutes=10)
        db.add(
            WaitObservation(
                id=f"pickup-{index}",
                counter_id=counter_id,
                joined_queue_at=(accepted - timedelta(minutes=2)).replace(tzinfo=None),
                order_accepted_at=accepted.replace(tzinfo=None),
                food_received_at=received.replace(tzinfo=None),
                staff_actor_id="staff",
                created_at=now.replace(tzinfo=None),
            )
        )
    db.commit()
    db.close()

    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["orderWait"]["state"] == "current"
    assert (status["orderWait"]["minMinutes"], status["orderWait"]["maxMinutes"]) == (2, 6)
    assert status["pickupWait"]["state"] == "unavailable"
    assert status["pickupWait"]["message"] == "Pickup wait unavailable"

    # Advancing time keeps stale pickup unavailable while fresh order wait stays current.
    clock.advance(minutes=1)
    status = test_client.get("/api/status").json()
    assert status["pickupWait"]["state"] == "unavailable"
    assert status["orderWait"]["state"] == "current"

    # Order wait also expires 15 minutes after its latest completion.
    clock.advance(minutes=13)
    status = test_client.get("/api/status").json()
    assert status["orderWait"]["state"] == "unavailable"
    assert status["pickupWait"]["state"] == "unavailable"


def test_manual_closure_and_schedule_precedence(client):
    test_client, clock, db_factory = client
    # 11:00 IST Tuesday, 22 Dec 2026.
    counter_id = _counter(db_factory, weekly_hours='{"tuesday": {"start": "11:00", "end": "14:00"}}')
    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["closed"] is False

    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    closed = test_client.put("/api/staff/closure", json={"closed": True}, headers=staff_headers(csrf))
    assert closed.status_code == 200
    assert closed.json()["closed"] is True

    login(test_client, "student", "student-pass")
    status = test_client.get("/api/status").json()
    assert status["closed"] is True
    assert status["closedReason"] == "manual"

    # Reopen manually during service hours.
    csrf = login(test_client, "staff", "staff-pass")["csrfToken"]
    test_client.put("/api/staff/closure", json={"closed": False}, headers=staff_headers(csrf))
    login(test_client, "student", "student-pass")
    assert test_client.get("/api/status").json()["closed"] is False

    # At closing time the schedule closes the counter even after manual reopen.
    clock.set(datetime(2026, 12, 22, 8, 30, 0, tzinfo=timezone.utc))  # 14:00 IST
    status = test_client.get("/api/status").json()
    assert status["closed"] is True
    assert status["closedReason"] == "schedule"


def test_hidden_student_identifiers_are_not_in_status(client):
    test_client, _, _ = client
    login(test_client, "student", "student-pass")
    body = test_client.get("/api/status").text
    assert "student" not in body
