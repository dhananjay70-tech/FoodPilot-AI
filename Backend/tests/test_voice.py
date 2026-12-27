"""Voice agent backend: language, interruption, voice approval, speech-to-text.

Offline: fake model providers and `httpx.MockTransport`. Orchestrator tests
use the real tools and a real (test) database user.
"""

import threading
import uuid

import httpx
import pytest

from app.agent import cancellation, language, tool_registry
from app.agent import conversation as conv_store
from app.agent.orchestrator import AgentOrchestrator, _user_approved
from app.services import transcription_service
from tests.test_providers import ADD, _calls, _text, spy, user  # noqa: F401

WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 28


@pytest.fixture(autouse=True)
def _clean_conversations():
    conv_store.clear_for_tests()
    yield
    conv_store.clear_for_tests()


class Script:
    """Plays turns; `on_call` runs before each one (to interrupt mid-turn)."""

    def __init__(self, turns, on_call=None):
        self.turns = list(turns)
        self.on_call = on_call or (lambda n: None)
        self.calls = 0
        self.instructions = []

    def generate(self, contents, system_instruction=None, **kw):
        self.calls += 1
        self.instructions.append(system_instruction)
        self.on_call(self.calls)
        return self.turns.pop(0) if self.turns else _text("ok")


@pytest.mark.parametrize("message,expected", [
    ("Show me restaurants near me.", "en"),
    ("Mujhe pizza order karna hai.", "hinglish"),
    ("Ek paneer pizza add kar do cart mein.", "hinglish"),
    ("मुझे पिज़्ज़ा ऑर्डर करना है", "hi"),
    ("मुझे पनीर वाला pizza चाहिए", "hi"),
    ("मुझे veg pizza चाहिए", "hinglish"),
    ("मुझे पनीर pizza order करना है।", "hinglish"),
    ("Done. पनीर pizza आपके cart में add कर दिया है।", "hinglish"),
])
def test_language_detection(message, expected):
    assert language.detect(message) == expected


@pytest.mark.parametrize("short", ["ok", "yes", "veg", "D0001", ""])
def test_short_replies_keep_the_language(short):
    assert language.detect(short, "hinglish") == "hinglish"


def test_language_switches_mid_conversation(user):
    provider = Script([])
    orchestrator = AgentOrchestrator(provider)
    first = orchestrator.chat(user, "Mujhe dinner chahiye")
    second = orchestrator.chat(user, "veg", first.conversation_id)
    third = orchestrator.chat(user, "Show me the menu please",
                              first.conversation_id)
    assert [first.language, second.language, third.language] == [
        "hinglish", "hinglish", "en"]
    assert "Hinglish" in provider.instructions[1]
    assert "reply in English" in provider.instructions[2]


@pytest.mark.parametrize("phrase", [
    "place the order", "Yes, place the order.", "confirm my order",
    "haan, order place kar do", "order confirm karo",
])
def test_explicit_spoken_approval(phrase):
    assert _user_approved(phrase, False, "voice")


@pytest.mark.parametrize("phrase", [
    "ok", "yes", "Sure.", "okay", "go ahead", "do it", "haan",
    "don't place the order", "should I place the order?",
])
def test_vague_speech_never_approves(phrase):
    assert not _user_approved(phrase, False, "voice")


def test_typed_approval():
    assert _user_approved("yes", False) and _user_approved("confirm", False)
    assert not _user_approved("ok", False)


def test_interrupt_during_model_call_runs_no_tool(user, spy):
    cancel = threading.Event()
    provider = Script([_calls(ADD)], on_call=lambda n: cancel.set())
    reply = AgentOrchestrator(provider).chat(user, "add a dosa",
                                             cancel_event=cancel)
    assert reply.interrupted and reply.message == "Stopped."
    assert spy == [] and provider.calls == 1


def test_interrupt_between_tools_keeps_what_ran(user, monkeypatch):
    cancel, ran = threading.Event(), []
    real = tool_registry.execute_tool

    def execute(name, args, account):
        ran.append(name)
        cancel.set()  # the user speaks while this tool is running
        return real(name, args, account)

    monkeypatch.setattr(tool_registry, "execute_tool", execute)
    provider = Script([_calls(ADD, ("preview_order", {}))])
    orchestrator = AgentOrchestrator(provider)
    reply = orchestrator.chat(user, "add a dosa and checkout",
                              cancel_event=cancel)
    assert ran == ["add_to_cart"]
    assert reply.interrupted and "already carried out" in reply.message
    assert [t.name for t in reply.tool_calls] == ["add_to_cart"]

    # history keeps both calls answered, so the conversation can continue
    conv = conv_store.get_or_create(user.id, reply.conversation_id)
    answered = [p.function_response.name for c in conv.contents
                for p in c.parts if p.function_response]
    assert answered == ["add_to_cart", "preview_order"]
    assert orchestrator.chat(user, "veg only please",
                             reply.conversation_id).message == "ok"


def test_interrupt_is_scoped_to_its_user():
    mine, other = uuid.uuid4(), uuid.uuid4()
    cancellation.event_for(other, "r1").set()
    assert not cancellation.event_for(mine, "r1").is_set()
    cancellation.finish(mine, "r1")
    cancellation.finish(other, "r1")


def test_voice_endpoints_require_auth(client):
    assert client.post("/api/v1/agent/transcribe", content=WAV).status_code == 401
    assert client.post("/api/v1/agent/interrupt",
                       json={"request_id": "r"}).status_code == 401


def test_transcribe_endpoint(client, make_user, auth_headers, monkeypatch):
    headers = auth_headers(make_user()["token"])
    url = "/api/v1/agent/transcribe"
    assert client.post(url, content=b"not audio",
                       headers=headers).status_code == 415
    assert client.post(url, content=WAV + b"0" * (5 * 1024 * 1024),
                       headers=headers).status_code == 413
    monkeypatch.setattr(transcription_service, "transcribe",
                        lambda audio: {"text": "hi", "language": "english"})
    assert client.post(url, content=WAV, headers=headers).json()["text"] == "hi"

    def down(audio):
        raise transcription_service.TranscriptionUnavailableError()

    monkeypatch.setattr(transcription_service, "transcribe", down)
    response = client.post(url, content=WAV, headers=headers)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "stt_unavailable"


# -- speech-to-text service ---------------------------------------------------

@pytest.fixture
def stt_keys(monkeypatch):
    for name in ("groq_api_key", "cloudflare_account_id",
                 "cloudflare_api_token"):
        monkeypatch.setattr(transcription_service.settings, name, "k")
    monkeypatch.setattr(transcription_service.settings, "sarvam_api_key", "")


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _whisper(text, lang="english", logprob=-0.3):
    return httpx.Response(200, json={
        "text": text, "language": lang,
        "segments": [{"avg_logprob": logprob}]})


def test_noise_hallucination_is_dropped(stt_keys):
    client = _client(lambda r: _whisper("Thank you.", logprob=-1.2))
    assert transcription_service.transcribe(WAV, client)["text"] == ""


def test_unexpected_language_is_retried_as_hindi(stt_keys):
    bodies = []

    def handler(request):
        bodies.append(request.content)
        return _whisper("x", "urdu") if len(bodies) == 1 else _whisper(
            "मुझे पिज़्ज़ा", "hindi")

    result = transcription_service.transcribe(WAV, _client(handler))
    assert result["text"] == "मुझे पिज़्ज़ा" and len(bodies) == 2
    assert b'name="language"' in bodies[1] and b'name="language"' not in bodies[0]


def test_cloudflare_takes_over_from_groq(stt_keys):
    def handler(request):
        if "groq" in request.url.host:
            return httpx.Response(429)
        return httpx.Response(200, json={"result": {
            "text": "hello", "transcription_info": {"language": "en"}}})

    assert transcription_service.transcribe(
        WAV, _client(handler))["text"] == "hello"


def test_all_stt_backends_down(stt_keys):
    with pytest.raises(transcription_service.TranscriptionUnavailableError):
        transcription_service.transcribe(
            WAV, _client(lambda r: httpx.Response(500)))
