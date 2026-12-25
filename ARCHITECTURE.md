# FoodPilot AI — Architecture

## Overview

FoodPilot AI is an AI-powered food ordering platform composed of four
deployables that communicate over HTTP:

- **Frontend** — React + Vite single-page application.
- **Backend** — one modular FastAPI application that hosts everything:
  auth, restaurant/menu/cart/order APIs, the AI agent, guardrails,
  dataset seeding, and the order simulator.
- **MCP Server** — a separate, standalone application that exposes
  food-ordering tools to external AI assistants (e.g. via the
  Model Context Protocol).
- **Evals** — scripts that measure agent quality.

There is intentionally **no separate AI backend**: the AI agent lives inside
`Backend/app/agent/` and uses the same MCP tools that external assistants use.

## Frontend architecture

- React 18+ with JSX (JavaScript only — no TypeScript).
- Vite for dev server and builds; `@vitejs/plugin-react` for JSX transform.
- `vite.config.js` proxies `/api/*` → `http://localhost:8000` so the frontend
  can call the backend without CORS issues during development.
- Phase 1 ships only the scaffold; food-ordering UI arrives in later phases.

## Backend modular architecture

```
Backend/app/
├── main.py          # FastAPI app factory, CORS, error handlers, routers
├── core/
│   ├── config.py    # Pydantic Settings (env-driven configuration)
│   └── database.py  # SQLAlchemy engine, session factory, get_db dependency
├── models/          # ORM models — all tables in the `foodpilot` PG schema
├── schemas/         # Pydantic request/response schemas (auth, profile, eval)
├── api/routes/      # HTTP routers — health, auth, profile, eval_token,
│                    #   restaurants, dishes, cart, orders
├── api/deps.py      # get_current_user + get_optional_user JWT dependencies
├── services/        # business logic — user, restaurant, dish, cart,
│                    #   order, eta, confirmation services (reused by MCP)
├── agent/           # Gemini agent (Phase 8): provider, prompts,
│                    #   schemas, tool_registry, orchestrator, conversation
├── guardrails/      # diet/allergen/budget/injection rule modules
├── seed/            # dataset import — app.seed.dataset_import (idempotent)
└── simulator/       # order lifecycle simulation (Phase 4+)
```

Design rules:

- `api/routes/` stays thin — validation and HTTP concerns only.
- `services/` holds business logic; routes call services.
- `agent/` orchestrates the conversational ordering flow and calls the same
  tool layer exposed by the MCP server.
- `core/` contains cross-cutting infrastructure (config, DB, security).

## AI agent and MCP server communication

- The **AI agent** (`Backend/app/agent/`, Phase 8) is a Gemini-powered
  tool-calling loop: `provider.py` (google-genai SDK, typed errors, bounded
  retry), `tool_registry.py` (live MCP schemas → function declarations +
  jsonschema validation + execution through the same
  `foodpilot_mcp.tools.*` functions via the contextvar user), and
  `orchestrator.py` (bounded iteration loop + confirmation gating).
- The agent executes tools **in-process** through the same functions the
  MCP server registers — identical code path, identical guardrails. User
  identity comes from the JWT on the `/api/v1/agent/chat` request, never
  from model arguments (`user_id` is schema-forbidden).
- Order safety: `place_order` executes only after an explicit user
  approval bound to a live `preview_order` confirmation; the model's
  `confirm_high_value` value is always discarded — the orchestrator sets it
  only after `EXTRA_CONFIRMATION_REQUIRED`. `cancel_order` requires an
  explicit cancel request. Conversations are in-memory, per-user, TTL'd.
- The **MCP Server** (`MCP_Server/`, Phase 6) is a separate process exposing
  exactly eight tools over MCP Streamable HTTP: `search_restaurants`,
  `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`,
  `track_order`, `cancel_order`.
- The MCP server **directly imports** the Backend's service layer
  (`app.services.*`), guardrails (`app.guardrails.*`), JWT validation
  (`app.core.security`) and session factory (`app.core.database`) — there
  is no duplicated business logic and no separate auth or DB config.
- Bearer auth is enforced by an ASGI middleware that validates the backend
  JWT and binds the user to a request-scoped context; tools never accept
  user-supplied ids.
- Ordering uses a two-step confirmation: `preview_order` issues a
  single-use, expiring `confirmation_id` (persisted in
  `foodpilot.order_confirmations`, cart-fingerprint bound); `place_order`
  consumes it exactly once before the authoritative transactional checkout.
  Orders above ₹2000 require a second explicit `confirm_high_value` ack.

## PostgreSQL integration

- All application tables live in the dedicated **`foodpilot` schema**
  (the database is shared with other apps; Alembic's `include_object`
  filter and `version_table_schema` confine migrations to that schema).
- Tables: `users`, `user_profiles`, `restaurants`, `dishes`, `carts`,
  `cart_items`, `orders`, `order_items`, `order_confirmations` — UUID PKs,
  dataset `source_id`
  unique columns preserve `R001`/`D0001`-style ids.
- The `dataset/` JSON files are imported read-only by
  `Backend/app/seed/dataset_import.py` (idempotent, batched,
  `ON CONFLICT (source_id) DO NOTHING`): 120 restaurants, 3,000 dishes.
- SQLAlchemy 2.0 provides the ORM; Psycopg 3 is the DBAPI driver
  (`postgresql+psycopg://` URLs).
- Alembic manages schema migrations (`alembic/` inside `Backend/`).
- Connection pooling (`pool_size=5`, `max_overflow=10`) plus
  `pool_pre_ping` for resilient connections.
- Works with local PostgreSQL and managed providers (Supabase, Neon) via a
  single `DATABASE_URL` environment variable — credentials are never
  hardcoded.

## Evals architecture

`Evals/` is a full evaluation framework (Phase 7): dataset loaders with
validation/dedup-reporting/deterministic partitioning, a SHA-256 integrity
manifest over `dataset/`, a deterministic baseline interpreter (no LLM
provider is configured), five evaluators (expectation flags, tool
selection/argument validation against live MCP schemas, guardrails,
workflow lifecycle, response safety), classification/tool/safety/workflow
metrics, an intent runner that executes every `intents.json` case through
the real MCP tool functions, a scenario runner for scripted + adversarial
conversations, a regression differ, and JSON/CSV/Markdown report writers.
Eval users mirror `/api/eval/token` semantics and are deleted after each
run. See `Evals/README.md`.

## Dataset usage policy

`dataset/` (originally `twiggy_genie_v1/`) contains the read-only Twiggy
Genie assessment data: `restaurants.*`, `dishes.*`, and `intents.json`.

- Files must never be modified, reformatted, or deleted.
- The dataset is consumed read-only by the seeding process in a later phase.
- No generated files, reports, or temporary artifacts may be written there.

## Phase 8 scope (completed)

Gemini agent (`Backend/app/agent/`): `google-genai` provider with typed
error mapping + bounded retry; tool registry exposing all eight MCP tools
via live schemas; orchestrator with max-iteration loop, per-user in-memory
conversations, profile-context injection (diet/allergens/city/budget only),
and hard order-confirmation gates. Endpoints: `POST /api/v1/agent/chat`,
`GET /api/v1/agent/status`. React chat UI in `Frontend/`. Evals gained a
live `--suite llm` mode driving the real agent through all 40 intents + 23
scenarios. `gemini-2.5-flash` is delisted — `gemini-3.5-flash` configured.

## Phase 7 scope (completed)

Evals framework (`Evals/`): `python -m Evals.run_evals --suite all` runs the
40-case `intents.json` suite plus 23 scripted/adversarial scenarios against
the real MCP tools — **40/40 intents and 23/23 scenarios pass**; dataset
integrity manifest verifies clean; 74 eval pytest tests pass; regression
diffing (`--baseline`) reports newly failing/passing cases and per-flag
regressions. Deterministic mode only (no LLM provider configured).

## Phase 6 scope (completed)

MCP Server (`MCP_Server/foodpilot_mcp/`): FastMCP + Streamable HTTP on
`127.0.0.1:8100/mcp`. Eight assessment tools delegating to backend services;
ASGI Bearer middleware reusing `decode_access_token`; per-request user
context (contextvar); consistent `{success,message,data|error}` payloads.
`foodpilot.order_confirmations` table (migration `ba31b4a7f8b0`) persists
single-use confirmation tokens (SHA-256 hashed, 5-min TTL, cart-fingerprint
bound, atomic consume). `order_service.cancel_order` and diet re-validation
in `cart_service.add_item`/checkout added backend-side. 68 MCP tests +
248 backend tests pass.

## Phase 5 scope (completed)

Guardrails: `app/guardrails/` pure rule modules — diet compatibility
(jain ≠ veg, requires `jain_friendly`), declared-allergen conflict checks
(case-insensitive, no allergy-safety claims), budget caps (profile budget vs
order grand total), and prompt-injection detection for untrusted
restaurant/dish text. Wired into dish listing (allergen exclusion +
profile-diet personalization), cart add (allergen block), checkout
(allergen + budget enforcement with rollback), cart responses
(`budget`/`budget_exceeded`), and restaurant responses
(`prompt_injection_risk` flag — 6 dataset descriptions flagged).

## Phase 4 scope (completed)

Commerce APIs: restaurant/dish discovery (search, filters, sorting,
pagination; UUID **or** dataset `source_id` path params), ETA estimation
(`eta_service`: Haversine + configurable speed/buffer, approximate fallback),
cart management (multi-restaurant carts, per-restaurant subtotals, flat
`DELIVERY_FEE`, server-side pricing, closed-restaurant rejection), and
checkout/order management (single-transaction order creation with
`dish_name`/`unit_price` snapshots, cart cleared atomically, own-orders-only
access). `order_items.dish_name` added via migration `1486e4372c75`.
Services (`restaurant/dish/cart/order/eta_service`) are HTTP-free so future
MCP tools reuse them directly.

## Phase 3 scope (completed)

Authentication and user management: bcrypt password hashing, JWT access
tokens (HS256, `JWT_SECRET`, `JWT_EXPIRE_MINUTES`), `get_current_user` Bearer
dependency, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`,
`GET /api/v1/auth/me`, `GET`/`PUT /api/v1/profile` (diet/allergens/city/
budget), and `POST /api/eval/token` — the Twiggy Genie assessment contract
that provisions a fresh eval user per call and returns `{"token": "<JWT>"}`.
`user_profiles` gained `diet`, `allergens` (JSONB), and `budget` columns via
migration `780725012f67`.

## Phase 2 scope (completed)

Phase 2 delivered: 8 SQLAlchemy models in the `foodpilot` schema, Alembic
migrations (initial schema + spice_level fix), and the idempotent dataset
import (120 restaurants, 3,000 dishes verified).

## Phase 1 scope

Phase 1 delivered only the foundation: project structure, Python environment,
FastAPI skeleton with health endpoints, database configuration, Alembic
setup, frontend scaffold verification, tests, docs, and Git/GitHub prep.
Remaining features (auth APIs, restaurant/menu/cart/order APIs, agent, MCP
tools, guardrails, order simulation, evals) are implemented in later phases.
