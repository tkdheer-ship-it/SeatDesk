# SeatDesk

SeatDesk is a full-stack intercity bus seat-booking platform that allows passengers to search trips, reserve seats and manage bookings. It also provides dedicated dashboards for bus operators and conductors to manage trips, bookings and passenger journeys.

## Live Application

| Service | URL |
|---|---|
| Frontend | https://seatdesk-frontend-nine.vercel.app/ |
| Backend API | https://seatdesk-backend-n6ry.onrender.com |
| API Health | https://seatdesk-backend-n6ry.onrender.com/health |
| API Documentation | https://seatdesk-backend-n6ry.onrender.com/docs |
| GitHub Repository | https://github.com/tkdheer-ship-it/SeatDesk |

## Technology Stack

- Frontend: HTML5, CSS3, Vanilla JavaScript
- Backend: Python, FastAPI
- ORM: SQLAlchemy
- Database: SQLite (local development), PostgreSQL (production supported)
- Authentication: JWT
- AI Integration: Google Gemini API / Mock mode
- Frontend Deployment: Vercel
- Backend Deployment: Render

## User Roles and Workflows

### Passenger
- Register and log in.
- Search intercity trips by route and travel date.
- View trip details, fares and seat availability.
- Create temporary booking holds.
- Complete simulated payments.
- View booking history and booking status.
- Cancel eligible bookings.

### Operator
- Access the operator dashboard.
- Create and manage owned trips.
- Update trip information.
- Claim available unassigned trips.
- Assign conductors to trips.
- Monitor passenger bookings.
- View booking summaries and revenue.
- Release expired booking holds for managed trips.

### Conductor
- Access the conductor dashboard.
- View assigned trips.
- View passenger and booking details.
- Update permitted boarding statuses.
- Complete assigned trips.
- View past trip history.

Backend role-based access control protects role-specific operations and data.

## Demo Accounts

Use the following accounts to explore the deployed application.

**Demo password for all accounts:**

`SeatDesk@2026`

| Role | Demo Email |
|---|---|
| Passenger | demo.passenger01@seatdesk.test |
| Passenger | demo.passenger02@seatdesk.test |
| Passenger | demo.passenger03@seatdesk.test |
| Passenger | demo.passenger04@seatdesk.test |
| Passenger | demo.passenger05@seatdesk.test |
| Passenger | demo.passenger06@seatdesk.test |
| Passenger | demo.passenger07@seatdesk.test |
| Passenger | demo.passenger08@seatdesk.test |
| Passenger | demo.passenger09@seatdesk.test |
| Passenger | demo.passenger10@seatdesk.test |
| Passenger | demo.passenger11@seatdesk.test |
| Passenger | demo.passenger12@seatdesk.test |
| Passenger | demo.passenger13@seatdesk.test |
| Passenger | demo.passenger14@seatdesk.test |
| Passenger | demo.passenger15@seatdesk.test |
| Passenger | demo.passenger16@seatdesk.test |
| Passenger | demo.passenger17@seatdesk.test |
| Passenger | demo.passenger18@seatdesk.test |
| Operator | demo.operator@seatdesk.test |
| Conductor | demo.conductor@seatdesk.test |

**How to log in:**
1. Open the [SeatDesk application](https://seatdesk-frontend-nine.vercel.app/).
2. Select the login option.
3. Enter one of the demo email addresses above.
4. Enter the shared demo password.
5. Access the dashboard corresponding to the account's role.

**Demo account notice:** These are shared demonstration accounts. Booking and trip changes may be visible to other users. Do not enter personal or sensitive information. Use a newly registered passenger account for independent testing.

## Project Structure

```text
SeatDesk/
├── backend/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   └── requirements.txt
├── frontend/          # Vercel deployment frontend
├── web/               # Local development frontend
├── .env.example
└── README.md
```

## Local Setup

### Prerequisites

- Python 3.10 or later
- Git
- A modern web browser

### 1. Clone the repository

```powershell
git clone https://github.com/tkdheer-ship-it/SeatDesk.git
cd SeatDesk
```

### 2. Create and activate a virtual environment

```powershell
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

```powershell
python -m pip install --upgrade pip
pip install -r .\backend\requirements.txt
```

### 4. Configure environment variables

Create the backend environment file:

```powershell
Copy-Item .\backend\.env.example .\backend\.env
```

Configure `backend/.env`:

```env
DATABASE_URL=
JWT_SECRET=replace_with_a_private_secret_at_least_32_characters
JWT_EXPIRE_MINUTES=60
LLM_MODE=mock
GEMINI_API_KEY=
```

Leave `DATABASE_URL` empty to use the default local SQLite configuration.

Keep your actual API keys, database credentials and JWT secret private. Never commit your real `.env` file to GitHub.

### 5. Start the backend

From the repository root:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000 --app-dir backend
```

Backend URL:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

### 6. Start the frontend

Open a second PowerShell terminal from the repository root:

```powershell
python -m http.server 5500 --directory web --bind 127.0.0.1
```

Open the application:

http://127.0.0.1:5500

## Environment Variables

| Variable | Description |
|---|---|
| DATABASE_URL | Database connection URL |
| JWT_SECRET | Secret used for JWT authentication |
| JWT_EXPIRE_MINUTES | JWT token expiration time |
| LLM_MODE | AI mode: mock or Gemini |
| GEMINI_API_KEY | Google Gemini API key, when using Gemini |

### Render Deployment

Configure the following environment variables in Render → Your Service → Environment:

- `DATABASE_URL`
- `JWT_SECRET`
- `JWT_EXPIRE_MINUTES`
- `LLM_MODE`
- `GEMINI_API_KEY` (when using Gemini)

For production, use a hosted PostgreSQL database and a strong private JWT secret.

## Features

- Passenger registration and JWT authentication
- Role-based access control
- Intercity bus trip search
- Route and timetable information
- Seat availability management
- Temporary booking holds
- Booking creation and management
- Simulated payment processing
- Booking cancellation
- Booking status management
- Automatic stale booking hold release
- Operator dashboard and trip management
- Conductor assignment
- Conductor dashboard and passenger management
- Booking summaries and revenue information
- AI-powered trip search
- Travel advisory search

## Time Zone Policy

Trip departures are stored as local wall-clock timestamps in India Standard Time (IST).

Trip search, trip creation, booking eligibility, cancellation windows and stale-hold timing follow the same IST policy.

## Deployment Architecture

```text
Passenger / Operator / Conductor
              |
              v
       Vercel Frontend
              |
          REST API
              |
              v
       Render Backend
        FastAPI
              |
              v
      SQLAlchemy ORM
              |
              v
      PostgreSQL Database
```

- Frontend: Vercel
- Backend: Render
- Database: SQLite for local development; PostgreSQL supported for production
- Authentication: JWT
- API Communication: REST API

## Project Objective

The objective of SeatDesk is to develop a secure and reliable intercity bus reservation platform that simplifies online seat booking for passengers and provides bus operators and conductors with dedicated tools to manage trips, bookings and passenger journeys.

## Important Notes

- Online payments are simulated; no real payment gateway is connected.
- Demo accounts are intended for application testing.
- Production data should be stored in a persistent hosted database.
- Never expose private credentials or API keys in the repository.

## API Documentation

Explore the backend endpoints:

https://seatdesk-backend-n6ry.onrender.com/docs

---

**Developed as a full-stack bus seat-booking application using FastAPI, SQLAlchemy and Vanilla JavaScript.**
