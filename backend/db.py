"""SQLAlchemy database configuration for local SQLite or Supabase PostgreSQL."""
import os
from collections.abc import Generator
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv(Path(__file__).with_name(".env"))

DATABASE_URL = (os.getenv("DATABASE_URL") or "sqlite:///./seatdesk.db").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix("postgres://")
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix("postgresql://")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
database_url = make_url(DATABASE_URL).difference_update_query(["pgbouncer"])
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def ensure_trip_staff_columns(target_engine=engine) -> None:
    """Add nullable staff links to an existing trips table without changing rows."""
    existing_columns = {column["name"] for column in inspect(target_engine).get_columns("trips")}
    with target_engine.begin() as connection:
        for column_name in ("operator_id", "conductor_id"):
            if column_name not in existing_columns:
                connection.execute(text(
                    f"ALTER TABLE trips ADD COLUMN {column_name} INTEGER REFERENCES users(id)"
                ))
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_trips_operator_id ON trips (operator_id)"
        ))
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_trips_conductor_id ON trips (conductor_id)"
        ))


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
