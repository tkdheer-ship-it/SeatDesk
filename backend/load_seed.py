"""Reset the database and load the deterministic, supplied SeatDesk seed."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import bcrypt
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
for path in (str(BACKEND_DIR), str(ROOT_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from db import Base, SessionLocal, engine  # noqa: E402
from models import Booking, Ledger, Route, Trip, User  # noqa: E402,F401


def _rows(data: Any, key: str) -> list[dict[str, Any]]:
    """Accept the documented dict-of-lists seed result and normalize row objects."""
    if isinstance(data, dict):
        rows = data.get(key, data.get(key.capitalize(), []))
    else:
        rows = getattr(data, key, [])
    result = []
    for row in rows:
        if isinstance(row, dict):
            result.append(dict(row))
        elif hasattr(row, "_asdict"):
            result.append(dict(row._asdict()))
        else:
            result.append(dict(vars(row)))
    return result


def _reset_postgres_sequences() -> None:
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as connection:
        for table in ("users", "routes", "trips", "bookings", "ledger"):
            connection.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM {table}), 1), "
                    f"EXISTS (SELECT 1 FROM {table}))"
                ),
                {"table_name": table},
            )


def load() -> None:
    try:
        import seed_data
    except ImportError as exc:
        raise RuntimeError(
            "The supplied, unmodified seed_data.py must be placed in the repository root."
        ) from exc

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed = seed_data.build()

    users = _rows(seed, "users")
    routes = _rows(seed, "routes")
    trips = _rows(seed, "trips")
    bookings = _rows(seed, "bookings")
    ledger = _rows(seed, "ledger")

    demo_password = getattr(seed_data, "DEMO_PASSWORD", "SeatDesk@2026")
    password_hash = bcrypt.hashpw(demo_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    for user in users:
        user.pop("password", None)
        user["password_hash"] = password_hash

    with SessionLocal() as db:
        for model, rows in (
            (User, users), (Route, routes), (Trip, trips),
            (Booking, bookings), (Ledger, ledger),
        ):
            db.add_all(model(**row) for row in rows)
            db.flush()
        db.commit()

    _reset_postgres_sequences()
    print(
        f"loaded: users={len(users)} routes={len(routes)} trips={len(trips)} "
        f"bookings={len(bookings)} ledger={len(ledger)}"
    )


if __name__ == "__main__":
    load()
