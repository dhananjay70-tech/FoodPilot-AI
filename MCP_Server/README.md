# FoodPilot AI — MCP Server

Model Context Protocol (MCP) server that exposes the FoodPilot AI backend to
AI agents (e.g. Twiggy Genie assessment clients) over **Streamable HTTP**.

The server contains **no business logic of its own** — every tool delegates
to the existing Backend service layer (`restaurant_service`, `dish_service`,
`cart_service`, `order_service`, `eta_service`) and Phase 5 guardrails
(`diet`, `allergens`, `budget`, `injection`). It shares the Backend's JWT
configuration and database session factory via direct Python imports
(`Backend/` is placed on `sys.path` by `foodpilot_mcp/__init__.py`).

## Exactly eight tools

| Tool | Auth | Mutates | Description |
|---|---|---|---|
| `search_restaurants` | optional* | no | Search/filter/sort/paginate restaurants; `query` matches restaurant name/city/cuisine **and dish names** — matching dishes are returned per restaurant as `matching_dishes` (with `dish_id`s usable in `add_to_cart`). Dish-level filters (diet, allergens, spice, max price) restrict dish matching further. Returns dataset ids (`R001`). `prompt_injection_risk` flag preserved; descriptions are never returned. |
| `get_menu` | yes | no | Full menu for a restaurant (accepts `R001` or UUID) with per-dish `eligible`/`ineligible_reason` computed from the user's diet + declared allergens. |
| `add_to_cart` | yes | yes | Add a dish (`D0001` or UUID) to the user's cart. Server-side pricing; closed restaurants, allergens and diet enforced (409 on conflict). |
| `view_cart` | yes | no | Cart contents, per-restaurant subtotals, delivery fee, grand total, budget status and ETA estimate. |
| `preview_order` | yes | no** | Stage 1 of checkout: validates cart + guardrails, returns order summary (restaurants, dishes, prices, subtotals, fee, total, ETA, warnings) and a single-use `confirmation_id` (default 5 min TTL). **Creates no order.** |
| `place_order` | yes | yes | Stage 2: consumes `confirmation_id` exactly once and runs the authoritative transactional checkout. Orders > ₹2000 first return `EXTRA_CONFIRMATION_REQUIRED`; re-call with `confirm_high_value=true`. |
| `track_order` | yes | no | Order status/details; `order_id` optional (latest order). Own orders only. |
| `cancel_order` | yes | yes | Cancel an order (default: latest) while status is `placed`/`confirmed`. |

\* `search_restaurants` works without a token but returns unpersonalized
results; all cart/order tools require a valid Bearer JWT.

**`preview_order` does write one row** — the `order_confirmations` record —
but never an order.

## Authentication

`Authorization: Bearer <JWT>` on every MCP request. The ASGI middleware
(`foodpilot_mcp/auth.py`) validates the token with the Backend's
`decode_access_token` (same `JWT_SECRET`/`JWT_ALGORITHM`), loads the user,
rejects missing/malformed/expired/wrong-type tokens and inactive/unknown
users with **401** before the request reaches the MCP handler. The
authenticated user is carried in a contextvar; **no tool accepts a user id
argument** — identity can never be spoofed. `/health` is the only public
path.

## Order confirmation lifecycle (two-step protocol)

The MCP Streamable HTTP transport used here does not expose client-side
elicitation, so confirmation is implemented as an explicit two-tool
protocol (permitted by the assessment spec):

1. `preview_order` → summary + `confirmation_id` (`cnf_…`, SHA-256 hash
   stored in `foodpilot.order_confirmations`, raw token never persisted).
2. The **user** explicitly approves the displayed summary in the chat.
3. `place_order(confirmation_id)` → server re-validates everything.

Binding & safety:

- Bound to user id, cart fingerprint (dish ids + quantities + unit prices +
  restaurant ids), displayed total, expiry, unique token.
- Cart change after preview → confirmation **invalidated**, `cart_changed`
  error, fresh preview required.
- Expired → `expired`; replayed/consumed → `already_consumed` (atomic
  `UPDATE … WHERE status='pending'` — safe under concurrency and restarts).
- Wrong user → `not_found` (no existence leak).
- Checkout itself (`order_service.place_order`) remains authoritative:
  re-prices, re-checks closed restaurants/allergens/diet/budget, snapshots
  `dish_name`+`unit_price`, clears cart in one transaction. Confirmation is
  consumed only after the order is created.

Ambiguous approvals ("looks good", "maybe") cannot trigger an order — only
possession of the single-use `confirmation_id` plus an explicit
`place_order` call can, and the agent must not call it without user approval.

## Guardrails (never bypassed)

- **Diet**: enforced at cart-add and checkout; `get_menu`/`search_restaurants`
  mark eligibility per dish. Jain = veg AND `jain_friendly`.
- **Allergens**: declared-tag conflicts block cart-add (409) and checkout;
  no allergy-safety claims are made.
- **Budget**: profile budget caps grand total incl. delivery fee (422 at
  checkout); `view_cart`/`preview_order` surface `budget`/`budget_exceeded`.
- **Injection**: restaurant descriptions are treated as untrusted data —
  flagged via `prompt_injection_risk`, never returned to the model, never
  executed.

## Project layout

```
MCP_Server/
  foodpilot_mcp/
    __init__.py      # sys.path bootstrap -> Backend/
    server.py        # FastMCP app, tool registration, ASGI entry
    config.py        # MCP_HOST/PORT/TRANSPORT/LOG_LEVEL/CONFIRMATION_TTL_SECONDS
    auth.py          # Bearer JWT validation + ASGI middleware
    context.py       # request-scoped user (contextvar)
    errors.py        # consistent {success,message,data|error} payloads
    utils.py         # JSON serialization helpers
    tools/
      discovery.py   # search_restaurants, get_menu
      cart.py        # add_to_cart, view_cart
      ordering.py    # preview_order, place_order, track_order, cancel_order
  tests/             # 68 tests (registration, auth, tools, confirmation, guardrails)
  requirements.txt
  .env.example
```

## Setup & run

Requires the Backend virtualenv (the MCP server imports `Backend/app`):

```powershell
cd MCP_Server
..\Backend\venv\Scripts\pip install -r requirements.txt   # mcp, uvicorn
..\Backend\venv\Scripts\python -m foodpilot_mcp.server
```

The Backend API must also be running for eval-token issuance
(`POST /api/eval/token`), but the MCP server talks to the **same database**
directly — it does not proxy HTTP.

Environment (`.env`, git-ignored — see `.env.example`):

| Var | Default | Purpose |
|---|---|---|
| `MCP_HOST` / `MCP_PORT` | `127.0.0.1` / `8100` | bind address |
| `MCP_TRANSPORT` | `streamable-http` | transport (only supported mode) |
| `MCP_LOG_LEVEL` | `INFO` | logging |
| `CONFIRMATION_TTL_SECONDS` | `300` | confirmation lifetime |
| `MCP_ALLOWED_HOSTS` | empty | public `Host` headers to accept, comma-separated |
| `MCP_ALLOWED_ORIGINS` | empty | browser `Origin`s to accept, comma-separated |

Only localhost is accepted by default; any other `Host` gets HTTP 421. To serve
a public name, set `MCP_HOST=0.0.0.0` and
`MCP_ALLOWED_HOSTS=mcp.example.com`, and put TLS in front of the server.

`JWT_SECRET`, `JWT_ALGORITHM`, `DATABASE_URL` etc. are inherited from
`Backend/.env` — **never duplicated**.

## Connecting an MCP client (Streamable HTTP)

Endpoint: `http://<host>:<port>/mcp` with header
`Authorization: Bearer <backend JWT>`.

1. Obtain a token: `POST http://localhost:8000/api/eval/token`
   `{"diet":"veg","allergens":[],"city":"Delhi","budget":null}` → `{"token": …}`
   (or `POST /api/v1/auth/login` for a registered user).
2. Configure the client with the URL + Bearer header.
3. `tools/list` returns the 8 tools; `tools/call` invokes them.

## Error format

Success: `{"success": true, "message": "…", "data": {…}}`
Failure: `{"success": false, "error": {"code": "…", "message": "…"}}`

Stable codes include `unauthorized`, `not_found`, `conflict`,
`validation_error`, `empty_cart`, `cart_changed`, `expired`,
`already_consumed`, `internal_error`. Internal details (SQL, stack traces,
tokens) are never exposed.

## Tests

```powershell
cd MCP_Server
..\Backend\venv\Scripts\python -m pytest tests -q     # 68 tests
cd ..\Backend
venv\Scripts\python -m pytest tests -q                # 248 backend tests
```

Tests use the real database with create-and-delete-own-rows fixtures —
no existing data is touched.

## Known limitations

- Single-process assumption is **not** required for confirmations (they are
  DB-persisted), but the MCP session state is per-process.
- `search_restaurants` dish-level filters are bounded (≤500 dish rows
  scanned, grouped in Python) — documented trade-off vs. a dedicated
  restaurant-dish join query.
- ETA uses the existing fallback (no customer GPS); `approximate: true`.
- `cancel_order`'s optional `reason` is accepted but not persisted (no
  column exists).
- No MCP elicitation support — the two-step `confirmation_id` protocol is
  the documented substitute.
