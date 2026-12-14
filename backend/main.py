"""SeatDesk FastAPI application: auth/RBAC and booking lifecycle endpoints."""
import logging
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from seed_data import DESK_NOW, FMT
except ImportError:  # Allows the API to start before the supplied root helper is added.
    DESK_NOW = "2026-12-01 09:00:00"
    FMT = "%Y-%m-%d %H:%M:%S"

from db import Base, engine, get_db
from algo import cosine_similarity, merge_sorted
from llm_client import LLMParseError, extract_trip_query
from models import Booking, Ledger, Route, Trip, User
from schemas import (
    AISearchRequest,
    AISearchResponse,
    AdvisorySearchResult,
    BookingCreate,
    BookingPage,
    BookingResponse,
    BookingStatusUpdate,
    CancelResponse,
    LoginRequest,
    OperatorSummaryResponse,
    RegisterRequest,
    ReleaseStaleHoldsResponse,
    TokenResponse,
    TimetableItem,
    TripItem,
    TripPage,
    UserResponse,
)
from security import create_access_token, get_current_user, hash_password, require_roles, verify_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seatdesk")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Establish the configured database connection and ensure the schema exists.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="SeatDesk API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "https://seatdesk-frontend-nine.vercel.app",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.6f}"
    logger.info("%s %s -> %s (%.6fs)", request.method, request.url.path, response.status_code, elapsed)
    return response


def hours_until(departure_at: str, now: str) -> float:
    return (datetime.strptime(departure_at, FMT) - datetime.strptime(now, FMT)).total_seconds() / 3600


def compute_seats_left(db: Session, trip: Trip) -> int:
    booked = (
        db.query(func.coalesce(func.sum(Booking.seats), 0))
        .filter(
            Booking.trip_id == trip.id,
            Booking.status.in_(["held", "confirmed", "boarded", "completed"]),
        )
        .scalar()
    )
    return trip.total_seats - int(booked)


def to_trip_item(db: Session, trip: Trip) -> TripItem:
    return TripItem(
        id=trip.id,
        origin=trip.route.origin,
        destination=trip.route.destination,
        operator=trip.operator,
        departure_at=trip.departure_at,
        bus_type=trip.bus_type,
        fare_inr=trip.fare_inr,
        seats_left=compute_seats_left(db, trip),
    )


def write_booking_notification(booking_id: int, trip_id: int, passenger_id: int, seats: int) -> None:
    path = BACKEND_DIR / "notifications.log"
    with path.open("a", encoding="utf-8") as file:
        file.write(
            f"booking {booking_id}: trip={trip_id} passenger={passenger_id} "
            f"seats={seats} at={DESK_NOW}\n"
        )


def get_booking_or_404(db: Session, booking_id: int) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(404, detail="Booking not found")
    return booking


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(400, detail="Email already registered")
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role="passenger",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, detail="Email already registered")
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, detail="Wrong email or password")
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@app.get("/auth/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@app.get("/trips", response_model=TripPage)
def list_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = db.query(Trip).join(Route).filter(Trip.departure_at >= DESK_NOW)
    if origin is not None:
        query = query.filter(func.lower(Route.origin) == origin.lower())
    if destination is not None:
        query = query.filter(func.lower(Route.destination) == destination.lower())
    if bus_type is not None:
        query = query.filter(func.lower(Trip.bus_type) == bus_type.lower())
    if max_fare is not None:
        query = query.filter(Trip.fare_inr <= max_fare)
    total = query.count()
    trips = query.options(joinedload(Trip.route)).order_by(Trip.id.asc()).offset((page - 1) * limit).limit(limit).all()
    return TripPage(items=[to_trip_item(db, trip) for trip in trips], total=total, page=page, limit=limit)


@app.get("/trips/{trip_id}", response_model=TripItem)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = db.query(Trip).options(joinedload(Trip.route)).filter(Trip.id == trip_id).first()
    if trip is None:
        raise HTTPException(404, detail="Trip not found")
    return to_trip_item(db, trip)


@app.post("/bookings", response_model=BookingResponse, status_code=201)
def create_booking(
    payload: BookingCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    # FOR UPDATE serializes inventory checks for concurrent requests on PostgreSQL.
    trip = db.query(Trip).filter(Trip.id == payload.trip_id).with_for_update().first()
    if trip is None:
        raise HTTPException(404, detail="Trip not found")
    if trip.departure_at < DESK_NOW:
        raise HTTPException(400, detail="Trip has already departed")
    seats_left = compute_seats_left(db, trip)
    if payload.seats > seats_left:
        raise HTTPException(400, detail=f"Not enough seats available: only {seats_left} seats left")
    booking = Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=payload.seats,
        amount_inr=payload.seats * trip.fare_inr,
        status="held",
        created_at=DESK_NOW,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    background_tasks.add_task(write_booking_notification, booking.id, booking.trip_id, booking.passenger_id, booking.seats)
    return booking


@app.get("/bookings", response_model=BookingPage)
def list_bookings(
    booking_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_roles("passenger", "operator")),
    db: Session = Depends(get_db),
):
    query = db.query(Booking)
    if current_user.role == "passenger":
        query = query.filter(Booking.passenger_id == current_user.id)
    if booking_status is not None:
        query = query.filter(Booking.status == booking_status)
    total = query.count()
    items = query.order_by(Booking.id.asc()).offset((page - 1) * limit).limit(limit).all()
    return BookingPage(items=items, total=total, page=page, limit=limit)


@app.post("/bookings/{booking_id}/pay", response_model=BookingResponse)
def pay_booking(
    booking_id: int,
    current_user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    if booking.passenger_id != current_user.id:
        raise HTTPException(403, detail="Not your booking")
    if booking.status != "held":
        raise HTTPException(400, detail="Only held bookings can be paid")
    booking.status = "confirmed"
    db.add(Ledger(booking_id=booking.id, entry_type="charge", amount_inr=booking.amount_inr))
    db.commit()
    db.refresh(booking)
    return booking


@app.patch("/bookings/{booking_id}/status", response_model=BookingResponse)
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdate,
    current_user: User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    allowed = {("confirmed", "boarded"), ("boarded", "completed")}
    if (booking.status, payload.status) not in allowed:
        raise HTTPException(400, detail=f"Cannot change status from {booking.status} to {payload.status}")
    booking.status = payload.status
    db.commit()
    db.refresh(booking)
    return booking


@app.post("/bookings/{booking_id}/cancel", response_model=CancelResponse)
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    if booking.passenger_id != current_user.id:
        raise HTTPException(403, detail="Not your booking")
    if booking.status not in {"held", "confirmed"}:
        raise HTTPException(400, detail="Only held or confirmed bookings can be cancelled")
    refund_inr = 0
    if booking.status == "confirmed":
        trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
        hours = hours_until(trip.departure_at, DESK_NOW)
        percentage = 90 if hours >= 24 else 50 if hours >= 12 else 0
        refund_inr = booking.amount_inr * percentage // 100
        if refund_inr > 0:
            db.add(Ledger(booking_id=booking.id, entry_type="refund", amount_inr=refund_inr))
    booking.status = "cancelled"
    db.commit()
    return CancelResponse(id=booking.id, status="cancelled", refund_inr=refund_inr)


@app.get("/operator/summary", response_model=OperatorSummaryResponse)
def operator_summary(
    current_user: User = Depends(require_roles("operator")), db: Session = Depends(get_db)
):
    charges = db.query(func.coalesce(func.sum(Ledger.amount_inr), 0)).filter(Ledger.entry_type == "charge").scalar()
    refunds = db.query(func.coalesce(func.sum(Ledger.amount_inr), 0)).filter(Ledger.entry_type == "refund").scalar()
    status_rows = db.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all()
    bookings_by_status = {row[0]: int(row[1]) for row in status_rows if row[1] > 0}
    route_rows = (
        db.query(Route.id, Route.origin, Route.destination, func.coalesce(func.sum(Booking.seats), 0).label("seats"))
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .filter(Booking.status != "cancelled")
        .group_by(Route.id, Route.origin, Route.destination)
        .order_by(func.sum(Booking.seats).desc(), Route.id.asc())
        .all()
    )
    if route_rows:
        top = route_rows[0]
        busiest_route, busiest_route_seats = f"{top[1]} to {top[2]}", int(top[3])
    else:
        busiest_route, busiest_route_seats = "", 0
    return OperatorSummaryResponse(
        revenue_inr=int(charges) - int(refunds),
        bookings_by_status=bookings_by_status,
        busiest_route=busiest_route,
        busiest_route_seats=busiest_route_seats,
    )


@app.post("/operator/release-stale-holds", response_model=ReleaseStaleHoldsResponse)
def release_stale_holds(
    current_user: User = Depends(require_roles("operator")), db: Session = Depends(get_db)
):
    cutoff = (datetime.strptime(DESK_NOW, FMT) - timedelta(minutes=15)).strftime(FMT)
    stale = (
        db.query(Booking)
        .filter(Booking.status == "held", Booking.created_at < cutoff)
        .order_by(Booking.id.asc())
        .all()
    )
    ids = [booking.id for booking in stale]
    for booking in stale:
        booking.status = "cancelled"
    db.commit()
    return ReleaseStaleHoldsResponse(released=len(ids), booking_ids=ids)


@app.get("/routes/{route_id}/timetable", response_model=list[TimetableItem])
def route_timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db),
):
    if db.get(Route, route_id) is None:
        raise HTTPException(404, detail="Route not found")
    trips = (
        db.query(Trip)
        .filter(Trip.route_id == route_id, Trip.departure_at >= DESK_NOW)
        .all()
    )
    list_a = sorted(
        [TimetableItem(trip_id=t.id, operator=t.operator, departure_at=t.departure_at)
         for t in trips if t.operator == operator_a],
        key=lambda item: item.departure_at,
    )
    list_b = sorted(
        [TimetableItem(trip_id=t.id, operator=t.operator, departure_at=t.departure_at)
         for t in trips if t.operator == operator_b],
        key=lambda item: item.departure_at,
    )
    return merge_sorted(list_a, list_b, key=lambda item: item.departure_at)


@app.post("/ai/search", response_model=AISearchResponse)
def ai_search(payload: AISearchRequest, db: Session = Depends(get_db)):
    try:
        parsed = extract_trip_query(payload.query)
    except LLMParseError as exc:
        raise HTTPException(502, detail=str(exc))
    query = db.query(Trip).join(Route).filter(Trip.departure_at >= DESK_NOW)
    if parsed.origin is not None:
        query = query.filter(func.lower(Route.origin) == parsed.origin.lower())
    if parsed.destination is not None:
        query = query.filter(func.lower(Route.destination) == parsed.destination.lower())
    if parsed.bus_type is not None:
        query = query.filter(func.lower(Trip.bus_type) == parsed.bus_type.lower())
    if parsed.max_fare_inr is not None:
        query = query.filter(Trip.fare_inr <= parsed.max_fare_inr)
    total = query.count()
    trips = query.options(joinedload(Trip.route)).order_by(Trip.id.asc()).limit(5).all()
    return AISearchResponse(
        parsed=parsed,
        total=total,
        trips=[to_trip_item(db, trip) for trip in trips],
    )


@app.get("/advisories/search", response_model=list[AdvisorySearchResult])
def search_advisories(
    q: str = Query(..., min_length=3),
    top_k: int = Query(default=3, ge=1, le=8),
):
    try:
        from advisories import ADVISORIES
        from mock_llm import mock_embed
    except ImportError as exc:
        raise HTTPException(503, detail="Supplied advisories.py and mock_llm.py are required") from exc

    query_vector = mock_embed(q)
    scored = []
    for advisory in ADVISORIES:
        document_vector = mock_embed(advisory["title"] + " " + advisory["text"])
        score = cosine_similarity(query_vector, document_vector)
        scored.append(
            AdvisorySearchResult(
                id=advisory["id"], title=advisory["title"], score=round(score, 4)
            )
        )
    scored.sort(key=lambda item: (-item.score, item.id))
    return scored[:top_k]
