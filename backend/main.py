"""SeatDesk FastAPI application: auth/RBAC and booking lifecycle endpoints."""
import logging
import sys
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from seed_data import FMT
except ImportError:  # The timestamp format is also used by the existing database schema.
    FMT = "%Y-%m-%d %H:%M:%S"

INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="IST")

from db import Base, engine, ensure_trip_staff_columns, get_db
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
    ManagedTripCreate,
    ManagedTripResponse,
    ManagedTripUpdate,
    OperatorSummaryResponse,
    RegisterRequest,
    ReleaseStaleHoldsResponse,
    RouteItem,
    StaffUserItem,
    TokenResponse,
    TimetableItem,
    TripItem,
    TripPage,
    UserResponse,
)
from security import create_access_token, get_current_user, hash_password, require_roles, verify_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seatdesk")


def current_desk_time() -> datetime:
    """Return local wall time in IST, matching the naive trip timestamps in the DB."""
    return datetime.now(INDIA_TIMEZONE).replace(tzinfo=None)


def current_desk_timestamp() -> str:
    return current_desk_time().strftime(FMT)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Establish the configured database connection and ensure the schema exists.
    Base.metadata.create_all(bind=engine)
    ensure_trip_staff_columns(engine)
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


def booked_seats_by_trip(db: Session, trips: list[Trip]) -> dict[int, int]:
    trip_ids = [trip.id for trip in trips]
    if not trip_ids:
        return {}
    rows = (
        db.query(Booking.trip_id, func.sum(Booking.seats))
        .filter(
            Booking.trip_id.in_(trip_ids),
            Booking.status.in_(["held", "confirmed", "boarded", "completed"]),
        )
        .group_by(Booking.trip_id)
        .all()
    )
    return {int(trip_id): int(seats) for trip_id, seats in rows}


def to_trip_item(db: Session, trip: Trip, *, booked_seats: int | None = None) -> TripItem:
    if booked_seats is None:
        seats_left = compute_seats_left(db, trip)
    else:
        seats_left = trip.total_seats - booked_seats
    return TripItem(
        id=trip.id,
        origin=trip.route.origin,
        destination=trip.route.destination,
        operator=trip.operator,
        departure_at=trip.departure_at,
        bus_type=trip.bus_type,
        fare_inr=trip.fare_inr,
        seats_left=seats_left,
    )


def to_managed_trip_response(
    db: Session,
    trip: Trip,
    *,
    is_unassigned: bool = False,
    booked_seats: int | None = None,
    conductor_name: str | None = None,
    conductor_loaded: bool = False,
) -> ManagedTripResponse:
    public_trip = to_trip_item(db, trip, booked_seats=booked_seats)
    if not conductor_loaded and trip.conductor_id is not None:
        conductor = db.get(User, trip.conductor_id)
        conductor_name = conductor.full_name if conductor else None
    return ManagedTripResponse(
        **public_trip.model_dump(),
        route_id=trip.route_id,
        operator_id=trip.operator_id,
        conductor_id=trip.conductor_id,
        conductor_name=conductor_name,
        total_seats=trip.total_seats,
        booked_seats=trip.total_seats - public_trip.seats_left,
        is_unassigned=is_unassigned,
    )


def to_managed_trip_responses(
    db: Session, trips: list[Trip], *, unassigned: bool = False
) -> list[ManagedTripResponse]:
    booked = booked_seats_by_trip(db, trips)
    conductor_ids = {trip.conductor_id for trip in trips if trip.conductor_id is not None}
    conductors = (
        {
            user.id: user.full_name
            for user in db.query(User).filter(User.id.in_(conductor_ids)).all()
        }
        if conductor_ids
        else {}
    )
    return [
        to_managed_trip_response(
            db,
            trip,
            is_unassigned=unassigned,
            booked_seats=booked.get(trip.id, 0),
            conductor_name=conductors.get(trip.conductor_id),
            conductor_loaded=True,
        )
        for trip in trips
    ]


def validate_managed_trip_fields(
    db: Session,
    *,
    route_id: int | None = None,
    departure_at: str | None = None,
    conductor_id: int | None = None,
    check_conductor: bool = False,
) -> None:
    if route_id is not None and db.get(Route, route_id) is None:
        raise HTTPException(422, detail="Route not found")
    if departure_at is not None:
        try:
            datetime.strptime(departure_at, FMT)
        except ValueError as exc:
            raise HTTPException(422, detail="Departure must use YYYY-MM-DD HH:MM:SS") from exc
        if departure_at <= current_desk_timestamp():
            raise HTTPException(422, detail="Departure must be in the future")
    if check_conductor and conductor_id is not None:
        conductor = db.get(User, conductor_id)
        if conductor is None or (conductor.role or "").strip().lower() != "conductor":
            raise HTTPException(422, detail="A valid conductor account is required")


def write_booking_notification(
    booking_id: int, trip_id: int, passenger_id: int, seats: int, created_at: str
) -> None:
    path = BACKEND_DIR / "notifications.log"
    with path.open("a", encoding="utf-8") as file:
        file.write(
            f"booking {booking_id}: trip={trip_id} passenger={passenger_id} "
            f"seats={seats} at={created_at}\n"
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
    travel_date: date | None = None,
    max_fare: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = db.query(Trip).join(Route).filter(Trip.departure_at >= current_desk_timestamp())
    if travel_date is not None:
        query = query.filter(
            Trip.departure_at >= f"{travel_date.isoformat()} 00:00:00",
            Trip.departure_at < f"{(travel_date + timedelta(days=1)).isoformat()} 00:00:00",
        )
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
    booked = booked_seats_by_trip(db, trips)
    return TripPage(
        items=[to_trip_item(db, trip, booked_seats=booked.get(trip.id, 0)) for trip in trips],
        total=total,
        page=page,
        limit=limit,
    )


@app.get("/trips/{trip_id}", response_model=TripItem)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = db.query(Trip).options(joinedload(Trip.route)).filter(Trip.id == trip_id).first()
    if trip is None:
        raise HTTPException(404, detail="Trip not found")
    return to_trip_item(db, trip)


@app.get("/operator/routes", response_model=list[RouteItem])
def list_operator_routes(
    _current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    routes = db.query(Route).order_by(Route.origin.asc(), Route.destination.asc()).all()
    return routes


@app.get("/operator/conductors", response_model=list[StaffUserItem])
def list_conductors(
    _current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    return (
        db.query(User)
        .filter(func.lower(User.role) == "conductor")
        .order_by(User.full_name.asc(), User.id.asc())
        .all()
    )


@app.get("/operator/trips", response_model=list[ManagedTripResponse])
def list_operator_trips(
    current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    trips = (
        db.query(Trip)
        .options(joinedload(Trip.route))
        .filter(Trip.operator_id == current_user.id)
        .order_by(Trip.departure_at.asc(), Trip.id.asc())
        .all()
    )
    return to_managed_trip_responses(db, trips)


@app.get("/operator/unassigned-trips", response_model=list[ManagedTripResponse])
def list_unassigned_trips(
    _current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    trips = (
        db.query(Trip)
        .options(joinedload(Trip.route))
        .filter(Trip.operator_id.is_(None))
        .order_by(Trip.departure_at.asc(), Trip.id.asc())
        .all()
    )
    return to_managed_trip_responses(db, trips, unassigned=True)


@app.post("/operator/trips", response_model=ManagedTripResponse, status_code=201)
def create_operator_trip(
    payload: ManagedTripCreate,
    current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    validate_managed_trip_fields(
        db,
        route_id=payload.route_id,
        departure_at=payload.departure_at,
        conductor_id=payload.conductor_id,
        check_conductor=True,
    )
    trip = Trip(
        route_id=payload.route_id,
        operator=payload.operator.strip(),
        operator_id=current_user.id,
        conductor_id=payload.conductor_id,
        departure_at=payload.departure_at,
        bus_type=payload.bus_type.strip(),
        fare_inr=payload.fare_inr,
        total_seats=payload.total_seats,
    )
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return to_managed_trip_response(db, trip)


@app.patch("/operator/trips/{trip_id}", response_model=ManagedTripResponse)
def update_operator_trip(
    trip_id: int,
    payload: ManagedTripUpdate,
    current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    trip = (
        db.query(Trip)
        .options(joinedload(Trip.route))
        .filter(Trip.id == trip_id, Trip.operator_id == current_user.id)
        .with_for_update(of=Trip)
        .first()
    )
    if trip is None:
        raise HTTPException(404, detail="Trip not found")
    updates = payload.model_dump(exclude_unset=True)
    for name, value in updates.items():
        if name != "conductor_id" and value is None:
            raise HTTPException(422, detail=f"{name} cannot be null")
    validate_managed_trip_fields(
        db,
        route_id=updates.get("route_id"),
        departure_at=updates.get("departure_at"),
        conductor_id=updates.get("conductor_id"),
        check_conductor="conductor_id" in updates,
    )
    if "total_seats" in updates:
        booked_seats = trip.total_seats - compute_seats_left(db, trip)
        if updates["total_seats"] < booked_seats:
            raise HTTPException(400, detail=f"Capacity cannot be lower than {booked_seats} booked seats")
    for name, value in updates.items():
        if name in {"operator", "bus_type"} and value is not None:
            value = value.strip()
        setattr(trip, name, value)
    db.commit()
    db.refresh(trip)
    db.expire(trip, ["route"])
    return to_managed_trip_response(db, trip)


@app.post("/operator/trips/{trip_id}/claim", response_model=ManagedTripResponse)
def claim_unassigned_trip(
    trip_id: int,
    current_user: User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    claimed = db.execute(
        update(Trip)
        .where(Trip.id == trip_id, Trip.operator_id.is_(None))
        .values(operator_id=current_user.id)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(404, detail="Unassigned trip not found")
    db.commit()
    trip = (
        db.query(Trip)
        .options(joinedload(Trip.route))
        .filter(Trip.id == trip_id, Trip.operator_id == current_user.id)
        .first()
    )
    return to_managed_trip_response(db, trip)


@app.get("/conductor/trips", response_model=list[ManagedTripResponse])
def list_conductor_trips(
    current_user: User = Depends(require_roles("conductor")),
    db: Session = Depends(get_db),
):
    trips = (
        db.query(Trip)
        .options(joinedload(Trip.route))
        .filter(Trip.conductor_id == current_user.id)
        .order_by(Trip.departure_at.asc(), Trip.id.asc())
        .all()
    )
    return to_managed_trip_responses(db, trips)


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
    now = current_desk_timestamp()
    if trip.departure_at <= now:
        raise HTTPException(409, detail="Trip has already departed")
    seats_left = compute_seats_left(db, trip)
    if payload.seats > seats_left:
        raise HTTPException(409, detail=f"Not enough seats available: only {seats_left} seats left")
    booking = Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=payload.seats,
        amount_inr=payload.seats * trip.fare_inr,
        status="held",
        created_at=now,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    background_tasks.add_task(
        write_booking_notification,
        booking.id,
        booking.trip_id,
        booking.passenger_id,
        booking.seats,
        booking.created_at,
    )
    return booking


@app.get("/bookings", response_model=BookingPage)
def list_bookings(
    booking_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_roles("passenger", "operator", "conductor")),
    db: Session = Depends(get_db),
):
    role = (current_user.role or "").strip().lower()
    query = (
        db.query(Booking)
        .join(Trip, Booking.trip_id == Trip.id)
        .options(
            joinedload(Booking.trip).joinedload(Trip.route),
            joinedload(Booking.passenger),
        )
    )
    if role == "passenger":
        query = query.filter(Booking.passenger_id == current_user.id)
    elif role == "operator":
        query = query.filter(Trip.operator_id == current_user.id)
    else:
        query = query.filter(Trip.conductor_id == current_user.id)
    if booking_status is not None:
        query = query.filter(Booking.status == booking_status)
    total = query.count()
    items = query.order_by(Booking.id.asc()).offset((page - 1) * limit).limit(limit).all()
    return BookingPage(
        items=[
            BookingResponse(
                id=item.id,
                trip_id=item.trip_id,
                passenger_id=item.passenger_id,
                seats=item.seats,
                amount_inr=item.amount_inr,
                status=item.status,
                created_at=item.created_at,
                passenger_name=item.passenger.full_name,
                origin=item.trip.route.origin,
                destination=item.trip.route.destination,
                departure_at=item.trip.departure_at,
                operator=item.trip.operator,
                bus_type=item.trip.bus_type,
            )
            for item in items
        ],
        total=total,
        page=page,
        limit=limit,
    )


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
        raise HTTPException(409, detail="Only held bookings can be paid")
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
    role = (current_user.role or "").strip().lower()
    if role == "operator" and booking.trip.operator_id != current_user.id:
        raise HTTPException(404, detail="Booking not found")
    if role == "conductor" and booking.trip.conductor_id != current_user.id:
        raise HTTPException(404, detail="Booking not found")
    allowed = {("confirmed", "boarded"), ("boarded", "completed")}
    if (booking.status, payload.status) not in allowed:
        raise HTTPException(409, detail=f"Cannot change status from {booking.status} to {payload.status}")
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
    trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
    if trip is None:
        raise HTTPException(404, detail="Trip not found")
    if trip.departure_at <= current_desk_timestamp():
        raise HTTPException(409, detail="Bookings for departed trips cannot be cancelled")
    if booking.status not in {"held", "confirmed"}:
        raise HTTPException(409, detail="Only held or confirmed bookings can be cancelled")
    refund_inr = 0
    if booking.status == "confirmed":
        hours = hours_until(trip.departure_at, current_desk_timestamp())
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
    ledger_totals = (
        db.query(Ledger.entry_type, func.coalesce(func.sum(Ledger.amount_inr), 0))
        .join(Booking, Ledger.booking_id == Booking.id)
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Ledger.entry_type.in_(["charge", "refund"]), Trip.operator_id == current_user.id)
        .group_by(Ledger.entry_type)
        .all()
    )
    totals_by_type = {entry_type: int(amount) for entry_type, amount in ledger_totals}
    status_rows = (
        db.query(Booking.status, func.count(Booking.id))
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Trip.operator_id == current_user.id)
        .group_by(Booking.status)
        .all()
    )
    bookings_by_status = {row[0]: int(row[1]) for row in status_rows if row[1] > 0}
    route_rows = (
        db.query(Route.id, Route.origin, Route.destination, func.coalesce(func.sum(Booking.seats), 0).label("seats"))
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .filter(Trip.operator_id == current_user.id)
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
        revenue_inr=totals_by_type.get("charge", 0) - totals_by_type.get("refund", 0),
        bookings_by_status=bookings_by_status,
        busiest_route=busiest_route,
        busiest_route_seats=busiest_route_seats,
    )


@app.post("/operator/release-stale-holds", response_model=ReleaseStaleHoldsResponse)
def release_stale_holds(
    current_user: User = Depends(require_roles("operator")), db: Session = Depends(get_db)
):
    cutoff = (current_desk_time() - timedelta(minutes=15)).strftime(FMT)
    stale = (
        db.query(Booking)
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Booking.status == "held", Booking.created_at < cutoff)
        .filter(Trip.operator_id == current_user.id)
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
        .filter(Trip.route_id == route_id, Trip.departure_at >= current_desk_timestamp())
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
    query = db.query(Trip).join(Route).filter(Trip.departure_at >= current_desk_timestamp())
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

