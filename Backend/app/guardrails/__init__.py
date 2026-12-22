"""Guardrails: diet, allergen, budget and prompt-injection checks.

These pure functions hold the business rules so routes, services and future
MCP tools / AI agents share one implementation. They operate on plain data
(dicts/models attributes) — no FastAPI or DB-session coupling.
"""

from app.guardrails import allergens, budget, diet, injection

__all__ = ["allergens", "budget", "diet", "injection"]
