# SeatDesk

A secured seat-booking platform for intercity bus travel, featuring passenger booking, seat availability, booking holds, payment simulation, and operator management.

## Tech stacks

- Frontend: HTML, CSS, Vanilla JavaScript
- Backend: Python, FastAPI
- ORM: SQLAlchemy
- Database: SQLite (default), PostgreSQL supported
- Authentication: JWT
- AI Integration: Gemini API / Mock mode
- Frontend Deployment: Vercel
- Backend Deployment: Render

## Live URLs

- Frontend (Vercel): https://seatdesk-frontend-nine.vercel.app/
- API (Render): https://seatdesk-backend-n6ry.onrender.com
- API Health: https://seatdesk-backend-n6ry.onrender.com/health
- API Documentation: https://seatdesk-backend-n6ry.onrender.com/docs
- GitHub Repository: https://github.com/tkdheer-ship-it/SeatDesk

## User roles

| Role | Responsibilities |
|---|---|
| Passenger | Register, log in, search trips, book seats, make dummy payments and manage personal bookings |
| Operator | Manage owned trips, assign conductors, monitor bookings and release stale holds for owned trips |
| Conductor | View assigned trips and passenger bookings; advance permitted boarding and completion statuses |

## Local setup

### Backend

```bash
cd backend
python -m venv .venv
```

Activate virtual environment:

Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables in `backend/.env`:

```env
DATABASE_URL=sqlite:///./seatdesk.db
JWT_SECRET=your_secure_secret_at_least_32_characters
JWT_EXPIRE_MINUTES=60
LLM_MODE=mock
GEMINI_API_KEY=
```

Run backend:

```bash
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd web
python -m http.server 5500
```

Open:

http://127.0.0.1:5500

Local API:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

## Environment variables

### Render

Configure these in Render → Environment:

- `DATABASE_URL`
- `JWT_SECRET`
- `JWT_EXPIRE_MINUTES`
- `LLM_MODE`
- `GEMINI_API_KEY` (if using Gemini)

**Database:** SQLite is the default local configuration. PostgreSQL is also supported through the `DATABASE_URL` setting.

Trip departures are stored as local wall-clock timestamps in India Standard Time (IST). Search, trip creation, booking eligibility, cancellation windows and stale-hold timing use the same IST policy.

**Important:** For persistent production data, configure a hosted PostgreSQL database or a suitable persistent disk for SQLite.

## API Documents

https://seatdesk-backend-n6ry.onrender.com/docs

## Features

- Passenger registration and JWT authentication
- Role-based access control
- Intercity bus trip search
- Trip details and route timetable
- Seat availability management
- Temporary seat booking holds
- Booking creation and management
- Dummy payment processing
- Booking cancellation
- Booking status management
- Automatic stale booking hold release
- Operator dashboard and booking summary
- AI-powered trip search
- Travel advisories search

## Project Objective

To develop a secure and reliable intercity bus seat-booking system that helps passengers discover trips and reserve seats while helping operators manage seat availability, booking activity, and expired booking holds.

## Deployment Architecture

- Frontend: Vercel
- Backend: Render
- Database: SQLite by default / PostgreSQL supported
- Authentication: JWT
- API Communication: REST API
