# FoodPilot AI — Backend

FastAPI backend for FoodPilot AI. Single modular application that will host
authentication, restaurant/menu/cart/order APIs, the AI agent, guardrails,
dataset seeding, and the order lifecycle simulator.

## Stack

Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2.0 · Psycopg 3 · Alembic ·
Pydantic v2 · Pydantic Settings · pytest · HTTPX

## Setup

```powershell
cd Backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in values:

```powershell
copy .env.example .env
```

| Variable        | Description                                             |
| --------------- | ------------------------------------------------------- |
| `APP_NAME`      | Application name                                        |
| `APP_ENV`       | `development` / `production`                            |
| `DEBUG`         | Enable debug mode                                       |
| `DATABASE_URL`  | `postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE` |
| `JWT_SECRET`    | Secret for JWT signing (used by future auth phase)      |
| `JWT_ALGORITHM` | JWT algorithm (default `HS256`)                         |
| `FRONTEND_URL`  | Allowed CORS origin (`http://localhost:5173`)           |

`.env` is git-ignored — never commit credentials.

## Running

```powershell
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>
- DB health: <http://localhost:8000/health/db>

## Testing

```powershell
pytest
```

## Migrations

```powershell
alembic revision --autogenerate -m "description"
alembic upgrade head
```

Requires `DATABASE_URL` to be set in `.env`.
