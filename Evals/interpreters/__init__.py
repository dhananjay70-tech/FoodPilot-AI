"""Deterministic baseline interpreter for evaluations.

IMPORTANT: this is an EVAL-HARNESS BASELINE, not a production agent. The
project has no NLU/LLM component (Backend/app/agent is a stub and no
provider is configured), so intent/entity "predictions" in deterministic
evaluations come from these transparent keyword rules. Results measure the
RULES + the real MCP/guardrail stack — never claimed as LLM accuracy.

Intent taxonomy is derived from the dataset's behavioral contract and the
eight MCP tools — the dataset itself defines expect flags, not labels.
"""
