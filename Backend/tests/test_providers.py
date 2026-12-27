"""Multi-provider fallback tests. Fully offline: fake providers and
`httpx.MockTransport`; no model API is ever called.

Orchestrator tests use the real MCP tools and a real (test) database user.
"""

import json
import uuid

import httpx
import pytest
from google.genai import types

from app.agent import conversation as conv_store
from app.agent import tool_registry
from app.agent.exceptions import (
    AllProvidersFailedError,
    EmptyModelResponseError,
    InvalidAPIKeyError,
    ModelUnavailableError,
    PermissionDeniedError,
    ProviderRequestError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuotaExhaustedError,
    RateLimitError,
)
from app.agent.orchestrator import AgentOrchestrator
from app.agent.provider import GeminiProvider
from app.agent.providers.base import FunctionCall, ModelTurn
from app.agent.providers.cloudflare_provider import CloudflareProvider
from app.agent.providers.groq_provider import GroqProvider
from app.agent.providers.openai_compatible import to_openai_messages
from app.agent.providers.openrouter_provider import OpenRouterProvider
from app.agent.providers.provider_manager import ProviderManager
from app.core.database import SessionLocal
from app.services import user_service


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


class Fake:
    """Scripted provider: each script item is a ModelTurn or an exception."""

    def __init__(self, name, script=(), configured=True):
        self.name = name
        self.label = name.title()
        self.model = f"{name}-model"
        self.configured = configured
        self.script = list(script)
        self.calls = 0
        self.seen = []

    def generate(self, contents, tools=None, system_instruction=None,
                 max_output_tokens=2048, temperature=0.3):
        self.calls += 1
        self.seen.append(list(contents))
        item = self.script.pop(0) if self.script else _text(f"from {self.name}")
        if isinstance(item, Exception):
            raise item
        return item


def _text(text):
    return ModelTurn(text=text, raw_content=types.Content(
        role="model", parts=[types.Part(text=text)]))


def _calls(*calls):
    fcs = [FunctionCall(name=n, args=a, call_id=f"c{uuid.uuid4().hex[:6]}")
           for n, a in calls]
    return ModelTurn(function_calls=fcs, raw_content=types.Content(
        role="model", parts=[types.Part(function_call=types.FunctionCall(
            id=c.call_id, name=c.name, args=c.args)) for c in fcs]))


def _manager(*providers, clock=None, **kw):
    clock = clock or Clock()
    kw.setdefault("cooldown_seconds", 300)
    kw.setdefault("fallback_enabled", True)
    return ProviderManager(list(providers), clock=clock, sleep=clock.sleep, **kw)


def _chain(*scripts, **kw):
    names = ("gemini", "groq", "openrouter", "cloudflare")
    fakes = [Fake(n, s) for n, s in zip(names, scripts)]
    return _manager(*fakes, **kw), fakes


# -- fallback order and classification ---------------------------------------

def test_primary_success_uses_no_fallback():
    manager, (gemini, groq) = _chain([], [])
    assert manager.generate([]).provider == "gemini"
    assert (gemini.calls, groq.calls) == (1, 0)


def test_daily_quota_switches_and_is_not_retried():
    manager, (gemini, groq) = _chain([QuotaExhaustedError()], [])
    assert manager.generate([]).provider == "groq"
    assert manager.generate([]).provider == "groq"
    assert gemini.calls == 1


def test_falls_through_in_priority_order():
    manager, fakes = _chain([QuotaExhaustedError()],
                            [ProviderUnavailableError()], [], [])
    assert manager.generate([]).provider == "openrouter"
    assert [f.calls for f in fakes] == [1, 1, 1, 0]


def test_all_fail_raises_single_error():
    manager, fakes = _chain(
        [QuotaExhaustedError()], [ProviderTimeoutError()],
        [InvalidAPIKeyError("x")], [ModelUnavailableError("x")])
    with pytest.raises(AllProvidersFailedError):
        manager.generate([])
    assert [f.calls for f in fakes] == [1, 1, 1, 1]


def test_unconfigured_providers_are_skipped():
    gemini = Fake("gemini", configured=False)
    groq = Fake("groq")
    assert _manager(gemini, groq).generate([]).provider == "groq"
    assert gemini.calls == 0
    for provider in (GroqProvider("", "m"), GroqProvider("k", ""),
                     GroqProvider("   ", "m"), OpenRouterProvider("<key>", "m"),
                     CloudflareProvider("", "token", "m")):
        assert not provider.configured


def test_no_configured_provider():
    with pytest.raises(AllProvidersFailedError):
        _manager(Fake("gemini", configured=False)).generate([])


def test_fallback_disabled_uses_only_first_configured():
    manager, (_, groq) = _chain([QuotaExhaustedError()], [],
                                fallback_enabled=False)
    with pytest.raises(AllProvidersFailedError):
        manager.generate([])
    assert groq.calls == 0


def test_invalid_key_selects_next():
    manager, _ = _chain([InvalidAPIKeyError("bad")], [])
    assert manager.generate([]).provider == "groq"
    assert manager.status()["providers"][0]["cooldown_reason"] == "authentication"


def test_non_provider_errors_do_not_switch():
    manager, (_, groq) = _chain([ValueError("bug")], [])
    with pytest.raises(ValueError):
        manager.generate([])
    assert groq.calls == 0


def test_short_rate_limit_retries_once_then_falls_back():
    clock = Clock()
    manager, (gemini, groq) = _chain(
        [RateLimitError(retry_after=2), RateLimitError(retry_after=2)], [],
        clock=clock)
    assert manager.generate([]).provider == "groq"
    assert gemini.calls == 2 and clock.slept == [2]


def test_long_rate_limit_falls_back_without_waiting():
    clock = Clock()
    manager, (gemini, _) = _chain([RateLimitError(retry_after=45)], [],
                                  clock=clock)
    assert manager.generate([]).provider == "groq"
    assert gemini.calls == 1 and clock.slept == []


def test_bad_reply_is_retried_once():
    manager, (gemini, groq) = _chain([EmptyModelResponseError("x")], [])
    assert manager.generate([]).provider == "gemini"
    assert (gemini.calls, groq.calls) == (2, 0)
    gemini.script = [EmptyModelResponseError("x")] * 2
    assert manager.generate([]).provider == "groq"
    assert gemini.calls == 4


def test_waits_for_a_short_rate_limit_when_nothing_else_answers():
    clock = Clock()
    manager, (_, groq) = _chain(
        [QuotaExhaustedError()], [RateLimitError(retry_after=20)],
        clock=clock)
    assert manager.generate([]).provider == "groq"
    assert groq.calls == 2 and clock.slept == [20]


def test_does_not_wait_for_a_long_rate_limit():
    clock = Clock()
    manager, _ = _chain([RateLimitError(retry_after=90)], clock=clock)
    with pytest.raises(AllProvidersFailedError):
        manager.generate([])
    assert clock.slept == []


def test_cooldown_skips_then_recovers():
    clock = Clock()
    manager, (gemini, _) = _chain([QuotaExhaustedError()], [], clock=clock)
    manager.generate([])
    clock.now += 299
    assert manager.generate([]).provider == "groq"
    clock.now += 2
    assert manager.generate([]).provider == "gemini"
    assert gemini.calls == 2


def test_one_temporary_error_does_not_rest_a_provider():
    manager, (gemini, _) = _chain(
        [ProviderUnavailableError(), ProviderUnavailableError()], [])
    manager.generate([])
    manager.generate([])          # tried again, fails a second time
    manager.generate([])          # now resting
    assert gemini.calls == 2


def test_refused_request_never_rests_a_provider():
    manager, (gemini, _) = _chain([ProviderRequestError()] * 3, [])
    for _ in range(3):
        manager.generate([])
    assert gemini.calls == 3


@pytest.mark.parametrize("message,details,expected", [
    ("API key not valid", "", "authentication"),
    ("Invalid JSON payload", "", "bad_request"),
])
def test_gemini_400_classification(message, details, expected):
    class Error(Exception):
        code = 400
    Error.message, Error.details = message, details
    assert GeminiProvider._map_error(Error()).category == expected


def test_gemini_per_minute_free_tier_limit_is_not_daily():
    class Error(Exception):
        code = 429
        message = "generate_content_free_tier_requests"
        details = ("GenerateRequestsPerMinutePerProjectPerModel-FreeTier "
                   "'retryDelay': '17s'")
    mapped = GeminiProvider._map_error(Error())
    assert isinstance(mapped, RateLimitError) and mapped.retry_after == 17.0


# -- OpenAI-compatible adapters ----------------------------------------------

def _adapter(cls, handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    if cls is CloudflareProvider:
        return cls("acct", "secret-key", "m", client=client)
    return cls("secret-key", "m", client=client)


def _reply(content="", calls=()):
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {"id": f"id{i}", "type": "function",
             "function": {"name": n, "arguments": a}}
            for i, (n, a) in enumerate(calls)]
    return httpx.Response(200, json={"choices": [{"message": message}]})


def _tools():
    return [types.Tool(
        function_declarations=tool_registry.function_declarations())]


ADAPTERS = [GroqProvider, OpenRouterProvider, CloudflareProvider]


@pytest.mark.parametrize("cls", ADAPTERS)
def test_adapter_sends_tools_and_parses_multiple_calls(cls):
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content), url=str(request.url))
        return _reply(calls=[("view_cart", "{}"),
                             ("get_menu", '{"restaurant_id": "R001"}')])

    turn = _adapter(cls, handler).generate(
        [types.Content(role="user", parts=[types.Part(text="hi")])],
        tools=_tools(), system_instruction="sys")
    assert [(c.name, c.args, c.call_id) for c in turn.function_calls] == [
        ("view_cart", {}, "id0"),
        ("get_menu", {"restaurant_id": "R001"}, "id1")]
    assert len(turn.raw_content.parts) == 2
    assert {t["function"]["name"] for t in sent["tools"]} == set(
        tool_registry.tool_schemas())
    assert sent["messages"][0] == {"role": "system", "content": "sys"}


@pytest.mark.parametrize("status,body,expected", [
    (401, "", InvalidAPIKeyError),
    (402, "", QuotaExhaustedError),
    (403, "model_permission_blocked_org", PermissionDeniedError),
    (404, "model_not_found", ModelUnavailableError),
    (429, "Rate limit on requests per day (RPD)", QuotaExhaustedError),
    (429, "used up your daily free allocation of neurons", QuotaExhaustedError),
    (429, "requests per minute", RateLimitError),
    (400, "tool_use_failed", EmptyModelResponseError),
    (400, "this model does not support tools", ModelUnavailableError),
    (413, "too large", ProviderRequestError),
    (503, "", ProviderUnavailableError),
])
def test_adapter_error_mapping_hides_body_and_key(status, body, expected):
    provider = _adapter(GroqProvider, lambda r: httpx.Response(
        status, text=body + " secret-key"))
    with pytest.raises(expected) as caught:
        provider.generate([])
    assert "secret-key" not in str(caught.value)


@pytest.mark.parametrize("exc,expected", [
    (httpx.ReadTimeout, ProviderTimeoutError),
    (httpx.ConnectError, ProviderUnavailableError),
])
def test_adapter_network_errors(exc, expected):
    def handler(request):
        raise exc("boom", request=request)
    with pytest.raises(expected):
        _adapter(GroqProvider, handler).generate([])


@pytest.mark.parametrize("content,calls", [
    ('<function=add_to_cart>{"dish_id":"D0001"}</function>', ()),
    ('{"name": "add_to_cart", "parameters": {}}', ()),
    ("", [("add_to_cart", "{not json")]),
    ("", ()),
])
def test_adapter_rejects_unusable_replies(content, calls):
    provider = _adapter(GroqProvider, lambda r: _reply(content, calls))
    with pytest.raises(EmptyModelResponseError):
        provider.generate([], tools=_tools())


def test_history_conversion_pairs_results_and_drops_orphans():
    def response(name):
        return types.Content(role="user", parts=[types.Part(
            function_response=types.FunctionResponse(
                name=name, response={"result": {"success": True}}))])

    history = [
        response("view_cart"),   # its call was trimmed away
        types.Content(role="user", parts=[types.Part(text="hi")]),
        _calls(("view_cart", {}), ("get_menu", {})).raw_content,
        response("view_cart"),   # get_menu never answered
        types.Content(role="user", parts=[types.Part(text="again")]),
    ]
    messages = to_openai_messages(history, None)
    assert [m["role"] for m in messages] == [
        "user", "assistant", "tool", "tool", "user"]
    ids = [c["id"] for c in messages[1]["tool_calls"]]
    assert [messages[2]["tool_call_id"], messages[3]["tool_call_id"]] == ids


# -- orchestrator: tools, history, safety across providers -------------------

@pytest.fixture(autouse=True)
def _clean_conversations():
    conv_store.clear_for_tests()
    yield
    conv_store.clear_for_tests()


@pytest.fixture
def user(cleanup_users):
    session = SessionLocal()
    account = user_service.register_user(
        session, name="Fallback Test",
        email=f"fb-{uuid.uuid4().hex[:10]}@example.com",
        password=uuid.uuid4().hex)
    profile = user_service.get_or_create_profile(session, account)
    profile.diet = "veg"
    profile.city = "Delhi"
    session.commit()
    cleanup_users.append(account.id)
    yield account
    session.close()


@pytest.fixture
def spy(monkeypatch):
    """Record every tool execution while still running the real tool."""
    executed = []
    real = tool_registry.execute_tool

    def record(name, args, account):
        executed.append((name, dict(args)))
        return real(name, args, account)

    monkeypatch.setattr(tool_registry, "execute_tool", record)
    return executed


ADD = ("add_to_cart", {"dish_id": "D0001", "quantity": 1})


def test_tools_and_history_survive_a_switch(user, spy):
    manager, (_, groq) = _chain(
        [_calls(("view_cart", {})), QuotaExhaustedError()],
        [_calls(ADD, ("view_cart", {})), _text("Added.")])
    reply = AgentOrchestrator(manager).chat(user, "add a dosa")
    assert reply.message == "Added."
    assert [name for name, _ in spy] == ["view_cart", "add_to_cart",
                                         "view_cart"]
    # the fallback received the question, the earlier call and its result
    history = to_openai_messages(groq.seen[0], None)
    assert [m["role"] for m in history] == ["user", "assistant", "tool"]


def test_identical_mutation_is_not_repeated(user, spy):
    manager, _ = _chain(
        [_calls(ADD), ProviderUnavailableError()],
        [_calls(ADD), _text("Added.")])
    reply = AgentOrchestrator(manager).chat(user, "add a dosa")
    assert [name for name, _ in spy] == ["add_to_cart"]
    assert reply.tool_calls[1].error_code == "already_executed"


def test_identical_search_is_not_run_twice(user, spy):
    search = ("search_restaurants", {"query": "dosa"})
    manager, (gemini,) = _chain([_calls(search), _calls(search), _text("Done.")])
    reply = AgentOrchestrator(manager).chat(user, "find dosa")
    assert reply.message == "Done."
    assert [name for name, _ in spy] == ["search_restaurants"]
    repeat = gemini.seen[-1][-1].parts[0].function_response.response["result"]
    assert "do not search again" in repeat["note"].lower()


def test_failure_before_any_tool_discards_the_turn(user):
    manager, (gemini,) = _chain([_text("hello"), QuotaExhaustedError()])
    orchestrator = AgentOrchestrator(manager)
    first = orchestrator.chat(user, "hi")
    conv = conv_store.get_or_create(user.id, first.conversation_id)
    before = (len(conv.contents), len(conv.display_history))
    with pytest.raises(AllProvidersFailedError):
        orchestrator.chat(user, "add a dosa",
                          conversation_id=first.conversation_id)
    assert (len(conv.contents), len(conv.display_history)) == before


def test_failure_after_tools_reports_it_and_keeps_confirmation(user):
    manager, _ = _chain([_calls(ADD), _calls(("preview_order", {})),
                         ProviderUnavailableError()])
    reply = AgentOrchestrator(manager).chat(user, "checkout a dosa")
    assert "already carried out" in reply.message
    assert reply.requires_confirmation and reply.confirmation_id


def test_fallback_cannot_order_without_approval(user, spy):
    manager, _ = _chain(
        [QuotaExhaustedError()],
        [_calls(ADD, ("preview_order", {})),
         _calls(("place_order", {"confirmation_id": "cnf_x",
                                 "confirm_high_value": True}))])
    reply = AgentOrchestrator(manager).chat(user, "order a dosa")
    assert reply.tool_calls[-1].error_code == "confirmation_required"
    assert "place_order" not in [name for name, _ in spy]


def test_pending_order_confirms_on_another_provider(user):
    class Ordering(Fake):
        def generate(self, contents, **kw):
            self.calls += 1
            done = {p.function_response.name:
                    p.function_response.response["result"]
                    for c in contents for p in c.parts if p.function_response}
            if "preview_order" not in done:
                return _calls(ADD, ("preview_order", {}))
            last = contents[-1].parts[0].text
            if last and last.startswith("yes"):
                cid = done["preview_order"]["data"]["confirmation_id"]
                return _calls(("place_order", {"confirmation_id": cid}))
            return _text("Please confirm the order.")

    gemini = Ordering("gemini")
    manager = _manager(gemini, Ordering("groq"))
    orchestrator = AgentOrchestrator(manager)
    first = orchestrator.chat(user, "I want a dosa")
    assert first.requires_confirmation
    manager._state["gemini"].cooldown_until = float("inf")
    second = orchestrator.chat(user, "yes, place it", confirm_order=True,
                               conversation_id=first.conversation_id)
    assert second.order_status == "placed"
    assert [t.name for t in second.tool_calls] == ["place_order"]


def test_high_value_ack_is_owned_by_the_backend(user, monkeypatch):
    seen = []

    def fake_execute(name, args, account):
        seen.append((name, dict(args)))
        if name == "preview_order":
            return {"success": True, "data": {
                "confirmation_id": "cnf_big", "grand_total": 2500,
                "requires_second_confirmation": True}}
        return {"success": True,
                "data": {"status": "EXTRA_CONFIRMATION_REQUIRED"}}

    monkeypatch.setattr(tool_registry, "execute_tool", fake_execute)
    place = ("place_order", {"confirmation_id": "cnf_big",
                             "confirm_high_value": True})
    manager, _ = _chain(
        [_calls(("preview_order", {})), _text("Confirm?"),
         QuotaExhaustedError()],
        [_calls(place), _text("Please confirm the large order.")])
    orchestrator = AgentOrchestrator(manager)
    first = orchestrator.chat(user, "big order")
    second = orchestrator.chat(user, "yes", conversation_id=first.conversation_id)
    assert seen[-1] == ("place_order", {"confirmation_id": "cnf_big",
                                        "confirm_high_value": False})
    assert second.requires_confirmation


@pytest.mark.parametrize("cls", ADAPTERS)
def test_diet_guardrail_is_identical_on_every_provider(cls, user):
    replies = iter([
        _reply(calls=[("add_to_cart",
                       '{"dish_id": "D0002", "quantity": 1}')]),
        _reply("That dish is not vegetarian."),
    ])
    manager = _manager(_adapter(cls, lambda r: next(replies)))
    reply = AgentOrchestrator(manager).chat(user, "add chettinad chicken")
    direct = tool_registry.execute_tool(
        "add_to_cart", {"dish_id": "D0002", "quantity": 1}, user)
    assert reply.tool_calls[0].success is False
    assert reply.tool_calls[0].error_code == direct["error"]["code"]


def test_other_users_cannot_use_a_conversation(user):
    orchestrator = AgentOrchestrator(_chain([])[0])
    first = orchestrator.chat(user, "hi")

    class Stranger:
        id = uuid.uuid4()
        profile = None

    with pytest.raises(KeyError):
        orchestrator.chat(Stranger(), "hi",
                          conversation_id=first.conversation_id)


# -- API ---------------------------------------------------------------------

@pytest.fixture
def api_manager():
    from app.api.routes import agent as route
    from app.main import app

    manager, _ = _chain([QuotaExhaustedError("gemini secret detail")],
                        [ProviderUnavailableError("groq secret detail")])
    app.dependency_overrides[route.get_provider] = lambda: manager
    app.dependency_overrides[route.get_orchestrator] = (
        lambda: AgentOrchestrator(manager))
    yield manager
    app.dependency_overrides.clear()


def test_total_failure_returns_friendly_message(client, make_user,
                                                auth_headers, api_manager):
    account = make_user()
    response = client.post("/api/v1/agent/chat", json={"message": "hi"},
                           headers=auth_headers(account["token"]))
    assert response.status_code == 503
    assert response.json()["detail"] == {
        "code": "ai_unavailable",
        "message": "Your AI assistant is temporarily unavailable. "
                   "Please try again in a little while."}


def test_diagnostics_require_an_allowed_user(client, make_user, auth_headers,
                                             api_manager, monkeypatch):
    url = "/api/v1/agent/status/providers"
    assert client.get(url).status_code == 401
    account = make_user()
    headers = auth_headers(account["token"])
    monkeypatch.setattr(
        "app.api.routes.agent.settings.ai_diagnostics_user_ids", "")
    assert client.get(url, headers=headers).status_code == 403
    monkeypatch.setattr(
        "app.api.routes.agent.settings.ai_diagnostics_user_ids",
        str(account["id"]))
    with pytest.raises(AllProvidersFailedError):
        api_manager.generate([])
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    first = response.json()["providers"][0]
    assert first["cooldown_reason"] == "quota_exhausted"
    assert "secret detail" not in response.text
    public = client.get("/api/v1/agent/status").json()
    assert set(public) == {"provider", "configured", "assistant_available"}
