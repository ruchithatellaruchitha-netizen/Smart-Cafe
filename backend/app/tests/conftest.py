from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password
from app.db import Base, get_db
from app.main import app
from app.models import User


class FakeClock:
    def __init__(self, now):
        self.now = now

    def set(self, now):
        self.now = now

    def advance(self, **kwargs):
        from datetime import timedelta
        self.now = self.now + timedelta(**kwargs)


@pytest.fixture()
def fake_now():
    return datetime(2026, 12, 22, 5, 30, 0, tzinfo=timezone.utc)  # 11:00 in Asia/Kolkata


@pytest.fixture()
def db_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with SessionTesting() as db:
        db.add(User(username="staff", password_hash=hash_password("staff-pass"), role="staff", display_name="Staff"))
        db.add(User(username="student", password_hash=hash_password("student-pass"), role="student", display_name="Student"))
        db.commit()
    yield SessionTesting
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def client(db_factory, fake_now):
    clock = FakeClock(fake_now)

    def override_db():
        db = db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[__import__("app.clock", fromlist=["get_now"]).get_now] = lambda: clock.now
    with TestClient(app) as test_client:
        yield test_client, clock, db_factory
    app.dependency_overrides.clear()


def login(client, username, password):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def staff_headers(csrf):
    return {"X-CSRF-Token": csrf}
