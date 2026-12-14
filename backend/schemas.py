"""Validated API request and response models. Password hashes are never serialized."""
from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str
    full_name: str = Field(..., min_length=1, max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if len(value) > 255 or not re.fullmatch(
            r"[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+",
            value,
            re.IGNORECASE,
        ):
            raise ValueError("A valid email address is required")
        return value

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Full name is required")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str


class TripItem(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int


class TripPage(BaseModel):
    items: list[TripItem]
    total: int
    page: int
    limit: int


class RouteItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    origin: str
    destination: str
    distance_km: int


class StaffUserItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str


class ManagedTripResponse(TripItem):
    route_id: int
    operator_id: int | None
    conductor_id: int | None
    conductor_name: str | None = None
    total_seats: int
    booked_seats: int
    is_unassigned: bool = False


class ManagedTripCreate(BaseModel):
    route_id: int
    operator: str = Field(..., min_length=1, max_length=50)
    departure_at: str = Field(..., min_length=19, max_length=19)
    bus_type: str = Field(..., min_length=1, max_length=20)
    fare_inr: int = Field(..., gt=0)
    total_seats: int = Field(..., ge=1, le=100)
    conductor_id: int | None = None


class ManagedTripUpdate(BaseModel):
    route_id: int | None = None
    operator: str | None = Field(default=None, min_length=1, max_length=50)
    departure_at: str | None = Field(default=None, min_length=19, max_length=19)
    bus_type: str | None = Field(default=None, min_length=1, max_length=20)
    fare_inr: int | None = Field(default=None, gt=0)
    total_seats: int | None = Field(default=None, ge=1, le=100)
    conductor_id: int | None = None


class BookingCreate(BaseModel):
    trip_id: int
    seats: int = Field(..., ge=1, le=6)


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str
    passenger_name: str | None = None
    origin: str | None = None
    destination: str | None = None
    departure_at: str | None = None
    operator: str | None = None
    bus_type: str | None = None


class BookingPage(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    limit: int


class BookingStatusUpdate(BaseModel):
    status: Literal["boarded", "completed"]


class CancelResponse(BaseModel):
    id: int
    status: str
    refund_inr: int


class OperatorSummaryResponse(BaseModel):
    revenue_inr: int
    bookings_by_status: dict[str, int]
    busiest_route: str
    busiest_route_seats: int


class ReleaseStaleHoldsResponse(BaseModel):
    released: int
    booking_ids: list[int]


class TimetableItem(BaseModel):
    trip_id: int
    operator: str
    departure_at: str


class TripQuery(BaseModel):
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None


class AISearchRequest(BaseModel):
    query: str


class AISearchResponse(BaseModel):
    parsed: TripQuery
    total: int
    trips: list[TripItem]


class AdvisorySearchResult(BaseModel):
    id: int
    title: str
    score: float
