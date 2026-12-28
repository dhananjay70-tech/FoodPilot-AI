# FoodPilot AI: Final Pre-deployment Audit

Date: 2026-12-28 (times in IST). Audited: the local working tree, which is
commit `26d935f` (same as GitHub `main`) plus **uncommitted** changes. Nothing
was committed, pushed or deployed during this audit.

## Decision: NO-GO

| # | Blocker | What closes it |
|---|---------|----------------|
| 1 | The OTP fixes and the other current work are not committed. GitHub `main` does not have them | Review, commit, push |
| 2 | `GET /api/v1/cart` never returns `delivery_error`, so the cart warning and the disabled "Place order" button do not work | Pass the field through in `_cart_out` (`Backend/app/api/routes/cart.py`) |
| 3 | 7 backend tests fail (6 also fail on the committed code) | See the comparison below |
| 4 | No deployment configuration in the repository, and no check against a host | Add configuration, then run host checks |
| 5 | No real email has been sent with the current code | Send to a named test recipient, from the host |

## Test results (working tree, 2026-12-28)

| Suite | Passed | Failed |
|-------|-------:|-------:|
| Backend (pytest, 9 min 50 s) | 624 | **7** |
| MCP server (pytest) | 70 | 0 |
| Evals (pytest) | 78 | 0 |
| Frontend (`node --test`) | 43 | 0 |
| Frontend production build (2405 modules) | OK | 0 errors |

The suites ran one after another against the configured database.

## The seven failures against the committed baseline

**Method.** `git archive HEAD` into a temporary folder outside the repository
(565 of 565 files identical to `HEAD`, no `.env`). The same seven tests ran there
and in the working tree with the same settings, three times each. Results were
identical on every run, and each shared failure stopped at the same line.

| Test (`Backend/tests/`) | `HEAD` | Working tree | Origin | Cause |
|------|--------|--------------|--------|-------|
| `test_agent.py` `test_schemas_cover_all_eight` | Pass | Fail | **Uncommitted changes** | C |
| `test_agent.py` `test_place_order_with_approval_and_real_preview` | Fail | Fail | Pre-existing | A |
| `test_providers.py` `test_identical_mutation_is_not_repeated` | Fail | Fail | Pre-existing | A |
| `test_providers.py` `test_failure_after_tools_reports_it_and_keeps_confirmation` | Fail | Fail | Pre-existing | A |
| `test_providers.py` `test_pending_order_confirms_on_another_provider` | Fail | Fail | Pre-existing | A |
| `test_voice.py` `test_interrupt_between_tools_keeps_what_ran` | Fail | Fail | Pre-existing | A |
| `test_delivery_city.py` `test_changing_city_stops_the_old_cart_and_reorder` | Fail | Fail | Pre-existing | B |

- **A, outdated test data.** The fixtures put the user in Delhi and then add dish
  `D0001`, which is in Bengaluru. The delivery-city rule rightly refuses it.
- **B, real product bug** (blocker 2). The cart service computes
  `delivery_error`; the route drops it.
- **C, outdated test.** It expects eight tools; the working tree adds
  assistant-only tools (13 in total, described in `Backend/README.md`).

**Hidden failures.** In further throwaway copies with causes A and B corrected,
`HEAD` passed 7 of 7 and the working tree 6 of 7 (only C). So nothing else in the
uncommitted code is masked by the shared failures. Only these seven tests were
run on the baseline, not the whole suite.

## AI providers

The "Gemini unavailable" warnings in test output come from fake providers that
`test_providers.py` names "gemini". One small live request with the real tool
declarations went to each configured provider, twice:

| Provider | Model | Result |
|----------|-------|--------|
| Gemini | `gemini-3.5-flash-lite` | Answered, called `view_cart` |
| Groq | `openai/gpt-oss-120b` | Answered, called `view_cart` |
| OpenRouter | `openrouter/free` | Answered, called `view_cart` |
| Cloudflare | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | Answered, called `view_cart` |

With a deliberately wrong Gemini key, the failure was classed as
`authentication`, Gemini was rested for 300 s and Groq answered. Worst case, four
providers can each use the 25 s timeout before a request fails.

## OTP security

**Fixed in the working tree.** Sign-in and reset emails are sent before the API
answers, so a failed delivery returns `502` instead of success. Verification and
registration use the address the code was sent to. Create Account no longer
inherits the sign-in email.

**Enumeration.** Known and unknown addresses get the same status and message on
success, cooldown, wrong code and daily limit (tested), and on delivery failure
(tested). Both send one email before answering. An unknown address receives a
"no account" note with no code. Response timing was not measured.

**Limits**, applied whether or not an account exists:

| Scope | Limit |
|-------|-------|
| One address and purpose | 1 per 60 s |
| One address | 10 per hour, 20 per day (new) |
| All addresses | 400 per day (new, `OTP_MAX_SENDS_PER_DAY_TOTAL`) |
| One network address | 20 sends per 15 min, 100 per day (new) |
| Code checks | 5 attempts per code, 40 per 15 min per network address |

**Residual risks.**
- Someone using several network addresses can use up the 400 and block all email
  codes for up to 24 hours. Password sign-in still works.
- The "no account" note can be sent to any domain, within the limits above.
- Network limits are held in memory: per worker, cleared on restart.
- A send that fails does not count toward the per-address or total limits.

## Registration and account persistence

The real backend and frontend, driven in headless Microsoft Edge, with the mail
server replaced by a local capture. **No email left the machine.**

| Check | Result |
|-------|--------|
| Sign-up email field starts empty | PASS |
| Code addressed to the typed address, even after a later edit of the box | PASS |
| Verify, create password, account created, signed in | PASS |
| Sign out, password sign-in | PASS |
| Email-code request for an address with no account: note, no code | PASS |
| Password sign-in after a backend restart, in a fresh browser | PASS |
| Database: one user with profile; bcrypt hash; no plain text; code used and redeemed | PASS |
| No page errors | PASS |

The test account and its two code rows were removed afterwards; `users` and
`user_profiles` were 113 before and after. Password reset was covered by the
backend tests, not in the browser.

## Repository

| Check | Result |
|-------|--------|
| GitHub `main` equals local `HEAD` (`26d935f`), no conflict markers | PASS |
| `.gitignore` tracked; `Backend/.env` ignored | PASS |
| Secret values from both `.env` files absent from tracked and new files (10 settings, 568 files) | PASS |
| Stash entry | 1, not touched |
| Index | 27 changed files were found **staged** at 11:35; see below |

No audit command staged them, and no repository code or hook runs `git add`.
The likely source is the editor's Source Control panel, which is not confirmed.
File contents matched the fingerprints taken before the suites ran. This audit
file was edited afterwards and is not staged.

## Also open

- The connection-pool fix from the previous audit is in the code
  (`pool_size=3`, `max_overflow=4`) but the parallel-request test was not
  repeated.
- `POST /api/eval/token` still needs no credentials, has no rate limit and
  creates a user on each call.
- The test suites write to whatever `DATABASE_URL` points to. Use a separate
  database if that is production.
- Online payment, a real GPS device and live voice were not checked.

---

# Previous audit (2026-12-27)

Kept for reference. Where it differs from the sections above, the sections above
are current.

Date: 2026-12-27 (times in IST). Audited: the local working folder, which is
commit `0d0226c` plus **uncommitted** fixes. The project has **not been
deployed** and has no live URL.

## Decision: NO-GO

| # | Blocker | Status |
|---|---------|--------|
| 1 | The fixes are only on this machine. GitHub `main` (`82596bb`) still has conflict markers in 9 files and no `.gitignore`, so deploying from GitHub would fail | FAIL |
| 2 | On a clean install on Windows ARM64, 20 or more parallel requests return HTTP 500 (database connection limit) | FAIL |
| 3 | No hosting target or deployment configuration, so no deployment check has run | PENDING |

Everything else that was tested passed. Passing tests do not cover blocker 2.

## Results

### Repository and secrets

| Check | Result |
|-------|--------|
| No conflict markers in the working folder (tracked and new files) | PASS |
| No conflict markers on GitHub `main` | **FAIL** (9 files) |
| Local `.gitignore` excludes `.env`, credentials, keys, venvs, build output | PASS |
| `.gitignore` present on GitHub `main` | **FAIL** (deleted) |
| Nothing staged; no `.env` or credential file tracked or addable | PASS |
| Current secret values from `Backend/.env` absent from files and Git history | PASS |
| All environment variables documented in `.env.example` files | **FAIL** (minor: frontend `VITE_API_BASE_URL`, `VITE_TRACKING_DEMO`) |

### Tests and build

| Suite | Result | Passed | Failed |
|-------|--------|--------|--------|
| Backend (pytest, 16 min 24 s) | PASS | 604 | 0 |
| MCP server (pytest) | PASS | 70 | 0 |
| Evals (pytest) | PASS | 78 | 0 |
| Frontend (`node --test`) | PASS | 42 | 0 |
| Frontend production build | PASS | 2404 modules | 0 errors |

Each of the backend and MCP runs gave one warning: a test signs a token with a
deliberately short key. A clean `npm ci` followed by `npm run build` also passed.
The suites ran one after another, not at the same time.

### Environment and database

| Check | Result |
|-------|--------|
| New virtual environment from `requirements.txt` connects to PostgreSQL with no `libpq.dll` (uses `pg8000`, TLS) | PASS |
| Alembic reports the database at head `a9b8c7d6e5f4` | PASS |
| `psycopg-binary` on x64 Windows, Linux, macOS | PENDING (wheels exist, not run) |
| Migrations on an empty database | PENDING (likely to fail: nothing creates the `foodpilot` schema) |

`alembic check` reports old `order_tracking` columns that the models no longer
have. Migration `b7c8d9e0f1a2` leaves them on purpose, so do not apply an
autogenerated migration without reviewing it.

### Services

| Check | Result |
|-------|--------|
| Backend starts; `/health` and `/health/db` return 200 | PASS |
| MCP server starts; `/health` returns 200 | PASS |
| Frontend dev server serves the app; no browser console errors | PASS |
| CORS allows the frontend origin and refuses another origin | PASS |
| Protected routes without a token return 401 | PASS |
| 40 parallel reads, existing venv (`psycopg`) | PASS |
| 40 parallel reads, clean install on Windows ARM64 (`pg8000`) | **FAIL** |

**The failure in detail.** The Supabase session pooler allows 15 connections in
total. Each process may open up to 15 (`pool_size=5`, `max_overflow=10`), and
the backend and MCP server both do. With `pg8000`, in two runs from a fresh
start: 2 of 20 requests failed, then 4 or 5 of 40, with `EMAXCONNSESSION`.
`psycopg` with the same settings had no failures. A likely reason is that
`pg8000` is slower, so requests overlap more.

**Proposed fix, not applied.** Limit the pool in `Backend/app/core/database.py`
to `pool_size=5`, `max_overflow=2`, preferably as settings. A trial launcher
with those values passed 20 and 40 parallel `pg8000` requests in one run.

### Authentication and OTP (live, temporary account)

18 of 18 checks passed. Outgoing mail was captured on a test instance, not sent.

| Check | Result |
|-------|--------|
| Sign-up: allowed domains, resend throttle, wrong and correct code, verification required and single-use | PASS |
| Password sign-in, wrong password refused | PASS |
| Email-code sign-in, code cannot be replayed | PASS |
| Password reset; old password and old session refused | PASS |
| Gmail SMTP sign-in, and Gmail accepting a real sign-up code | PASS |
| Real code delivered and used (see note) | PASS |
| Real delivery of a password-reset email | PENDING |

Note: at 19:09 a real email-code sign-in to the sender's own address succeeded
on the running server. The audit scripts did not make it. The code is only
available in the email, so delivery worked; **please confirm it was you.**

### Checkout and order lifecycle (live, temporary accounts)

| Check | Result |
|-------|--------|
| Browse, cart, quantity, delivery estimate, payment methods (5 checks) | PASS |
| Unavailable payment, stale total, empty cart refused (3 checks) | PASS |
| Cash-on-delivery checkout, order read and tracking (3 checks) | PASS |
| Another user cannot read or track the order (2 checks) | PASS |
| Placed, confirmed, preparing, rider assigned, picked up, delivered; wrong-role and backward moves refused (15 checks) | PASS |
| Browser: password sign-in, restaurants, add to cart, checkout, order history, tracking page | PASS |
| Browser: sign-up, email-code and password-reset screens | PENDING |
| Rider positions from a real GPS device | PENDING |
| Online payment | PENDING (no gateway connected) |
| Live AI chat and voice | PENDING |

Delivery progression was driven on a temporary server instance with a temporary
admin, because `DELIVERY_ADMIN_USER_IDS` is blank.

### MCP Streamable HTTP and the 421 issue

12 of 12 live checks passed: 401 without a token; initialize; 8 tools; search,
add to cart, preview, place, track and cancel; an invented confirmation refused.

**421 cause:** `FastMCP` was created without a host, so the SDK accepted only
localhost `Host` headers. **Fixed locally** with `MCP_ALLOWED_HOSTS`.

| Check | Result |
|-------|--------|
| Default server rejects `Host: mcp.example.com` with 421 | PASS (intended) |
| With `MCP_ALLOWED_HOSTS=mcp.example.com`, that host works end to end | PASS |
| Other hosts still rejected | PASS |
| Public endpoint with real DNS and TLS | PENDING DEPLOYMENT |

### Deployment

| Check | Result |
|-------|--------|
| Deployment configuration and tested instructions | PENDING |
| Live URL loads, including in a private window | PENDING DEPLOYMENT |
| HTTPS, production CORS and API base URL | PENDING DEPLOYMENT |
| Production database migrations | PENDING DEPLOYMENT |
| OTP email delivery from the host | PENDING DEPLOYMENT |

## Database before and after the live checks

Row counts and a content hash of every `foodpilot` table were taken after the
test suites, again after the live checks, and again after removing the audit's
own records.

| Table | Before | After live checks | After cleanup |
|-------|-------:|------------------:|--------------:|
| `users`, `user_profiles` | 106 | 111 | 106 |
| `carts` | 16 | 18 | 16 |
| `orders` | 18 | 22 | 18 |
| `order_items` | 20 | 24 | 20 |
| `order_confirmations` | 18 | 19 | 18 |
| `order_tracking` | 1 | 5 | 1 |
| `order_riders` | 0 | 1 | 0 |
| `email_otps` | 1 | 6 | **2** |
| `restaurants`, `dishes` | 120, 3000 | 120, 3000 | 120, 3000 |
| Other tables | unchanged | unchanged | unchanged |

Explanation of each change:
- **5 users and profiles:** one sign-up account, one second account for the
  access checks, and admin, rider and customer for the lifecycle.
- **2 carts:** the two of those accounts that added items.
- **4 orders, 4 items, 4 tracking rows:** one order each from the API, MCP
  (cancelled), browser and lifecycle checks.
- **1 confirmation, 1 rider:** the MCP preview and the lifecycle rider.
- **5 OTP rows:** 4 from audit addresses (removed) and 1 from the 19:09 sign-in
  (kept).

After cleanup every table except `email_otps` had the same content hash as
before, and the OTP row that existed before the audit was unchanged. So no
existing record was modified.

## To reach GO

1. Apply the pool limit (blocker 2) and repeat the parallel-request test.
2. Commit the fixes, then merge GitHub `main`. It deleted `.gitignore` and
   `p3.txt`, so expect a conflict on `.gitignore`: **keep the local file**.
   Check that `Backend/.env` is still ignored before staging, then push.
3. Choose a host, add its configuration, and run the pending deployment checks.

## Deployment notes (untested on any host)

- **Backend:** from `Backend/`,
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, one worker (the rate
  limiter and agent conversations are held in memory).
- **Settings:** `APP_ENV=production`, `DEBUG=false`, `DATABASE_URL`, a
  `JWT_SECRET` of at least 32 bytes, `FRONTEND_URL` set to the exact HTTPS
  frontend origin, and the email and AI keys in use.
- **Database:** on a new one, `CREATE SCHEMA foodpilot;`, then
  `alembic upgrade head` and `python -m app.seed.dataset_import`. Back up an
  existing one first. Keep all processes within its connection limit.
- **Frontend:** set `VITE_API_BASE_URL` at build time, run `npm ci` and
  `npm run build`, serve `dist/` over HTTPS.
- **MCP:** needs `Backend/` and `MCP_Server/` and both requirements files. Set
  `MCP_HOST=0.0.0.0` and `MCP_ALLOWED_HOSTS`, behind TLS.

## Other items to decide

- `POST /api/eval/token` needs no credentials and creates a user on each call.
  Restrict it before public deployment if the assessment allows.
- Six Evals report files dated 18:58 and 19:00 are new and untracked. No audit
  command created them. They record 40/40 intents and 23/23 scenarios passed,
  which this audit has not verified. They were left in place.
- A 12 MB video in the repository root is unused; `p3.txt` and `design-canvas/`
  are tracked.
- The landing page says "India's #1 AI food delivery app" without support.
- A stash (`foodpilot-backup-before-sync`) exists and was not touched.
