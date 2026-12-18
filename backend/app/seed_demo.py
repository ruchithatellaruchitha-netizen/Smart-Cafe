"""Replace local demo records with a repeatable acceptance-case scenario.

Run only against the disposable local Podman database. Do not use in production.
"""

import argparse
from datetime import datetime, timedelta, timezone

from .db import SessionLocal
from .models import CounterConfig, ManualClosure, MenuItem, SeatingCheck, WaitObservation

SCENARIOS = ("live", "seating-open", "mixed", "stale", "closed", "empty")


def seed(scenario: str) -> None:
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as db:
        for model in (WaitObservation, SeatingCheck, MenuItem, ManualClosure, CounterConfig):
            db.query(model).delete()

        if scenario == "empty":
            return

        db.add(CounterConfig(cafeteria_timezone="Asia/Kolkata", is_active=True))
        db.add(ManualClosure(closed=scenario == "closed", changed_at=now, actor_id="demo-staff"))

        # Recent order samples give a short queue estimate.
        if scenario in ("live", "seating-open", "mixed", "closed"):
            for index, order_minutes in enumerate((2, 3, 3, 4, 5)):
                accepted = now - timedelta(minutes=index + 1)
                db.add(WaitObservation(
                    queue_entered_at=accepted - timedelta(minutes=order_minutes),
                    order_accepted_at=accepted,
                    callout_at=None,
                    observer_id="demo-observer",
                    created_at=now,
                ))
            # Separate completed samples show a longer pickup wait. All timestamps
            # remain in the past and inside the 30-minute observation window.
            if scenario != "mixed":
                for index, pickup_minutes in enumerate((8, 9, 10, 11, 12)):
                    callout = now - timedelta(minutes=index + 1)
                    accepted = callout - timedelta(minutes=pickup_minutes)
                    db.add(WaitObservation(
                        queue_entered_at=accepted - timedelta(minutes=2),
                        order_accepted_at=accepted,
                        callout_at=callout,
                        observer_id="demo-observer",
                        created_at=now,
                    ))
        else:
            # Four samples older than the freshness window cannot yield an estimate.
            for index in range(4):
                accepted = now - timedelta(minutes=18 + index)
                db.add(WaitObservation(
                    queue_entered_at=accepted - timedelta(minutes=2),
                    order_accepted_at=accepted,
                    callout_at=accepted + timedelta(minutes=3),
                    observer_id="demo-observer",
                    created_at=now,
                ))

        db.add(SeatingCheck(
            busy=scenario != "seating-open",
            checkedAt=now - timedelta(minutes=18 if scenario in ("mixed", "stale") else 2),
            actor_id="demo-staff",
        ))

        menu = (
            ("Veg Meal", "Available", 2),
            ("Paneer Wrap", "Running low", 4),
            ("Fruit Bowl", "Sold out", 3),
            ("Pasta Bowl", "Available", 35 if scenario in ("mixed", "stale") else 5),
        )
        for name, status, age in menu:
            db.add(MenuItem(
                name=name,
                status=status,
                confirmedAt=now - timedelta(minutes=35 if scenario == "stale" else age),
                service_date=now,
                actor_id="demo-staff",
            ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    args = parser.parse_args()
    seed(args.scenario)
    print(f"Seeded demo scenario: {args.scenario}")
