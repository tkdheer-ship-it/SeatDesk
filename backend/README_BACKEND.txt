SeatDesk backend
===============

Configuration
-------------
Copy .env.example to .env. Set DATABASE_URL to the Supabase PostgreSQL
connection string (the SQLAlchemy psycopg driver is supported), or leave it
blank to use sqlite:///./seatdesk.db. Set JWT_SECRET to a private secret.

Install and run (from this backend directory)
----------------------------------------------
pip install -r requirements.txt
python load_seed.py
uvicorn main:app --reload --port 8000

The API creates missing tables on startup. The seed loader drops and recreates
all five tables before loading the deterministic supplied seed. Run it only
against a disposable local database; never point it at Supabase or production.
It expects the unmodified seed_data.py in the repository root. The project also
expects the unmodified mock_llm.py and advisories.py at the repository root for
the assistant endpoints added in the next phase.

This repository also includes seed_demo.py, which inserts a future-dated demo
dataset only when the configured database is empty. It requires
SEATDESK_DEMO_PASSWORD and JWT_SECRET to be set. Use it only with a disposable
local database; it refuses to seed a database that already contains records.

API documentation: http://127.0.0.1:8000/docs

Authentication
--------------
POST /auth/register creates a passenger account and returns a bearer token.
POST /auth/login returns a bearer token. Use it in Authorization: Bearer <token>
for GET /auth/me and protected booking routes.

Booking lifecycle
-----------------
POST /bookings creates a held booking. The allowed transitions are:

held -> confirmed       POST /bookings/{id}/pay (passenger owner)
confirmed -> boarded    PATCH /bookings/{id}/status (operator/conductor)
boarded -> completed    PATCH /bookings/{id}/status (operator/conductor)
held/confirmed -> cancelled  POST /bookings/{id}/cancel (passenger owner)

Only held bookings older than the fixed 15-minute cutoff are released by
POST /operator/release-stale-holds. Cancellation refunds follow the fixed
SeatDesk clock and ledger entries are created for charges and positive refunds.
