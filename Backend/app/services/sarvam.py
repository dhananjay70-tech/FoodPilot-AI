"""Sarvam AI REST calls: speech-to-text (saaras) and text-to-speech (bulbul).

Both are single request/response APIs — nothing here streams. The key stays on
the server, and upstream bodies are never logged or returned to clients.
"""

import base64
import io
import logging
import time
import wave
from array import array

import httpx

from app.agent.providers.base import is_set
from app.core.config import settings

logger = logging.getLogger("foodpilot_agent.sarvam")

_BASE_URL = "https://api.sarvam.ai"
_MAX_STT_SECONDS = 29.0      # the REST API accepts at most 30 s
_SPLIT_SEARCH_SECONDS = 4.0  # look this far back for a quiet place to cut
MAX_TTS_CHARS = 2500

_resting_until = 0.0  # set after a key or credit failure


class SarvamError(Exception):
    """A Sarvam call failed. `category` is safe to log."""

    def __init__(self, category: str):
        super().__init__(f"Sarvam request failed: {category}")
        self.category = category


def _usable(enabled: bool, model: str) -> bool:
    return (enabled and is_set(settings.sarvam_api_key) and bool(model)
            and time.monotonic() >= _resting_until)


def stt_usable() -> bool:
    return _usable(settings.sarvam_stt_enabled, settings.sarvam_stt_model)


def tts_usable() -> bool:
    return _usable(settings.sarvam_tts_enabled, settings.sarvam_tts_model)


def reset_cooldown() -> None:
    global _resting_until
    _resting_until = 0.0


def _category(response: httpx.Response) -> str:
    try:
        code = str(response.json()["error"]["code"])
    except (ValueError, KeyError, TypeError):
        code = ""
    status = response.status_code
    if status in (401, 403) or code == "invalid_api_key_error":
        return "authentication"
    if status == 402 or code in ("insufficient_quota_error",
                                 "seat_budget_exhausted_error"):
        return "quota_exhausted"
    if status == 429:
        return "rate_limited"
    return "unavailable" if status >= 500 else "bad_request"


def _post(client: httpx.Client, path: str, **kwargs) -> dict:
    global _resting_until
    try:
        response = client.post(
            _BASE_URL + path,
            headers={"api-subscription-key": settings.sarvam_api_key.strip()},
            timeout=settings.ai_provider_timeout_seconds, **kwargs)
    except httpx.TimeoutException:
        raise SarvamError("timeout") from None
    except httpx.HTTPError:
        raise SarvamError("unavailable") from None
    if response.status_code >= 400:
        category = _category(response)
        if category in ("authentication", "quota_exhausted"):
            # retrying cannot help; do not call again for a while
            _resting_until = (time.monotonic()
                              + settings.ai_provider_cooldown_seconds)
        raise SarvamError(category)
    try:
        return response.json()
    except ValueError:
        raise SarvamError("unavailable") from None


def split_wav(audio: bytes) -> list[bytes]:
    """Cut 16-bit PCM WAV into pieces under the limit, at the quietest points."""
    try:
        with wave.open(io.BytesIO(audio)) as source:
            params = source.getparams()
            frames = source.readframes(params.nframes)
    except (wave.Error, EOFError):
        return [audio]  # not plain PCM: let the API judge it
    rate, width = params.framerate, params.sampwidth * params.nchannels
    limit = int(_MAX_STT_SECONDS * rate)
    total = len(frames) // width
    if total <= limit or params.sampwidth != 2:
        return [audio]

    window = rate // 10
    pieces, start = [], 0
    while start < total:
        end = total
        if total - start > limit:
            earliest = start + limit - int(_SPLIT_SEARCH_SECONDS * rate)
            end = min(
                range(earliest, start + limit - window + 1, window),
                key=lambda i: sum(map(abs, array(
                    "h", frames[i * width:(i + window) * width]))),
            ) + window // 2
        out = io.BytesIO()
        with wave.open(out, "wb") as piece:
            piece.setnchannels(params.nchannels)
            piece.setsampwidth(params.sampwidth)
            piece.setframerate(rate)
            piece.writeframes(frames[start * width:end * width])
        pieces.append(out.getvalue())
        start = end
    return pieces


def transcribe(audio: bytes, client: httpx.Client) -> dict:
    """WAV -> {"text", "language"}.

    `codemix` keeps English words in Latin script and Hindi in Devanagari, so
    the spoken mix survives. It returns "" for silence and noise.
    """
    def call(piece: bytes, language: str) -> dict:
        return _post(client, "/speech-to-text",
                     files={"file": ("speech.wav", piece, "audio/wav")},
                     data={"model": settings.sarvam_stt_model,
                           "mode": "codemix", "language_code": language})

    texts, detected = [], None
    for piece in split_wav(audio):
        result = call(piece, "unknown")
        language = result.get("language_code")
        # short clips are sometimes taken for another Indian language
        if language and language not in ("hi-IN", "en-IN"):
            result = call(piece, "hi-IN")
            language = result.get("language_code")
        texts.append((result.get("transcript") or "").strip())
        detected = detected or language
    return {"text": " ".join(t for t in texts if t), "language": detected}


def _voice(language: str) -> tuple[str, str]:
    """(language_code, speaker). Roman Hinglish is read as written."""
    if language == "en":
        return "en-IN", settings.sarvam_tts_speaker_en
    if language == "hi":
        return "hi-IN", settings.sarvam_tts_speaker_hi
    return "hi-IN", settings.sarvam_tts_speaker_hinglish


def synthesize(text: str, language: str,
               client: httpx.Client | None = None) -> bytes:
    """Text -> MP3 bytes. The text is sent unchanged: no translation."""
    if not tts_usable():
        raise SarvamError("not_available")
    code, speaker = _voice(language)
    owned = client is None
    client = client or httpx.Client()
    try:
        data = _post(client, "/text-to-speech", json={
            "text": text[:MAX_TTS_CHARS], "language_code": code,
            "model": settings.sarvam_tts_model, "speaker": speaker,
            "output_audio_codec": "mp3", "speech_sample_rate": 24000,
            "enable_preprocessing": True,
        })
        audio = b"".join(base64.b64decode(a, validate=True)
                         for a in data["audios"])
    except (KeyError, TypeError, ValueError):
        raise SarvamError("unavailable") from None
    finally:
        if owned:
            client.close()
    if not audio:
        raise SarvamError("unavailable")
    return audio
