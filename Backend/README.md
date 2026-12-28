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
| `DELIVERY_FEE`        | Flat delivery fee added to cart/order totals (default `40.0`) |
| `ETA_AVG_SPEED_KMH`   | Assumed average delivery speed for ETA (default `20.0`) |
| `ETA_BUFFER_MINUTES`  | Handling buffer added to every ETA (default `10`)       |
| `ETA_FALLBACK_TRAVEL_MINUTES` | Travel-time fallback when customer coords are unknown (default `20`) |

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

All under `/api/v1/auth`. Emails are trimmed and lowercased.

1. **Create an account** — `send-otp` `{"email","purpose":"register"}` →
   `verify-otp` `{"email","otp","purpose":"register"}` returns a
   `verification_token` → `register`
   `{"name","email","password","confirm_password","verification_token"}`
   (`201`; password 8+ characters, at most 72 bytes). `register` without the
   token → `403`. New accounts are limited to
   `AUTH_ALLOWED_EMAIL_DOMAINS` (default Gmail).
2. **Sign in with a password** — `login` `{"email","password"}` returns
   `{"access_token","token_type","expires_in"}`; bad credentials → `401`.
   Ten failures in 15 minutes → `429`.
3. **Sign in with a code** — `send-otp` (`"purpose":"login"`) → `verify-otp`
   returns an access token.
4. **Reset a password** — `forgot-password` `{"email"}` → `verify-reset-otp`
   `{"email","otp"}` returns a `reset_token` → `reset-password`
   `{"reset_token","password","confirm_password"}`. A reset ends every earlier
   session, including MCP ones.
5. **Me** — `GET me` (Bearer) returns the current user + profile.

Codes are 6 random digits, stored only as a keyed hash (`email_otps`), valid
for 5 minutes, single use, 5 attempts, one per 60 seconds and 10 per hour per
address. Each works only for the purpose it was sent for. Sign-in and reset
requests answer the same way whether or not an account exists: an address
without one is emailed a note instead of a code. The email is sent before the
answer, and a failed delivery returns `502 email_failed`. Each address may get
20 emails a day, and all addresses together 400 (`OTP_MAX_SENDS_PER_DAY_TOTAL`);
past either, the answer is `429`. Each network address may ask 20 times in 15
minutes and 100 times a day. Those per-network limits are kept in memory, so
they are per worker process.

### Email setup (Gmail)

Turn on 2-Step Verification for the sending Google account, create an **App
Password**, and put both in `Backend/.env` (never in the frontend):

```
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

Mail goes through `smtp.gmail.com:587` with STARTTLS. Until both are set the
code endpoints answer `503`; password sign-in and evaluation tokens still
work. Run `alembic upgrade head` to create `email_otps`.

6. **Profile** — `GET /api/v1/profile` returns the caller's profile (created
   on demand); `PUT /api/v1/profile` partially updates `full_name`, `phone`,
   `address`, `city`, `diet` (`veg|jain|eggetarian|nonveg`), `allergens`
   (list of strings), `budget` (> 0). Profiles are strictly scoped to the
   token's user — there is no way to read or write another user's profile.
7. **Evaluation token** — `POST /api/eval/token` implements the Twiggy Genie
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

## Commerce APIs (Phase 4)

All commerce logic lives in `app/services/` (`restaurant_service`,
`dish_service`, `cart_service`, `order_service`, `eta_service`) so routes stay
thin and future MCP tools can reuse the same functions.

### Discovery (public)

| Endpoint | Notes |
| --- | --- |
| `GET /api/v1/restaurants` | `q` (name/city/cuisine), `city`, `cuisine`, `veg_only`, `price_band` (1–4), `min_rating`, `is_open`, `sort` (name, rating, price_band, city + `_desc` variants), `limit`/`offset` → `{items,total,limit,offset}` |
| `GET /api/v1/restaurants/{id}` | UUID **or** `source_id` (`R001`); includes `dish_count` |
| `GET /api/v1/restaurants/{id}/dishes` | Menu with dish filters + pagination |
| `GET /api/v1/restaurants/{id}/eta` | ETA estimate; optional `lat`/`lng` customer coords |
| `GET /api/v1/dishes` | `q`, `restaurant_id` (UUID or `R001`), `veg_type`, `jain_only`, `min_spice`/`max_spice`, `min_price`/`max_price`, `open_only`, `sort`, pagination. Optional `diet` param; without it the caller's profile diet is applied when a valid token is sent |
| `GET /api/v1/dishes/{id}` | UUID or `source_id` (`D0001`) |

### Cart (Bearer auth, user-scoped)

| Endpoint | Notes |
| --- | --- |
| `GET /api/v1/cart` | Items with dish+restaurant info, per-restaurant subtotals, `items_subtotal`, `delivery_fee`, `grand_total` |
| `POST /api/v1/cart/items` | `{dish_id, quantity}` — `dish_id` accepts UUID or `D0001`; existing dish increments qty; closed restaurants → 409 |
| `PUT /api/v1/cart/items/{item_id}` | `{quantity}` positive int |
| `DELETE /api/v1/cart/items/{item_id}` | Remove one item |
| `DELETE /api/v1/cart` | Clear cart |
| `GET /api/v1/cart/eta` | Worst-case ETA across cart restaurants; optional `lat`/`lng` |

Multi-restaurant carts are allowed; subtotals are grouped per restaurant.
Prices are always computed server-side from `dishes.price`.

### Orders (Bearer auth, user-scoped)

| Endpoint | Notes |
| --- | --- |
| `POST /api/v1/orders` | Checkout: single transaction — locks cart, re-validates dishes/restaurants, re-prices, snapshots `dish_name`+`unit_price`, creates order (`status="placed"`), clears cart. Empty cart → 409; closed restaurant → 409 with rollback |
| `GET /api/v1/orders` | Own orders, newest first, `limit`/`offset` |
| `GET /api/v1/orders/{id}` | Own order detail; 404 for missing/foreign orders |

### ETA method

`eta_service.py`: with customer `lat`/`lng`, distance = Haversine, travel =
distance ÷ `ETA_AVG_SPEED_KMH`, prep = max `prep_minutes` of relevant dishes,
plus `ETA_BUFFER_MINUTES`. Without coordinates, travel falls back to
`ETA_FALLBACK_TRAVEL_MINUTES` and `approximate: true`. ETAs are estimates,
never guarantees.

### Example

```powershell
# Add dish (source_id works) and check out
curl -X POST http://localhost:8000/api/v1/cart/items -H "Authorization: Bearer $TOKEN" `
  -H "Content-Type: application/json" -d '{"dish_id":"D0001","quantity":2}'
curl -X POST http://localhost:8000/api/v1/orders -H "Authorization: Bearer $TOKEN"
# -> {"id":"...","status":"placed","items_subtotal":"686.00",
#     "delivery_fee":"40.00","total_amount":"726.00",...}
```

## Guardrails (Phase 5)

`app/guardrails/` holds pure, reusable rule functions (no FastAPI/DB coupling)
shared by routes, services and future MCP tools / agent:

| Module | Rules |
| --- | --- |
| `diet.py` | `veg`/`jain`/`eggetarian`/`nonveg` → allowed `veg_type`s; **jain requires `jain_friendly`** (never treated as plain veg); `nonveg`/unset = unrestricted |
| `allergens.py` | Case-insensitive intersection of declared allergies. Checks dataset tags only — **never claims allergy-safety** (ingredient data is incomplete) |
| `budget.py` | Profile `budget` = max intended spend per order (grand total incl. fee); `None` = no limit |
| `injection.py` | Regex detection of prompt-injection phrases in untrusted text (restaurant/dish content) |

### Where guardrails are enforced

- `GET /api/v1/dishes` — `allergens=peanut,dairy` param excludes dishes
  declaring them; authenticated users automatically exclude their profile
  allergens (explicit param overrides profile).
- `POST /api/v1/cart/items` — 409 when the dish declares a profile allergen.
- `POST /api/v1/orders` — 409 on allergen conflicts, 422 when the total
  exceeds the profile budget (full rollback; cart preserved).
- `GET /api/v1/cart` — response includes `budget` and `budget_exceeded`.
- Restaurant responses include `prompt_injection_risk: true` when the
  description matches injection patterns (6 dataset restaurants are flagged;
  descriptions are still returned as data, never executed).

## Gemini agent (Phase 8)

`app/agent/` implements a conversational food-ordering agent powered by
Gemini (`google-genai` SDK). It uses the eight public MCP tools plus five
assistant-only ones from `MCP_Server/foodpilot_mcp/tools/account.py`
(`get_order_history`, `repeat_order`, `update_cart_item`, `clear_cart`,
`get_profile`). The public MCP server still exposes exactly eight. Both kinds
call the same services, so no business logic is duplicated.

Placing and cancelling an order always need the user's confirmation: the
backend runs `place_order` / `cancel_order` itself, only after the user's own
message approves it. Typed and spoken messages go through the same path.

### Architecture

| Module | Responsibility |
|---|---|
| `provider.py` | `GeminiProvider` — SDK wrapper; typed errors (invalid key, 429, 5xx, timeout, empty/MAX_TOKENS), bounded backoff on retryable errors only, `ping()` diagnostics |
| `providers/` | Groq, OpenRouter and Cloudflare adapters (one OpenAI-compatible base) and `ProviderManager` (fallback + cooldown) |
| `prompts.py` | System prompt: untrusted-data rules, no invented ids, order-confirmation discipline |
| `schemas.py` | `ChatRequest`/`ChatResponse`, `Conversation`, `PendingConfirmation` |
| `tool_registry.py` | Live MCP tool schemas → Gemini function declarations; jsonschema arg validation; executes the real `foodpilot_mcp.tools.*` functions with the request user's contextvar |
| `orchestrator.py` | Model/tool loop (bounded by `AGENT_MAX_ITERATIONS`), confirmation gating |
| `conversation.py` | In-memory per-user conversation store (TTL + history limit; no new tables) |

### Endpoints

- `POST /api/v1/agent/chat` — Bearer auth. Body:
  `{"message": "...", "conversation_id": null, "confirm_order": false}`.
  Response: `{conversation_id, message, tool_calls[], requires_confirmation,
  confirmation_id, order_status}`.
- `GET /api/v1/agent/status` — public summary (`provider`, `configured`,
  `assistant_available`). Makes no external call.
- `GET /api/v1/agent/status/providers` — per-provider model, cooldown, last
  failure and latency. Bearer auth, and the user id must be listed in
  `AI_DIAGNOSTICS_USER_IDS`.

### Provider fallback

Gemini → Groq → OpenRouter → Cloudflare. A provider is used only when its key
and model are set (see `.env.example`); the model must support tool calling.

| Failure | Action | Rest period |
|---|---|---|
| Daily quota / no credit | next provider | cooldown, or longer if asked |
| Rate limit | one retry if asked to wait ≤5 s, else next | retry delay, or 60 s |
| Auth, missing or incapable model | next provider | cooldown |
| 5xx, connection, timeout | next provider | cooldown after 2 in a row |
| Refused or oversized request, malformed reply | next provider | none |

Tool errors and guardrail rejections never switch providers. If all providers
fail before any tool succeeds, the API returns `503 ai_unavailable` and the
turn is discarded; after a tool has succeeded, it returns a normal response
saying so. Cooldowns are in memory and per process. Fallback providers receive
the same conversation and dietary profile context that Gemini does.

### Order-confirmation safety (critical)

- `place_order` is **never** executed on the model's decision. It runs only
  when the conversation holds a live `preview_order` confirmation AND the
  user explicitly approved it this turn (`confirm_order: true` in the
  request, or an explicit approval phrase like "yes, place the order" in
  the user's own message).
- `confirm_high_value` is **stripped from model arguments** and set only by
  the orchestrator, and only after the tool itself returned
  `EXTRA_CONFIRMATION_REQUIRED` — preserving the two-step >₹2000 protocol.
- `cancel_order` requires an explicit cancel request in the user's message.
- Confirmation tokens remain single-use, cart-fingerprint-bound, user-bound
  and TTL-limited (Phase 6 `order_confirmations` — unchanged).

### Configuration (`.env`)

```
GEMINI_API_KEY=...          # secret — never committed
GEMINI_MODEL=gemini-3.5-flash
GEMINI_TIMEOUT_SECONDS=30
AGENT_MAX_ITERATIONS=8
AGENT_MAX_OUTPUT_TOKENS=2048
AGENT_HISTORY_LIMIT=30
AGENT_CONVERSATION_TTL_SECONDS=3600
```

`gemini-2.5-flash` is delisted for new API keys — use `gemini-3.5-flash`
(or `gemini-3.5-flash-lite` as fallback). Thinking models need
`maxOutputTokens` ≥ ~256.

### Known limitations

- Conversations are in-memory: restart loses history (clients get a fresh
  `conversation_id`); no DB persistence by design (no migration added).
- Provider errors map to 429/502/503/504 with generic messages — raw
  provider responses are never returned to clients.
- The agent sees only diet/allergens/city/budget from the profile — never
  name, phone, or address.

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
| `order_items`    | Order lines: `dish_name`+`unit_price` snapshots, `quantity`, `line_total` computed | unique (`order_id`,`dish_id`) |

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
pytest                                        # 211 tests
python -m app.seed.dataset_import             # idempotent re-run -> 0 inserted
```

Quick DB check:

```powershell
python -c "from app.core.database import engine; from sqlalchemy import text; \
print(engine.connect().execute(text('select count(*) from foodpilot.restaurants')).scalar())"
```

Requires `DATABASE_URL` to be set in `.env`.

## Voice agent

| Part | Implementation |
|---|---|
| VAD | Silero v5 in the browser (`@ricky0123/vad-web`); tuning in `VAD_CONFIG`, `Frontend/src/hooks/useVoice.js` |
| Speech-to-text | `POST /api/v1/agent/transcribe` (raw WAV): Sarvam `saaras:v4` (`codemix`, auto-detect; split under 30 s), then Groq and Cloudflare Whisper |
| Interim text | Browser `SpeechRecognition` where available (preview, and fallback if the server fails) |
| Text-to-speech | `POST /api/v1/agent/speak` -> MP3 from Sarvam `bulbul:v4-flash`; browser `speechSynthesis` if it fails |
| Interruption | `POST /api/v1/agent/interrupt` with the chat `request_id`: running steps finish, no new ones start |

Chat responses are single JSON replies; nothing is streamed. With
`input_mode: "voice"`, approving an order needs an explicit phrase such as
"place the order" (a bare "ok" or "yes" is ignored). The VAD model and ONNX
runtime are copied to `Frontend/public/vad/` by the Vite config. The microphone
needs HTTPS or localhost.

Frontend helper tests: `cd Frontend && node --test tests/*.test.js`.

## Order tracking

`GET /api/v1/orders/{id}/tracking` returns the delivery point, the six journey
steps with the times they were recorded, and one journey per assigned rider
(plus one for pickups that have no rider yet). Each journey has its pickups in
order, the rider position (only if one was sent), the road route (OSRM) and an
estimate. Restaurants more than 30 km from the delivery point are listed as
`unreachable` and never joined into a route. The customer, assigned delivery
partners (their own part only) and admins may read it.

| Endpoint (under `/api/v1/orders/{id}/tracking`) | Who | Body |
| --- | --- | --- |
| `PUT /destination` | customer, before pickup | `{"lat", "lng"}` |
| `POST /partner` | admin | `{"partner_user_id", "partner_name", "partner_phone"?, "vehicle_type"?, "restaurant_ids"?}` |
| `POST /location` | assigned partner; admin | `{"lat", "lng"}`; admin adds `"partner_user_id"` if several riders |
| `POST /pickup` | assigned partner; admin | `{"restaurant_id"}` |
| `POST /status` | admin; partner for pickup and delivery | `{"status"}` |

`restaurant_ids` limits a rider to those pickups (default: all of them). The
order is delivered once every rider has delivered. Admins are the user ids in
`DELIVERY_ADMIN_USER_IDS` (blank: nobody). Nothing sends rider positions by
itself: a rider app or GPS device has to call `/location`, about every 10
seconds, with the partner's token. A position older than 2 minutes is shown as
last known. The default OSRM server is a public demo for light use; point
`OSRM_BASE_URL` elsewhere for production.

The page has a simulated preview (development builds, or a frontend built with
`VITE_TRACKING_DEMO=true`). It runs in the browser only and saves nothing.

Run `alembic upgrade head` to create the `order_tracking` and `order_riders`
tables.
