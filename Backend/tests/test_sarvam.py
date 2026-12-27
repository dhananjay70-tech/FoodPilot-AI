"""Sarvam speech-to-text and text-to-speech. Mocked: no API is called."""

import base64
import io
import json
import wave

import httpx
import pytest

from app.agent import language
from app.services import sarvam, transcription_service

MP3 = b"ID3\x04\x00fake-mp3-frames"


def _wav(seconds: float, rate: int = 16000, quiet_at: float | None = None):
    samples = bytearray(b"\x10\x10" * int(seconds * rate))
    if quiet_at is not None:
        a, b = int(quiet_at * rate) * 2, int((quiet_at + 0.3) * rate) * 2
        samples[a:b] = bytes(b - a)
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(bytes(samples))
    return out.getvalue()


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    s = sarvam.settings
    for name, value in (("sarvam_api_key", "secret-sarvam"),
                        ("sarvam_stt_enabled", True),
                        ("sarvam_tts_enabled", True),
                        ("sarvam_stt_model", "saaras:v4"),
                        ("sarvam_tts_model", "bulbul:v4-flash"),
                        ("groq_api_key", "k"),
                        ("cloudflare_account_id", ""),
                        ("cloudflare_api_token", "")):
        monkeypatch.setattr(s, name, value)
    sarvam.reset_cooldown()
    yield
    sarvam.reset_cooldown()


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _heard(transcript, code="hi-IN"):
    return httpx.Response(200, json={"transcript": transcript,
                                     "language_code": code})


@pytest.mark.parametrize("transcript,code,reply_language", [
    ("मुझे पनीर वाला कुछ दिखाओ।", "hi-IN", "hi"),
    ("Show me vegetarian restaurants in Delhi.", "en-IN", "en"),
    ("मुझे पनीर pizza order करना है।", "hi-IN", "hinglish"),
    ("Mujhe paneer pizza order karna hai.", "en-IN", "hinglish"),
])
def test_stt_keeps_the_spoken_language(transcript, code, reply_language):
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), body=request.content,
                    key=request.headers["api-subscription-key"])
        return _heard(transcript, code)

    result = transcription_service.transcribe(_wav(1), _client(handler))
    assert result["text"] == transcript
    assert language.detect(result["text"]) == reply_language
    assert seen["url"] == "https://api.sarvam.ai/speech-to-text"
    assert seen["key"] == "secret-sarvam"
    for part in (b"saaras:v4", b"codemix", b"unknown", b"audio/wav"):
        assert part in seen["body"]


def test_other_language_guess_is_retried_as_hindi():
    bodies = []

    def handler(request):
        bodies.append(request.content)
        return (_heard("x", "mr-IN") if len(bodies) == 1
                else _heard("मुझे", "hi-IN"))

    assert sarvam.transcribe(_wav(1), _client(handler))["text"] == "मुझे"
    assert b"hi-IN" in bodies[1]


def test_long_audio_is_split_at_a_quiet_point():
    pieces = sarvam.split_wav(_wav(65, quiet_at=27.0))
    lengths = []
    for piece in pieces:
        with wave.open(io.BytesIO(piece)) as f:
            lengths.append(f.getnframes() / f.getframerate())
    assert len(pieces) == 3 and max(lengths) <= 29.0
    assert 27.0 <= lengths[0] <= 27.4
    assert sum(lengths) == pytest.approx(65)
    calls = []

    def handler(request):
        calls.append(1)
        return _heard(f"part{len(calls)}", "en-IN")

    result = sarvam.transcribe(_wav(65), _client(handler))
    assert result["text"] == "part1 part2 part3"


@pytest.mark.parametrize("status,code,category", [
    (403, "invalid_api_key_error", "authentication"),
    (402, "insufficient_quota_error", "quota_exhausted"),
    (429, "rate_limit_exceeded_error", "rate_limited"),
    (503, "model_overloaded", "unavailable"),
    (400, "invalid_request_error", "bad_request"),
])
def test_errors_are_classified_without_leaking(status, code, category):
    client = _client(lambda r: httpx.Response(status, json={
        "error": {"code": code, "message": "secret-sarvam"}}))
    with pytest.raises(sarvam.SarvamError) as caught:
        sarvam.synthesize("hello", "en", client)
    assert caught.value.category == category
    assert "secret-sarvam" not in str(caught.value)
    # only failures that retrying cannot fix rest the service
    assert sarvam.tts_usable() == (category not in
                                   ("authentication", "quota_exhausted"))


def test_timeout():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(sarvam.SarvamError) as caught:
        sarvam.synthesize("hello", "en", _client(handler))
    assert caught.value.category == "timeout"


@pytest.mark.parametrize("status", [402, 403, 429, 500])
def test_stt_falls_back_to_whisper(status):
    def handler(request):
        if request.url.host == "api.sarvam.ai":
            return httpx.Response(status, json={})
        return httpx.Response(200, json={"text": "hello",
                                         "language": "english"})

    assert transcription_service.transcribe(
        _wav(1), _client(handler))["text"] == "hello"


def test_disabled_stt_is_not_called(monkeypatch):
    monkeypatch.setattr(sarvam.settings, "sarvam_stt_enabled", False)
    hosts = []

    def handler(request):
        hosts.append(request.url.host)
        return httpx.Response(200, json={"text": "hi", "language": "english"})

    transcription_service.transcribe(_wav(1), _client(handler))
    assert hosts == ["api.groq.com"]


@pytest.mark.parametrize("lang,code,speaker,text", [
    ("hi", "hi-IN", "simran_hi_assistant", "आपके cart में जोड़ दिया है।"),
    ("en", "en-IN", "simran_en_customer", "Added to your cart."),
    ("hinglish", "hi-IN", "simran_enhi_customer",
     "Aapke cart mein add kar diya hai."),
])
def test_tts_request_and_decoding(lang, code, speaker, text):
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content), url=str(request.url))
        return httpx.Response(200, json={
            "audios": [base64.b64encode(MP3).decode()]})

    assert sarvam.synthesize(text, lang, _client(handler)) == MP3
    assert sent["url"] == "https://api.sarvam.ai/text-to-speech"
    assert (sent["text"], sent["language_code"], sent["speaker"]) == (
        text, code, speaker)
    assert sent["model"] == "bulbul:v4-flash"


@pytest.mark.parametrize("body", [{}, {"audios": []}, {"audios": ["%%%"]}])
def test_unusable_audio_is_an_error(body):
    with pytest.raises(sarvam.SarvamError):
        sarvam.synthesize("hi", "en", _client(
            lambda r: httpx.Response(200, json=body)))


def test_speak_endpoint(client, make_user, auth_headers, monkeypatch):
    url = "/api/v1/agent/speak"
    assert client.post(url, json={"text": "hi"}).status_code == 401
    headers = auth_headers(make_user()["token"])
    assert client.post(url, json={"text": "a" * 2501},
                       headers=headers).status_code == 422
    monkeypatch.setattr(sarvam, "synthesize", lambda text, lang: MP3)
    response = client.post(url, json={"text": "hi", "language": "hi"},
                           headers=headers)
    assert response.content == MP3
    assert response.headers["content-type"] == "audio/mpeg"

    def fail(text, lang):
        raise sarvam.SarvamError("quota_exhausted")

    monkeypatch.setattr(sarvam, "synthesize", fail)
    response = client.post(url, json={"text": "hi"}, headers=headers)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "tts_unavailable"
    assert "quota" not in response.text
