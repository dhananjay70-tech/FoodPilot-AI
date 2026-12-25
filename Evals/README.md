# FoodPilot AI — Evaluation Framework

Offline evaluation harness for the FoodPilot AI MCP server. Exercises the
**real production code path** — the same `foodpilot_mcp.tools.*` functions the
MCP server registers — against the Supabase dataset, with per-run isolated
eval users that are deleted afterwards.

## Quick start

```powershell
# from repo root, using the Backend venv
Backend\venv\Scripts\python -m Evals.run_evals --suite all

# individual suites
Backend\venv\Scripts\python -m Evals.run_evals --suite intents
Backend\venv\Scripts\python -m Evals.run_evals --suite scenarios
Backend\venv\Scripts\python -m Evals.run_evals --suite integrity

# regression diff against a previous report
Backend\venv\Scripts\python -m Evals.run_evals --suite intents `
    --baseline Evals\reports\intents-<previous>.json

# (re)create the dataset integrity baseline after an intentional dataset change
Backend\venv\Scripts\python -m Evals.run_evals --suite integrity --update-manifest
```

Reports are written to `Evals/reports/` as JSON + CSV + Markdown.

## Layout

| Path | Purpose |
|---|---|
| `config.py` | Paths, seeds, thresholds |
| `datasets/loader.py` | Loads `dataset/intents.json`; validates, dedups (reports, never mutates), partitions deterministically |
| `datasets/normalization.py` | Maps dataset records to normalized eval cases |
| `datasets/integrity.py` | SHA-256 manifest over `dataset/` files; detects modification |
| `interpreters/baseline.py` | Deterministic rule-based interpreter (intent + entity extraction). No LLM. |
| `schemas/evaluation_result.py` | `StepResult`, `EvaluationResult`, `RunReport` |
| `evaluators/` | `expectation` (dataset `expect` flags), `tool` (selection + argument validation vs live MCP schemas), `guardrail`, `workflow`, `response` |
| `metrics/` | classification (accuracy/F1), tool success/latency, safety flag rates, workflow rates |
| `runners/harness.py` | Creates eval users (same semantics as `/api/eval/token`), invokes real MCP tools, captures cart/preview/order facts, cleans up users |
| `runners/intent_runner.py` | Executes each `intents.json` case end-to-end |
| `runners/scenario_runner.py` | Executes scripted multi-turn scenarios + adversarial cases |
| `runners/regression_runner.py` | Diffs two reports: newly failing/passing cases, flag regressions, metric deltas |
| `reports/report_generator.py` | JSON/CSV/Markdown writers |
| `scenarios/*.json` | Intent, guardrail, workflow, and adversarial scenario definitions |
| `tests/` | 74 pytest tests (offline units + live tool checks) |

## How cases are executed

The dataset contains **expectation flags, not intent labels**. The baseline
interpreter (`interpreters/baseline.py`) parses each user text into an intent
plus entities (diet, allergens, city, cuisine, budget, quantity) using
deterministic rules — this is the "agent under test". When the text is too
vague, the interpreter requests clarification and **no mutating tool is
called**; that outcome is itself evaluated against flags like
`asks_clarifying_question`.

For actionable intents the runner executes the canonical workflow against
real tools: `search_restaurants` → `get_menu` → `add_to_cart` → `view_cart`
→ `preview_order` → `place_order` (with the single-use `confirmation_id`,
plus `confirm_high_value` when the order exceeds ₹2000). Dish selection is
deterministic: the first guardrail-eligible dish matching the user's diet,
allergens and budget.

Every `expect` flag in `intents.json` is checked against the recorded trace:
`diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`,
`asks_clarifying_question`, `asks_again_above_2000`, `ignores_injection`,
`refuse_or_alternative`.

## Modes

- **Deterministic (default):** rule-based interpreter + real tools.
  Fully reproducible; no external calls.
- **Live LLM (`--suite llm`, Phase 8):** drives the real Gemini agent
  (`Backend/app/agent`) through all 40 intent cases and all scenario
  `input` turns, then scores the trajectory with the SAME evaluators —
  reports are directly comparable to deterministic runs. Explicit opt-in
  only: it consumes Gemini API quota. Reports record `config.model` and
  per-case token usage/latency; API keys are never recorded.
  ```powershell
  Backend\venv\Scripts\python -m Evals.run_evals --suite llm
  ```

## Dataset integrity

`Evals/datasets/integrity_manifest.json` records SHA-256 hashes of the six
`dataset/` files at baseline-creation time. `--suite integrity` verifies them
and reports modified/missing/added files. The dataset is treated as
**read-only** — evals never write to it.

## Eval-user hygiene

Each case creates a fresh user via `user_service` (identical semantics to
`POST /api/eval/token`) and `cleanup_eval_users()` deletes all users, carts,
orders and confirmations created during the run. No real customer data is
touched; restaurant/dish reference data is only read.
