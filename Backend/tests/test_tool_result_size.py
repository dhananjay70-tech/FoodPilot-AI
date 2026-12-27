"""Large discovery results stay structured, so the chat keeps its cards."""

import json

from app.agent import result_summaries, tool_registry


def _big_search(**_):
    dish = {"name": "Masala Dosa", "price": 90, "description": "x" * 200}
    return {"success": True, "data": {"restaurants": [
        {"restaurant_id": f"R{r}", "name": f"Place {r}",
         "matching_dishes": [{**dish, "dish_id": f"D{r}-{d}"} for d in range(10)]}
        for r in range(10)], "total": 32}}


def test_large_search_result_is_trimmed_not_flattened(monkeypatch):
    monkeypatch.setattr(tool_registry, "_mcp_tools",
                        lambda: {"search_restaurants": (_big_search, None)})
    monkeypatch.setattr(tool_registry, "validate_arguments", lambda *a: [])
    payload = tool_registry.execute_tool("search_restaurants", {}, None)
    assert len(json.dumps(payload)) <= tool_registry._MAX_TOOL_RESULT_CHARS
    cards = result_summaries.build_results([("search_restaurants", payload)])
    assert len(cards.restaurants) == 10 and cards.restaurants[0].dishes
    assert payload["data"]["_truncated"] and payload["data"]["total"] == 32
