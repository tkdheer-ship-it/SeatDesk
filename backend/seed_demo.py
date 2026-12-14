from __future__ import annotations
import sys
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
from db import Base, SessionLocal, engine, ensure_trip_staff_columns
from models import User, Route, Trip, Booking, Ledger
from security import hash_password
INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="IST")
DEMO_PASSWORD = os.getenv("SEATDESK_DEMO_PASSWORD", "")
EXPECTED = {
    "users": 20,
    "routes": 10,
    "trips": 50,
    "bookings": 110,
    "ledger": 102,
}
ROUTE_DATA = [
    ("Patna", "Delhi", 1000),
    ("Patna", "Ranchi", 330),
    ("Patna", "Kolkata", 580),
    ("Patna", "Varanasi", 250),
    ("Delhi", "Jaipur", 280),
    ("Delhi", "Lucknow", 550),
    ("Ranchi", "Kolkata", 420),
    ("Lucknow", "Varanasi", 320),
    ("Gaya", "Patna", 100),
    ("Muzaffarpur", "Darbhanga", 65),
]
OPERATORS = [
    "Bihar Express",
    "National Travels",
    "Royal Bus",
    "City Connect",
    "Highway Travels",
]
BUS_TYPES = ["AC Sleeper", "AC Seater", "Non-AC Sleeper"]
def counts(db):
    return {
        "users": db.query(User).count(),
        "routes": db.query(Route).count(),
        "trips": db.query(Trip).count(),
        "bookings": db.query(Booking).count(),
        "ledger": db.query(Ledger).count(),
    }


def desk_now() -> datetime:
    return datetime.now(INDIA_TIMEZONE).replace(tzinfo=None)


def main():
    if not DEMO_PASSWORD:
        raise RuntimeError("Set SEATDESK_DEMO_PASSWORD before creating demo accounts")
    # Create missing tables only; never drop or recreate existing tables.
    Base.metadata.create_all(bind=engine)
    ensure_trip_staff_columns(engine)
    with SessionLocal() as db:
        with db.begin():
            existing = counts(db)
            marker = db.query(User).filter(
                User.email == "demo.passenger01@seatdesk.test"
            ).first()
            if marker:
                if existing != EXPECTED:
                    raise RuntimeError(
                        f"Demo marker exists but counts differ: {existing}. "
                        "No changes were made."
                    )
                print("Demo data already exists. Nothing changed.")
                print(existing)
                return
            if any(existing.values()):
                raise RuntimeError(
                    f"Database is not empty: {existing}. "
                    "For safety, no records were inserted or changed."
                )
            password_hash = hash_password(DEMO_PASSWORD)
            # 20 users: 18 passengers, one operator, one conductor.
            users = []
            for i in range(1, 19):
                users.append(User(
                    email=f"demo.passenger{i:02d}@seatdesk.test",
                    full_name=f"Demo Passenger {i:02d}",
                    password_hash=password_hash,
                    role="passenger",
                ))
            users.append(User(
                email="demo.operator@seatdesk.test",
                full_name="Demo Bus Operator",
                password_hash=password_hash,
                role="operator",
            ))
            users.append(User(
                email="demo.conductor@seatdesk.test",
                full_name="Demo Conductor",
                password_hash=password_hash,
                role="conductor",
            ))
            db.add_all(users)
            db.flush()
            passengers = users[:18]
            # 10 routes.
            routes = [
                Route(
                    origin=origin,
                    destination=destination,
                    distance_km=distance,
                )
                for origin, destination, distance in ROUTE_DATA
            ]
            db.add_all(routes)
            db.flush()
            # 50 trips: five per route.
            trips = []
            first_departure = desk_now().replace(minute=0, second=0, microsecond=0) + timedelta(days=2)
            for i in range(50):
                route = routes[i % 10]
                departure = (first_departure + timedelta(days=i // 10, hours=(i % 5) * 3)).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                trips.append(Trip(
                    route_id=route.id,
                    operator=OPERATORS[i % len(OPERATORS)],
                    operator_id=users[18].id,
                    conductor_id=users[19].id,
                    departure_at=departure,
                    bus_type=BUS_TYPES[i % len(BUS_TYPES)],
                    fare_inr=500 + (i % 10) * 100,
                    total_seats=40,
                ))
            db.add_all(trips)
            db.flush()
            # 110 bookings. All seat counts remain within trip capacity.
            bookings = []
            for i in range(110):
                trip = trips[i % 50]
                passenger = passengers[i % len(passengers)]
                seats = 1 + (i % 3)
                if i < 98:
                    status = "confirmed"
                elif i < 100:
                    status = "cancelled"
                elif i < 106:
                    status = "cancelled"
                else:
                    status = "held"
                booking = Booking(
                    trip_id=trip.id,
                    passenger_id=passenger.id,
                    seats=seats,
                    amount_inr=seats * trip.fare_inr,
                    status=status,
                    created_at=desk_now().strftime("%Y-%m-%d %H:%M:%S"),
                )
                db.add(booking)
                db.flush()
                bookings.append(booking)
                # First 100 bookings have a payment charge.
                if i < 100:
                    db.add(Ledger(
                        booking_id=booking.id,
                        entry_type="charge",
                        amount_inr=booking.amount_inr,
                    ))
                # Two paid cancellations also have refund entries.
                if i in (98, 99):
                    refund = booking.amount_inr // 2
                    db.add(Ledger(
                        booking_id=booking.id,
                        entry_type="refund",
                        amount_inr=refund,
                    ))
            db.flush()
            actual = counts(db)
            if actual != EXPECTED:
                raise RuntimeError(
                    f"Count verification failed: {actual}. "
                    "Transaction will be rolled back."
                )
        print("Demo data inserted successfully.")
        print(f"Counts: {counts(db)}")
        print("Demo accounts created using SEATDESK_DEMO_PASSWORD.")
if __name__ == "__main__":
    main()
