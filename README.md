# TravelWallet AI

TravelWallet AI is the existing React dashboard with a FastAPI/MongoDB backend. The implemented foundation includes password-based account access, protected routes, owner-scoped finance and trip APIs, dashboard calculations, budgets, savings goals, trip expenses, preferences, notifications, reports/exports, and server-side AI/OCR integration points. Availability of database, password-reset email, Gemini, and OCR services depends on local configuration. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for what has and has not been verified.

## Requirements

- Node.js 20.19+ or 22.12+
- Python 3.10+ (the project has been tested with Python 3.12)
- MongoDB Community Server or a MongoDB Atlas cluster
- Optional: SMTP account for password-reset links
- Optional: Gemini API key for AI itineraries and the financial assistant
- Optional: PaddleOCR runtime/models for receipt scanning

## Install

Run these commands from the project root in Windows PowerShell:

```powershell
npm.cmd install
Copy-Item .env.example .env
py -3 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

If Python is not installed, install Python 3.12 from [python.org](https://www.python.org/downloads/windows/) and enable the Python launcher. Do not copy real credentials into either `.env.example` file. `.env` files and virtual environments are ignored by Git.

## Configure MongoDB and secrets

The backend reads `backend\.env`. The default database name is `travelwallet_ai`, and the default URI uses local MongoDB:

```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=travelwallet_ai
```

For Atlas, use the URI from the Atlas **Connect** dialog and put the value only in your ignored local `backend\.env`:

```dotenv
MONGODB_URI=mongodb+srv://<database-user>:<url-encoded-password>@<cluster-host>/?retryWrites=true&w=majority
MONGODB_DATABASE=travelwallet_ai
```

Create a dedicated database user with only the required database permissions, URL-encode special characters in its password, and restrict Atlas Network Access to your development IP. Never share the URI or commit it. Create a private JWT signing key locally; for example:

```powershell
$bytes = New-Object byte[] 48
[System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
$secret = [Convert]::ToBase64String($bytes)
Add-Content backend\.env "JWT_SECRET_KEY=$secret"
```

Keep the generated value private. Set `COOKIE_SECURE=true` when serving the API over HTTPS. For local HTTP development, the example uses `false`.

The API health endpoint returns 200 when the process is running. Only `GET /api/v1/health/database` tests a real MongoDB ping; it returns 503 when MongoDB is unavailable. Do not treat API health as proof of database connectivity.

## Optional integrations

Password-reset email requires SMTP. Account registration and login do not require email verification. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, and `SMTP_USE_STARTTLS` in `backend\.env` to enable password-reset email.

For local development, Mailpit can capture email without sending it externally. Install Mailpit from its [official releases](https://github.com/axllent/mailpit/releases), start it, then use this local-only configuration:

```dotenv
SMTP_HOST=127.0.0.1
SMTP_PORT=1025
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=travelwallet@localhost
SMTP_USE_STARTTLS=false
```

Open the Mailpit inbox at `http://127.0.0.1:8025` to retrieve password-reset links. This confirms delivery to the local test inbox only; it does not deliver messages to real recipients. For production, configure an authenticated SMTP provider with STARTTLS, a verified sender address/domain, and credentials kept only in the backend environment. Plaintext SMTP is restricted to local development.

AI features use Gemini from the backend only. Set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`) in `backend\.env`; the key must not be put in frontend variables. Generated travel costs are estimates, not live travel prices or availability.

Receipt scanning accepts JPEG, PNG, and WebP files up to 8 MB. OCR output remains a review draft until explicitly confirmed. The base backend dependencies do not include the large OCR runtime. To enable it, install the optional dependencies:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-ocr.txt
```

PaddleOCR may download model data at first use. Receipt upload will report OCR as unavailable until its runtime and models are ready.

## Run the application

Start the backend in one PowerShell window:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in another window from the project root:

```powershell
npm.cmd run dev
```

Open `http://localhost:5173`. The frontend API base defaults to `http://127.0.0.1:8000/api/v1`; override it in the root `.env` with `VITE_API_BASE_URL` and restart Vite if needed. Swagger and ReDoc are at `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/redoc`.

## Test and build

```powershell
npm.cmd run lint
npm.cmd run build
backend\.venv\Scripts\python.exe -m pytest backend\app\tests -q
backend\.venv\Scripts\python.exe -m pip check
```

The API tests use an isolated in-memory Mongo-compatible test database; they do not prove that a live MongoDB instance is configured. Browser-based persistence tests require a reachable isolated test database and email delivery. See [TEST_REPORT.md](TEST_REPORT.md) for the latest E2E run and its configuration limits.

## Data model

See [backend/docs/mongodb-schema.md](backend/docs/mongodb-schema.md) for the MongoDB document shapes, ownership rules, and indexes for users, transactions, categories, budgets, savings goals, trips, itineraries, receipts, and notifications. Money is persisted using MongoDB `Decimal128`; trip expenses use the same transaction record as finance history.

## Current implementation boundaries

- Account access includes registration, login/logout, refresh sessions, password reset/change, profile update, and account deletion. New accounts can sign in immediately; existing `email_verified` fields are ignored and are not rewritten.
- Finance APIs and dashboard values are account-scoped and use the database; no demo-value fallback is used after a backend error.
- Trip records and expenses are implemented; expenses are linked to the ordinary transaction ledger rather than duplicated.
- The AI and receipt UI require the optional service configuration above. OCR extraction must be reviewed before a transaction is created.
- Recurring-payment automation, full group-expense settlement, checklist management, and some travel-management workflows are not complete. Do not rely on these as implemented features.
- Production build may show a bundle-size advisory from the charting dependency; it is not a build failure.
