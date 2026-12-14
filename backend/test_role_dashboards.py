"""Role-scoped dashboard API tests using an isolated SQLite database."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db import Base, ensure_trip_staff_columns, get_db
from main import app
from models import Booking, Ledger, Route, Trip, User
from security import hash_password


class RoleDashboardAPITests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.now = datetime(2026, 12, 15, 9, 0, 0)
        self.clock = patch("main.current_desk_time", return_value=self.now)
        self.clock.start()

        def override_get_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        self.client.__enter__()
        self._create_fixture_data()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.clock.stop()
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def _create_fixture_data(self):
        password = "DashboardTest@123"
        with self.Session() as db:
            self.users = {
                "passenger": User(email="passenger-role@test.local", full_name="Passenger One", password_hash=hash_password(password), role="PASSENGER"),
                "passenger2": User(email="passenger-two@test.local", full_name="Passenger Two", password_hash=hash_password(password), role="passenger"),
                "operator": User(email="operator-role@test.local", full_name="Operator One", password_hash=hash_password(password), role="OPERATOR"),
                "operator2": User(email="operator-two@test.local", full_name="Operator Two", password_hash=hash_password(password), role="operator"),
                "conductor": User(email="conductor-role@test.local", full_name="Conductor One", password_hash=hash_password(password), role="CONDUCTOR"),
                "conductor2": User(email="conductor-two@test.local", full_name="Conductor Two", password_hash=hash_password(password), role="conductor"),
            }
            db.add_all(self.users.values())
            db.flush()
            self.route = Route(origin="Patna", destination="Delhi", distance_km=1000)
            self.route2 = Route(origin="Ranchi", destination="Kolkata", distance_km=420)
            db.add_all([self.route, self.route2])
            db.flush()
            self.trip = Trip(
                route_id=self.route.id,
                operator="Operator One Coaches",
                operator_id=self.users["operator"].id,
                conductor_id=self.users["conductor"].id,
                departure_at=self._departure(2),
                bus_type="AC Sleeper",
                fare_inr=1100,
                total_seats=40,
            )
            self.trip2 = Trip(
                route_id=self.route2.id,
                operator="Operator Two Coaches",
                operator_id=self.users["operator2"].id,
                conductor_id=self.users["conductor2"].id,
                departure_at=self._departure(3),
                bus_type="AC Seater",
                fare_inr=700,
                total_seats=35,
            )
            self.unassigned_trip = Trip(
                route_id=self.route.id,
                operator="Legacy Coaches",
                departure_at=self._departure(4),
                bus_type="Non-AC Sleeper",
                fare_inr=500,
                total_seats=30,
            )
            db.add_all([self.trip, self.trip2, self.unassigned_trip])
            db.flush()
            self.booking = Booking(
                trip_id=self.trip.id,
                passenger_id=self.users["passenger"].id,
                seats=2,
                amount_inr=2200,
                status="confirmed",
                created_at="2026-12-14 09:00:00",
            )
            self.booking2 = Booking(
                trip_id=self.trip2.id,
                passenger_id=self.users["passenger2"].id,
                seats=1,
                amount_inr=700,
                status="confirmed",
                created_at="2026-12-14 09:00:00",
            )
            self.past_trip = Trip(
                route_id=self.route.id,
                operator="History Coaches",
                operator_id=self.users["operator"].id,
                conductor_id=self.users["conductor"].id,
                departure_at=self._departure(-1),
                bus_type="AC Seater",
                fare_inr=600,
                total_seats=20,
            )
            db.add_all([self.booking, self.booking2])
            db.add(self.past_trip)
            db.flush()
            db.add_all([
                Ledger(booking_id=self.booking.id, entry_type="charge", amount_inr=2200),
                Ledger(booking_id=self.booking2.id, entry_type="charge", amount_inr=700),
            ])
            db.commit()
            self.ids = {
                "operator": self.users["operator"].id,
                "operator2": self.users["operator2"].id,
                "conductor": self.users["conductor"].id,
                "conductor2": self.users["conductor2"].id,
                "trip": self.trip.id,
                "trip2": self.trip2.id,
                "past_trip": self.past_trip.id,
                "unassigned_trip": self.unassigned_trip.id,
                "booking": self.booking.id,
                "booking2": self.booking2.id,
                "route": self.route.id,
                "route2": self.route2.id,
            }
        self.password = password

    def _departure(self, days=0, hours=2):
        return (self.now + timedelta(days=days, hours=hours)).strftime("%Y-%m-%d %H:%M:%S")

    def _token(self, key):
        user = self.users[key]
        response = self.client.post(
            "/auth/login",
            json={"email": user.email, "password": self.password},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["access_token"]

    def _headers(self, key):
        return {"Authorization": f"Bearer {self._token(key)}"}

    def test_all_three_roles_login_and_me_returns_the_database_role(self):
        for key, expected_role in (
            ("passenger", "PASSENGER"),
            ("operator", "OPERATOR"),
            ("conductor", "CONDUCTOR"),
        ):
            with self.subTest(role=expected_role):
                token = self._token(key)
                response = self.client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["role"], expected_role)

    def test_missing_authentication_returns_401_for_protected_workflows(self):
        for path in ("/bookings", "/operator/trips", "/conductor/trips"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_staff_trip_and_booking_lists_are_scoped_to_assignments(self):
        operator_trips = self.client.get("/operator/trips", headers=self._headers("operator"))
        self.assertEqual(operator_trips.status_code, 200)
        self.assertEqual(
            {trip["id"] for trip in operator_trips.json()},
            {self.ids["trip"], self.ids["past_trip"]},
        )

        conductor_trips = self.client.get("/conductor/trips", headers=self._headers("conductor"))
        self.assertEqual(conductor_trips.status_code, 200)
        self.assertEqual(
            {trip["id"] for trip in conductor_trips.json()},
            {self.ids["trip"], self.ids["past_trip"]},
        )

        for role in ("passenger", "operator", "conductor"):
            response = self.client.get("/bookings", headers=self._headers(role))
            self.assertEqual(response.status_code, 200)
            self.assertEqual([item["id"] for item in response.json()["items"]], [self.ids["booking"]])
            self.assertEqual(response.json()["items"][0]["passenger_name"], "Passenger One")

        operator_two_bookings = self.client.get("/bookings", headers=self._headers("operator2"))
        self.assertEqual([item["id"] for item in operator_two_bookings.json()["items"]], [self.ids["booking2"]])
        passenger_two_bookings = self.client.get("/bookings", headers=self._headers("passenger2"))
        self.assertEqual([item["id"] for item in passenger_two_bookings.json()["items"]], [self.ids["booking2"]])

    def test_trip_search_filters_current_and_selected_travel_dates(self):
        upcoming = self.client.get("/trips")
        upcoming_ids = {trip["id"] for trip in upcoming.json()["items"]}
        self.assertIn(self.ids["trip"], upcoming_ids)
        self.assertNotIn(self.ids["past_trip"], upcoming_ids)

        selected = self.client.get(f"/trips?travel_date={self._departure(2).split()[0]}")
        self.assertEqual([trip["id"] for trip in selected.json()["items"]], [self.ids["trip"]])
        self.assertEqual(selected.json()["items"][0]["seats_left"], 38)

    def test_booking_rejects_past_departures_and_invalid_or_unavailable_seats(self):
        headers = self._headers("passenger")
        past = self.client.post(
            "/bookings",
            headers=headers,
            json={"trip_id": self.ids["past_trip"], "seats": 1},
        )
        self.assertEqual(past.status_code, 409, past.text)
        self.assertEqual(self.client.post("/bookings", headers=headers, json={"trip_id": self.ids["trip"], "seats": 0}).status_code, 422)
        self.assertEqual(self.client.post("/bookings", headers=headers, json={"trip_id": self.ids["trip"], "seats": 7}).status_code, 422)

        with self.Session() as db:
            db.query(Trip).filter(Trip.id == self.ids["trip"]).update({"total_seats": 2})
            db.commit()
        sold_out = self.client.post(
            "/bookings",
            headers=headers,
            json={"trip_id": self.ids["trip"], "seats": 1},
        )
        self.assertEqual(sold_out.status_code, 409, sold_out.text)

        valid = self.client.post(
            "/bookings",
            headers=headers,
            json={"trip_id": self.ids["trip2"], "seats": 2},
        )
        self.assertEqual(valid.status_code, 201, valid.text)
        self.assertEqual(valid.json()["amount_inr"], 1400)
        self.assertEqual(valid.json()["passenger_id"], self.users["passenger"].id)

        paid = self.client.post(
            f"/bookings/{valid.json()['id']}/pay",
            headers=headers,
        )
        self.assertEqual(paid.status_code, 200, paid.text)
        self.assertEqual(paid.json()["status"], "confirmed")
        cancelled = self.client.post(
            f"/bookings/{valid.json()['id']}/cancel",
            headers=headers,
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["refund_inr"], 1260)

    def test_departed_booking_remains_in_history_but_cannot_be_cancelled(self):
        with self.Session() as db:
            historical = Booking(
                trip_id=self.ids["past_trip"],
                passenger_id=self.users["passenger"].id,
                seats=1,
                amount_inr=600,
                status="confirmed",
                created_at="2026-12-03 09:00:00",
            )
            db.add(historical)
            db.commit()
            historical_id = historical.id

        headers = self._headers("passenger")
        history = self.client.get("/bookings", headers=headers)
        historical_item = next(item for item in history.json()["items"] if item["id"] == historical_id)
        self.assertEqual(historical_item["status"], "confirmed")
        self.assertEqual(historical_item["departure_at"], self._departure(-1))

        rejected = self.client.post(f"/bookings/{historical_id}/cancel", headers=headers)
        self.assertEqual(rejected.status_code, 409, rejected.text)
        self.assertIn("departed", rejected.json()["detail"])
        unchanged = self.client.get("/bookings", headers=headers)
        unchanged_item = next(item for item in unchanged.json()["items"] if item["id"] == historical_id)
        self.assertEqual(unchanged_item["status"], "confirmed")

    def test_operator_metrics_are_scoped_to_owned_trips(self):
        response = self.client.get("/operator/summary", headers=self._headers("operator"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revenue_inr"], 2200)
        self.assertEqual(response.json()["bookings_by_status"], {"confirmed": 1})

    def test_operator_releases_only_its_stale_holds_using_current_time(self):
        with self.Session() as db:
            stale = Booking(
                trip_id=self.ids["trip"],
                passenger_id=self.users["passenger"].id,
                seats=1,
                amount_inr=1100,
                status="held",
                created_at=(self.now - timedelta(minutes=16)).strftime("%Y-%m-%d %H:%M:%S"),
            )
            recent = Booking(
                trip_id=self.ids["trip"],
                passenger_id=self.users["passenger"].id,
                seats=1,
                amount_inr=1100,
                status="held",
                created_at=(self.now - timedelta(minutes=14)).strftime("%Y-%m-%d %H:%M:%S"),
            )
            db.add_all([stale, recent])
            db.commit()
            stale_id, recent_id = stale.id, recent.id

        response = self.client.post(
            "/operator/release-stale-holds",
            headers=self._headers("operator"),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"released": 1, "booking_ids": [stale_id]})
        with self.Session() as db:
            self.assertEqual(db.get(Booking, stale_id).status, "cancelled")
            self.assertEqual(db.get(Booking, recent_id).status, "held")

    def test_ownership_guards_block_cross_operator_and_cross_conductor_access(self):
        operator_cross_update = self.client.patch(
            f"/operator/trips/{self.ids['trip2']}",
            headers=self._headers("operator"),
            json={"fare_inr": 100},
        )
        self.assertEqual(operator_cross_update.status_code, 404)

        conductor_trip_update = self.client.patch(
            f"/operator/trips/{self.ids['trip']}",
            headers=self._headers("conductor"),
            json={"fare_inr": 100},
        )
        self.assertEqual(conductor_trip_update.status_code, 403)

        operator_cross_status = self.client.patch(
            f"/bookings/{self.ids['booking2']}/status",
            headers=self._headers("operator"),
            json={"status": "boarded"},
        )
        self.assertEqual(operator_cross_status.status_code, 404)

        conductor_cross_status = self.client.patch(
            f"/bookings/{self.ids['booking2']}/status",
            headers=self._headers("conductor"),
            json={"status": "boarded"},
        )
        self.assertEqual(conductor_cross_status.status_code, 404)

        passenger_staff_view = self.client.get("/operator/trips", headers=self._headers("passenger"))
        self.assertEqual(passenger_staff_view.status_code, 403)
        passenger_status_update = self.client.patch(
            f"/bookings/{self.ids['booking']}/status",
            headers=self._headers("passenger"),
            json={"status": "boarded"},
        )
        self.assertEqual(passenger_status_update.status_code, 403)

        passenger_foreign_pay = self.client.post(
            f"/bookings/{self.ids['booking2']}/pay",
            headers=self._headers("passenger"),
        )
        self.assertEqual(passenger_foreign_pay.status_code, 403)
        passenger_foreign_cancel = self.client.post(
            f"/bookings/{self.ids['booking2']}/cancel",
            headers=self._headers("passenger"),
        )
        self.assertEqual(passenger_foreign_cancel.status_code, 403)

        conductor_staff_view = self.client.get("/operator/trips", headers=self._headers("conductor"))
        self.assertEqual(conductor_staff_view.status_code, 403)
        operator_conductor_view = self.client.get("/conductor/trips", headers=self._headers("operator"))
        self.assertEqual(operator_conductor_view.status_code, 403)

    def test_operator_can_claim_legacy_trip_and_assign_conductor_to_new_trip(self):
        unassigned = self.client.get("/operator/unassigned-trips", headers=self._headers("operator"))
        self.assertEqual([trip["id"] for trip in unassigned.json()], [self.ids["unassigned_trip"]])
        claim = self.client.post(
            f"/operator/trips/{self.ids['unassigned_trip']}/claim",
            headers=self._headers("operator"),
        )
        self.assertEqual(claim.status_code, 200, claim.text)
        self.assertEqual(claim.json()["operator_id"], self.ids["operator"])
        competing_claim = self.client.post(
            f"/operator/trips/{self.ids['unassigned_trip']}/claim",
            headers=self._headers("operator2"),
        )
        self.assertEqual(competing_claim.status_code, 404)

        conductors = self.client.get("/operator/conductors", headers=self._headers("operator"))
        self.assertEqual(conductors.status_code, 200)
        self.assertEqual({item["id"] for item in conductors.json()}, {self.ids["conductor"], self.ids["conductor2"]})
        created = self.client.post(
            "/operator/trips",
            headers=self._headers("operator"),
            json={
                "route_id": self.ids["route"],
                "operator": "Operator One Coaches",
                "departure_at": self._departure(10),
                "bus_type": "AC Sleeper",
                "fare_inr": 900,
                "total_seats": 36,
                "conductor_id": self.ids["conductor"],
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["operator_id"], self.ids["operator"])
        self.assertEqual(created.json()["conductor_id"], self.ids["conductor"])
        persisted_assignment = self.client.get("/conductor/trips", headers=self._headers("conductor"))
        self.assertIn(created.json()["id"], {trip["id"] for trip in persisted_assignment.json()})
        updated = self.client.patch(
            f"/operator/trips/{created.json()['id']}",
            headers=self._headers("operator"),
            json={"route_id": self.ids["route2"], "conductor_id": None},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["origin"], "Ranchi")
        self.assertIsNone(updated.json()["conductor_id"])

    def test_status_conflicts_and_conductor_can_board_and_complete_assigned_booking(self):
        reduce_capacity = self.client.patch(
            f"/operator/trips/{self.ids['trip']}",
            headers=self._headers("operator"),
            json={"total_seats": 1},
        )
        self.assertEqual(reduce_capacity.status_code, 400)

        invalid_transition = self.client.patch(
            f"/bookings/{self.ids['booking']}/status",
            headers=self._headers("conductor"),
            json={"status": "completed"},
        )
        self.assertEqual(invalid_transition.status_code, 409)

        already_paid = self.client.post(
            f"/bookings/{self.ids['booking']}/pay",
            headers=self._headers("passenger"),
        )
        self.assertEqual(already_paid.status_code, 409)

        advance = self.client.patch(
            f"/bookings/{self.ids['booking']}/status",
            headers=self._headers("conductor"),
            json={"status": "boarded"},
        )
        self.assertEqual(advance.status_code, 200, advance.text)
        self.assertEqual(advance.json()["status"], "boarded")
        complete = self.client.patch(
            f"/bookings/{self.ids['booking']}/status",
            headers=self._headers("conductor"),
            json={"status": "completed"},
        )
        self.assertEqual(complete.status_code, 200, complete.text)
        self.assertEqual(complete.json()["status"], "completed")
        completed_history = self.client.get("/bookings", headers=self._headers("conductor"))
        self.assertEqual(completed_history.json()["items"][0]["status"], "completed")

        cannot_cancel_completed = self.client.post(
            f"/bookings/{self.ids['booking']}/cancel",
            headers=self._headers("passenger"),
        )
        self.assertEqual(cannot_cancel_completed.status_code, 409)

    def test_startup_migration_adds_nullable_assignment_columns_without_losing_rows(self):
        legacy_engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
        with legacy_engine.begin() as connection:
            connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
            connection.execute(text(
                "CREATE TABLE trips (id INTEGER PRIMARY KEY, route_id INTEGER NOT NULL, operator VARCHAR(50) NOT NULL, "
                "departure_at VARCHAR(19) NOT NULL, bus_type VARCHAR(20) NOT NULL, fare_inr INTEGER NOT NULL, total_seats INTEGER NOT NULL)"
            ))
            connection.execute(text(
                "INSERT INTO trips VALUES (1, 7, 'Legacy Coaches', '2027-01-02 09:00:00', 'AC Seater', 800, 32)"
            ))
        ensure_trip_staff_columns(legacy_engine)
        columns = {column["name"] for column in inspect(legacy_engine).get_columns("trips")}
        self.assertTrue({"operator_id", "conductor_id"}.issubset(columns))
        with legacy_engine.connect() as connection:
            row = connection.execute(text("SELECT id, operator_id, conductor_id FROM trips WHERE id=1")).one()
            self.assertEqual(tuple(row), (1, None, None))
        legacy_engine.dispose()


if __name__ == "__main__":
    unittest.main()
