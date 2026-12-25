"""Agent orchestrator: the model/tool loop.

Flow per user message:
1. Load (or create) the user's conversation; append the user turn.
2. Loop (bounded by agent_max_iterations):
   a. Call Gemini with conversation contents + tool declarations.
   b. If the model returns text only -> final answer, done.
   c. For each function_call: gate dangerous tools, validate args,
      execute via tool_registry (real MCP functions, real user context),
      append function_response parts, continue.
3. Persist updated contents; return ChatResponse.

ORDER SAFETY — the critical invariant:
- place_order is NEVER executed on the model's say-so. It runs only when
  the conversation holds a pending preview AND the *user* explicitly
  approved it this turn (structured confirm_order flag or an explicit
  approval phrase in the user's own message).
- confirm_high_value is injected by the orchestrator — the model's value
  for it is always discarded. It is set only after the user has approved
  a preview whose total exceeds the big-order threshold (two-step ack).
- cancel_order likewise requires an explicit user request this turn.
"""

import re
import uuid

from google.genai import types

from ..core.config import settings
from . import conversation as conv_store
from .exceptions import AgentError, ProviderError
from .prompts import SYSTEM_PROMPT
from .provider import GeminiProvider
from .schemas import ChatResponse, PendingConfirmation, ToolCallSummary
from . import tool_registry

# Explicit user approval phrases — the USER's own words, never the model's.
_APPROVAL_RE = re.compile(
    r"^\s*(yes|yeah|yep|confirm|confirmed|place (?:the |my )?order|"
    r"go ahead|ok(?:ay)?|sure|approve[ds]?|do it|proceed|"
    r"high[- ]value confirm(?:ed)?|confirm high[- ]value)\b[\s.!]*$",
    re.I,
)

# cancel requires an explicit request verb in the user's message
_CANCEL_RE = re.compile(
    r"\b(cancel|cancellation)\b", re.I
)

_TOOL_RESULT_PREFIX = "Tool '{name}' {status}: "


def _profile_context(user) -> str:
    """Minimal dietary context for the system prompt.

    Only diet/allergens/city/budget are sent — never name, phone, address
    or other personal data. Defensive: works with detached/shim users.
    """
    try:
        profile = getattr(user, "profile", None)
    except Exception:
        profile = None
    if profile is None:
        return ""
    parts = []
    diet = getattr(profile, "diet", None)
    if diet:
        parts.append(f"diet={diet}")
    city = getattr(profile, "city", None)
    if city:
        parts.append(f"city={city}")
    allergens = getattr(profile, "allergens", None) or []
    if allergens:
        parts.append("allergens=" + ",".join(str(a) for a in allergens))
    budget = getattr(profile, "budget", None)
    if budget is not None:
        parts.append(f"budget=₹{budget}")
    if not parts:
        return ""
    return (
        "\n\nCurrent user profile (already enforced server-side by tools; "
        "use it to personalize, never ask for it again): "
        + "; ".join(parts)
        + "."
    )


def _user_approved(message: str, confirm_flag: bool) -> bool:
    return bool(confirm_flag) or bool(_APPROVAL_RE.match(message or ""))


def _truncate(text: str, limit: int = 2000) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "…"


def _function_response_part(name: str, payload: dict) -> types.Part:
    return types.Part(function_response=types.FunctionResponse(
        name=name,
        response={"result": payload},
    ))


def _model_text_fallback(turn_text: str, tool_summaries: list) -> str:
    if turn_text:
        return turn_text
    if tool_summaries:
        ok = [t.name for t in tool_summaries if t.success]
        if ok:
            return "Done — used: " + ", ".join(ok) + "."
    return "I couldn't complete that request. Please try again."


class AgentOrchestrator:
    """Runs the Gemini tool-calling loop for one user message."""

    def __init__(self, provider: GeminiProvider | None = None):
        self.provider = provider or GeminiProvider()

    # -- public entry point -------------------------------------------------

    def chat(
        self,
        user,
        message: str,
        conversation_id: str | None = None,
        confirm_order: bool = False,
    ) -> ChatResponse:
        conv = conv_store.get_or_create(user.id, conversation_id)
        conv_store.append_user_turn(conv, message)
        conv.contents.append(types.Content(
            role="user",
            parts=[types.Part(text=message)],
        ))

        approved = _user_approved(message, confirm_order)
        wants_cancel = bool(_CANCEL_RE.search(message or ""))

        declarations = [types.Tool(function_declarations=
                                   tool_registry.function_declarations())]
        system_instruction = SYSTEM_PROMPT + _profile_context(user)
        tool_summaries: list[ToolCallSummary] = []
        final_text = ""
        iterations = 0

        while iterations < settings.agent_max_iterations:
            iterations += 1
            turn = self.provider.generate(
                contents=conv.contents,
                tools=declarations,
                system_instruction=system_instruction,
                max_output_tokens=settings.agent_max_output_tokens,
            )

            # record the model turn (includes thought signatures for replay)
            if turn.raw_content is not None:
                conv.contents.append(turn.raw_content)

            if not turn.function_calls:
                final_text = turn.text or ""
                break

            # execute each requested tool call
            for call in turn.function_calls:
                gated = self._gate(call.name, conv, approved, wants_cancel,
                                   call.args)
                if gated is not None:
                    payload = gated
                else:
                    args = self._sanitize_args(call.name, call.args, conv)
                    payload = tool_registry.execute_tool(call.name, args, user)
                tool_summaries.append(ToolCallSummary(
                    name=call.name,
                    success=payload.get("success", False),
                    error_code=(payload.get("error") or {}).get("code"),
                ))
                conv.contents.append(types.Content(
                    role="user",
                    parts=[_function_response_part(call.name, payload)],
                ))
                self._capture_confirmation(conv, call.name, payload)

            # if the model only called gated/blocked tools and produced no
            # text, give it one more pass to phrase the reply — the loop
            # continues naturally since contents now hold tool responses.

        else:
            # iteration cap hit — force a final text-only answer
            try:
                turn = self.provider.generate(
                    contents=conv.contents,
                    system_instruction=(
                        system_instruction
                        + "\nYou have reached the tool-call limit. Answer "
                          "the user now with what you have; do not call tools."
                    ),
                    max_output_tokens=settings.agent_max_output_tokens,
                )
                final_text = turn.text or ""
                if turn.raw_content is not None:
                    conv.contents.append(turn.raw_content)
            except ProviderError:
                final_text = ("I ran into a limit while working on that. "
                              "Please try a simpler request.")

        if not final_text:
            final_text = _model_text_fallback("", tool_summaries)

        conv_store.append_model_turn(conv, final_text,
                                     [t.model_dump() for t in tool_summaries])

        pending = conv.pending_confirmation
        return ChatResponse(
            conversation_id=conv.conversation_id,
            message=_truncate(final_text, 4000),
            tool_calls=tool_summaries,
            requires_confirmation=pending is not None,
            confirmation_id=(pending.confirmation_id if pending else None),
            order_status=self._last_order_status(conv),
        )

    # -- gating --------------------------------------------------------------

    def _gate(self, name: str, conv, approved: bool, wants_cancel: bool,
              args: dict) -> dict | None:
        """Return a synthetic tool payload when a call must be blocked."""
        if name == "place_order":
            if not approved:
                return {"success": False, "error": {
                    "code": "confirmation_required",
                    "message": (
                        "ORDER REQUIRES USER CONFIRMATION: show the user the "
                        "order preview (items, quantities, total) and ask "
                        "them to explicitly approve it. Do NOT call "
                        "place_order again until the user approves."
                    ),
                }}
            pending = conv.pending_confirmation
            requested = (args or {}).get("confirmation_id")
            if pending is None or requested != pending.confirmation_id:
                return {"success": False, "error": {
                    "code": "invalid_confirmation",
                    "message": (
                        "No matching order preview exists for this "
                        "confirmation_id. Call preview_order first."
                    ),
                }}
            # strip any model-supplied confirm_high_value — orchestrator owns it
            return None  # allowed; args sanitized in _sanitize_args
        if name == "cancel_order" and not (wants_cancel or approved):
            return {"success": False, "error": {
                "code": "confirmation_required",
                "message": (
                    "CANCELLATION REQUIRES USER REQUEST: only cancel when "
                    "the user explicitly asked to cancel an order."
                ),
            }}
        return None

    def _sanitize_args(self, name: str, args: dict, conv) -> dict:
        """Remove/override arguments the model must not control."""
        args = dict(args or {})
        args.pop("confirm_high_value", None)  # model value always discarded
        if name == "place_order":
            pending = conv.pending_confirmation
            # The backend — never the model — sets confirm_high_value, and
            # only AFTER the tool itself demanded the second ack
            # (EXTRA_CONFIRMATION_REQUIRED). The user's approval is already
            # bound to the displayed total via the confirmation fingerprint.
            args["confirm_high_value"] = bool(
                pending and pending.extra_confirmation_seen
            )
        return args

    # -- state tracking -------------------------------------------------------

    @staticmethod
    def _capture_confirmation(conv, tool_name: str, payload: dict) -> None:
        """Track preview confirmations and high-value second ack state."""
        if not payload.get("success"):
            return
        data = payload.get("data") or {}
        if tool_name == "preview_order":
            cid = data.get("confirmation_id")
            if cid:
                conv.pending_confirmation = PendingConfirmation(
                    confirmation_id=cid,
                    grand_total=data.get("grand_total"),
                    requires_high_value=bool(
                        data.get("requires_second_confirmation")),
                )
        elif tool_name == "place_order":
            status = data.get("status")
            if status == "EXTRA_CONFIRMATION_REQUIRED":
                # keep pending; the next approved place_order gets the ack
                if conv.pending_confirmation:
                    conv.pending_confirmation.extra_confirmation_seen = True
            elif status not in (None, "EXTRA_CONFIRMATION_REQUIRED"):
                # order placed/cancelled — confirmation consumed
                conv.pending_confirmation = None
        elif tool_name == "cancel_order":
            conv.pending_confirmation = None
        elif tool_name == "add_to_cart" and conv.pending_confirmation:
            # cart changed after preview — the token fingerprint will reject
            # it anyway; clear local state to fail fast with a clear message
            conv.pending_confirmation = None

    @staticmethod
    def _last_order_status(conv) -> str | None:
        for entry in reversed(conv.display_history):
            for tc in entry.get("tool_calls") or []:
                if tc.get("name") == "place_order" and tc.get("success"):
                    return "placed"
        return None
