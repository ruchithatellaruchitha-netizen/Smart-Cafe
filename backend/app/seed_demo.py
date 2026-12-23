"""Replace local demo records with a repeatable acceptance-case scenario.

Run only against the disposable local Podman database. Demo accounts are
created or refreshed here; passwords are for local use only.
"""

import argparse
from datetime import datetime, timedelta, timezone

from .auth import hash_password
from .db import SessionLocal
from .models import (
    AuthSession,
    CounterConfig,
    ManualClosure,
    MenuItemDraft,
    MenuItemPublished,
    SeatingCheck,
    User,
    WaitObservation,
)
from .services import local_date

SCENARIOS = ("live", "seating-open", "mixed", "stale", "closed", "empty")
DEMO_TIMEZONE = "Asia/Kolkata"
DEMO_USERS = (
    ("staff", "staff-demo-pass", "staff", "Demo Cafeteria Staff"),
    ("student", "student-demo-pass", "student", "Demo Student"),
)


def _upsert_users(db) -> None:
    for username, password, role, display_name in DEMO_USERS:
        user = db.query(User).filter(User.username == username).first()
        if user is None:
            db.add(
                User(
                    username=username,
                    password_hash=hash_password(password),
                    role=role,
                    display_name=display_name,
                    is_active=True,
                )
            )
        else:
            user.password_hash = hash_password(password)
            user.role = role
            user.display_name = display_name
            user.is_active = True


def seed(scenario: str) -> None:
    now = datetime.now(timezone.utc)
    today = local_date(now, DEMO_TIMEZONE)
    yesterday = today - timedelta(days=1)

    with SessionLocal.begin() as db:
        for model in (
            WaitObservation,
            SeatingCheck,
            MenuItemPublished,
            MenuItemDraft,
            ManualClosure,
            CounterConfig,
        ):
            db.query(model).delete()

        _upsert_users(db)

        if scenario == "empty":
            return

        counter = CounterConfig(
            cafeteria_timezone=DEMO_TIMEZONE,
            weekly_service_hours=None,  # Local demo has no production hours configured.
            effective_date=now.replace(tzinfo=None),
            is_active=True,
        )
        db.add(counter)
        db.flush()

        db.add(
            ManualClosure(
                counter_id=counter.id,
                closed=scenario == "closed",
                changed_at=now.replace(tzinfo=None),
                actor_id="staff",
            )
        )

        if scenario in ("live", "seating-open", "mixed", "closed"):
            # Five recent accepted samples: order wait 2-5 minutes.
            for index, order_minutes in enumerate((2, 3, 3, 4, 5)):
                accepted = now - timedelta(minutes=index + 1)
                db.add(
                    WaitObservation(
                        id=f"demo-order-{scenario}-{index}",
                        counter_id=counter.id,
                        joined_queue_at=(accepted - timedelta(minutes=order_minutes)).replace(tzinfo=None),
                        order_accepted_at=accepted.replace(tzinfo=None),
                        food_received_at=None,
                        staff_actor_id="staff",
                        created_at=now.replace(tzinfo=None),
                    )
                )

            if scenario != "mixed":
                # Five recent handover samples: pickup wait 8-12 minutes.
                for index, pickup_minutes in enumerate((8, 9, 10, 11, 12)):
                    received = now - timedelta(minutes=index + 1)
                    accepted = received - timedelta(minutes=pickup_minutes)
                    db.add(
                        WaitObservation(
                            id=f"demo-pickup-{scenario}-{index}",
                            counter_id=counter.id,
                            joined_queue_at=(accepted - timedelta(minutes=2)).replace(tzinfo=None),
                            order_accepted_at=accepted.replace(tzinfo=None),
                            food_received_at=received.replace(tzinfo=None),
                            staff_actor_id="staff",
                            created_at=now.replace(tzinfo=None),
                        )
                    )
            else:
                # Four pickup samples completed 17-20 minutes ago: insufficient and stale.
                for index in range(4):
                    received = now - timedelta(minutes=17 + index)
                    accepted = received - timedelta(minutes=10)
                    db.add(
                        WaitObservation(
                            id=f"demo-pickup-mixed-{index}",
                            counter_id=counter.id,
                            joined_queue_at=(accepted - timedelta(minutes=2)).replace(tzinfo=None),
                            order_accepted_at=accepted.replace(tzinfo=None),
                            food_received_at=received.replace(tzinfo=None),
                            staff_actor_id="staff",
                            created_at=now.replace(tzinfo=None),
                        )
                    )
        else:
            # Four samples older than the freshness window cannot yield an estimate.
            for index in range(4):
                accepted = now - timedelta(minutes=18 + index)
                db.add(
                    WaitObservation(
                        id=f"demo-stale-{index}",
                        counter_id=counter.id,
                        joined_queue_at=(accepted - timedelta(minutes=2)).replace(tzinfo=None),
                        order_accepted_at=accepted.replace(tzinfo=None),
                        food_received_at=(accepted + timedelta(minutes=3)).replace(tzinfo=None),
                        staff_actor_id="staff",
                        created_at=now.replace(tzinfo=None),
                    )
                )

        seating_age = 18 if scenario in ("mixed", "stale") else 2
        db.add(
            SeatingCheck(
                counter_id=counter.id,
                busy=scenario != "seating-open",
                checked_at=(now - timedelta(minutes=seating_age)).replace(tzinfo=None),
                actor_id="staff",
            )
        )

        menu = (
            ("Veg Meal", "Available", 2),
            ("Paneer Wrap", "Running low", 4),
            ("Fruit Bowl", "Sold out", 3),
            ("Pasta Bowl", "Available", 35 if scenario in ("mixed", "stale") else 5),
        )
        for name, status, age in menu:
            confirmed = (now - timedelta(minutes=age)).replace(tzinfo=None)
            db.add(
                MenuItemPublished(
                    counter_id=counter.id,
                    service_date=today,
                    name=name,
                    status=status,
                    confirmed_at=confirmed,
                    actor_id="staff",
                    published_at=now.replace(tzinfo=None),
                )
            )
            db.add(
                MenuItemDraft(
                    counter_id=counter.id,
                    service_date=today,
                    name=name,
                    status=status,
                    confirmed_at=confirmed,
                    actor_id="staff",
                )
            )

        # Yesterday's published menu lets staff test copy-forward in the local demo.
        for name, status in (
            ("Veg Meal", "Available"),
            ("Paneer Wrap", "Running low"),
            ("Fruit Bowl", "Sold out"),
        ):
            db.add(
                MenuItemPublished(
                    counter_id=counter.id,
                    service_date=yesterday,
                    name=name,
                    status=status,
                    confirmed_at=(now - timedelta(days=1)).replace(tzinfo=None),
                    actor_id="staff",
                    published_at=(now - timedelta(days=1)).replace(tzinfo=None),
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    args = parser.parse_args()
    seed(args.scenario)
    print(f"Seeded demo scenario: {args.scenario}")
