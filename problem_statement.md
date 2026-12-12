# SeatDesk — Full Project Problem Statement

## A Secured Seat-Booking Desk for Intercity Bus Travel

---

# 1. Project Overview

**Project Name:** SeatDesk  
**Project Type:** Full-Stack Web Application  
**Domain:** Intercity Bus Ticket Booking  
**Total Duration:** 10 Days  
**Total Marks:** 100  
**Repository:** One public GitHub repository  
**Default Database:** SQLite  
**Backend:** Python, FastAPI, SQLAlchemy  
**Frontend:** HTML, CSS and JavaScript

## 1.1 Background

Imagine a bus-booking platform similar to redBus. Passengers should be able to search for available intercity bus trips, view fares and seat availability, book seats, make payments, and cancel bookings.

Operators should be able to monitor bookings, release expired seat holds and view operational summaries. Conductors should be able to mark passengers as boarded and complete journeys.

SeatDesk is a fictional, educational implementation of this scenario.

**Important:** All data is synthetic. Do not use real redBus data, pricing, policies or proprietary information.

## 1.2 Project Objective

Build a secured, full-stack bus seat-booking application with:

- A relational database for users, routes, trips, bookings and financial transactions.
- Secure user registration and login using JWT authentication.
- Role-based authorization for passengers, operators and conductors.
- Trip searching, filtering and pagination.
- Seat booking, payment confirmation and cancellation.
- Seat inventory management.
- Operator summaries and stale-hold release.
- Algorithm implementations for sorting, searching and pair calculations.
- An offline AI-style natural-language trip search.
- Semantic policy search using vector embeddings.
- A responsive browser-based frontend.
- Complete documentation and verification evidence.

## 1.3 Project Parts and Marks

| Part      | Description                                           |   Marks |
| --------- | ----------------------------------------------------- | ------: |
| Part A    | Seat-Inventory Database, Models, Seed and SQL Reports |      20 |
| Part B    | Secured Booking API                                   |      35 |
| Part C    | Algorithms Toolkit and Assistant Layer                |      20 |
| Part D    | Browser Client, README and Repository Hygiene         |      25 |
| **Total** |                                                       | **100** |

All four parts must work together in one repository.

---

# 2. Technical Requirements

## 2.1 Backend Technology

- Python 3.11+
- FastAPI
- SQLAlchemy 2.x
- Pydantic v2
- PostgreSQL or SQLite
- JWT authentication
- bcrypt password hashing
- python-dotenv
- Uvicorn

## 2.2 Allowed Python Packages

The following libraries are permitted:

| Package          | Purpose                            |
| ---------------- | ---------------------------------- |
| Standard library | Core Python functionality          |
| fastapi          | REST API                           |
| uvicorn          | API server                         |
| sqlalchemy 2.x   | ORM and database operations        |
| pydantic v2      | Request and response validation    |
| python-dotenv    | Environment variables              |
| bcrypt           | Password hashing                   |
| httpx            | FastAPI TestClient testing         |
| psycopg          | Optional PostgreSQL connection     |
| PyJWT            | JWT authentication                 |
| google-genai     | Optional hosted Gemini integration |

Do not introduce unnecessary third-party packages.

The browser frontend must use plain HTML, CSS and JavaScript.

## 2.3 Important Project Rules

1. SQLite must work without a paid service or external account.
2. PostgreSQL is optional.
3. Hosted AI integration is optional.
4. All required Part C functionality must work offline.
5. API keys and secrets must be stored in environment variables.
6. Never commit `.env` or actual secrets.
7. Use the supplied `seed_data.py`, `mock_llm.py` and `advisories.py` files without modifying them.
8. The application must work from a clean GitHub clone.
9. The grader must be able to follow the README commands.
10. The user must understand the code, even if an AI coding assistant is used.

## 2.4 Time Handling

The project uses a fixed reference time:

`2026-12-01 09:00:00`

This is defined by:

```python
DESK_NOW = "2026-12-01 09:00:00"
```

All booking-related time decisions must use `DESK_NOW`, not the computer's current date or time.

JWT expiration is the exception: it must use real UTC wall-clock time.

All database timestamps use:

```python
FMT = "%Y-%m-%d %H:%M:%S"
```

They are stored as `String(19)` in the format:

`YYYY-MM-DD HH:MM:SS`

This format allows chronological string comparisons and sorting.

---

# PART A — SEAT-INVENTORY DATABASE, MODELS, SEED AND SQL REPORTS

**Marks: 20**

# 3. Database Design

Create a relational database containing five tables:

1. users
2. routes
3. trips
4. bookings
5. ledger

## 3.1 Users Table

| Column        | Type        | Constraints                 |
| ------------- | ----------- | --------------------------- |
| id            | Integer     | Primary Key                 |
| email         | String(255) | Unique, Not Null            |
| password_hash | String(255) | Not Null                    |
| full_name     | String(100) | Not Null                    |
| role          | String(20)  | Not Null, default passenger |

Allowed roles:

- passenger
- operator
- conductor

Passwords must never be stored in plain text.

## 3.2 Routes Table

| Column      | Type       | Constraints |
| ----------- | ---------- | ----------- |
| id          | Integer    | Primary Key |
| origin      | String(50) | Not Null    |
| destination | String(50) | Not Null    |
| distance_km | Integer    | Not Null    |

## 3.3 Trips Table

| Column       | Type       | Constraints             |
| ------------ | ---------- | ----------------------- |
| id           | Integer    | Primary Key             |
| route_id     | Integer    | Foreign Key → routes.id |
| operator     | String(50) | Not Null                |
| departure_at | String(19) | Not Null                |
| bus_type     | String(20) | Not Null                |
| fare_inr     | Integer    | Not Null                |
| total_seats  | Integer    | Not Null                |

Each trip belongs to one route.

## 3.4 Bookings Table

| Column       | Type       | Constraints            |
| ------------ | ---------- | ---------------------- |
| id           | Integer    | Primary Key            |
| trip_id      | Integer    | Foreign Key → trips.id |
| passenger_id | Integer    | Foreign Key → users.id |
| seats        | Integer    | Not Null               |
| amount_inr   | Integer    | Not Null               |
| status       | String(20) | Default held           |
| created_at   | String(19) | Not Null               |

Allowed booking statuses:

- held
- confirmed
- boarded
- completed
- cancelled

## 3.5 Ledger Table

| Column     | Type       | Constraints               |
| ---------- | ---------- | ------------------------- |
| id         | Integer    | Primary Key               |
| booking_id | Integer    | Foreign Key → bookings.id |
| entry_type | String(10) | charge or refund          |
| amount_inr | Integer    | Not Null                  |

The ledger records financial charges and refunds.

## 3.6 Seat Inventory Calculation

Available seats must be calculated from the bookings table.

The following statuses occupy seats:

- held
- confirmed
- boarded
- completed

Cancelled bookings release seats.

Formula:

```text
seats_left =
total_seats -
SUM(seats for bookings with status in
held, confirmed, boarded, completed)
```

Cancelled bookings must not be counted in occupied inventory.

---

# 4. Supplied Seed Data

The supplied `seed_data.py` must be copied and used without modification.

It provides deterministic synthetic data.

## 4.1 Fixed Configuration

```python
FMT = "%Y-%m-%d %H:%M:%S"

DESK_NOW = "2026-12-01 09:00:00"

DEMO_PASSWORD = "SeatDesk@2026"
```

## 4.2 Routes

The supplied route list:

| Origin    | Destination | Distance |
| --------- | ----------- | -------: |
| Bengaluru | Chennai     |   346 km |
| Chennai   | Bengaluru   |   346 km |
| Bengaluru | Hyderabad   |   570 km |
| Hyderabad | Bengaluru   |   570 km |
| Pune      | Mumbai      |   150 km |
| Mumbai    | Pune        |   150 km |
| Mumbai    | Goa         |   590 km |
| Goa       | Mumbai      |   590 km |
| Pune      | Goa         |   450 km |
| Hyderabad | Pune        |   560 km |

## 4.3 Operators

- Coastline Express
- Highway Kings

## 4.4 Bus Types

| Bus Type      | Base Fare per km | Total Seats |
| ------------- | ---------------: | ----------: |
| AC Sleeper    |             ₹260 |          30 |
| AC Seater     |             ₹190 |          40 |
| Non-AC Seater |             ₹130 |          44 |

The seed generator uses its deterministic random generator and supplied fare calculation to produce the final trip fares.

## 4.5 Seed Dataset Counts

| Entity         | Count |
| -------------- | ----: |
| Users          |    20 |
| Routes         |    10 |
| Trips          |    50 |
| Bookings       |   110 |
| Ledger entries |   102 |

Expected booking statuses:

| Status    | Count |
| --------- | ----: |
| Confirmed |    62 |
| Cancelled |    18 |
| Completed |    16 |
| Held      |    14 |

Initial booking amount: ₹2,27,670.

Initial ledger:

| Entry Type      | Count |        Amount |
| --------------- | ----: | ------------: |
| Charge          |    90 |     ₹1,95,670 |
| Refund          |    12 |       ₹12,965 |
| **Net Revenue** |       | **₹1,82,705** |

The final trip, trip ID 50, has no bookings.

The first trip of every route has already departed relative to `DESK_NOW`.

The seed generator uses:

```python
rng = random.Random(2606)
```

It must produce the same data every time.

## 4.6 Demo Users

| User ID | Email                       | Role      |
| ------: | --------------------------- | --------- |
|       1 | ops.manager@seatdesk.test   | operator  |
|       2 | ops.lead@seatdesk.test      | operator  |
|       3 | conductor.one@seatdesk.test | conductor |
|       4 | conductor.two@seatdesk.test | conductor |
|    5–20 | Passenger demo accounts     | passenger |

Passenger email addresses use the first name in lowercase followed by `@mail.test`.

All supplied demo accounts use:

`SeatDesk@2026`

The seed loader must hash this password using bcrypt before storing it.

---

# 5. Database Implementation

## 5.1 db.py

Create the SQLAlchemy database configuration.

Requirements:

- Read `DATABASE_URL` from environment variables.
- Load environment variables using python-dotenv.
- Default to:

```text
sqlite:///./seatdesk.db
```

- Create the SQLAlchemy engine.
- Create `SessionLocal`.
- Create declarative `Base`.
- Implement `get_db()` as a generator.
- Always close the database session in a `finally` block.

## 5.2 models.py

Create one SQLAlchemy model for each database table.

Requirements:

- Use SQLAlchemy 2.x.
- Use `mapped_column()` for every database column.
- Define primary keys.
- Define foreign keys.
- Define relationships.

Required relationships:

- Trip → Route
- Booking → Trip

The booking also references its passenger user, and the ledger references its booking.

## 5.3 load_seed.py

Create a seed-loading script.

The `load()` function must:

1. Drop existing tables.
2. Recreate all tables.
3. Call `seed_data.build()`.
4. Insert users.
5. Insert routes.
6. Insert trips.
7. Insert bookings.
8. Insert ledger entries.
9. Preserve supplied IDs.
10. Hash the demo passwords using bcrypt.

Insert parent records before child records.

Running the script twice must recreate the same database.

Expected output:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

The loader must call `build()` directly. The generated `seed.json` file is not required by the loader.

If PostgreSQL is used with explicit IDs, reset sequences after insertion using `setval()` and `pg_get_serial_sequence()` for all relevant tables.

SQLite does not require this sequence reset.

---

# 6. SQL Reports

Create:

`sql/reports.sql`

The SQL file must contain five reports: R1–R5.

## R1 — Route Booking Summary

Return:

- Origin
- Destination
- Booking count
- Total booked seats
- Total booking amount

Exclude cancelled bookings.

Use joins between routes, trips and bookings.

Group results by route.

Expected output:

| Origin    | Destination | Bookings | Seats | Amount |
| --------- | ----------- | -------: | ----: | -----: |
| Bengaluru | Chennai     |        6 |    24 |  16440 |
| Bengaluru | Hyderabad   |       11 |    27 |  33070 |
| Chennai   | Bengaluru   |        9 |    21 |  12230 |
| Goa       | Mumbai      |       16 |    38 |  37440 |
| Hyderabad | Bengaluru   |        7 |    21 |  27900 |
| Hyderabad | Pune        |       10 |    18 |  14220 |
| Mumbai    | Goa         |        7 |    17 |  15450 |
| Mumbai    | Pune        |       10 |    29 |   9730 |
| Pune      | Goa         |        8 |    24 |  22100 |
| Pune      | Mumbai      |        8 |    21 |   6620 |

## R2 — Bus Types with Revenue Above ₹60,000

Group bookings by bus type.

Calculate the total amount from non-cancelled bookings.

Return only bus types whose total amount is greater than ₹60,000.

Expected:

| Bus Type   | Revenue |
| ---------- | ------: |
| AC Seater  |   67750 |
| AC Sleeper |   70000 |

Non-AC Seater is excluded because its revenue is ₹57,450.

Use `GROUP BY` and `HAVING`.

## R3 — Trips Without Bookings

Return all trips with no booking of any status.

Required columns:

- Trip ID
- Origin
- Destination
- Bookings count

Use a `LEFT JOIN` from trips to bookings.

Use:

```sql
COUNT(bookings.id)
```

Do not use `COUNT(*)`.

Expected:

| Trip ID | Origin    | Destination | Bookings |
| ------: | --------- | ----------- | -------: |
|      13 | Bengaluru | Hyderabad   |        0 |
|      17 | Hyderabad | Bengaluru   |        0 |
|      20 | Hyderabad | Bengaluru   |        0 |
|      50 | Hyderabad | Pune        |        0 |

Explanation for README:

- An inner join between trips and bookings returns 46 trips.
- A left join retains all trips.
- `COUNT(*)` would return 1 for an unmatched trip because the left join produces one NULL-extended row.
- `COUNT(bookings.id)` returns zero because the booking ID is NULL.

## R4 — Stale Held Bookings

Find held bookings created before:

`2026-12-01 08:45:00`

Return:

- Booking ID
- Created timestamp

Expected booking IDs:

```text
8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107
```

Examples:

- Booking 8: `2026-12-01 08:40:00`
- Booking 11: `2026-12-01 08:02:00`

## R5 — Ledger Summary

Group ledger entries by entry type.

Return:

- Entry type
- Number of entries
- Total amount

Expected:

| Entry Type | Count | Amount |
| ---------- | ----: | -----: |
| charge     |    90 | 195670 |
| refund     |    12 |  12965 |

Net revenue:

`195670 - 12965 = 182705`

---

# PART B — SECURED BOOKING API

**Marks: 35**

# 7. Backend Project Configuration

Create:

- `requirements.txt`
- `.env`
- `.env.example`
- `.gitignore`

The actual `.env` file must not be committed.

The `.env.example` file must work when copied to `.env`.

Required configuration keys:

```env
DATABASE_URL=sqlite:///./seatdesk.db
JWT_SECRET=development-only-secret-at-least-32-characters
JWT_EXPIRE_MINUTES=60
LLM_MODE=mock
GEMINI_API_KEY=
```

Use pinned dependency versions.

Reference package versions:

| Package       | Reference Version |
| ------------- | ----------------- |
| Python        | 3.11.16           |
| FastAPI       | 0.165.0           |
| Starlette     | 1.10.0            |
| SQLAlchemy    | 2.1.9             |
| Pydantic      | 2.14.4            |
| bcrypt        | 5.0.0             |
| PyJWT         | 2.15.1            |
| python-dotenv | 1.2.4             |
| Uvicorn       | 0.54.0            |
| httpx         | 0.28.1            |

Pin the versions actually used.

Use FastAPI version 0.122 or higher if relying on HTTPBearer, or implement the required 401 behaviour with a custom dependency.

Run the API using:

```bash
uvicorn main:app --port 8000
```

---

# 8. Backend Architecture

Keep responsibilities separated.

Recommended files:

```text
app/
    main.py
    db.py
    models.py
    schemas.py
    security.py
    dependencies.py
    services/
```

The application architecture must separate:

- Main application and CORS
- Routes and HTTP status handling
- Authentication dependencies
- Request and response validation
- Business rules
- Database models and sessions

Business logic must not be placed entirely inside route handlers.

Every endpoint returning a database row must have an appropriate response model.

Never expose `password_hash` in API responses.

---

# 9. Authentication and Security

## 9.1 Password Handling

- Hash passwords using bcrypt.
- Never store plaintext passwords.
- Never return password hashes.
- Registration passwords must be at least 8 characters.
- Registration passwords must not exceed 72 bytes.

## 9.2 JWT Authentication

Use JWT with HS256.

JWT payload must include:

- User ID
- User role
- Expiration

If using the standard `sub` claim, store the user ID as a string and convert it back to an integer after decoding.

Use:

`JWT_EXPIRE_MINUTES`

for token expiration.

JWT expiration must use real UTC time.

Invalid signature, altered payload, expired token or invalid token must return:

HTTP 401.

Use the Bearer authorization scheme.

## 9.3 Authorization

Implement one reusable authentication dependency that resolves the authenticated user.

Build role-specific authorization checks on top of that dependency.

Required permissions must be enforced on the server, not merely hidden in the frontend.

## 9.4 Standard Error Format

API errors must use:

```json
{
  "detail": "Error message"
}
```

Use the required HTTP status codes for each endpoint.

---

# 10. API Endpoints

## 10.1 Health

### GET /health

Access: Anyone.

Expected:

HTTP 200

```json
{
  "status": "ok"
}
```

## 10.2 Registration

### POST /auth/register

Access: Anyone.

Request:

```json
{
  "email": "new.user@mail.test",
  "password": "Passw0rd!",
  "full_name": "New User"
}
```

Success:

HTTP 201

```json
{
  "access_token": "...",
  "token_type": "bearer"
}
```

Requirements:

- Role must always be passenger.
- Do not accept a role field from the registration request.
- Duplicate email returns 400.
- Password shorter than 8 characters returns 422.
- Password longer than 72 bytes returns 422.
- Missing required fields return 422.
- Use JSON, not form data.

Use a plain string for email rather than EmailStr, because `.test` is a reserved domain and the supplied demo emails must be accepted.

## 10.3 Login

### POST /auth/login

Access: Anyone.

Request:

```json
{
  "email": "aarav@mail.test",
  "password": "SeatDesk@2026"
}
```

Success:

HTTP 200

```json
{
  "access_token": "...",
  "token_type": "bearer"
}
```

Incorrect email or password:

HTTP 401

Exact error:

```text
Wrong email or password
```

The same error must be returned for an unknown email and an incorrect password.

A password longer than 72 bytes must be treated as an incorrect password and must not cause an internal server error.

## 10.4 Current User

### GET /auth/me

Access: Any authenticated user.

Success:

HTTP 200

Example:

```json
{
  "id": 5,
  "email": "aarav@mail.test",
  "full_name": "Aarav Rao",
  "role": "passenger"
}
```

Missing, invalid or expired token:

HTTP 401.

Never return `password_hash`.

---

# 11. Trip APIs

## 11.1 List Trips

### GET /trips

Access: Public.

Return only trips with:

`departure_at >= DESK_NOW`

Default sorting:

`id ASC`

Supported query parameters:

| Parameter   | Behaviour                     |
| ----------- | ----------------------------- |
| origin      | Case-insensitive exact match  |
| destination | Case-insensitive exact match  |
| bus_type    | Case-insensitive exact match  |
| max_fare    | Positive integer maximum fare |
| page        | Default 1, minimum 1          |
| limit       | Default 10, range 1–50        |

Response format:

```json
{
  "items": [],
  "total": 40,
  "page": 1,
  "limit": 10
}
```

Each trip item:

```json
{
  "id": 2,
  "origin": "Bengaluru",
  "destination": "Chennai",
  "operator": "Highway Kings",
  "departure_at": "2026-12-01 18:00:00",
  "bus_type": "AC Sleeper",
  "fare_inr": 920,
  "seats_left": 26
}
```

Invalid query parameters return 422.

## 11.2 Trip Details

### GET /trips/{trip_id}

Access: Public.

Return one trip, including trips that have already departed.

Use the same trip-item response shape as GET `/trips`.

Unknown trip:

HTTP 404.

---

# 12. Booking APIs

## 12.1 Create Booking

### POST /bookings

Access: Passenger only.

Request:

```json
{
  "trip_id": 22,
  "seats": 3
}
```

Seat quantity must be between 1 and 6.

Success:

HTTP 201.

Example:

```json
{
  "id": 111,
  "trip_id": 22,
  "passenger_id": 5,
  "seats": 3,
  "amount_inr": 840,
  "status": "held",
  "created_at": "2026-12-01 09:00:00"
}
```

Business rules:

- Unknown trip: 404.
- Departed trip: 400.
- Insufficient inventory: 400.
- Invalid seat quantity: 422.
- Non-passenger role: 403.
- Missing or invalid token: 401.

Calculate amount on the server:

`amount_inr = seats × fare_inr`

Do not trust an amount supplied by the client.

New bookings must have:

- Status: held
- Created time: DESK_NOW

After the response has been returned, a background task must append a notification to:

`notifications.log`

Each notification line must begin with:

```text
booking <id>:
```

Use FastAPI BackgroundTasks.

## 12.2 List Bookings

### GET /bookings

Access:

- Passenger: Own bookings only.
- Operator: All bookings.
- Conductor: 403.

Supports:

- Pagination.
- Optional status filter.

Use the same pagination response structure as GET `/trips`.

Default sorting:

`id ASC`

## 12.3 Pay Booking

### POST /bookings/{booking_id}/pay

Access: Passenger who owns the booking.

Rules:

- Booking must exist.
- User must own the booking.
- Booking status must be held.
- Change status to confirmed.
- Create a charge ledger entry.

Errors:

- Unknown booking: 404.
- Not owner: 403.
- Not held: 400.

## 12.4 Update Booking Status

### PATCH /bookings/{booking_id}/status

Access: Operator or conductor.

Request:

```json
{
  "status": "boarded"
}
```

Allowed status values:

- boarded
- completed

Allowed transitions:

```text
confirmed → boarded
boarded → completed
```

Invalid status in request:

HTTP 422.

Invalid status transition:

HTTP 400.

Other roles:

HTTP 403.

Unknown booking:

HTTP 404.

## 12.5 Cancel Booking

### POST /bookings/{booking_id}/cancel

Access: Passenger who owns the booking.

Only these statuses can be cancelled:

- held
- confirmed

Completed and boarded bookings cannot be cancelled.

Unknown booking:

HTTP 404.

Wrong owner:

HTTP 403.

Non-cancellable booking:

HTTP 400.

### Refund Rules

Refund depends on the time remaining before departure.

| Time before departure    | Refund |
| ------------------------ | -----: |
| 24 hours or more         |    90% |
| 12 to less than 24 hours |    50% |
| Less than 12 hours       |     0% |

Formula:

```python
refund_inr = amount_inr * percentage // 100
```

Use `hours_until()` with the fixed reference time.

Held booking cancellation:

- Refund is zero.
- Do not create a ledger row.

Confirmed booking cancellation:

- Calculate refund.
- Create refund ledger entry only when refund is greater than zero.

Response:

```json
{
  "id": 1,
  "status": "cancelled",
  "refund_inr": 740
}
```

---

# 13. Operator APIs

## 13.1 Operator Summary

### GET /operator/summary

Access: Operator only.

Calculate:

### Revenue

```text
Revenue = Total charges - Total refunds
```

### Bookings by Status

Return counts for statuses that are present.

Omit zero-count statuses.

### Busiest Route

The busiest route is the route with the greatest number of seats in non-cancelled bookings.

If there is a tie, choose the route with the lower route ID.

Return:

- `busiest_route`
- `busiest_route_seats`

Example:

```json
{
  "revenue_inr": 182705,
  "bookings_by_status": {
    "confirmed": 62,
    "cancelled": 18,
    "held": 14,
    "completed": 16
  },
  "busiest_route": "Goa to Mumbai",
  "busiest_route_seats": 38
}
```

## 13.2 Release Stale Holds

### POST /operator/release-stale-holds

Access: Operator only.

Release held bookings older than 15 minutes relative to `DESK_NOW`.

Rules:

- Change status to cancelled.
- Do not create a refund.
- Do not create a ledger entry.
- Return the number of released bookings.
- Return their IDs.
- Repeated calls must not release the same booking again.

Initial expected result:

```json
{
  "released": 12,
  "booking_ids": [8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107]
}
```

Second call:

```json
{
  "released": 0,
  "booking_ids": []
}
```

---

# 14. Middleware and CORS

## 14.1 Request Timing Middleware

Implement middleware that:

- Measures request processing time.
- Adds `X-Process-Time` to the response.
- Logs one line per request.

## 14.2 CORS

Allow exactly:

```text
http://localhost:5500
```

Allow all methods and headers.

The API must not allow:

```text
http://evil.test
```

The browser client must be opened using `localhost`, not `127.0.0.1`.

---

# 15. Part B Reference Walkthrough

**All steps must be executed in this exact order against a freshly loaded database.**

First:

```bash
python load_seed.py
```

Then start the server.

Use demo password:

`SeatDesk@2026`

Paste each request, its status and key values into README.

Tokens differ between runs and are not compared.

## W01–W07: Authentication

| Step | Request                                                               | Expected                                                           |
| ---- | --------------------------------------------------------------------- | ------------------------------------------------------------------ |
| W01  | GET `/health`                                                         | 200, `{"status":"ok"}`                                             |
| W02  | POST `/auth/login` as Aarav with wrong password                       | 401                                                                |
| W03  | GET `/auth/me` as Aarav                                               | 200, id 5, aarav@mail.test, Aarav Rao, passenger; no password_hash |
| W04  | GET `/auth/me` without token                                          | 401                                                                |
| W05  | Register `new.user@mail.test` with `Passw0rd!` and full name New User | 201, access_token and token_type                                   |
| W06  | Repeat same registration                                              | 400                                                                |
| W07  | Register with password `short`                                        | 422                                                                |

## W08–W14: Trip APIs

| Step | Request                                               | Expected                        |
| ---- | ----------------------------------------------------- | ------------------------------- |
| W08  | GET `/trips`                                          | 200, total 40, page 1, limit 10 |
| W09  | GET `/trips?origin=Pune&destination=Goa`              | 200, total 4, IDs 42–45         |
| W10  | GET `/trips?max_fare=600`                             | 200, total 12                   |
| W11  | GET `/trips?origin=pune&destination=goa&max_fare=800` | 200, total 2, IDs 42,43         |
| W12  | GET `/trips?page=2&limit=15`                          | 200, total 40                   |
| W13  | GET `/trips?max_fare=0`, then `/trips?limit=51`       | 422 for both                    |
| W14  | GET `/trips/22`, then `/trips/999`                    | 200, then 404                   |

W08 first trip:

```json
{
  "id": 2,
  "origin": "Bengaluru",
  "destination": "Chennai",
  "operator": "Highway Kings",
  "departure_at": "2026-12-01 18:00:00",
  "bus_type": "AC Sleeper",
  "fare_inr": 920,
  "seats_left": 26
}
```

W08 IDs:

```text
[2, 3, 4, 5, 7, 8, 9, 10, 12, 13]
```

W09 IDs:

```text
[42, 43, 44, 45]
```

W10 IDs:

```text
[5, 8, 9, 10, 22, 23, 24, 25, 27, 28]
```

W11 IDs:

```text
[42, 43]
```

W12 IDs:

```text
[20, 22, 23, 24, 25, 27, 28, 29, 30, 32, 33, 34, 35, 37, 38]
```

W14 trip 22:

- Pune → Mumbai
- Departure: `2026-12-01 18:00:00`
- Bus type: AC Seater
- Fare: ₹280
- Seats left: 35

## W15–W18: Operator APIs

| Step | Request                                    | Expected                             |
| ---- | ------------------------------------------ | ------------------------------------ |
| W15  | GET `/operator/summary` as Aarav           | 403                                  |
| W16  | GET `/operator/summary` as ops.manager     | 200, initial summary                 |
| W17  | POST `/operator/release-stale-holds` twice | First releases 12, second releases 0 |
| W18  | GET `/operator/summary`                    | Updated summary                      |

W16:

- Revenue: ₹182,705
- Confirmed: 62
- Cancelled: 18
- Held: 14
- Completed: 16
- Busiest route: Goa to Mumbai
- Busiest route seats: 38

W17 released IDs:

```text
[8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107]
```

W18:

- Revenue: ₹182,705
- Confirmed: 62
- Cancelled: 30
- Held: 2
- Completed: 16
- Busiest route: Goa to Mumbai
- Busiest route seats: 34

## W19–W21: Booking Creation

| Step | Request                                         | Expected                     |
| ---- | ----------------------------------------------- | ---------------------------- |
| W19  | POST `/bookings` with trip 22, 3 seats as Aarav | 201, booking 111, amount 840 |
| W20  | Invalid booking requests                        | 422, 422, 404, 400, 403, 401 |
| W21  | Book 6 seats on trip 15 four times              | 201 four times; IDs 112–115  |

W19 response:

```json
{
  "id": 111,
  "trip_id": 22,
  "passenger_id": 5,
  "seats": 3,
  "amount_inr": 840,
  "status": "held",
  "created_at": "2026-12-01 09:00:00"
}
```

The notification log must contain a line beginning:

```text
booking 111:
```

Trip 22 seats left after booking:

`32`

W20 cases:

1. Seats = 0 → 422.
2. Seats = 7 → 422.
3. Trip ID = 999 → 404.
4. Trip ID = 1, already departed → 400.
5. Valid body as operator → 403.
6. Valid body without token → 401.

W21:

- Four successful bookings.
- Booking IDs 112, 113, 114, 115.
- Each amount: ₹8,940.
- Trip 15 seats left: 0.
- Final attempt for one additional seat: 400.
- Error message must indicate zero seats left.

## W22–W24: Payment and Booking Lifecycle

| Step | Request                                   | Expected                          |
| ---- | ----------------------------------------- | --------------------------------- |
| W22  | Pay booking 111 as Diya, then Aarav twice | 403, 200 confirmed, 400           |
| W23  | GET operator summary                      | Revenue ₹183,545                  |
| W24  | Status transition and cancellation tests  | 403, 400, 422, 200, 400, 200, 400 |

W23:

- Revenue: ₹183,545
- Confirmed: 63
- Cancelled: 30
- Held: 6
- Completed: 16
- Busiest route: Bengaluru to Hyderabad
- Busiest route seats: 47

W24 sequence:

1. Aarav attempts to mark booking 111 boarded → 403.
2. Conductor attempts completed directly → 400.
3. Conductor submits status held → 422.
4. Conductor marks booking boarded → 200.
5. Conductor tries boarded again → 400.
6. Conductor marks booking completed → 200.
7. Aarav attempts cancellation → 400.

## W25: Cancellation and Refund Tests

Perform in this order:

| Booking | Passenger | Expected refund |
| ------: | --------- | --------------: |
|       3 | Dev       |            ₹740 |
|      18 | Ishaan    |          ₹2,034 |
|       1 | Rohan     |              ₹0 |
| 1 again | Rohan     |             400 |
|       6 | Kabir     |              ₹0 |
|       2 | Rohan     |             403 |

Details:

- Booking 3 departs in 21.25 hours: 50% of ₹1,480 = ₹740.
- Booking 18 departs in 36.75 hours: 90% of ₹2,260 = ₹2,034.
- Booking 1 departs in 9 hours: no refund.
- Booking 1 cannot be cancelled twice.
- Booking 6 is held, so no refund and no ledger refund row.
- Booking 2 does not belong to Rohan.

## W26–W28: Final Booking Queries and Summary

| Step | Request                                       | Expected      |
| ---- | --------------------------------------------- | ------------- |
| W26  | GET `/bookings?status=held` as operator       | 200, total 5  |
| W27  | GET `/bookings` as Aarav, conductor, operator | 200, 403, 200 |
| W28  | GET `/operator/summary`                       | Final summary |

W26 IDs:

```text
[38, 112, 113, 114, 115]
```

W27:

- Aarav: 200, total 15; first page IDs `[22, 27, 28, 35, 41, 62, 72, 82, 91, 106]`.
- Conductor: 403.
- Operator: 200, total 115.

W28 final:

| Metric              |               Expected |
| ------------------- | ---------------------: |
| Revenue             |               ₹180,771 |
| Confirmed           |                     59 |
| Cancelled           |                     34 |
| Completed           |                     17 |
| Held                |                      5 |
| Busiest route       | Bengaluru to Hyderabad |
| Busiest route seats |                     45 |

After W28:

- Ledger rows: 105.
- Refund rows: 14.

## 15.1 CORS Verification Evidence

With the server running, send a preflight OPTIONS request to:

`/bookings`

Allowed origin:

```text
Origin: http://localhost:5500
Access-Control-Request-Method: POST
```

Expected response includes:

```text
access-control-allow-origin: http://localhost:5500
```

Disallowed origin:

```text
Origin: http://evil.test
Access-Control-Request-Method: POST
```

Expected:

- No `access-control-allow-origin` header.
- Reference server responds with HTTP 400.

Paste both observed results into README.

## 15.2 Additional Security Verification

The README must show at least one attempt using a JWT with an altered payload or signature.

Expected result:

HTTP 401.

The README must also demonstrate that `password_hash` does not appear in response bodies.

---

# PART C — ALGORITHMS TOOLKIT AND ASSISTANT LAYER

**Marks: 20**

Part C adds three capabilities:

1. Algorithms toolkit.
2. Combined timetable.
3. Free-text trip search and policy search.

All required functionality must work offline using the supplied `mock_llm.py` and `advisories.py`.

---

# 16. C1 — Algorithms Toolkit

**Marks: 8**

Create:

`algo.py`

Use plain Python functions.

Do not use frameworks or libraries other than the Python standard library.

Implement exactly these five functions.

## 16.1 merge_sorted(a, b, key=lambda x: x)

Purpose:

Merge two lists that are already sorted by a key into one new sorted list.

Requirements:

- Use two pointers.
- Use one pass.
- When keys are equal, take the element from `a` first.
- Return a new sorted list.
- Do not use `sort()` or `sorted()`.

Time complexity:

`O(n + m)`

Reference tests:

```python
merge_sorted(
    [360, 540, 1320],
    [375, 540, 900]
)
```

Expected:

```python
[360, 375, 540, 540, 900, 1320]
```

Empty-list test:

```python
merge_sorted([], [5])
```

Expected:

```python
[5]
```

Equal-key test:

```python
merge_sorted(
    [(1, "a"), (2, "a")],
    [(1, "b"), (2, "b")],
    key=lambda t: t[0]
)
```

Expected:

```python
[
    (1, "a"),
    (1, "b"),
    (2, "a"),
    (2, "b")
]
```

## 16.2 second_highest_fare(fares)

Purpose:

Return the second-largest distinct value.

Requirements:

- One pass.
- Track the largest and second-largest values.
- Do not sort.
- Return `None` if fewer than two distinct values exist.

Time complexity:

`O(n)`

Tests:

```python
second_highest_fare([920, 700, 920, 690, 700])
```

Expected:

```python
700
```

```python
second_highest_fare([500, 500])
```

Expected:

```python
None
```

```python
second_highest_fare([])
```

Expected:

```python
None
```

## 16.3 duplicate_bookings(bookings)

Input:

A list of dictionaries containing:

- passenger_id
- trip_id

Purpose:

Return sorted `(passenger_id, trip_id)` pairs that occur more than once.

Requirements:

- One pass with a dictionary of counts.
- Return only pairs with count greater than one.
- Return pairs in sorted order.

Time complexity:

`O(n + d log d)`

where `d` is the number of duplicate pairs.

Test:

```python
duplicate_bookings([
    {"passenger_id": 1, "trip_id": 2},
    {"passenger_id": 1, "trip_id": 2},
    {"passenger_id": 1, "trip_id": 2},
    {"passenger_id": 3, "trip_id": 2}
])
```

Expected:

```python
[(1, 2)]
```

## 16.4 pairs_for_budget_nested(fares, budget)

Purpose:

Return every pair of indices `(i, j)` where:

- `i < j`
- `fares[i] + fares[j] == budget`

Return:

```python
(pairs, comparisons)
```

Requirements:

- Use two nested loops.
- Return pairs in increasing index order.
- Count every pair comparison.

Time complexity:

`O(n²)`

## 16.5 pairs_for_budget_hashed(fares, budget)

Purpose:

Return the same pairs as the nested version using a dictionary.

Return:

```python
(pairs, lookups)
```

Requirements:

- Use a dictionary mapping each fare value to earlier indices.
- Make one dictionary lookup per fare.
- Find pairs in one pass.
- Return pairs sorted by increasing `(i, j)`.

Time complexity:

`O(n + p log p)`

where `p` is the number of resulting pairs.

The dictionary lookup has expected constant time, O(1), so the pass uses one lookup per input fare rather than comparing each fare against every other fare.

## 16.6 Algorithm Reference Checkpoints

Use:

```python
data = seed_data.build()

fares = [
    t["fare_inr"]
    for t in data["trips"]
]
```

There are 50 fare values in trip-ID order.

Expected:

```python
second_highest_fare(fares) == 1500
```

Largest fare:

`1530`

Duplicate bookings:

```python
[
    (6, 15),
    (15, 48),
    (18, 47),
    (20, 43)
]
```

### Budget 1000

Expected pairs:

```python
[
    (0, 25),
    (2, 24),
    (23, 42),
    (27, 42)
]
```

Nested comparisons:

`1225`

Hashed lookups:

`50`

### Budget 1500

Expected pairs:

```python
[
    (0, 34),
    (2, 33),
    (17, 29),
    (20, 30),
    (20, 43),
    (25, 40),
    (35, 45),
    (35, 47),
    (42, 44),
    (45, 46),
    (46, 47)
]
```

Nested comparisons:

`1225`

Hashed lookups:

`50`

The README must include a table with:

- All five functions.
- Time complexities.
- The measured counts 1225 and 50.
- One sentence explaining why a dictionary lookup does not grow with the length of the list.

---

# 17. C2 — Combined Timetable

**Marks: 2**

Create endpoint:

`GET /routes/{route_id}/timetable`

Required query parameters:

- `operator_a`
- `operator_b`

Both are required.

Requirements:

1. Find the route.
2. Return 404 if the route does not exist.
3. Select trips departing at or after `DESK_NOW`.
4. Create one list for operator A.
5. Create one list for operator B.
6. Sort each list by `departure_at`.
7. Merge the two lists using `merge_sorted()`.
8. Use `departure_at` as the merge key.
9. Return trips in merged order.

Response shape:

```json
[
  {
    "trip_id": 2,
    "operator": "Highway Kings",
    "departure_at": "2026-12-01 18:00:00"
  }
]
```

An operator that matches no trips contributes an empty list.

## 17.1 Timetable Checkpoints

Route 1:

```text
operator_a=Coastline Express
operator_b=Highway Kings
```

Expected IDs:

```text
[2, 3, 4, 5]
```

Expected operators:

```text
[
    "Highway Kings",
    "Coastline Express",
    "Highway Kings",
    "Coastline Express"
]
```

Departures:

```text
2026-12-01 18:00:00
2026-12-02 06:15:00
2026-12-02 21:45:00
2026-12-03 10:00:00
```

Swapping operator parameters must return the identical list.

Using:

```text
operator_a=Highway Kings
operator_b=Nobody
```

Expected IDs:

```text
[2, 4]
```

Unknown route:

`/routes/999/timetable`

Expected:

HTTP 404.

---

# 18. C3 — Free-Text Trip Search

**Marks: 6**

Create endpoint:

`POST /ai/search`

A traveller should be able to search using a natural-language sentence.

Examples:

- Pune to Goa under 800.
- I need an AC sleeper from Mumbai to Goa below INR 1,200.
- Non-AC bus Hyderabad to Pune.
- Anything leaving Chennai.
- Cheap bus to Bengaluru within 600 rupees.

The application converts the sentence into a structured query and uses that query to search the database.

The model's output must be validated before it is used.

## 18.1 TripQuery Pydantic Model

Define a Pydantic model named:

`TripQuery`

Required fields:

```python
origin: str | None = None

destination: str | None = None

max_fare_inr: int | None = None

bus_type: str | None = None
```

Important:

All fields must explicitly allow null values.

The supplied mock writes JSON null for fields it does not find.

In Pydantic v2, a plain type with a default of `None` does not necessarily accept an incoming JSON null. Explicit nullable types are required.

## 18.2 llm_client.py

Create:

`llm_client.py`

Implement:

`extract_trip_query(text)`

Requirements:

- Read `LLM_MODE` from environment variables.
- Default to `mock`.
- In mock mode, call `mock_parse_trip_request(text)`.
- The mock returns a JSON string.
- Convert the returned string into `TripQuery` using:

```python
TripQuery.model_validate_json(...)
```

- Empty response must raise an error.
- Invalid response must raise an error.
- The API endpoint must convert these errors into HTTP 502.

## 18.3 Mock AI Integration

The supplied `mock_llm.py` contains:

- `mock_parse_trip_request(text)`
- `mock_embed(text, dim=256)`

Use the supplied file without modifying it.

Mock mode must work offline and must not require an API key.

## 18.4 Optional Gemini Integration

Hosted Gemini integration is optional and is not graded.

If implementing it:

- Use the `google-genai` package.
- Import with:

```python
from google import genai
```

Do not use the older `google-generativeai` package for this import.

Read the key from:

`GEMINI_API_KEY`

Never commit the key.

The supplied reference integration uses:

```python
genai.Client(api_key=...)
```

and:

```python
client.models.generate_content(
    model=...,
    contents=...,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=TripQuery,
        system_instruction=...
    )
)
```

Embedding example:

```python
client.models.embed_content(
    model="gemini-embedding-001",
    contents=...
)
```

The hosted model name is provider-defined.

The optional hosted model was not called as part of the supplied reference checks.

Free-tier hosted access may be rate-limited.

All acceptance criteria must be satisfied in mock mode.

## 18.5 AI Search API Request

```json
{
  "query": "Pune to Goa under 800"
}
```

## 18.6 AI Search API Response

```json
{
  "parsed": {
    "origin": "Pune",
    "destination": "Goa",
    "max_fare_inr": 800,
    "bus_type": null
  },
  "total": 2,
  "trips": []
}
```

Requirements:

- Use the same filters as GET `/trips`.
- Origin: case-insensitive exact match.
- Destination: case-insensitive exact match.
- Bus type: case-insensitive exact match.
- Fare must be at or below max_fare_inr.
- Departure must be at or after `DESK_NOW`.
- Sort by trip ID ascending.
- Return only the first five matching trips.
- Each trip uses the same response shape as GET `/trips`.
- `total` is the total number of matches, not just the number returned.

A valid query with no matching trips must still return HTTP 200.

## 18.7 AI Search Checkpoints

| Query                                                   | Parsed result                      | Total | Trip IDs |
| ------------------------------------------------------- | ---------------------------------- | ----: | -------- |
| Pune to Goa under 800                                   | Pune → Goa, max 800                |     2 | 42,43    |
| I need an AC sleeper from Mumbai to Goa below INR 1,200 | Mumbai → Goa, max 1200, AC Sleeper |     0 | None     |
| non ac bus Hyderabad to Pune                            | Hyderabad → Pune, Non-AC Seater    |     2 | 47,48    |
| anything leaving Chennai                                | Chennai origin                     |     4 | 7,8,9,10 |
| cheap bus to Bengaluru within 600 rupees                | Bengaluru destination, max 600     |     3 | 8,9,10   |
| hello there                                             | No useful query                    |   502 | —        |
| Delhi to Jaipur under 500                               | Unsupported cities                 |   502 | —        |

The first five queries must return HTTP 200.

The final two must return HTTP 502.

---

# 19. C4 — Policy Search

**Marks: 4**

Create endpoint:

`GET /advisories/search?q=...&top_k=...`

The application searches passenger advisories using vector similarity.

## 19.1 Supplied Advisories

Use the supplied `advisories.py` without modification.

It contains eight advisories:

1. Cancellation and refund policy.
2. Luggage allowance.
3. Boarding time.
4. Sleeper berth rules.
5. Seat hold timer.
6. Rest stops.
7. Child fares.
8. Delayed departure.

The advisory text and titles must be used as supplied.

## 19.2 Vector Creation

Each advisory must be converted to a vector using:

```python
mock_embed(title + " " + text)
```

The user query must also be converted to a vector.

The supplied mock embedding is a hashed bag-of-words embedding.

It uses:

- Lowercase tokenization.
- Stop-word removal.
- CRC32 hashing.
- Fixed 256-dimensional vectors.

It matches shared words rather than true semantic meaning.

A hosted embedding model could match meaning, but it is not required.

## 19.3 cosine_similarity(a, b)

Write the function yourself.

Formula:

```text
cosine_similarity =
dot_product(a, b) /
(magnitude(a) × magnitude(b))
```

If either vector has zero magnitude, return:

`0.0`

Do not import a library for cosine similarity.

## 19.4 Search Parameters

| Parameter     | Requirement                    |
| ------------- | ------------------------------ |
| q             | Required, minimum 3 characters |
| top_k         | Default 3                      |
| top_k minimum | 1                              |
| top_k maximum | 8                              |

Invalid query or top_k must return HTTP 422.

## 19.5 Search Response

Return a list:

```json
[
  {
    "id": 1,
    "title": "Cancellation and refund policy",
    "score": 0.4042
  }
]
```

Requirements:

- Return the top_k results.
- Round scores to four decimal places.
- Sort by score descending.
- If scores are equal, sort by ID ascending.

## 19.6 Cosine Similarity Checkpoints

| Vector A | Vector B | Expected |
| -------- | -------- | -------: |
| [1,0]    | [1,0]    |      1.0 |
| [1,0]    | [0,1]    |      0.0 |
| [0,0]    | [1,1]    |      0.0 |
| [1,2,3]  | [2,4,6]  |      1.0 |
| [1,1,0]  | [1,0,1]  |      0.5 |

Important:

Floating-point comparisons must use a tolerance.

For example:

```python
math.isclose(
    actual,
    expected,
    abs_tol=1e-9
)
```

The final test may return approximately:

`0.4999999999999999`

Therefore, do not compare floating-point values using exact equality.

## 19.7 Advisory Search Checkpoints

For `top_k=3`:

### Query: refund for cancelling a ticket

|  ID | Title                          |  Score |
| --: | ------------------------------ | -----: |
|   1 | Cancellation and refund policy | 0.4042 |
|   3 | Boarding time                  | 0.3397 |
|   8 | Delayed departure              | 0.2981 |

### Query: luggage kg allowance

|  ID | Title             |  Score |
| --: | ----------------- | -----: |
|   2 | Luggage allowance | 0.6236 |
|   6 | Rest stops        | 0.2722 |
|   3 | Boarding time     | 0.2265 |

### Query: pay seat hold within minutes

|  ID | Title           |  Score |
| --: | --------------- | -----: |
|   5 | Seat hold timer | 0.6025 |
|   7 | Child fares     | 0.2683 |
|   3 | Boarding time   | 0.2631 |

### Query: child ticket

|  ID | Title             |  Score |
| --: | ----------------- | -----: |
|   7 | Child fares       | 0.4243 |
|   3 | Boarding time     | 0.2774 |
|   8 | Delayed departure | 0.1826 |

Query:

`GET /advisories/search?q=ab`

Expected:

HTTP 422.

---

# PART D — BROWSER CLIENT, README AND REPOSITORY HYGIENE

**Marks: 25**

# 20. D1 — Browser Client and Layout

**Marks: 4**

Create a thin browser frontend inside:

`web/`

Required files:

```text
web/
    index.html
    css/
        style.css
    js/
        api.js
        app.js
```

Use only:

- HTML
- CSS
- JavaScript

The frontend must call the Part B and Part C API.

## 20.1 Server Addresses

Frontend:

`http://localhost:5500`

Backend:

`http://127.0.0.1:8000`

Use exactly `localhost` for the frontend because the API CORS rule allows only:

`http://localhost:5500`

Do not use `127.0.0.1:5500` for the frontend.

Serve the frontend using VS Code Live Server or:

```bash
cd web
python -m http.server 5500
```

## 20.2 HTML Requirements

Create:

`web/index.html`

The page must link its stylesheet using a `<link>` tag.

It must link its scripts using `<script>` tags at the end of the body.

Do not use:

- Inline style attributes.
- Inline event-handler attributes.

## 20.3 Required HTML Elements and Exact IDs

| Element               | Required ID |
| --------------------- | ----------- |
| Sign-in form          | login-form  |
| Email input           | email       |
| Password input        | password    |
| Search form           | search-form |
| Origin input          | origin      |
| Destination input     | destination |
| Maximum fare input    | max-fare    |
| Feedback paragraph    | message     |
| Trip result container | trip-list   |

The login form must contain email and password inputs.

The search form must contain three text inputs.

## 20.4 CSS Layout

Navigation bar:

```css
display: flex;
justify-content: space-between;
```

Trip list:

```css
display: grid;
grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
```

The trip list must also have a gap.

Cards must reflow on narrow screens.

---

# 21. D2 — Trip Search Frontend

**Marks: 6**

On page load:

- Fetch trips from the backend.
- Display the first page of results.
- Display the number of matching trips.

On every submission of `#search-form`:

- Call `event.preventDefault()`.
- Read the search inputs.
- Validate the fare.
- Build the URL.
- Fetch results.
- Render cards.

## 21.1 API URL

The base API address is:

`http://127.0.0.1:8000`

Search endpoint:

`/trips`

Append non-empty inputs in this exact order:

1. origin
2. destination
3. max_fare

Use:

`encodeURIComponent()`

Example:

```text
http://127.0.0.1:8000/trips?origin=Pune&destination=Goa
```

## 21.2 Fare Validation

If max-fare is not empty, it must be a positive whole number.

Invalid values:

- abc
- 0
- Negative numbers.
- Decimal numbers.
- Non-integer values.

If invalid:

Display exactly:

```text
Max fare must be a positive whole number
```

Do not send an API request.

## 21.3 Promise Chain

Use:

```javascript
fetch(...)
    .then(res => res.json())
    .then(...)
    .catch(...)
```

On network failure, display:

```text
Could not reach SeatDesk
```

## 21.4 Trip Card Rendering

Each trip must be rendered as:

```html
<article class="trip-card"></article>
```

Use:

- `document.createElement()`
- `appendChild()`
- `textContent`

Do not use `innerHTML` for API data.

Each card must contain:

1. An `<h3>` with origin to destination.
2. One `<p>` with operator and bus type.
3. One `<p>` with departure time.
4. One `<p>` with INR fare.
5. One `<p>` with seats left.
6. One booking button.

The booking button must have:

```html
class="book-btn"
```

It must also have:

```html
data-trip-id
```

set to the trip ID.

## 21.5 Search Feedback

After a successful search started by:

- Page load.
- Search form submission.

Display:

```text
<total> trips found
```

If no items are found:

Display one paragraph:

```html
<p class="empty">No trips found</p>
```

Do not display trip cards in that case.

The booking-triggered reload is the exception: it must not overwrite the booking success message.

---

# 22. D3 — Sign-in and Booking Frontend

**Marks: 6**

## 22.1 Login

Submitting `#login-form` must:

- Call `event.preventDefault()`.
- Read email and password.
- Send JSON to `/auth/login`.

Request:

```json
{
  "email": "diya@mail.test",
  "password": "SeatDesk@2026"
}
```

On HTTP 200:

- Store `access_token` in localStorage.
- Use key `seatdesk_token`.
- Display:

```text
Logged in as <email>
```

On failure:

- Display the response's `detail` text.
- Do not store a token.

## 22.2 Event Delegation

Attach exactly one click listener to:

`#trip-list`

Do not attach a separate click listener to every booking button.

The event listener must:

1. Read `event.target`.
2. Ignore clicks that are not on an element with class `book-btn`.
3. Read the trip ID from `data-trip-id`.

## 22.3 Booking Without Login

If no token exists in localStorage:

Display:

```text
Please log in first
```

Do not send a booking request.

## 22.4 Booking With Login

If a token exists, send:

POST `/bookings`

Headers:

```text
Content-Type: application/json
Authorization: Bearer <token>
```

Request:

```json
{
  "trip_id": 42,
  "seats": 1
}
```

On HTTP 201:

Display:

```text
Seat held: booking #<id>, INR <amount_inr>
```

Then reload the trip search results.

The reload must update the cards and seats-left values.

However, it must not overwrite the booking success message.

Two acceptable approaches:

- Set the booking message after the reload finishes.
- Tell the reload function to skip updating the message when triggered by booking.

Once the page has settled, the booking message must remain visible.

On any other status, display the response's `detail` when it is a string.

---

# 23. Frontend Reference Checkpoints

Run F1–F10 in order against a freshly loaded database.

Paste observed results into README.

| Step | Action                                    | Expected                                                  |
| ---- | ----------------------------------------- | --------------------------------------------------------- |
| F1   | Open page                                 | 10 cards; message `40 trips found`                        |
| F2   | Search Pune to Goa                        | 4 cards; message `4 trips found`; first title Pune to Goa |
| F3   | Search max fare abc, then 0               | Validation message both times; no request                 |
| F4   | Clear origin/destination, max fare 600    | 12 trips found; 10 cards                                  |
| F5   | Origin Delhi                              | No cards; one empty paragraph                             |
| F6   | Search Pune to Goa, book while signed out | Please log in first; no request                           |
| F7   | Login Diya with wrong password            | Wrong email or password; nothing stored                   |
| F8   | Login Diya with correct password          | Logged in as diya@mail.test; JWT stored                   |
| F9   | Book first Pune-Goa card                  | Booking 111, INR 620; message remains after reload        |
| F10  | Inspect trip 42 card again                | Seats left decreases from 41 to 40                        |

### F2 Request

Expected request:

```text
/trips?origin=Pune&destination=Goa
```

Expected first card title:

`Pune to Goa`

### F3

Expected validation message:

```text
Max fare must be a positive whole number
```

No request must be sent.

### F5

Expected:

```text
No trips found
```

It must be one element with class `empty`.

### F7

Wrong login:

```text
Wrong email or password
```

There must be no `seatdesk_token` stored.

### F8

Correct login:

```text
Logged in as diya@mail.test
```

The token must have three parts separated by two dots.

### F9

Expected:

```text
Seat held: booking #111, INR 620
```

The message must remain after the search results reload.

### F10

Trip 42 seats:

```text
41 → 40
```

---

# 24. D4 — README Documentation

**Marks: 5**

Create:

`README.md`

at the repository root.

The README must contain the following five sections in this exact order.

## Section 1 — Run

Include exact commands for:

1. Cloning the repository.
2. Creating a virtual environment.
3. Activating the virtual environment.
4. Installing dependencies.
5. Copying `.env.example` to `.env`.
6. Loading the seed database.
7. Starting the API.
8. Serving the frontend.

The commands must work from a clean clone.

Example setup commands for Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python load_seed.py
```

Start the API in one terminal:

```powershell
uvicorn main:app --port 8000
```

Serve the frontend from the `web` directory in another terminal:

```powershell
cd web
python -m http.server 5500
```

Open:

`http://localhost:5500`

Also provide appropriate commands for other supported operating systems if needed.

## Section 2 — Configuration

Document:

- `DATABASE_URL`
- `JWT_SECRET`
- `JWT_EXPIRE_MINUTES`
- `LLM_MODE`
- `GEMINI_API_KEY`
- SQLite default.
- How to switch to PostgreSQL.
- How to switch to hosted Gemini.
- PostgreSQL sequence reset note if PostgreSQL is used.

The mock mode must work without an API key.

## Section 3 — Endpoint Table

List every endpoint.

Include:

- HTTP method.
- Endpoint path.
- Required role.
- Successful status.
- Failure statuses.

Include all Part B and Part C endpoints.

## Section 4 — Algorithms

Include:

- Five algorithm functions.
- Time complexity.
- Nested pair comparison count: 1225.
- Hashed pair lookup count: 50.
- Explanation of dictionary lookup complexity.

## Section 5 — Verification Log

Include pasted evidence for:

- W01–W28.
- CORS allowed-origin request.
- CORS rejected-origin request.
- R1–R5 SQL reports.
- Part C algorithm tests.
- Part C timetable tests.
- Part C AI search tests.
- Part C cosine similarity tests.
- Part C policy search tests.
- F1–F10 browser tests.
- JWT tampering test.
- Password-hash exposure test.

The README must contain observed results, not invented claims.

## README Link Restrictions

The README must contain no external links other than the submission itself.

Local addresses such as:

- `http://localhost:5500`
- `http://127.0.0.1:8000`

may appear in commands and logs. They are local application addresses, not external resource links.

---

# 25. D5 — Repository Hygiene

**Marks: 4**

All work must be committed to the `main` branch.

Requirements:

- At least 10 commits.
- Each commit must have a message of at least three words.
- Commit messages must explain what changed.
- Commits must be small and meaningful.
- No secret may appear in any commit.
- `.env` must never appear in any commit.
- `.env.example` must be present.
- `.gitignore` must contain the required exclusions.

Required `.gitignore` entries:

```gitignore
.env
*.db
notifications.log
__pycache__/
.venv/
venv/
```

The project must have a clean and understandable Git history.

---

# 26. Final Project Acceptance Criteria

## Part A — Database (20 marks)

- [ ] All five database tables exist.
- [ ] Primary and foreign keys are correct.
- [ ] SQLAlchemy 2.x models are used.
- [ ] Passwords are hashed.
- [ ] Seed loader recreates the database.
- [ ] Seed output matches exact counts.
- [ ] R1–R5 outputs match reference results.
- [ ] R3 LEFT JOIN and COUNT explanation is documented.

## Part B — API (35 marks)

- [ ] Health endpoint works.
- [ ] Registration works.
- [ ] Login works.
- [ ] JWT authentication works.
- [ ] Invalid JWT returns 401.
- [ ] Password hashes never appear in responses.
- [ ] Role-based permissions are enforced server-side.
- [ ] Trip listing and filters work.
- [ ] Pagination works.
- [ ] Trip details work.
- [ ] Booking creation works.
- [ ] Inventory is correctly calculated.
- [ ] Payment confirmation works.
- [ ] Boarding and completion work.
- [ ] Cancellation and refunds work.
- [ ] Operator summary works.
- [ ] Stale-hold release works.
- [ ] Background notifications are written after the response.
- [ ] Middleware adds `X-Process-Time`.
- [ ] CORS allows only the required origin.
- [ ] W01–W28 all match the expected results.

## Part C — Algorithms and Assistant (20 marks)

- [ ] Five algorithm functions work.
- [ ] Required complexity approaches are followed.
- [ ] Algorithm reference outputs match.
- [ ] README contains complexity table.
- [ ] README contains 1225 comparisons and 50 lookups.
- [ ] Timetable endpoint uses `merge_sorted()`.
- [ ] Timetable reference outputs match.
- [ ] TripQuery supports explicit nullable fields.
- [ ] Mock AI trip extraction works offline.
- [ ] Invalid/empty AI output returns 502.
- [ ] AI search reference results match.
- [ ] Cosine similarity is implemented manually.
- [ ] Five cosine tests pass within tolerance.
- [ ] Policy search rankings match.

## Part D — Frontend and Submission (25 marks)

- [ ] Required frontend files exist.
- [ ] Required HTML IDs exist.
- [ ] Navigation uses flex layout.
- [ ] Trip list uses responsive CSS grid.
- [ ] Search works on page load.
- [ ] Search works on form submission.
- [ ] Fare validation prevents invalid requests.
- [ ] API data is rendered using safe DOM methods.
- [ ] No API data is inserted using `innerHTML`.
- [ ] Event delegation is registered once.
- [ ] Login stores JWT correctly.
- [ ] Booking sends Bearer token.
- [ ] Booking reload preserves the success message.
- [ ] F1–F10 results match.
- [ ] README has all five sections in order.
- [ ] Verification evidence is complete.
- [ ] At least 10 meaningful commits exist.
- [ ] No `.env` or secrets are committed.
- [ ] `.env.example` is present.

---

# 27. Final Submission Requirements

Submit one public GitHub repository.

Requirements:

- All code must be in the same repository.
- All work must be committed on `main`.
- Include the complete README.
- Include all backend files.
- Include all frontend files.
- Include SQL reports.
- Include required supplied reference files.
- Include `.env.example`.
- Do not commit `.env`.
- Do not commit database files.
- Do not commit notification logs.
- Do not submit external deployment links.
- Do not submit screenshots, PDFs, hosted notebooks or separate evidence documents.

The grader will:

1. Clone the repository into a clean folder.
2. Create a Python virtual environment.
3. Install dependencies using the README.
4. Copy `.env.example` to `.env`.
5. Run the seed loader.
6. Start the API.
7. Run the required reference walkthroughs.
8. Test the browser client.
9. Compare results against the supplied checkpoints.

The repository must be reproducible from a clean clone.

---

# 28. Important Development Principles

1. Keep database logic separate from API routes.
2. Keep business logic separate from frontend JavaScript.
3. Never trust client-provided booking amounts.
4. Enforce authorization on the backend.
5. Never expose password hashes.
6. Use fixed `DESK_NOW` for booking and inventory rules.
7. Use real UTC time only for JWT expiration.
8. Validate all model-generated JSON before using it.
9. Use the supplied offline mock implementation.
10. Use `merge_sorted()` for the combined timetable.
11. Use the required algorithmic approaches.
12. Use `textContent` and safe DOM methods for API data.
13. Use one event-delegation listener for booking buttons.
14. Ensure booking notifications are written after the HTTP response.
15. Preserve exact reference results.
16. Keep the application runnable without paid services.
17. Document actual verification results.
18. Maintain a clean Git history.

---

# END OF SEATDESK PROJECT PROBLEM STATEMENT

**Total Marks: 100**

- Part A: 20
- Part B: 35
- Part C: 20
- Part D: 25

**Final Deliverable:** One complete, reproducible, public GitHub repository containing the SeatDesk application and its documentation.
