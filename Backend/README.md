# FoodPilot AI — Backend

FastAPI backend for FoodPilot AI. Single modular application that will host
authentication, restaurant/menu/cart/order APIs, the AI agent, guardrails,
dataset seeding, and the order lifecycle simulator.

## Stack

Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2.0 · Psycopg 3 · Alembic ·
Pydantic v2 · Pydantic Settings · PyJWT · bcrypt · pytest · HTTPX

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
| `DATABASE_URL`        | `postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE` |
| `JWT_SECRET`          | Secret for JWT signing (required for auth endpoints)   |
| `JWT_ALGORITHM`       | JWT algorithm (default `HS256`)                         |
| `JWT_EXPIRE_MINUTES`  | Access-token lifetime in minutes (default `60`)         |
| `FRONTEND_URL`        | Allowed CORS origin (`http://localhost:5173`)           |

`.env` is git-ignored — never commit credentials.

## Running

```powershell
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>
- DB health: <http://localhost:8000/health/db>

## Authentication & user management (Phase 3)

### Architecture

- Passwords are hashed with **bcrypt** (`app/core/security.py`); plaintext
  passwords are never stored or returned.
- Access tokens are **JWTs** (HS256) signed with `JWT_SECRET`. Payload:
  `sub` (user UUID), `iat`, `exp`, `type="access"`, plus optional profile
  claims for eval tokens. Lifetime = `JWT_EXPIRE_MINUTES` (default 60).
- `get_current_user` (`app/api/deps.py`) is the FastAPI dependency that
  resolves `Authorization: Bearer <JWT>` to an active `User`, returning 401
  for missing/invalid/expired tokens or unknown/inactive users.

### Flows

1. **Register** — `POST /api/v1/auth/register` with
   `{"name","email","password"}` (password ≥ 8 chars). Creates `users` +
   `user_profiles` rows in one transaction; `201` returns the user.
   Duplicate email → `409`.
2. **Login** — `POST /api/v1/auth/login` with `{"email","password"}`.
   Returns `{"access_token","token_type":"bearer","expires_in"}`.
   Bad credentials → `401`.
3. **Me** — `GET /api/v1/auth/me` (Bearer) returns the current user + profile.
4. **Profile** — `GET /api/v1/profile` returns the caller's profile (created
   on demand); `PUT /api/v1/profile` partially updates `full_name`, `phone`,
   `address`, `city`, `diet` (`veg|jain|eggetarian|nonveg`), `allergens`
   (list of strings), `budget` (> 0). Profiles are strictly scoped to the
   token's user — there is no way to read or write another user's profile.
5. **Evaluation token** — `POST /api/eval/token` implements the Twiggy Genie
   assessment contract: body `{"diet","allergens","city","budget"}` creates a
   **fresh isolated user** per call (random unusable password, email under
   `eval.foodpilot.local`) and returns `{"token":"<JWT>"}` whose claims echo
   the submitted profile. The token works as a Bearer token on all protected
   endpoints (`/api/v1/auth/me`, `/api/v1/profile`, ...). Repeated calls
   always produce distinct users.

Example:

```powershell
curl -X POST http://localhost:8000/api/eval/token -H "Content-Type: application/json" `
  -d '{"diet":"veg","allergens":["nuts"],"city":"Pune","budget":600}'
# -> {"token":"eyJ..."}

curl http://localhost:8000/api/v1/profile -H "Authorization: Bearer eyJ..."
# -> {"user_id":"...","diet":"veg","allergens":["nuts"],"city":"Pune","budget":"600.00",...}
```

### Testing

```powershell
pytest
```

`tests/test_security.py` and `tests/test_auth_schemas.py` are fully offline.
`tests/test_auth_api.py` exercises the HTTP endpoints against the configured
database; its fixtures create rows and delete **only those rows** at teardown
— no existing data is touched. No real credentials are needed by tests.

## Database schema (`foodpilot`)

All tables live in the PostgreSQL `foodpilot` schema (Alembic's
`alembic_version` table also lives there). UUID primary keys; dataset records
keep their original ids in a unique `source_id` column (`R001`, `D0001`, ...).

| Table            | Purpose                                        | Key constraints |
| ---------------- | ---------------------------------------------- | --------------- |
| `users`          | Accounts (email unique, password_hash)         | —               |
| `user_profiles`  | 1:1 profile (name, phone, address, city, `diet`, `allergens` JSONB, `budget`, dietary prefs JSONB) | unique `user_id` |
| `restaurants`    | 120 seeded restaurants                        | unique `source_id`, `price_band` 1–4 |
| `dishes`         | 3,000 seeded dishes                            | unique `source_id`, FK→restaurants, `veg_type`/`spice_level` (0–5) checks |
| `carts`          | One active cart per user                       | unique `user_id` |
| `cart_items`     | Cart lines                                     | unique (`cart_id`,`dish_id`), `quantity`>0 |
| `orders`         | Orders (`placed`→`confirmed`→`preparing`→`out_for_delivery`→`delivered`/`cancelled`) | status check |
| `order_items`    | Order lines with `unit_price` snapshot         | unique (`order_id`,`dish_id`) |

Relationships: `User`→`UserProfile`/`Cart` (1:1), `User`→`Order` (1:N),
`Restaurant`→`Dish` (1:N), `Cart`→`CartItem` (1:N), `Order`→`OrderItem` (1:N),
`CartItem`/`OrderItem`→`Dish` (N:1).

## Migrations

Alembic is restricted to the `foodpilot` schema (`include_object` filter in
`alembic/env.py`) — this database is shared with other apps, so autogenerate
never touches other schemas.

```powershell
alembic revision --autogenerate -m "description"
alembic upgrade head
alembic downgrade -1
alembic current
```

## Dataset import

The original dataset in `../dataset/` is **read-only**. The importer maps its
JSON files into the models and is idempotent (`ON CONFLICT (source_id) DO
NOTHING`):

```powershell
python -m app.seed.dataset_import
```

Expected result: 120 restaurants, 3,000 dishes (25 dishes per restaurant).

## Verification

```powershell
pytest                                        # 122 tests
python -m app.seed.dataset_import             # idempotent re-run -> 0 inserted
```

Quick DB check:

```powershell
python -c "from app.core.database import engine; from sqlalchemy import text; \
print(engine.connect().execute(text('select count(*) from foodpilot.restaurants')).scalar())"
```

Requires `DATABASE_URL` to be set in `.env`.
