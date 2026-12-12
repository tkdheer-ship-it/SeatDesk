# SeatDesk

SeatDesk is a FastAPI intercity bus booking API with a plain HTML, CSS, and JavaScript browser client. The backend lives in `backend/` and the client lives in `web/`.

## Run

From a clean checkout, open a terminal at the repository root and run the following in PowerShell:

```powershell
cd backend
python -m venv ..\.venv
..\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python load_seed.py
uvicorn main:app --port 8000
```

In a second terminal, serve the browser client:

```powershell
cd web
python -m http.server 5500
```

Open `http://localhost:5500`. The API documentation is available at `http://127.0.0.1:8000/docs`.

On macOS or Linux, create and activate the environment with `python3 -m venv .venv` and `source .venv/bin/activate`; run the loader and Uvicorn from `backend/` and serve `web/` on port 5500.

## Configuration

Copy `backend/.env.example` to `backend/.env` and configure:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy database URL. Blank or unset uses `sqlite:///./seatdesk.db`. For Supabase, use its PostgreSQL connection URL; PostgreSQL URLs are handled through psycopg. |
| `JWT_SECRET` | Private signing key for HS256 access tokens. Replace the development value before deployment. |
| `JWT_EXPIRE_MINUTES` | Access-token lifetime in minutes. |
| `LLM_MODE` | `mock` for offline parsing or `gemini` for hosted Gemini. |
| `GEMINI_API_KEY` | Required only when `LLM_MODE=gemini`. |

Mock mode needs no API key. To use Gemini, install the optional client with `pip install google-genai`, then set `LLM_MODE=gemini` and `GEMINI_API_KEY`. PostgreSQL seed loading resets the `users`, `routes`, `trips`, `bookings`, and `ledger` sequences after preserving the seeded IDs. The supplied `seed_data.py`, `mock_llm.py`, and `advisories.py` must be present at the repository root for seed loading and the Part C assistant features.

## Endpoint Table

| Method | Path | Required role | Success | Common failures |
| --- | --- | --- | --- | --- |
| GET | `/health` | Public | 200 | — |
| POST | `/auth/register` | Public | 201 | 400 duplicate email; 422 invalid fields/password |
| POST | `/auth/login` | Public | 200 | 401 wrong credentials |
| GET | `/auth/me` | Any authenticated user | 200 | 401 missing or invalid token |
| GET | `/trips` | Public | 200 | 422 invalid filters or pagination |
| GET | `/trips/{trip_id}` | Public | 200 | 404 unknown trip |
| POST | `/bookings` | Passenger | 201 | 400 departed trip or insufficient seats; 403 wrong role; 404 unknown trip; 422 invalid seats |
| GET | `/bookings` | Passenger, operator | 200 | 403 wrong role; 422 invalid pagination |
| POST | `/bookings/{booking_id}/pay` | Owning passenger | 200 | 400 not held; 403 not owner/role; 404 unknown booking |
| PATCH | `/bookings/{booking_id}/status` | Operator, conductor | 200 | 400 invalid transition; 403 wrong role; 404 unknown booking; 422 invalid status |
| POST | `/bookings/{booking_id}/cancel` | Owning passenger | 200 | 400 non-cancellable; 403 not owner/role; 404 unknown booking |
| GET | `/operator/summary` | Operator | 200 | 403 wrong role |
| POST | `/operator/release-stale-holds` | Operator | 200 | 403 wrong role |
| GET | `/routes/{route_id}/timetable` | Public | 200 | 404 unknown route; 422 missing query parameters |
| POST | `/ai/search` | Public | 200 | 502 parsing/model failure |
| GET | `/advisories/search` | Public | 200 | 422 invalid query; 503 supplied helper files missing |

## Algorithms

| Function | Approach | Time complexity |
| --- | --- | --- |
| `merge_sorted(a, b, key)` | Two-pointer merge; ties take from `a` first | O(n + m) |
| `second_highest_fare(fares)` | Single pass tracking two distinct maxima | O(n) |
| `duplicate_bookings(bookings)` | Dictionary frequency count, then sorted duplicate keys | O(n + k log k) including output sort |
| `pairs_for_budget_nested(fares, budget)` | Compare each index pair once | O(n²) |
| `pairs_for_budget_hashed(fares, budget)` | Complement lookup in a hash map | O(n + p log p) including pair sorting |

For 50 fares, the nested implementation performs 50 × 49 / 2 = 1225 comparisons. The hashed version makes 50 complement lookups. Dictionary lookup is O(1) on average, though collisions can increase the cost. `cosine_similarity` computes the dot product and vector magnitudes directly.

## Verification Log

Observed during this build:

- Python compilation completed successfully for the backend modules.
- `GET /health` returned 200 with `{"status":"ok"}` and an `X-Process-Time` response header.
- An auth and booking smoke flow verified registration, `/auth/me` without a password hash, login, `held → confirmed → boarded → completed`, and rejection of completed-booking cancellation with 400.
- `python backend/load_seed.py` could not run to completion because the supplied root `seed_data.py` is absent. The `mock_llm.py` and `advisories.py` helpers are absent as well, so seed counts, SQL report outputs, AI parsing, and advisory rankings remain unverified.
- The configured local database used SQLite. No Supabase URL was configured, so live PostgreSQL connectivity was not verified.
- The W01–W28, CORS-origin/rejection, R1–R5, full Part C, and F1–F10 reference walkthroughs have not been run; no results are claimed for them.

The local `main` branch has 11 commits with messages describing their changes. No Git remote is configured, so this workspace has not been published to a public repository.
