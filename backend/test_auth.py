"""Isolated API tests for passenger registration and authentication."""
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db import Base, get_db
from main import app
from models import User
from security import verify_password


class PassengerAuthTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

        def override_get_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_register_login_and_authenticated_me(self):
        credentials = {
            "email": "passenger@test.com",
            "password": "SeatDesk@123",
            "full_name": "Test Passenger",
        }

        registered = self.client.post("/auth/register", json=credentials)
        self.assertEqual(registered.status_code, 201, registered.text)
        registration_body = registered.json()
        self.assertEqual(registration_body["token_type"], "bearer")
        self.assertTrue(registration_body["access_token"])
        self.assertNotIn("password", registration_body)
        self.assertNotIn("password_hash", registration_body)

        with self.Session() as db:
            user = db.query(User).filter_by(email=credentials["email"]).one()
            self.assertNotEqual(user.password_hash, credentials["password"])
            self.assertTrue(verify_password(credentials["password"], user.password_hash))

        login = self.client.post(
            "/auth/login",
            json={"email": credentials["email"], "password": credentials["password"]},
        )
        self.assertEqual(login.status_code, 200, login.text)
        login_body = login.json()
        self.assertTrue(login_body["access_token"])
        self.assertNotIn("password", login_body)
        self.assertNotIn("password_hash", login_body)

        me = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {login_body['access_token']}"},
        )
        self.assertEqual(me.status_code, 200, me.text)
        me_body = me.json()
        self.assertEqual(
            {key: me_body[key] for key in ("email", "full_name", "role")},
            {"email": credentials["email"], "full_name": credentials["full_name"], "role": "passenger"},
        )
        self.assertNotIn("password", me_body)
        self.assertNotIn("password_hash", me_body)

    def test_duplicate_email_is_rejected_without_creating_another_user(self):
        credentials = {
            "email": "passenger@test.com",
            "password": "SeatDesk@123",
            "full_name": "Test Passenger",
        }
        self.assertEqual(self.client.post("/auth/register", json=credentials).status_code, 201)
        duplicate = dict(credentials, email=" PASSENGER@Test.com ")
        response = self.client.post("/auth/register", json=duplicate)
        self.assertEqual(response.status_code, 400)
        with self.Session() as db:
            self.assertEqual(db.query(User).count(), 1)

    def test_invalid_email_short_password_and_blank_name_are_rejected(self):
        baseline = {
            "email": "passenger@test.com",
            "password": "SeatDesk@123",
            "full_name": "Test Passenger",
        }
        for changes in (
            {"email": "not-an-email"},
            {"password": "short"},
            {"full_name": "   "},
        ):
            with self.subTest(changes=changes):
                response = self.client.post("/auth/register", json={**baseline, **changes})
                self.assertEqual(response.status_code, 422)

    def test_deployed_frontend_origin_can_preflight_login(self):
        response = self.client.options(
            "/auth/login",
            headers={
                "Origin": "https://seatdesk-frontend-nine.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "https://seatdesk-frontend-nine.vercel.app",
        )


if __name__ == "__main__":
    unittest.main()
