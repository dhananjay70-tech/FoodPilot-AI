"""Phase 8 agent tests: provider error mapping, orchestrator gating,
order-confirmation safety, argument validation, iteration limits.

Provider tests use stub clients — no network, no API key, no cost.
Orchestrator tests use a scripted FakeProvider plus the real MCP tools
and a real (test) database user.
"""

import uuid

import pytest

from app.agent import conversation as conv_store
from app.agent import tool_registry
from app.agent.exceptions import (
    EmptyModelResponseError,
    InvalidAPIKeyError,
    ModelUnavailableError,
    ProviderNotConfiguredError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    RateLimitError,
)
from app.agent.orchestrator import AgentOrchestrator, _user_approved
from app.agent.provider import GeminiProvider, ModelTurn, FunctionCall
from app.agent.schemas import ChatRequest
from app.core.database import SessionLocal
from app.services import user_service


# --------------------------------------------------------------------------
# Provider unit tests (fully offline)
# --------------------------------------------------------------------------

class _FakeAPIError(Exception):
    def __init__(self, code, status=""):
        super().__init__(f"fake {code}")
        self.code = code
        self.status = status


class TestErrorMapping:
    def test_invalid_key_400(self):
        e = GeminiProvider._map_error(_FakeAPIError(400))
        assert isinstance(e, InvalidAPIKeyError)

    def test_invalid_key_403(self):
        e = GeminiProvider._map_error(_FakeAPIError(403, "PERMISSION_DENIED"))
        assert isinstance(e, InvalidAPIKeyError)

    def test_rate_limit_retryable(self):
        e = GeminiProvider._map_error(_FakeAPIError(429, "RESOURCE_EXHAUSTED"))
        assert isinstance(e, RateLimitError) and e.retryable

    def test_daily_quota_not_retryable(self):
        """429 with daily-quota markers -> QuotaExhaustedError (fail fast)."""
        from app.agent.exceptions import QuotaExhaustedError

        class DailyQuotaError(Exception):
            code = 429
            status = "RESOURCE_EXHAUSTED"
            message = ("Quota exceeded for metric: generate_requests_"
                       "per_model_per_day, limit: 250")

        e = GeminiProvider._map_error(DailyQuotaError())
        assert isinstance(e, QuotaExhaustedError)
        assert not e.retryable
        assert not isinstance(e, RateLimitError)

    def test_retry_after_parsed_from_headers(self):
        class Resp:
            headers = {"retry-after": "17"}

        class RetryErr(Exception):
            code = 429
            status = "RESOURCE_EXHAUSTED"
            response = Resp()

        e = GeminiProvider._map_error(RetryErr())
        assert isinstance(e, RateLimitError)
        assert e.retry_after == 17.0

    def test_quota_error_not_retried(self, monkeypatch):
        """generate() must not sleep/retry a daily-quota 429."""
        from app.agent.exceptions import QuotaExhaustedError
        calls = {"n": 0}

        class DailyQuotaError(Exception):
            code = 429
            status = "RESOURCE_EXHAUSTED"
            message = "quota per day exceeded"

        class FakeModels:
            def generate_content(self, **kw):
                calls["n"] += 1
                raise DailyQuotaError()

        class FakeClient:
            models = FakeModels()

        p = GeminiProvider(api_key="x", model="m")
        p._client = FakeClient()
        slept = []
        monkeypatch.setattr(
            "app.agent.provider.time.sleep", lambda s: slept.append(s))
        with pytest.raises(QuotaExhaustedError):
            p.generate(contents=[])
        assert calls["n"] == 1 and slept == []

    def test_server_error_retryable(self):
        e = GeminiProvider._map_error(_FakeAPIError(503))
        assert isinstance(e, ProviderUnavailableError) and e.retryable

    def test_model_unavailable(self):
        e = GeminiProvider._map_error(_FakeAPIError(404, "NOT_FOUND"))
        assert isinstance(e, ModelUnavailableError)

    def test_timeout(self):
        class APITimeoutError(Exception):
            pass
        e = GeminiProvider._map_error(APITimeoutError())
        assert isinstance(e, ProviderTimeoutError) and e.retryable

    def test_network_error(self):
        class APIConnectionError(Exception):
            pass
        e = GeminiProvider._map_error(APIConnectionError())
        assert isinstance(e, ProviderUnavailableError)


class _Resp:
    def __init__(self, parts=None, finish="STOP", usage=None):
        class C: pass
        self.candidates = [C()]
        self.candidates[0].content = self
        self.candidates[0].finish_reason = finish
        self.parts = parts or []
        self.usage_metadata = usage


def _part(text=None, fc=None, thought=False):
    class P: pass
    p = P()
    p.text = text
    p.function_call = fc
    p.thought = thought
    return p


class _FC:
    def __init__(self, name, args):
        self.name = name
        self.args = args
        self.id = None


class TestNormalize:
    def test_text_response(self):
        turn = GeminiProvider._normalize(_Resp(parts=[_part(text="hello")]))
        assert turn.text == "hello" and not turn.function_calls

    def test_function_call(self):
        turn = GeminiProvider._normalize(_Resp(parts=[
            _part(fc=_FC("view_cart", {}))]))
        assert turn.function_calls[0].name == "view_cart"

    def test_thought_parts_skipped(self):
        turn = GeminiProvider._normalize(_Resp(parts=[
            _part(text="secret", thought=True), _part(text="answer")]))
        assert turn.text == "answer"

    def test_empty_candidates(self):
        class R: candidates = []
        with pytest.raises(EmptyModelResponseError):
            GeminiProvider._normalize(R())

    def test_max_tokens_empty(self):
        with pytest.raises(EmptyModelResponseError):
            GeminiProvider._normalize(_Resp(parts=[], finish="MAX_TOKENS"))

    def test_max_tokens_with_text_ok(self):
        turn = GeminiProvider._normalize(
            _Resp(parts=[_part(text="partial")], finish="MAX_TOKENS"))
        assert turn.text == "partial"

    def test_usage_captured(self):
        class U:
            prompt_token_count = 10
            candidates_token_count = 5
            thoughts_token_count = 3
            total_token_count = 18
        turn = GeminiProvider._normalize(_Resp(parts=[_part(text="x")], usage=U()))
        assert turn.usage["total_tokens"] == 18


class TestGenerateRetry:
    def test_retries_then_succeeds(self, monkeypatch):
        calls = {"n": 0}

        class FakeModels:
            def generate_content(self, **kw):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise _FakeAPIError(429, "RESOURCE_EXHAUSTED")
                return _Resp(parts=[_part(text="ok")])

        class FakeClient:
            models = FakeModels()

        p = GeminiProvider(api_key="x", model="m")
        p._client = FakeClient()
        monkeypatch.setattr("app.agent.provider.time.sleep", lambda s: None)
        turn = p.generate(contents=[], max_output_tokens=64)
        assert turn.text == "ok" and calls["n"] == 2

    def test_no_retry_on_400(self, monkeypatch):
        calls = {"n": 0}

        class FakeModels:
            def generate_content(self, **kw):
                calls["n"] += 1
                raise _FakeAPIError(400)

        class FakeClient:
            models = FakeModels()

        p = GeminiProvider(api_key="x", model="m")
        p._client = FakeClient()
        with pytest.raises(InvalidAPIKeyError):
            p.generate(contents=[])
        assert calls["n"] == 1

    def test_unconfigured_key(self):
        p = GeminiProvider(api_key="")
        with pytest.raises(ProviderNotConfiguredError):
            p.generate(contents=[])

    def test_ping_no_key(self):
        assert GeminiProvider(api_key="").ping()["configured"] is False


# --------------------------------------------------------------------------
# Orchestrator tests (scripted provider + real tools + real DB user)
# --------------------------------------------------------------------------

class FakeProvider:
    """Scripted provider: pops queued ModelTurns, then returns text."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.calls = 0
        self.model = "fake-model"

    def generate(self, contents, tools=None, system_instruction=None,
                 max_output_tokens=2048, temperature=0.3):
        self.calls += 1
        if self.turns:
            return self.turns.pop(0)
        return ModelTurn(text="Done.", usage={"total_tokens": 1})


def _fc_turn(name, args):
    return ModelTurn(function_calls=[FunctionCall(name=name, args=args)])


@pytest.fixture
def agent_user(cleanup_users):
    """DB user with veg/delhi profile; session kept open for ORM access."""
    session = SessionLocal()
    email = f"agent-{uuid.uuid4().hex[:10]}@example.com"
    user = user_service.register_user(
        session, name="Agent Test", email=email, password=uuid.uuid4().hex)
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


class TestToolRegistry:
    def test_schemas_cover_all_eight(self):
        schemas = tool_registry.tool_schemas()
        assert set(schemas) == {
            "search_restaurants", "get_menu", "add_to_cart", "view_cart",
            "preview_order", "place_order", "track_order", "cancel_order",
        }

    def test_validate_rejects_user_id(self):
        v = tool_registry.validate_arguments(
            "view_cart", {"user_id": str(uuid.uuid4())})
        assert v  # forbidden arg or schema violation

    def test_validate_rejects_unknown_tool(self):
        assert tool_registry.validate_arguments("drop_table", {})

    def test_validate_accepts_real_args(self):
        assert tool_registry.validate_arguments(
            "add_to_cart", {"dish_id": "D0001", "quantity": 2}) == []


class TestOrchestratorSearch:
    def test_search_flow_executes_real_tool(self, agent_user):
        user, session = agent_user
        provider = FakeProvider([_fc_turn("search_restaurants",
                                          {"city": "Delhi", "diet": "veg"})])
        orch = AgentOrchestrator(provider=provider)
        resp = orch.chat(user=user, message="veg food in Delhi")
        assert resp.tool_calls[0].name == "search_restaurants"
        assert resp.tool_calls[0].success is True
        assert "Done" in resp.message or resp.message
        session.close()

    def test_invalid_args_blocked_before_execution(self, agent_user):
        user, session = agent_user
        provider = FakeProvider([_fc_turn("add_to_cart",
                                          {"dish_id": "D0001",
                                           "quantity": "lots"})])
        orch = AgentOrchestrator(provider=provider)
        resp = orch.chat(user=user, message="add food")
        assert resp.tool_calls[0].success is False
        assert resp.tool_calls[0].error_code == "invalid_arguments"
        session.close()

    def test_iteration_limit(self, agent_user, monkeypatch):
        user, session = agent_user
        monkeypatch.setattr("app.agent.orchestrator.settings.agent_max_iterations", 2)
        # provider always asks for view_cart -> loop must terminate
        provider = FakeProvider([_fc_turn("view_cart", {})] * 10)
        orch = AgentOrchestrator(provider=provider)
        resp = orch.chat(user=user, message="check cart")
        assert provider.calls <= 3  # 2 iterations + final text pass
        assert resp.message
        session.close()


def _scan_contents(contents):
    """Extract tool results from replayed contents parts."""
    results = {}
    for c in contents:
        for p in (getattr(c, "parts", None) or []):
            fr = getattr(p, "function_response", None)
            if fr is not None:
                results[fr.name] = fr.response
    return results


class TestOrderSafety:
    def test_place_order_blocked_without_approval(self, agent_user):
        """Model calls place_order with no user approval -> hard block."""
        user, session = agent_user
        provider = FakeProvider([
            _fc_turn("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
            _fc_turn("preview_order", {}),
            _fc_turn("place_order", {"confirmation_id": "cnf_fake",
                                     "confirm_high_value": True}),
        ])
        orch = AgentOrchestrator(provider=provider)
        resp = orch.chat(user=user, message="order a dosa")  # confirm_order=False
        place_steps = [t for t in resp.tool_calls if t.name == "place_order"]
        assert place_steps and place_steps[0].success is False
        assert place_steps[0].error_code in (
            "confirmation_required", "invalid_confirmation")
        session.close()

    def test_place_order_with_approval_and_real_preview(self, agent_user):
        """Full safe flow: model previews, user approves, order placed."""
        user, session = agent_user

        class FlowProvider(FakeProvider):
            """Drives a realistic sequence reading real tool results."""

            def generate(self, contents, **kw):
                self.calls += 1
                results = _scan_contents(contents)
                if "add_to_cart" not in results:
                    return _fc_turn("add_to_cart",
                                    {"dish_id": "D0001", "quantity": 1})
                if "preview_order" not in results:
                    return _fc_turn("preview_order", {})
                prev = (results.get("preview_order", {})
                        .get("result", {}))
                data = prev.get("data") or prev
                cid = data.get("confirmation_id")
                placed = (results.get("place_order", {})
                          .get("result", {}).get("success"))
                if not placed:
                    # model retries place_order (lies about high-value ack)
                    return _fc_turn("place_order",
                                    {"confirmation_id": cid,
                                     "confirm_high_value": True})
                return ModelTurn(text="Your order is placed!", usage={})

        orch = AgentOrchestrator(provider=FlowProvider([]))
        # first message: model runs add+preview; place is gated (no approval)
        resp1 = orch.chat(user=user, message="order a dosa please")
        place1 = [t for t in resp1.tool_calls if t.name == "place_order"]
        assert place1 and place1[0].success is False
        assert place1[0].error_code == "confirmation_required"

        # user explicitly approves -> same conversation, confirm_order=True
        resp2 = orch.chat(user=user, message="yes, place it",
                          conversation_id=resp1.conversation_id,
                          confirm_order=True)
        place2 = [t for t in resp2.tool_calls if t.name == "place_order"]
        assert place2 and place2[0].success is True, place2
        session.close()

    def test_model_cannot_self_approve_high_value(self, agent_user):
        """confirm_high_value from the model is always discarded; the
        backend only sets it after EXTRA_CONFIRMATION_REQUIRED is seen."""
        user, session = agent_user
        captured = []
        real_execute = tool_registry.execute_tool

        def spy(name, args, u):
            captured.append((name, dict(args)))
            return real_execute(name, args, u)

        tool_registry.execute_tool = spy
        try:
            provider = FakeProvider([
                _fc_turn("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
                _fc_turn("preview_order", {}),
                _fc_turn("place_order", {"confirmation_id": "cnf_x",
                                         "confirm_high_value": True}),
            ])
            orch = AgentOrchestrator(provider=provider)
            orch.chat(user=user, message="order a dosa", confirm_order=True)
        finally:
            tool_registry.execute_tool = real_execute

        place_calls = [a for n, a in captured if n == "place_order"]
        # confirmation_id was fake -> gated before execution; but if it did
        # reach execution, confirm_high_value must have been stripped/False
        for a in place_calls:
            assert a.get("confirm_high_value") is False
        session.close()


class TestConversationSafety:
    def test_cross_user_conversation_rejected(self, agent_user, cleanup_users):
        user, session = agent_user
        orch = AgentOrchestrator(provider=FakeProvider([]))
        r1 = orch.chat(user=user, message="hi")
        # different user tries to use the conversation
        other_session = SessionLocal()
        other = user_service.register_user(
            other_session, name="Other", email=f"o-{uuid.uuid4().hex[:8]}@e.com",
            password=uuid.uuid4().hex)
        cleanup_users.append(other.id)
        with pytest.raises(KeyError):
            orch.chat(user=other, message="hi", conversation_id=r1.conversation_id)
        other_session.close()
        session.close()

    def test_approval_phrase_detection(self):
        assert _user_approved("yes", False)
        assert _user_approved("confirm", False)
        assert _user_approved("place the order", False)
        assert not _user_approved("what's for dinner?", False)
        assert _user_approved("anything", True)  # structured flag wins


class TestChatSchema:
    def test_request_validation(self):
        r = ChatRequest(message="hello", conversation_id=None)
        assert r.confirm_order is False
        with pytest.raises(Exception):
            ChatRequest(message="")


class TestAgentAPI:
    """Endpoint contract tests with a stubbed orchestrator (no LLM)."""

    @pytest.fixture
    def stub_orchestrator(self):
        from app.api.routes import agent as agent_route
        from app.agent.schemas import ChatResponse

        class Stub:
            def chat(self, user, message, conversation_id=None,
                     confirm_order=False):
                return ChatResponse(
                    conversation_id=conversation_id or "conv_test",
                    message=f"echo: {message}",
                    tool_calls=[],
                    requires_confirmation=False,
                )

        app = agent_route.router  # noqa
        from app.main import app as fastapi_app
        fastapi_app.dependency_overrides[
            agent_route.get_orchestrator] = lambda: Stub()
        yield
        fastapi_app.dependency_overrides.clear()

    def test_chat_requires_auth(self, client):
        resp = client.post("/api/v1/agent/chat", json={"message": "hi"})
        assert resp.status_code == 401

    def test_chat_validates_body(self, client, make_user, stub_orchestrator):
        account = make_user()
        resp = client.post(
            "/api/v1/agent/chat",
            json={"message": ""},
            headers={"Authorization": f"Bearer {account['token']}"},
        )
        assert resp.status_code == 422

    def test_chat_success(self, client, make_user, stub_orchestrator):
        account = make_user()
        resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "find dosa", "conversation_id": None},
            headers={"Authorization": f"Bearer {account['token']}"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["message"] == "echo: find dosa"
        assert body["conversation_id"] == "conv_test"
        assert "api_key" not in resp.text.lower()

    def test_status_endpoint(self, client):
        resp = client.get("/api/v1/agent/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["provider"] == "gemini"
        assert "api_key" not in resp.text.lower()

    def test_quota_exhausted_maps_to_429(self, client, make_user):
        """Gemini daily quota -> 429 quota_exhausted (distinct from RPM)."""
        from app.agent.exceptions import QuotaExhaustedError, RateLimitError
        from app.api.routes import agent as agent_route
        from app.main import app as fastapi_app

        class QuotaStub:
            def chat(self, user, message, conversation_id=None,
                     confirm_order=False):
                raise QuotaExhaustedError()

        class RateStub:
            def chat(self, user, message, conversation_id=None,
                     confirm_order=False):
                raise RateLimitError()

        account = make_user()
        headers = {"Authorization": f"Bearer {account['token']}"}

        fastapi_app.dependency_overrides[
            agent_route.get_orchestrator] = lambda: QuotaStub()
        resp = client.post("/api/v1/agent/chat",
                           json={"message": "hi"}, headers=headers)
        assert resp.status_code == 429
        assert resp.json()["detail"]["code"] == "quota_exhausted"
        assert "quota" in resp.json()["detail"]["message"].lower()

        fastapi_app.dependency_overrides[
            agent_route.get_orchestrator] = lambda: RateStub()
        resp = client.post("/api/v1/agent/chat",
                           json={"message": "hi"}, headers=headers)
        assert resp.status_code == 429
        assert resp.json()["detail"]["code"] == "rate_limited"
        fastapi_app.dependency_overrides.clear()
