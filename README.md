# FoodPilot AI

AI-powered food ordering platform built as part of the Twiggy Genie assessment.
FoodPilot AI combines a React frontend, a modular FastAPI backend, an AI agent
(orchestrated inside the backend), a standalone MCP server, PostgreSQL
persistence, and an evaluation suite.

## Project features

- User accounts, profiles and JWT authentication
- Restaurant and menu discovery APIs (search, filters, sorting, pagination)
- Delivery ETA estimates (Haversine-based with documented fallbacks)
- Cart management and checkout with order snapshots
- Guardrails: diet/allergen/budget checks and prompt-injection detection
- MCP server exposing 8 food-ordering tools to external AI assistants
- Secure two-step order confirmation (single-use, expiring confirmation ids)
- Gemini-powered conversational food ordering agent (Phase 8)
- React chat UI for the agent with explicit order confirmation
- Automated evaluation framework covering intents, guardrails, workflows, and adversarial cases

## Technology stack

| Layer    | Technologies                                             |
| -------- | -------------------------------------------------------- |
| Frontend | React, Vite, JavaScript, JSX                             |
| Backend  | Python 3.12, FastAPI, Uvicorn                            |
| Data     | PostgreSQL, SQLAlchemy 2.0, Psycopg 3, Alembic            |
| Config   | Pydantic v2, Pydantic Settings, python-dotenv            |
| Testing  | Pytest, HTTPX, FastAPI TestClient                        |
| DevOps   | Git, GitHub                                              |

## Project structure

```
FoodPilot AI/
├── Backend/                  # FastAPI backend (single backend for everything)
│   ├── app/
│   │   ├── core/             # config, database
│   │   ├── models/           # SQLAlchemy models (users, restaurants, dishes, cart, orders)
│   │   ├── schemas/          # Pydantic schemas (auth, profile, commerce)
│   │   ├── api/routes/       # HTTP routers (health, auth, profile, eval,
│   │   │                     #   restaurants, dishes, cart, orders)
│   │   ├── services/         # business logic (user, restaurant, dish,
│   │   │                     #   cart, order, eta)
│   │   ├── agent/            # AI agent orchestration (future phases)
│   │   ├── guardrails/       # agent safety guardrails (future phases)
│   │   ├── seed/             # dataset import (dataset_import.py)
│   │   └── simulator/        # order lifecycle simulator (future phases)
│   ├── alembic/              # database migrations
│   ├── tests/                # pytest suite
│   ├── venv/                 # Python virtual environment (git-ignored)
│   ├── requirements.txt
│   ├── .env / .env.example
│   └── pytest.ini
├── Frontend/                 # React + Vite application
│   ├── public/
│   └── src/
├── MCP_Server/               # standalone MCP server (Streamable HTTP)
│   ├── foodpilot_mcp/        # server, auth, context, errors, tools/
│   ├── tests/                # MCP test suite (68 tests)
│   ├── requirements.txt
│   ├── .env.example
│   └── README.md             # full MCP documentation
├── Evals/                    # evaluation framework (Phase 7)
│   ├── run_evals.py          # CLI: python -m Evals.run_evals --suite all
│   ├── datasets/             # loaders, normalization, integrity manifest
│   ├── interpreters/         # deterministic baseline interpreter
│   ├── evaluators/ metrics/ runners/ reports/ scenarios/ tests/
│   └── README.md             # full evals documentation
├── dataset/                  # ORIGINAL Twiggy Genie dataset — READ ONLY
│   ├── dishes.csv / dishes.json
│   ├── restaurants.csv / restaurants.json
│   ├── intents.json
│   └── README.md
├── README.md
└── ARCHITECTURE.md
```

> **Dataset policy:** everything inside `dataset/` is the original assessment
> data. It must never be modified, regenerated, or used for temporary files.

## Backend installation

Requires **Python 3.12**.

```powershell
cd Backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

No separate PostgreSQL client library is needed: `psycopg-binary` includes it.
Windows on ARM64 has no such package, so `pg8000` is installed and used there
automatically.

## Frontend installation

Requires **Node.js 18+** and **npm**.

```powershell
cd Frontend
npm install
```

## PostgreSQL configuration

1. Create a PostgreSQL database (local install, or a managed provider such as
   Supabase or Neon).
2. Copy `Backend/.env.example` to `Backend/.env`.
3. Set `DATABASE_URL` using the SQLAlchemy + Psycopg 3 format:

   ```
   DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE
   ```

   For Supabase/Neon, use the connection string from your provider dashboard
   (pooler URLs are supported).

> Never commit `.env` or real credentials — both are git-ignored.

## Environment variables

See `Backend/.env.example`:

| Variable        | Purpose                              |
| --------------- | ------------------------------------ |
| `APP_NAME`      | Application name                     |
| `APP_ENV`       | Environment (development/production) |
| `DEBUG`         | Debug mode                           |
| `DATABASE_URL`      | PostgreSQL connection string         |
| `JWT_SECRET`        | JWT signing secret (auth tokens)     |
| `JWT_ALGORITHM`     | JWT algorithm                        |
| `JWT_EXPIRE_MINUTES`| Access-token lifetime (default 60)   |
| `FRONTEND_URL`      | Allowed CORS origin                  |
| `DELIVERY_FEE`      | Flat delivery fee (default 40.0)     |
| `ETA_AVG_SPEED_KMH` | ETA travel speed assumption          |
| `ETA_BUFFER_MINUTES`| ETA handling buffer                  |
| `ETA_FALLBACK_TRAVEL_MINUTES` | ETA fallback travel time    |
| `GEMINI_API_KEY`          | Gemini API key (secret, git-ignored) |
| `GEMINI_MODEL`            | Gemini model (default `gemini-3.5-flash`) |
| `GEMINI_TIMEOUT_SECONDS`  | Provider timeout (default 30) |
| `AGENT_MAX_ITERATIONS`    | Max model/tool loop iterations (default 12) |
| `AGENT_HISTORY_LIMIT`     | Conversation history cap (default 30) |

## Running all services locally

Three terminals (PowerShell). Ports verified against the actual config —
the backend is **8000**, not 8001:

```powershell
# Terminal 1 — FastAPI backend  ->  http://localhost:8000  (/docs for Swagger)
cd Backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000

# Terminal 2 — MCP server  ->  http://127.0.0.1:8100/mcp
cd MCP_Server
..\Backend\venv\Scripts\python -m foodpilot_mcp.server

# Terminal 3 — React frontend  ->  http://localhost:5173
cd Frontend
npm run dev
```

| Service  | URL                              | Notes                                   |
| -------- | -------------------------------- | --------------------------------------- |
| Frontend | http://localhost:5173            | calls the backend directly (CORS)       |
| Backend  | http://localhost:8000            | `/docs`, `/health`, `/health/db`        |
| MCP      | http://127.0.0.1:8100/mcp        | Streamable HTTP, Bearer JWT required    |

The agent (`POST /api/v1/agent/chat`) imports the same MCP tool functions
directly — the standalone MCP server on :8100 is for external MCP clients
and the evals harness; the frontend never talks to it. First run only:
`cd Backend; .\venv\Scripts\python -m app.seed.dataset_import` seeds the
dataset (idempotent — safe to re-run).

## Running the backend

```powershell
cd Backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

- API root: <http://localhost:8000/>
- Health check: <http://localhost:8000/health>
- DB health check: <http://localhost:8000/health/db>
- **Swagger UI:** <http://localhost:8000/docs>
- **ReDoc:** <http://localhost:8000/redoc>

## Running the frontend

```powershell
cd Frontend
npm run dev
```

The Vite dev server runs at <http://localhost:5173>. The frontend calls the
backend directly at `http://localhost:8000` (absolute URL in
`src/services/api.js`, allowed via CORS `FRONTEND_URL`); a `/api` proxy to
the backend also exists in `vite.config.js` but is unused by the app.

## Testing

```powershell
cd Backend
.\venv\Scripts\Activate.ps1
pytest
```

Tests use `fastapi.testclient` + HTTPX. Security/schema tests are fully
offline; API tests run against the configured database and only create and
remove their own fixture rows — no real credentials required.

## Running the MCP server

The MCP server runs inside the Backend virtualenv (it imports `Backend/app`
for services, guardrails and JWT validation — no duplicated logic):

```powershell
cd MCP_Server
..\Backend\venv\Scripts\pip install -r requirements.txt
..\Backend\venv\Scripts\python -m foodpilot_mcp.server
```

Listens on `MCP_HOST:MCP_PORT` (default `127.0.0.1:8100`), Streamable HTTP
transport at `/mcp`, Bearer JWT required (see `MCP_Server/README.md`).

## AI agent (Phase 8)

The backend hosts a Gemini-powered chat agent at `POST /api/v1/agent/chat`
(Bearer JWT — including eval tokens). It calls the same eight MCP tools the
external server exposes, with the request user's identity — the model can
never act as another user, invent ids/prices, or place/cancel orders without
explicit user approval (`confirm_order` or an approval phrase; >₹2000 orders
keep the two-step high-value ack). Provider status: `GET /api/v1/agent/status`.
The React frontend (`Frontend/`) is a chat UI — sign in, chat, confirm orders.
Full details: `Backend/README.md` § Gemini agent.

## Evaluation

```powershell
# deterministic suites (no API cost)
Backend\venv\Scripts\python -m Evals.run_evals --suite all

# LIVE Gemini agent evaluation (consumes API quota, explicit opt-in)
Backend\venv\Scripts\python -m Evals.run_evals --suite llm
```

The `llm` suite drives the real agent through all 40 intent cases and 23
scenarios and writes separate reports to `Evals/reports/` (see
`Evals/README.md`).

## Database

PostgreSQL (Supabase) with all application tables in the **`foodpilot` schema**:
`users`, `user_profiles`, `restaurants`, `dishes`, `carts`, `cart_items`,
`orders`, `order_items`, `order_confirmations`. UUID primary keys; original dataset ids
(`R001`–`R120`, `D0001`–`D3000`) are preserved in unique `source_id` columns.

- 120 restaurants and 3,000 dishes are seeded from `dataset/` (read-only).
- Re-run the idempotent import: `cd Backend && python -m app.seed.dataset_import`
- Migrations: `cd Backend && alembic upgrade head` (see `Backend/README.md`).

## Database migrations (Alembic)

With `DATABASE_URL` configured in `Backend/.env`:

```powershell
cd Backend
.\venv\Scripts\Activate.ps1

# Generate a migration after changing models
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

## GitHub setup

The repository lives at the `FoodPilot AI/` root (single repo — never create
separate repos inside `Backend/` or `Frontend/`).

```powershell
cd "FoodPilot AI"
git init
git add .
git commit -m "Initial FoodPilot AI foundation"
git branch -M main
git remote add origin https://github.com/<your-username>/FoodPilot-AI.git
git push -u origin main
```

The GitHub repository must be **public** and named `FoodPilot-AI` (or a
suitable lowercase equivalent).
