"""Agent chat endpoint: POST /api/v1/agent/chat + provider status."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from ...agent.exceptions import AgentError, ProviderError
from ...agent.orchestrator import AgentOrchestrator
from ...agent.provider import GeminiProvider
from ...agent.schemas import ChatRequest, ChatResponse
from ..deps import get_current_user

logger = logging.getLogger("foodpilot_agent.api")

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])

_orchestrator: AgentOrchestrator | None = None
_provider: GeminiProvider | None = None


def get_provider() -> GeminiProvider:
    global _provider
    if _provider is None:
        _provider = GeminiProvider()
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
    try:
        return orchestrator.chat(
            user=user,
            message=body.message,
            conversation_id=body.conversation_id,
            confirm_order=body.confirm_order,
        )
    except KeyError:
        raise HTTPException(
            status_code=404, detail="Conversation not found"
        )
    except ProviderError as exc:
        # typed provider failures -> safe client-facing errors
        status = 503
        code = "provider_unavailable"
        name = type(exc).__name__
        if name == "RateLimitError":
            status, code = 429, "rate_limited"
        elif name in ("InvalidAPIKeyError", "ModelUnavailableError"):
            status, code = 502, "provider_config_error"
        elif name == "ProviderTimeoutError":
            status, code = 504, "provider_timeout"
        elif name == "ProviderNotConfiguredError":
            status, code = 503, "provider_not_configured"
        logger.warning("agent chat provider error: %s", name)
        raise HTTPException(
            status_code=status,
            detail={"code": code, "message": "The assistant is temporarily unavailable. Please try again."},
        )
    except AgentError:
        logger.exception("agent chat failed")
        raise HTTPException(
            status_code=500,
            detail={"code": "agent_error", "message": "Something went wrong. Please try again."},
        )


@router.get("/status")
def agent_status(provider: GeminiProvider = Depends(get_provider)):
    """Provider diagnostics — status only, never secrets or raw responses."""
    return provider.ping()
