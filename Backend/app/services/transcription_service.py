"""Speech-to-text: Sarvam first, then Whisper on Groq and Cloudflare Workers AI.

Audio is forwarded to the provider and never stored or logged.
"""

import base64
import logging

import httpx

from app.agent.providers.base import is_set
from app.core.config import settings
from app.services import sarvam

logger = logging.getLogger("foodpilot_agent.stt")
logging.getLogger("httpx").setLevel(logging.WARNING)

# biases spelling toward Roman Hinglish and food vocabulary
_PROMPT = ("Food ordering in English or Hinglish: mujhe paneer pizza chahiye, "
           "cart mein add kar do, order cancel karo, ₹500 ke andar dinner.")
# measured: real speech -0.3 to -0.5, silence and noise below -0.7
_MIN_AVG_LOGPROB = -0.7
_EXPECTED = {"english", "hindi", "en", "hi"}


class TranscriptionUnavailableError(Exception):
    """No speech-to-text provider could handle the request."""


def _groq(audio: bytes, client: httpx.Client, language: str | None) -> dict:
    data = {"model": settings.groq_stt_model, "prompt": _PROMPT,
            "response_format": "verbose_json", "temperature": "0"}
    if language:
        data["language"] = language
    response = client.post(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
        files={"file": ("speech.wav", audio, "audio/wav")}, data=data,
        timeout=settings.ai_provider_timeout_seconds)
    response.raise_for_status()
    return response.json()


def _cloudflare(audio: bytes, client: httpx.Client,
                language: str | None) -> dict:
    body = {"audio": base64.b64encode(audio).decode(),
            "initial_prompt": _PROMPT}
    if language:
        body["language"] = language
    response = client.post(
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.cloudflare_account_id}/ai/run/{settings.cloudflare_stt_model}",
        headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"},
        json=body, timeout=settings.ai_provider_timeout_seconds)
    response.raise_for_status()
    result = response.json()["result"]
    info = result.get("transcription_info") or {}
    return {"text": result.get("text"), "language": info.get("language"),
            "segments": result.get("segments")}


def _is_noise(segments: list | None) -> bool:
    """Whisper invents phrases for noise, but with low confidence.

    (Its `no_speech_prob` stays 0 on the turbo model, so it is not used.)
    """
    return bool(segments) and all(
        (s.get("avg_logprob") or 0) < _MIN_AVG_LOGPROB for s in segments)


def transcribe(audio: bytes, client: httpx.Client | None = None) -> dict:
    """WAV bytes -> {"text", "language"}; text is "" for non-speech."""
    backends = []
    if sarvam.stt_usable():
        # (no `language` argument: it detects and retries by itself)
        backends.append(("Sarvam", lambda a, c, _l: sarvam.transcribe(a, c)))
    if is_set(settings.groq_api_key) and settings.groq_stt_model:
        backends.append(("Groq", _groq))
    if (is_set(settings.cloudflare_account_id)
            and is_set(settings.cloudflare_api_token)
            and settings.cloudflare_stt_model):
        backends.append(("Cloudflare", _cloudflare))

    owned = client is None
    client = client or httpx.Client()
    try:
        for label, call in backends:
            try:
                result = call(audio, client, None)
                # short clips are often mistaken for a third language
                detected = str(result.get("language") or "").lower()
                if label != "Sarvam" and detected and detected not in _EXPECTED:
                    result = call(audio, client, "hi")
                text = (result.get("text") or "").strip()
                if _is_noise(result.get("segments")):
                    text = ""
                return {"text": text[:4000], "language": result.get("language")}
            except (sarvam.SarvamError, httpx.HTTPError, KeyError,
                    ValueError) as exc:
                logger.warning("%s transcription failed (%s)", label,
                               getattr(exc, "category", type(exc).__name__))
        raise TranscriptionUnavailableError()
    finally:
        if owned:
            client.close()
