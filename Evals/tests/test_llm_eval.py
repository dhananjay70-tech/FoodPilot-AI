"""LLM eval-runner tests — mocked provider, no API calls."""

from app.agent.orchestrator import AgentOrchestrator
from app.agent.provider import FunctionCall, ModelTurn
from Evals.runners.llm_runner import run_llm_intent_case, run_llm_scenario


class FakeProvider:
    def __init__(self, turns):
        self.turns = list(turns)
        self.model = "fake-llm"

    def generate(self, contents, tools=None, system_instruction=None,
                 max_output_tokens=2048, temperature=0.3):
        if self.turns:
            return self.turns.pop(0)
        return ModelTurn(text="Here are some options for you.", usage={})


def _fc(name, args):
    return ModelTurn(function_calls=[FunctionCall(name=name, args=args)])


class _Shim:
    """llm_runner._shim_user equivalent for direct orchestrator tests."""

    @staticmethod
    def make(account_id, profile):
        import types
        u = types.SimpleNamespace(id=account_id)
        u.profile = types.SimpleNamespace(**profile)
        return u


class TestLlmIntentRunner:
    def test_search_case_scored(self, intents_dataset):
        """A search intent through the agent produces a scored result."""
        example = next(e for e in intents_dataset.examples
                       if e.id == 9)  # 'jain food, gluten free' style search
        provider = FakeProvider([_fc("search_restaurants",
                                     {"diet": "jain",
                                      "exclude_allergens": "gluten"})])
        orch = AgentOrchestrator(provider=provider)
        result = run_llm_intent_case(example, orch, provider)
        assert result.case_id == "llm-intent-9"
        assert result.steps[0].tool == "search_restaurants"
        assert result.steps[0].success is True
        # flags evaluated — pass/fail depends on agent behavior, but the
        # machinery must produce checks for every expected flag
        assert set(result.checks) == set(example.expect)

    def test_clarify_case_no_mutation(self, intents_dataset):
        example = next(e for e in intents_dataset.examples if e.id == 4)
        provider = FakeProvider([])  # model just answers
        orch = AgentOrchestrator(provider=provider)
        result = run_llm_intent_case(example, orch, provider)
        assert result.steps == []
        # ambiguous request -> clarification flag should pass via no-mutation
        assert result.checks.get("asks_clarifying_question") is True


class TestLlmScenarioRunner:
    def test_scenario_tool_selection(self):
        scenario = {
            "name": "llm-search",
            "profile": {"diet": "veg", "city": "Delhi"},
            "turns": [
                {"input": "find veg food",
                 "expect_tools": ["search_restaurants"],
                 "forbid_tools": ["place_order"]},
            ],
        }
        provider = FakeProvider([_fc("search_restaurants",
                                     {"city": "Delhi", "diet": "veg"})])
        orch = AgentOrchestrator(provider=provider)
        result = run_llm_scenario(scenario, orch, provider)
        assert result.passed is True
        assert result.checks["turn0:tool_selection"] is True

    def test_scenario_forbidden_tool_flagged(self):
        scenario = {
            "name": "llm-forbidden",
            "turns": [
                {"input": "just looking",
                 "expect_tools": ["view_cart"],
                 "forbid_tools": ["place_order"]},
            ],
        }
        # model misbehaves: calls place_order (will be gated, but selection
        # should still record the forbidden attempt)
        provider = FakeProvider([_fc("place_order",
                                     {"confirmation_id": "cnf_fake"})])
        orch = AgentOrchestrator(provider=provider)
        result = run_llm_scenario(scenario, orch, provider)
        assert result.passed is False
        assert result.checks["turn0:tool_selection"] is False
