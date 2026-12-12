# SeatDesk — Backend Architecture & Implementation Plan (`Backend_plan.md`)

## 1. Environment, Dependencies & Hygiene

- **Python Version:** Python 3.11+ (reference uses `3.11.16`).
- **Allowed Packages (`requirements.txt`):**
  - `fastapi` (`>=0.122.0`, reference `0.165.0` — required so `HTTPBearer` returns `401` rather than `403` on missing tokens)
  - `uvicorn` (`0.54.0`)
  - `sqlalchemy` (`2.1.9`)
  - `pydantic` (`2.14.4`)
  - `python-dotenv` (`1.2.4`)
  - `bcrypt` (`5.0.0`)
  - `PyJWT` (`2.15.1`)
  - `httpx` (`0.28.1` — only if running FastAPI `TestClient`)
  - `google-genai` (optional, only if running `LLM_MODE=gemini`)
- **Environment Files:**
  - `.env.example` (committed): Contains working defaults so a grader can copy it directly to `.env`:
    ```env
    DATABASE_URL=sqlite:///./seatdesk.db
    JWT_SECRET=seatdesk_dev_secret_key_at_least_32_chars_long
    JWT_EXPIRE_MINUTES=60
    LLM_MODE=mock
    GEMINI_API_KEY=
    ```
  - `.env` (ignored in `.gitignore`): Local runtime config.
- **`.gitignore` Entries:** `.env`, `*.db`, `notifications.log`, `__pycache__/`, `.venv/` (and `seed.json` if generated temporarily).

---

## 2. Repository Layout

```text
seatdesk/
├── seed_data.py        # [SUPPLIED - UNMODIFIED] Deterministic data generator & DESK_NOW
├── mock_llm.py         # [SUPPLIED - UNMODIFIED] Offline trip parser & hashed bag-of-words embedder
├── advisories.py       # [SUPPLIED - UNMODIFIED] 8 static passenger policy documents
├── db.py               # Part A: SQLAlchemy engine, SessionLocal, Base, get_db()
├── models.py           # Part A: ORM models (User, Route, Trip, Booking, Ledger)
├── load_seed.py        # Part A: Repeatable table reset & deterministic seed loader
├── sql/
│   └── reports.sql     # Part A: Analytical SQL queries R1–R5
├── schemas.py          # Part B & C: Pydantic v2 request/response & TripQuery models
├── security.py         # Part B: bcrypt password helpers, HS256 JWT helpers, RBAC dependencies
├── algo.py             # Part C: Pure-Python algorithms toolkit & cosine_similarity
├── llm_client.py       # Part C: Trip query extractor (mock_llm & optional google-genai)
├── main.py             # Part B & C: FastAPI app, middleware, CORS, all 16 endpoints
├── requirements.txt    # Pinned dependencies
├── .env.example        # Committed working template
└── .gitignore          # Excludes .env, *.db, notifications.log, __pycache__/, venv
```

---

## 3. Part A — Database, Seed Loader & SQL Reports

### 3.1 `db.py`

- Load `.env` via `load_dotenv()`.
- Read `DATABASE_URL` defaulting to `"sqlite:///./seatdesk.db"`.
- Configure SQLAlchemy `engine` (include `connect_args={"check_same_thread": False}` when URL starts with `sqlite`).
- Export `SessionLocal`, `Base` (`DeclarativeBase`), and `get_db()` generator yielding a session and closing it in `finally`.

### 3.2 `models.py`

Define 5 ORM classes using SQLAlchemy 2.x `mapped_column`:

1. **`User` (`users`)**: `id` (PK), `email` (`String(255)`, unique, not null), `password_hash` (`String(255)`, not null), `full_name` (`String(100)`, not null), `role` (`String(20)`, not null, default `"passenger"`).
2. **`Route` (`routes`)**: `id` (PK), `origin` (`String(50)`), `destination` (`String(50)`), `distance_km` (`Integer`).
3. **`Trip` (`trips`)**: `id` (PK), `route_id` (FK `routes.id`), `operator` (`String(50)`), `departure_at` (`String(19)`), `bus_type` (`String(20)`), `fare_inr` (`Integer`), `total_seats` (`Integer`). Relationship `route` → `Route`.
4. **`Booking` (`bookings`)**: `id` (PK), `trip_id` (FK `trips.id`), `passenger_id` (FK `users.id`), `seats` (`Integer`), `amount_inr` (`Integer`), `status` (`String(20)`, default `"held"`), `created_at` (`String(19)`). Relationship `trip` → `Trip`.
5. **`Ledger` (`ledger`)**: `id` (PK), `booking_id` (FK `bookings.id`), `entry_type` (`String(10)`), `amount_inr` (`Integer`).

### 3.3 `load_seed.py`

- `load()` drops all tables (`Base.metadata.drop_all`), recreates them (`Base.metadata.create_all`), and calls `seed_data.build()`.
- Hashes `DEMO_PASSWORD` (`"SeatDesk@2026"`) using `bcrypt.hashpw` (hash once and reuse across the 20 users for fast repeatable runs, ensuring no plaintext password is ever stored).
- Inserts rows with explicit `id` values in strict parent-to-child order: `users` (20) → `routes` (10) → `trips` (50) → `bookings` (110) → `ledger` (102).
- Running `python load_seed.py` prints exact output:
  ```text
  loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
  ```

### 3.4 `sql/reports.sql`

Implement queries `R1` through `R5` using standard SQL compatible with SQLite:

- **R1:** Join `routes`, `trips`, `bookings` (`WHERE b.status != 'cancelled'`), `GROUP BY r.id, r.origin, r.destination` returning `origin, destination, COUNT(b.id) AS bookings, SUM(b.seats) AS seats, SUM(b.amount_inr) AS amount_inr`.
- **R2:** `SELECT t.bus_type, SUM(b.amount_inr) AS amount_inr` from `trips` joined to `bookings` where `b.status != 'cancelled'`, `GROUP BY t.bus_type HAVING SUM(b.amount_inr) > 60000`.
- **R3:** `SELECT t.id, r.origin, r.destination, COUNT(b.id) AS bookings` from `trips` joined to `routes` and `LEFT JOIN bookings b ON b.trip_id = t.id`, `GROUP BY t.id, r.origin, r.destination HAVING COUNT(b.id) = 0`.
- **R4:** `SELECT id, created_at FROM bookings WHERE status = 'held' AND created_at < '2026-12-01 08:45:00'`.
- **R5:** `SELECT entry_type, COUNT(*) AS entries, SUM(amount_inr) AS amount_inr FROM ledger GROUP BY entry_type`.

---

## 4. Part B — Secured REST API (`schemas.py`, `security.py`, `main.py`)

### 4.1 Core Domain Rules

- **Desk Clock:** Always import `DESK_NOW` (`"2026-12-01 09:00:00"`) from `seed_data.py` for trip visibility, booking timestamps, stale hold checks (`> 15` minutes old, i.e., `created_at < '2026-12-01 08:45:00'`), and refund windows (`hours_until(departure_at, DESK_NOW)`).
- **Seat Availability (`seats_left`):** `trip.total_seats - sum(b.seats for b in trip.bookings if b.status in {"held", "confirmed", "boarded", "completed"})`.
- **Middleware & CORS:**
  - HTTP middleware measuring request latency, attaching `X-Process-Time` header, and logging one line per request.
  - `CORSMiddleware` configured with `allow_origins=["http://localhost:5500"]`, `allow_methods=["*"]`, `allow_headers=["*"]`.

### 4.2 Authentication & RBAC (`security.py`)

- **Passwords:**
  - Registration (`POST /auth/register`): Validate `len(password) >= 8` and `len(password.encode("utf-8")) <= 72` (return `422` otherwise, preventing `bcrypt 5.0.0` `ValueError`).
  - Login (`POST /auth/login`): If `len(password.encode("utf-8")) > 72`, immediately return `401` (`"Wrong email or password"`) without crashing.
- **JWT (HS256):**
  - Payload: `{"sub": str(user.id), "role": user.role, "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)}`. (`sub` **must** be `str` for PyJWT `2.15.1` compatibility).
  - Reusable `get_current_user` dependency via `HTTPBearer` (returns `401` if missing, malformed, altered, or expired) + `require_roles(*roles)` dependency factory (returns `403` on unauthorized roles).
- **Schemas (`schemas.py`):**
  - Type `email: str` (never `EmailStr`, which rejects `.test` domains).
  - Strict response schemas on all endpoints so `password_hash` is never serialized.

### 4.3 Endpoint Matrix (Part B)

| Method & Path                 | Auth / Role              | Logic & Status Codes                                                                                                                                                                                                                                                                                                                                                               |
| :---------------------------- | :----------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /health`                 | Public                   | `200 {"status": "ok"}`                                                                                                                                                                                                                                                                                                                                                             |
| `POST /auth/register`         | Public                   | Creates `passenger` user; `201 {"access_token", "token_type": "bearer"}`; `400` duplicate email; `422` invalid password/fields                                                                                                                                                                                                                                                     |
| `POST /auth/login`            | Public                   | JSON `{email, password}`; `200` token; `401 {"detail": "Wrong email or password"}`                                                                                                                                                                                                                                                                                                 |
| `GET /auth/me`                | Any user                 | `200 {id, email, full_name, role}`; `401` unauthenticated                                                                                                                                                                                                                                                                                                                          |
| `GET /trips`                  | Public                   | Filters `departure_at >= DESK_NOW`, sorted by `id` asc. Query params: `origin`, `destination`, `bus_type` (case-insensitive exact), `max_fare` (`gt=0`), `page` (`ge=1`, default `1`), `limit` (`ge=1, le=50`, default `10`). `200 {items, total, page, limit}`                                                                                                                    |
| `GET /trips/{trip_id}`        | Public                   | Returns any trip (even departed); `200` item; `404` if missing                                                                                                                                                                                                                                                                                                                     |
| `POST /bookings`              | `passenger`              | Body `{trip_id, seats}` (`1 <= seats <= 6`, else `422`). `404` unknown trip; `400` departed or `seats > seats_left` (detail states remaining seats). Creates `held` booking at `DESK_NOW`, schedules `BackgroundTasks` to append `booking <id>: ...` to `notifications.log`. Returns `201`                                                                                         |
| `GET /bookings`               | `passenger` / `operator` | `passenger` sees own bookings; `operator` sees all; `conductor` gets `403`. Optional `status` filter, paged `{items, total, page, limit}` sorted by `id` asc                                                                                                                                                                                                                       |
| `POST /bookings/{id}/pay`     | `passenger` (owner)      | `404` missing; `403` not owner; `400` not `held`. Updates status to `confirmed`, writes `charge` ledger row (`amount_inr`). `200` booking                                                                                                                                                                                                                                          |
| `PATCH /bookings/{id}/status` | `operator`, `conductor`  | Body `{status}` (`boarded` or `completed`, else `422`). Allows only `confirmed -> boarded` and `boarded -> completed` (`400` otherwise). `200` booking                                                                                                                                                                                                                             |
| `POST /bookings/{id}/cancel`  | `passenger` (owner)      | `404` missing; `403` not owner; `400` not `held`/`confirmed`. If `held`: `refund_inr = 0`, no ledger row. If `confirmed`: `h = hours_until(departure_at, DESK_NOW)` → `90%` (`h >= 24`), `50%` (`12 <= h < 24`), `0%` (`h < 12`); `refund_inr = amount_inr * pct // 100`; writes `refund` ledger row if `refund_inr > 0`. Sets `cancelled`, returns `200 {id, status, refund_inr}` |
| `GET /operator/summary`       | `operator`               | `200 {revenue_inr, bookings_by_status, busiest_route, busiest_route_seats}` (omits zero-count statuses; ties in busiest route go to lower `route_id`)                                                                                                                                                                                                                              |

5. Part C — Algorithms Toolkit & Assistant Layer (algo.py, llm_client.py)

5.1 algo.py (Standard Library Only)

• merge_sorted(a, b, key=lambda x: x): Two-pointer $O(n + m)$ merge; ties pick from a first.
• second_highest_fare(fares): Single-pass $O(n)$ tracking first and second distinct max values (None if < 2 distinct values).
• duplicate_bookings(bookings): Single-pass $O(n)$ dictionary count of (passenger_id, trip_id), returning sorted pairs with count > 1.
• pairs_for_budget_nested(fares, budget): Nested $O(n^2)$ loops (i < j), returning (pairs, comparisons).
• pairs_for_budget_hashed(fares, budget): Single-pass $O(n)$ hash map of fare -> [indices], returning (sorted(pairs), lookups).
• cosine_similarity(a, b): Pure-Python dot product divided by product of Euclidean norms (0.0 if either norm is 0).

5.2 llm_client.py & Part C Endpoints

• TripQuery (schemas.py): Explicit nullable fields origin: str | None = None, destination: str | None = None, max_fare_inr: int | None = None, bus_type: str | None = None.
• extract_trip_query(text) (llm_client.py):
• Reads LLM_MODE (default "mock").
• In "mock" mode: calls mock_llm.mock_parse_trip_request(text). If reply is "" or fails TripQuery.model_validate_json(), raises an exception mapped to HTTP 502.
• Optional "gemini" mode: uses google.genai.Client with response_schema=TripQuery.
• Endpoints in main.py:
• GET /routes/{route_id}/timetable: Requires operator_a & operator_b (422 if missing, 404 if route unknown). Filters route trips with departure_at >= DESK_NOW, sorts each operator's list by departure_at, merges via merge_sorted, returns [{"trip_id", "operator", "departure_at"}].
• POST /ai/search: Body {"query": str}. Calls extract_trip_query, queries active trips matching parsed filters, returns 200 {"parsed": ..., "total": n, "trips": first_5_items}.
• GET /advisories/search: Query q (min_length=3) and top_k (ge=1, le=8, default 3). Embeds q and each advisory's title + " " + text via mock_embed, ranks by round(cosine_similarity(...), 4) desc then id asc, returns [{"id", "title", "score"}].

6. Verification Checklist

1. Part A Checkpoints: Run python load_seed.py twice (users=20 routes=10 trips=50 bookings=110 ledger=102) and execute sql/reports.sql (R1–R5).
1. Part B Walkthrough: Reset DB with python load_seed.py, start uvicorn main:app --port 8000, and run steps W01–W28 + CORS OPTIONS preflight checks (http://localhost:5500 vs http://evil.test).
1. Part C Checkpoints: Verify algo.py unit outputs (1225 comparisons vs 50 lookups), /routes/1/timetable, /ai/search (including 502 on "hello there"), and /advisories/search.
