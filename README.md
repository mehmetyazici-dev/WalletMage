## Backend

The backend is a FastAPI app in `backend/`.

### Run locally

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

The health check is available at:

```text
http://127.0.0.1:8000/health
```

### Run with Docker Compose

From the project root:

```powershell
$env:JWT_SECRET_KEY = "change-this-local-development-secret-32-characters"
docker compose up --build
```

This starts:

- PostgreSQL on port `5432`
- Backend API on port `8000`
- A persistent Docker volume named `walletmage_postgres_data`

The backend uses this database URL inside Docker:

```text
postgresql+psycopg://walletmage:walletmage@postgres:5432/walletmage
```

The backend also needs `JWT_SECRET_KEY` for signing login tokens.

The backend waits and retries until PostgreSQL accepts connections.

Stop the services:

```powershell
docker compose down
```

Stop the services and delete the local PostgreSQL volume:

```powershell
docker compose down -v
```

### Database configuration

Set `DATABASE_URL` before running the app or migrations.

Example:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://walletmage:walletmage@localhost:5432/walletmage"
```

You can also copy `backend/.env.example` to `backend/.env` for local reference. The app reads `DATABASE_URL` from the environment.

### Run migrations

Create a migration after adding or changing SQLAlchemy models:

```powershell
cd backend
python -m alembic revision --autogenerate -m "describe change"
```

Apply migrations to the database:

```powershell
cd backend
python -m alembic upgrade head
```

Run migrations against the Docker Compose database:

```powershell
docker compose exec backend python -m alembic upgrade head
```

### Authentication endpoints

Register a user:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/auth/register -ContentType "application/json" -Body '{"email":"user@example.com","password":"secretpass123"}'
```

Log in:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/auth/login -ContentType "application/json" -Body '{"email":"user@example.com","password":"secretpass123"}'
```

The login response includes an access token. Send that token as a bearer token when calling protected endpoints like `/users/me`.

### Expense endpoints

The expense endpoints require a bearer token from `/auth/login`.

Create an expense:

```powershell
$token = $login.access_token
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/expenses -Headers @{ Authorization = "Bearer $token" } -ContentType "application/json" -Body '{"amount":"12.50","currency":"USD","category":"Food","description":"Lunch","spent_at":"2026-06-02T12:00:00Z"}'
```

List your expenses:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/expenses -Headers @{ Authorization = "Bearer $token" }
```

Get one expense:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/expenses/1 -Headers @{ Authorization = "Bearer $token" }
```

Update one expense:

```powershell
Invoke-RestMethod -Method Patch -Uri http://127.0.0.1:8000/expenses/1 -Headers @{ Authorization = "Bearer $token" } -ContentType "application/json" -Body '{"category":"Groceries"}'
```

Delete one expense:

```powershell
Invoke-RestMethod -Method Delete -Uri http://127.0.0.1:8000/expenses/1 -Headers @{ Authorization = "Bearer $token" }
```

### Analytics endpoints

Analytics endpoints also require a bearer token.

Monthly summary:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/analytics/monthly-summary?year=2026&month=6" -Headers @{ Authorization = "Bearer $token" }
```

Category breakdown for a date range. The `end_date` is exclusive, so `2026-07-01` means up to the start of July 1:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/analytics/category-breakdown?start_date=2026-06-01&end_date=2026-07-01" -Headers @{ Authorization = "Bearer $token" }
```

Compare two months:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/analytics/compare-months?year_a=2026&month_a=5&year_b=2026&month_b=6" -Headers @{ Authorization = "Bearer $token" }
```

### Run tests

```powershell
cd backend
python -m pytest
```
