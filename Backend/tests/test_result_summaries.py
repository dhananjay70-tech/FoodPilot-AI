"""p10 tests: structured agent result summaries.

Covers the whitelist projection (only real tool-payload fields, no
internal UUIDs/descriptions/tokens), dedup/caps, ETA enrichment failure
tolerance, and end-to-end wiring through the orchestrator with the real
tools + test database.
"""

import uuid

import pytest

from app.agent import conversation as conv_store
from app.agent import result_summaries
from app.agent.orchestrator import AgentOrchestrator
from app.agent.provider import ModelTurn, FunctionCall
from app.agent.schemas import AgentResults
from app.core.database import SessionLocal
from app.services import user_service


def _payload_search():
    return {
        "success": True,
        "message": "Found 2 restaurant(s)",
        "data": {
            "total": 2,
            "limit": 10,
            "restaurants": [
                {
                    "restaurant_id": "R001",
                    "uuid": "internal-uuid-should-not-leak",
                    "name": "Dosa Palace",
                    "city": "Delhi",
                    "cuisine": "South Indian",
                    "rating": 4.3,
                    "is_open": True,
                    "price_band": "₹",
                    "prompt_injection_risk": False,
                    "description": "UNTRUSTED DESCRIPTION",
                    "matching_dishes": [
                        {
                            "dish_id": "D0001",
                            "uuid": "dish-uuid",
                            "name": "Mysore Masala Dosa",
                            "veg_type": "veg",
                            "jain_friendly": True,
                            "spice_level": 2,
                            "allergens": ["nuts"],
                            "price": 120.0,
                            "prep_minutes": 15,
                            "rating": 4.5,
                            "eligible": True,
                            "ineligible_reason": None,
                        }
                    ],
                },
                {
                    "restaurant_id": "R002",
                    "name": "Biryani House",
                    "city": "Delhi",
                    "cuisine": "Biryani",
                    "rating": 4.1,
                    "is_open": False,
                    "price_band": "₹₹",
                    "matching_dishes": [],
                },
            ],
        },
    }


def _payload_menu():
    return {
        "success": True,
        "data": {
            "restaurant": {
                "restaurant_id": "R003",
                "name": "Pizza Place",
                "city": "Mumbai",
                "cuisine": "Italian",
                "rating": 4.0,
                "is_open": True,
                "price_band": "₹₹",
            },
            "menu": [
                {
                    "dish_id": "D0100",
                    "name": "Margherita Pizza",
                    "veg_type": "veg",
                    "jain_friendly": False,
                    "spice_level": 0,
                    "allergens": ["dairy", "gluten"],
                    "price": 299.0,
                    "rating": 4.2,
                    "eligible": False,
                    "ineligible_reason": "does not match diet 'veg'",
                }
            ],
            "total": 1,
        },
    }


class TestBuildResults:
    def test_search_payload_projects_whitelisted_fields(self):
        res = result_summaries.build_results(
            [("search_restaurants", _payload_search())]
        )
        assert res is not None
        assert len(res.restaurants) == 2
        r1 = res.restaurants[0]
        assert r1.restaurant_id == "R001"
        assert r1.name == "Dosa Palace"
        assert r1.cuisine == "South Indian"
        assert r1.rating == 4.3
        assert r1.is_open is True
        assert r1.eta_minutes is None  # filled later by enrich_eta
        d = r1.dishes[0]
        assert d.dish_id == "D0001"
        assert d.price == 120.0
        assert d.veg_type == "veg"
        assert d.jain_friendly is True
        assert d.spice_level == 2
        assert d.allergens == ["nuts"]
        assert d.eligible is True

    def test_no_internal_or_untrusted_fields_leak(self):
        dumped = result_summaries.build_results(
            [("search_restaurants", _payload_search())]
        ).model_dump_json()
        for forbidden in ("uuid", "description", "prompt_injection_risk",
                          "UNTRUSTED", "internal-uuid", "dish-uuid",
                          "confirmation_id", "expires_at"):
            assert forbidden not in dumped

    def test_get_menu_produces_restaurant_with_dishes(self):
        res = result_summaries.build_results(
            [("get_menu", _payload_menu())]
        )
        assert res is not None
        r = res.restaurants[0]
        assert r.restaurant_id == "R003"
        assert r.dishes[0].dish_id == "D0100"
        assert r.dishes[0].eligible is False
        assert "diet" in (r.dishes[0].ineligible_reason or "")

    def test_failed_and_irrelevant_tools_ignored(self):
        records = [
            ("view_cart", {"success": True, "data": {"cart": {}}}),
            ("place_order", {"success": False, "error": {"code": "x"}}),
            ("search_restaurants", {"success": False,
                                    "error": {"code": "not_found"}}),
        ]
        assert result_summaries.build_results(records) is None

    def test_dedup_and_caps(self):
        records = [("search_restaurants", _payload_search()),
                   ("search_restaurants", _payload_search())]
        res = result_summaries.build_results(records)
        # same restaurants seen twice -> deduped by restaurant_id
        assert len(res.restaurants) == 2
        assert len(res.restaurants[0].dishes) == 1

    def test_enrich_eta_survives_db_failure(self, monkeypatch):
        res = result_summaries.build_results(
            [("search_restaurants", _payload_search())]
        )

        def boom(*a, **k):
            raise RuntimeError("db down")

        monkeypatch.setattr(
            "app.services.eta_service.estimate_restaurant_eta", boom
        )
        out = result_summaries.enrich_eta(res)
        assert out is res
        assert out.restaurants[0].eta_minutes is None

    def test_summarize_never_raises(self):
        assert result_summaries.summarize([("bogus", {"success": True})]) is None
        assert result_summaries.summarize([]) is None


# --------------------------------------------------------------------------
# Orchestrator integration (scripted provider + real tools + real DB)
# --------------------------------------------------------------------------

class _FakeProvider:
    def __init__(self, turns):
        self.turns = list(turns)
        self.model = "fake"

    def generate(self, contents, **kw):
        if self.turns:
            return self.turns.pop(0)
        return ModelTurn(text="Done.", usage={})


def _fc(name, args):
    return ModelTurn(function_calls=[FunctionCall(name=name, args=args)])


@pytest.fixture
def agent_user(cleanup_users):
    session = SessionLocal()
    user = user_service.register_user(
        session, name="Res Test",
        email=f"res-{uuid.uuid4().hex[:10]}@example.com",
        password=uuid.uuid4().hex)
    profile = user_service.get_or_create_profile(session, user)
    profile.diet = "veg"
    profile.city = "Delhi"
    session.commit()
    cleanup_users.append(user.id)
    return user, session


@pytest.fixture(autouse=True)
def _clean_conversations():
    conv_store.clear_for_tests()
    yield
    conv_store.clear_for_tests()


class TestOrchestratorResults:
    def test_search_turn_returns_structured_results(self, agent_user):
        user, session = agent_user
        orch = AgentOrchestrator(provider=_FakeProvider([
            _fc("search_restaurants", {"city": "Delhi", "diet": "veg",
                                       "limit": 3}),
        ]))
        resp = orch.chat(user=user, message="veg food in Delhi")
        assert resp.results is not None
        assert isinstance(resp.results, AgentResults)
        assert len(resp.results.restaurants) >= 1
        card = resp.results.restaurants[0]
        assert card.restaurant_id and card.name
        # every dish id must be a contract source_id usable by add_to_cart
        for d in card.dishes:
            assert d.dish_id
            assert d.price >= 0
        session.close()

    def test_non_discovery_turn_has_no_results(self, agent_user):
        user, session = agent_user
        orch = AgentOrchestrator(provider=_FakeProvider([
            _fc("view_cart", {}),
        ]))
        resp = orch.chat(user=user, message="what's in my cart")
        assert resp.results is None
        session.close()

    def test_results_contain_no_secrets(self, agent_user):
        user, session = agent_user
        orch = AgentOrchestrator(provider=_FakeProvider([
            _fc("search_restaurants", {"city": "Delhi", "limit": 2}),
        ]))
        resp = orch.chat(user=user, message="food in delhi")
        blob = resp.model_dump_json().lower()
        for forbidden in ("api_key", "password", "secret", "description"):
            assert forbidden not in blob
        # contract ids only — no internal UUIDs inside result cards
        for card in (resp.results.restaurants if resp.results else []):
            assert card.restaurant_id.startswith("R")
            for d in card.dishes:
                assert d.dish_id.startswith("D")
        session.close()
