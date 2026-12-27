"""Agent chat endpoint: POST /api/v1/agent/chat + provider status."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from ...agent import cancellation
from ...agent.exceptions import (
    AgentError,
    AllProvidersFailedError,
    ProviderError,
    QuotaExhaustedError,
)
from ...agent.orchestrator import AgentOrchestrator
from ...agent.providers.provider_manager import ProviderManager
from ...agent.schemas import (
    ChatRequest,
    ChatResponse,
    InterruptRequest,
    SpeakRequest,
)
from ...services import sarvam, transcription_service
from ...core.config import settings
from ..deps import get_current_user

logger = logging.getLogger("foodpilot_agent.api")

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])

_orchestrator: AgentOrchestrator | None = None
_provider: ProviderManager | None = None

_UNAVAILABLE_MESSAGE = ("Your AI assistant is temporarily unavailable. "
                        "Please try again in a little while.")


def get_provider() -> ProviderManager:
    global _provider
    if _provider is None:
        _provider = ProviderManager()
    return _provider


def get_orchestrator() -> AgentOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator(provider=get_provider())
    return _orchestrator


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    request: Request,
    user=Depends(get_current_user),
    orchestrator: AgentOrchestrator = Depends(get_orchestrator),
):
    """Send a natural-language message to the FoodPilot agent.

    Authenticated via Bearer JWT (including eval tokens). The user's
    identity comes from the token — never from the request body.
    """
    extra = {}
    if body.input_mode == "voice":
        extra["input_mode"] = body.input_mode
    if body.confirmation_id:
        extra["confirmation_id"] = body.confirmation_id
    if body.confirmation_step is not None:
        extra["confirmation_step"] = body.confirmation_step
    if body.request_id:
        extra["cancel_event"] = cancellation.event_for(user.id, body.request_id)
    try:
        return orchestrator.chat(
            user=user,
            message=body.message,
            conversation_id=body.conversation_id,
            confirm_order=body.confirm_order,
            **extra,
        )
    except KeyError:
        raise HTTPException(
            status_code=404, detail="Conversation not found"
        )
    except AllProvidersFailedError:
        # raised only when no tool changed anything, so a retry is safe
        raise HTTPException(
            status_code=503,
            detail={"code": "ai_unavailable", "message": _UNAVAILABLE_MESSAGE},
        )
    except ProviderError as exc:
        # typed provider failures -> safe client-facing errors
        status = 503
        code = "provider_unavailable"
        name = type(exc).__name__
        if isinstance(exc, QuotaExhaustedError):
            # daily/project quota — distinct from a per-minute rate limit
            status, code = 429, "quota_exhausted"
        elif name == "RateLimitError":
            status, code = 429, "rate_limited"
        elif name in ("InvalidAPIKeyError", "ModelUnavailableError"):
            status, code = 502, "provider_config_error"
        elif name == "ProviderTimeoutError":
            status, code = 504, "provider_timeout"
        elif name == "ProviderNotConfiguredError":
            status, code = 503, "provider_not_configured"
        logger.warning("agent chat provider error: %s", name)
        message = "The assistant is temporarily unavailable. Please try again."
        if code == "quota_exhausted":
            message = ("The AI assistant has reached its usage quota for "
                       "today. Please try again later.")
        elif code == "rate_limited":
            message = ("The assistant is busy right now. "
                       "Please wait a moment and try again.")
        raise HTTPException(
            status_code=status,
            detail={"code": code, "message": message},
        )
    except AgentError:
        logger.exception("agent chat failed")
        raise HTTPException(
            status_code=500,
            detail={"code": "agent_error", "message": "Something went wrong. Please try again."},
        )
    finally:
        if body.request_id:
            cancellation.finish(user.id, body.request_id)


@router.post("/interrupt", status_code=202)
def interrupt(body: InterruptRequest, user=Depends(get_current_user)):
    """Stop the caller's own in-flight turn from starting further steps."""
    cancellation.event_for(user.id, body.request_id).set()
    return {"accepted": True}


@router.post("/speak", response_class=Response)
def speak(body: SpeakRequest, user=Depends(get_current_user)):
    """Text-to-speech: returns a complete MP3 (not streamed)."""
    try:
        audio = sarvam.synthesize(body.text, body.language)
    except sarvam.SarvamError as exc:
        logger.warning("text-to-speech failed (%s)", exc.category)
        # the client then falls back to the browser's own voice
        raise HTTPException(
            status_code=503,
            detail={"code": "tts_unavailable",
                    "message": "Spoken replies are unavailable right now."},
        )
    return Response(audio, media_type="audio/mpeg",
                    headers={"Cache-Control": "no-store"})


_MAX_AUDIO_BYTES = 5 * 1024 * 1024  # ~2.5 minutes of 16 kHz mono PCM


@router.post("/transcribe")
async def transcribe(request: Request, user=Depends(get_current_user)):
    """Speech-to-text. Body is a raw WAV file."""
    audio = bytearray()
    async for chunk in request.stream():
        audio.extend(chunk)
        if len(audio) > _MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Recording is too long")
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise HTTPException(status_code=415, detail="Expected WAV audio")
    try:
        return await run_in_threadpool(transcription_service.transcribe,
                                       bytes(audio))
    except transcription_service.TranscriptionUnavailableError:
        raise HTTPException(
            status_code=503,
            detail={"code": "stt_unavailable",
                    "message": "Voice recognition is unavailable right now."},
        )


@router.get("/status")
def agent_status(manager: ProviderManager = Depends(get_provider)):
    """Public summary: no models, failures or secrets; no external calls."""
    primary = manager.providers[0]
    return {
        "provider": primary.name,
        "configured": primary.configured,
        "assistant_available": manager.available(),
    }


@router.get("/status/providers")
def provider_diagnostics(
    user=Depends(get_current_user),
    manager: ProviderManager = Depends(get_provider),
):
    """Detailed provider state for users in AI_DIAGNOSTICS_USER_IDS."""
    allowed = {i.strip().lower()
               for i in settings.ai_diagnostics_user_ids.split(",") if i.strip()}
    if str(user.id).lower() not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized")
    return manager.status()
