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

### Run tests

```powershell
cd backend
python -m pytest
```
