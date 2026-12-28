"""Agent orchestrator: the model/tool loop.

Flow per user message:
1. Load (or create) the user's conversation; append the user turn.
2. Loop (bounded by agent_max_iterations):
   a. Call the model (with provider fallback) using conversation contents + tool declarations.
   b. If the model returns text only -> final answer, done.
   c. For each function_call: gate dangerous tools, validate args,
      execute via tool_registry (real MCP functions, real user context),
      append function_response parts, continue.
3. Persist updated contents; return ChatResponse.

ORDER SAFETY — the critical invariant:
- place_order is NEVER executed on the model's say-so. It runs only when
  the conversation holds a pending preview AND the *user* explicitly
  approved it this turn (structured confirm_order flag or an explicit
  approval phrase in the user's own message). The backend then runs it
  itself, once, without consulting the model; a place_order call coming
  from the model is always refused.
- only a preview shown to the user before this message can be approved.
- confirm_high_value is injected by the orchestrator — the model's value
  for it is always discarded. It is set only after the user has approved
  a preview whose total exceeds the big-order threshold (two-step ack).
- cancel_order never runs on the model's call either. The call records which
  order is meant and asks the user; the backend cancels it only when the next
  message says yes.
"""

import json
import re
import uuid

from google.genai import types

from ..core.config import settings
from ..services import eta_service, order_service
from . import approval
from . import conversation as conv_store
from . import language as languages
from . import request_guard
from . import result_summaries
from .exceptions import AgentError, ProviderError
from .prompts import SYSTEM_PROMPT
from .providers.provider_manager import ProviderManager
from .schemas import (
    ChatResponse,
    PendingCancellation,
    PendingConfirmation,
    ToolCallSummary,
)
from . import tool_registry

_REPLIES = {
    "placed": {
        "en": "Your order is placed. Total ₹{total}, Cash on Delivery. Order {order}.",
        "hi": "आपका ऑर्डर हो गया है। कुल ₹{total}, कैश ऑन डिलीवरी। ऑर्डर {order}।",
        "hinglish": "Aapka order place ho gaya hai. Total ₹{total}, Cash on Delivery. Order {order}.",
    },
    "second": {
        "en": "This order is ₹{total}, which is above ₹2000. Please confirm once more to place it.",
        "hi": "यह ऑर्डर ₹{total} का है, जो ₹2000 से ज़्यादा है। ऑर्डर करने के लिए एक बार और कन्फर्म करें।",
        "hinglish": "Yeh order ₹{total} ka hai, jo ₹2000 se zyada hai. Place karne ke liye ek baar aur confirm karein.",
    },
    "stale": {
        "en": "Nothing was ordered yet. Please check the latest summary (₹{total}) and confirm it.",
        "hi": "अभी कुछ ऑर्डर नहीं हुआ है। नया सारांश (₹{total}) देखकर कन्फर्म करें।",
        "hinglish": "Abhi kuch order nahi hua hai. Latest summary (₹{total}) check karke confirm karein.",
    },
    "failed": {
        "en": "The order was not placed: {reason} Ask me to review your order again.",
        "hi": "ऑर्डर नहीं हुआ: {reason} ऑर्डर दोबारा दिखाने के लिए कहें।",
        "hinglish": "Order place nahi hua: {reason} Order dobara review karne ko bolein.",
    },
    "unknown_outcome": {
        "en": "Something went wrong while placing the order. Please check My Orders before trying again.",
        "hi": "ऑर्डर करते समय गड़बड़ हुई। दोबारा कोशिश से पहले My Orders देखें।",
        "hinglish": "Order place karte waqt problem hui. Dobara try karne se pehle My Orders check karein.",
    },
    "unconfirmed": {
        "en": "Nothing has been ordered yet. To place this ₹{total} order, say “confirm order” or press Confirm order.",
        "hi": "अभी कुछ ऑर्डर नहीं हुआ है। ₹{total} का ऑर्डर करने के लिए “ऑर्डर कर दो” कहें या Confirm order दबाएँ।",
        "hinglish": "Abhi kuch order nahi hua hai. ₹{total} ka order karne ke liye “order kar do” bolein ya Confirm order dabayein.",
    },
    "not_ordered": {
        "en": "Nothing has been ordered. Ask me to review your order first.",
        "hi": "कोई ऑर्डर नहीं हुआ है। पहले ऑर्डर दिखाने के लिए कहें।",
        "hinglish": "Koi order nahi hua hai. Pehle order review karne ko bolein.",
    },
    "nothing_pending": {
        "en": "There is no order waiting for confirmation. Check My Orders, or ask me to review your cart.",
        "hi": "कन्फर्म करने के लिए कोई ऑर्डर बाकी नहीं है। My Orders देखें, या कार्ट दिखाने के लिए कहें।",
        "hinglish": "Confirm karne ke liye koi order pending nahi hai. My Orders check karein, ya cart review karne ko bolein.",
    },
    "which_dish": {
        "en": "Which dish do you mean, and from which restaurant?",
        "hi": "आप किस डिश की बात कर रहे हैं, और किस रेस्तरां से?",
        "hinglish": "Aap kis dish ki baat kar rahe hain, aur kis restaurant se?",
    },
    "cancel_ask": {
        "en": "Cancel order {order} (₹{total})? Say “yes, cancel it” or “no, keep it”.",
        "hi": "ऑर्डर {order} (₹{total}) रद्द करना है? “हाँ, कैंसिल कर दो” या “नहीं, रहने दो” कहें।",
        "hinglish": "Order {order} (₹{total}) cancel karna hai? “Haan, cancel kar do” ya “nahi, rehne do” bolein.",
    },
    "cancelled": {
        "en": "Order {order} is cancelled.",
        "hi": "ऑर्डर {order} रद्द हो गया है।",
        "hinglish": "Order {order} cancel ho gaya hai.",
    },
    "cancel_kept": {
        "en": "Okay, order {order} is not cancelled.",
        "hi": "ठीक है, ऑर्डर {order} रद्द नहीं किया गया है।",
        "hinglish": "Theek hai, order {order} cancel nahi kiya hai.",
    },
    "cancel_failed": {
        "en": "The order was not cancelled: {reason}",
        "hi": "ऑर्डर रद्द नहीं हुआ: {reason}",
        "hinglish": "Order cancel nahi hua: {reason}",
    },
    "busy": {
        "en": "I'm still working on your previous message.",
        "hi": "मैं अभी आपके पिछले संदेश पर काम कर रहा हूँ।",
        "hinglish": "Main abhi aapke pichhle message par kaam kar raha hoon.",
    },
}


def _reply(language: str, key: str, **values) -> str:
    return _REPLIES[key].get(language, _REPLIES[key]["en"]).format(**values)


def _money(value) -> str:
    return f"{float(value or 0):.2f}".removesuffix(".00")


def _step(pending) -> int:
    return 2 if pending.extra_confirmation_seen else 1


# "suggest / show me something" is not a request to put it in the cart
_BROWSE_RE = re.compile(
    r"\b(recommend|suggest|show|dikha\w*|batao|bataiye|sujha\w*)|सुझा|दिखा|बता",
    re.IGNORECASE)
_WANTS_ITEM_RE = re.compile(
    r"\b(add|order|cart|buy|get me|want|chahiye|daal\w*|dal ?do|jod\w*|manga\w*|de ?do)\b"
    r"|डाल|जोड़|ऑर्डर|आर्डर|कार्ट|मंगा|चाहिए|दे दो",
    re.IGNORECASE)


def _only_browsing(message: str) -> bool:
    message = message or ""
    return bool(_BROWSE_RE.search(message)
                and not _WANTS_ITEM_RE.search(message))


# "review my order" is about the cart, unless it asks after an order already sent
_REVIEW_RE = re.compile(r"\b(review|preview|check ?out)\b|रिव्यू", re.IGNORECASE)
_TRACKING_RE = re.compile(
    r"\b(track\w*|status|where|kaha+n|deliver\w*|past|history|previous|pichh?l\w*"
    r"|last|latest|placed)\b|ट्रैक|कहाँ|कहां|पिछल",
    re.IGNORECASE)


def _reviewing_cart(message: str) -> bool:
    message = message or ""
    return bool(_REVIEW_RE.search(message)
                and not _TRACKING_RE.search(message))


_TOOL_RESULT_PREFIX = "Tool '{name}' {status}: "

# tools that change data: an identical successful call runs once per message
_MUTATING_TOOLS = tool_registry.MUTATING_TOOLS
# a successful one of these makes an order preview out of date
_CART_CHANGES = {"add_to_cart", "update_cart_item", "clear_cart",
                 "repeat_order"}
# lookups whose result cannot change while one message is being answered
_DISCOVERY_TOOLS = {"search_restaurants", "get_menu"}


def _interrupted_message(tool_summaries: list) -> str:
    """System notice for when every provider fails after tools already ran."""
    done = [t.name for t in tool_summaries if t.success]
    if _MUTATING_TOOLS.intersection(done):
        return ("I couldn't finish my reply, but part of your request was "
                "already carried out. Please check your cart and My Orders "
                "before asking again.")
    return ("I couldn't finish my reply. Anything I found is shown here — "
            "please try again in a little while.")


def _interrupted_by_user_message(tool_summaries: list) -> str:
    done = [t.name for t in tool_summaries if t.success]
    if _MUTATING_TOOLS.intersection(done):
        return ("Stopped. Part of your earlier request was already carried "
                "out, so please check your cart and My Orders.")
    return "Stopped."


def _dialogue(conv) -> tuple[list[str], str]:
    """What the user has typed, and the last reply they were shown."""
    said, reply = [], ""
    for content in conv.contents:
        text = " ".join(p.text for p in content.parts or [] if getattr(p, "text", None))
        if not text:
            continue
        if content.role == "user":
            said.append(text)
        else:
            reply = text
    return said, reply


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
    locality = getattr(profile, "locality", None)
    location = locality or city
    if location:
        parts.append(f"location={location}")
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


def _user_approved(message: str, confirm_flag: bool,
                   input_mode: str = "text") -> bool:
    return bool(confirm_flag) or approval.classify(message, input_mode) is not None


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

    def __init__(self, provider=None):
        self.provider = provider or ProviderManager()

    # -- public entry point -------------------------------------------------

    def chat(
        self,
        user,
        message: str,
        conversation_id: str | None = None,
        confirm_order: bool = False,
        input_mode: str = "text",
        cancel_event=None,
        confirmation_id: str | None = None,
        confirmation_step: int | None = None,
    ) -> ChatResponse:
        conv = conv_store.get_or_create(user.id, conversation_id)
        kind = approval.classify(message, input_mode)
        # one turn at a time per conversation: a duplicate approval must not
        # run alongside the first one, or queue up as a second approval
        if not conv.lock.acquire(blocking=not (confirm_order or kind)):
            return self._response(conv, _reply(conv.language, "busy"))
        try:
            return self._turn(
                conv, user, message, kind, confirm_order, cancel_event,
                confirmation_id, confirmation_step)
        finally:
            conv.lock.release()

    def _turn(self, conv, user, message, kind, confirm_order, cancel_event,
              confirmation_id, confirmation_step) -> ChatResponse:
        conv_store.append_user_turn(conv, message)
        turn_start = len(conv.contents)
        conv.contents.append(types.Content(
            role="user",
            parts=[types.Part(text=message)],
        ))

        def interrupted() -> bool:
            return cancel_event is not None and cancel_event.is_set()

        # the button sends a fixed English sentence: keep the user's language
        if not confirm_order:
            conv.language = languages.detect(message, conv.language)
        pending = conv.pending_confirmation
        asked_just_now = bool(pending and pending.awaiting_reply)
        if pending:
            pending.awaiting_reply = False
        # only the message right after the question can answer it
        cancelling, conv.pending_cancellation = conv.pending_cancellation, None
        if cancelling and not confirm_order:
            answer = approval.classify_cancel(message, input_mode)
            if answer == "yes":
                return self._cancel(conv, user, cancelling, interrupted())
            if answer == "no":
                return self._fixed_reply(conv, _reply(
                    conv.language, "cancel_kept",
                    order=cancelling.order_id[:8]))
            if approval.is_vague(message):
                conv.pending_cancellation = cancelling
                return self._cancel_question(conv, cancelling)
        approves_order = (confirm_order or kind == "explicit"
                          or (kind == "bare" and asked_just_now))
        if approves_order and (pending or (confirm_order and confirmation_id)):
            return self._approve(conv, user, confirmation_id,
                                 confirmation_step, interrupted())
        approved = confirm_order or kind is not None
        vague = approval.is_vague(message)
        if not pending and request_guard.refers_to_nothing(
                message, has_history=turn_start > 0):
            return self._fixed_reply(conv, _reply(conv.language, "which_dish"))
        # answered without the model: left to itself it claims success here,
        # or rebuilds the cart that was just ordered
        if pending and vague and asked_just_now:
            pending.awaiting_reply = True
            return self._fixed_reply(conv, _reply(
                conv.language, "unconfirmed",
                total=_money(pending.grand_total)))
        if pending is None and conv.order_just_placed and (approved or vague):
            return self._fixed_reply(
                conv, _reply(conv.language, "nothing_pending"))
        conv.order_just_placed = False
        browsing = _only_browsing(message)
        reviewing = _reviewing_cart(message)

        declarations = [types.Tool(function_declarations=
                                   tool_registry.function_declarations())]
        system_instruction = (SYSTEM_PROMPT + _profile_context(user)
                              + languages.instruction(conv.language))
        tool_summaries: list[ToolCallSummary] = []
        result_records: list[tuple[str, dict]] = []
        final_text = ""
        iterations = 0
        executed: set[tuple[str, str]] = set()  # successful mutations
        searched: set[tuple[str, str]] = set()  # successful discovery calls

        while iterations < settings.agent_max_iterations:
            if interrupted():
                break
            iterations += 1
            try:
                turn = self.provider.generate(
                    contents=conv.contents,
                    tools=declarations,
                    system_instruction=system_instruction,
                    max_output_tokens=settings.agent_max_output_tokens,
                )
            except ProviderError:
                if not any(t.success for t in tool_summaries):
                    # nothing happened: drop the turn so a retry is clean
                    del conv.contents[turn_start:]
                    conv.display_history.pop()
                    raise
                # tools already ran: report that instead of an error
                final_text = _interrupted_message(tool_summaries)
                conv.contents.append(types.Content(
                    role="model", parts=[types.Part(text=final_text)]))
                break

            # record the model turn (includes thought signatures for replay)
            if turn.raw_content is not None:
                conv.contents.append(turn.raw_content)

            if not turn.function_calls:
                final_text = turn.text or ""
                break

            # execute each requested tool call
            for call in turn.function_calls:
                if interrupted():
                    # not run; every call still needs a result in history
                    conv.contents.append(types.Content(
                        role="user",
                        parts=[_function_response_part(call.name, {
                            "success": False, "error": {
                                "code": "interrupted",
                                "message": "Not run: the user interrupted.",
                            }})],
                    ))
                    continue
                gated = self._gate(call.name, conv, approved, browsing,
                                   reviewing)
                if gated is None and call.name == "add_to_cart":
                    mismatch = request_guard.check_add(
                        message, dict(call.args or {}), user)
                    if mismatch:
                        gated = {"success": False, "error": {
                            "code": "not_what_was_asked",
                            "message": mismatch + (
                                " Do not add a substitute. Tell the user what "
                                "is not available and ask what they would like."),
                        }}
                if gated is not None:
                    payload = gated
                elif call.name == "cancel_order":
                    payload = self._request_cancel(conv, call.args, user)
                else:
                    args = self._sanitize_args(call.name, call.args, conv)
                    args = tool_registry.coerce_arguments(call.name, args)
                    note = None
                    if call.name == "search_restaurants":
                        args, note = tool_registry.delivery_city_args(
                            args, user, *_dialogue(conv))
                    key = (call.name,
                           json.dumps(args, sort_keys=True, default=str))
                    if key in executed:
                        payload = {"success": False, "error": {
                            "code": "already_executed",
                            "message": ("This action already succeeded for "
                                        "this message. Do not repeat it."),
                        }}
                    elif key in searched:
                        payload = {"success": True, "note": (
                            "Same search as before, with the same result. Do "
                            "not search again: answer the user now.")}
                    else:
                        payload = tool_registry.execute_tool(call.name, args,
                                                             user)
                        if note:
                            payload = {**payload, "note": note}
                        if (call.name in _MUTATING_TOOLS
                                and payload.get("success")):
                            executed.add(key)
                        if (call.name in _DISCOVERY_TOOLS
                                and payload.get("success")):
                            searched.add(key)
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
                result_records.append((call.name, payload))

            if conv.pending_cancellation:
                # the app words this question, so it cannot claim success
                final_text = _reply(
                    conv.language, "cancel_ask",
                    order=conv.pending_cancellation.order_id[:8],
                    total=_money(conv.pending_cancellation.order.total_amount))
                conv.contents.append(types.Content(
                    role="model", parts=[types.Part(text=final_text)]))
                break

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

        if not final_text and interrupted():
            final_text = _interrupted_by_user_message(tool_summaries)
            conv.contents.append(types.Content(
                role="model", parts=[types.Part(text=final_text)]))
        if not final_text:
            final_text = _model_text_fallback("", tool_summaries)

        # place_order from the model is always refused, whatever it then says
        if any(t.name == "place_order" and not t.success
               for t in tool_summaries):
            pending = conv.pending_confirmation
            if pending:
                pending.awaiting_reply = True
                final_text = _reply(conv.language, "unconfirmed",
                                    total=_money(pending.grand_total))
            else:
                final_text = _reply(conv.language, "not_ordered")
            conv.contents.append(types.Content(
                role="model", parts=[types.Part(text=final_text)]))

        conv_store.append_model_turn(conv, final_text,
                                     [t.model_dump() for t in tool_summaries])
        return self._response(
            conv, final_text, tool_summaries,
            results=result_summaries.summarize(
                result_records, *eta_service.profile_coordinates(user)),
            order=result_summaries.order_summary(result_records),
            cart=result_summaries.cart_summary(result_records),
            orders=result_summaries.order_history(result_records),
            cancel_confirmation=(conv.pending_cancellation.order
                                 if conv.pending_cancellation else None),
            interrupted=interrupted(),
        )

    @staticmethod
    def _response(conv, text: str, tool_summaries=(), **extra) -> ChatResponse:
        pending = conv.pending_confirmation
        return ChatResponse(
            conversation_id=conv.conversation_id,
            message=_truncate(text, 4000),
            tool_calls=list(tool_summaries),
            requires_confirmation=pending is not None,
            confirmation_id=(pending.confirmation_id if pending else None),
            confirmation_step=_step(pending) if pending else None,
            order_preview=pending.preview if pending else None,
            language=conv.language,
            **extra,
        )

    def _fixed_reply(self, conv, text: str) -> ChatResponse:
        conv.contents.append(types.Content(
            role="model", parts=[types.Part(text=text)]))
        conv_store.append_model_turn(conv, text, [])
        return self._response(conv, text)

    # -- approved checkout ----------------------------------------------------

    def _approve(self, conv, user, confirmation_id, confirmation_step,
                 interrupted: bool) -> ChatResponse:
        """Act on the user's approval of the pending preview: one
        place_order call, no model involved."""
        pending = conv.pending_confirmation
        summaries: list[ToolCallSummary] = []
        order_status = None
        order = None

        if interrupted:
            text = _interrupted_by_user_message([])
        elif pending is None:
            text = _reply(conv.language, "nothing_pending")
        elif (confirmation_id not in (None, pending.confirmation_id)
              or confirmation_step not in (None, _step(pending))):
            pending.awaiting_reply = True
            text = _reply(conv.language, "stale",
                          total=_money(pending.grand_total))
        else:
            args = self._sanitize_args(
                "place_order",
                {"confirmation_id": pending.confirmation_id}, conv)
            payload = tool_registry.execute_tool("place_order", args, user)
            error = payload.get("error") or {}
            summaries.append(ToolCallSummary(
                name="place_order",
                success=payload.get("success", False),
                error_code=error.get("code"),
            ))
            data = payload.get("data") or {}
            if not payload.get("success"):
                conv.pending_confirmation = None
                if error.get("code") == "internal_error":
                    text = _reply(conv.language, "unknown_outcome")
                else:
                    text = _reply(conv.language, "failed",
                                  reason=error.get("message", ""))
            elif data.get("status") == "EXTRA_CONFIRMATION_REQUIRED":
                pending.extra_confirmation_seen = True
                pending.awaiting_reply = True
                text = _reply(conv.language, "second",
                              total=_money(data.get("grand_total")))
            else:
                conv.pending_confirmation = None
                conv.order_just_placed = True
                order_status = "placed"
                order = result_summaries.order_summary(
                    [("place_order", payload)])
                text = _reply(conv.language, "placed",
                              total=_money(data.get("total_amount")),
                              order=str(data.get("id", ""))[:8])

        conv.contents.append(types.Content(
            role="model", parts=[types.Part(text=text)]))
        conv_store.append_model_turn(conv, text,
                                     [t.model_dump() for t in summaries])
        return self._response(conv, text, summaries,
                              order_status=order_status, order=order)

    # -- cancellation ----------------------------------------------------------

    def _request_cancel(self, conv, args, user) -> dict:
        """The model's cancel_order call: find the order and ask the user.
        Nothing is cancelled here."""
        order_id = (args or {}).get("order_id")
        found = tool_registry.execute_tool(
            "track_order", {"order_id": order_id} if order_id else {}, user)
        if not found.get("success"):
            return found
        data = found.get("data") or {}
        data = data.get("order", data)
        order = result_summaries.one_order(data) if data else None
        if order is None:
            return {"success": False, "error": {
                "code": "not_found", "message": "No orders found"}}
        if order.status not in order_service.CANCELLABLE_STATUSES:
            return {"success": False, "error": {
                "code": "conflict",
                "message": ("Order cannot be cancelled in status "
                            f"'{order.status}'"),
            }}
        conv.pending_cancellation = PendingCancellation(order.id, order)
        conv.pending_confirmation = None
        return {"success": False, "error": {
            "code": "confirmation_required",
            "message": "The user is being asked to confirm. Nothing is "
                       "cancelled yet.",
        }}

    def _cancel_question(self, conv, pending) -> ChatResponse:
        text = _reply(conv.language, "cancel_ask",
                      order=pending.order_id[:8],
                      total=_money(pending.order.total_amount))
        conv.contents.append(types.Content(
            role="model", parts=[types.Part(text=text)]))
        conv_store.append_model_turn(conv, text, [])
        return self._response(conv, text, cancel_confirmation=pending.order)

    def _cancel(self, conv, user, pending, interrupted: bool) -> ChatResponse:
        """The user said yes: one cancel_order call, no model involved."""
        summaries: list[ToolCallSummary] = []
        extra = {}
        if interrupted:
            text = _interrupted_by_user_message([])
        else:
            payload = tool_registry.execute_tool(
                "cancel_order", {"order_id": pending.order_id}, user)
            error = payload.get("error") or {}
            summaries.append(ToolCallSummary(
                name="cancel_order",
                success=payload.get("success", False),
                error_code=error.get("code"),
            ))
            if payload.get("success"):
                conv.pending_confirmation = None
                extra = {"order_status": "cancelled",
                         "order": result_summaries.order_summary(
                             [("cancel_order", payload)])}
                text = _reply(conv.language, "cancelled",
                              order=pending.order_id[:8])
            else:
                text = _reply(conv.language, "cancel_failed",
                              reason=error.get("message", ""))
        conv.contents.append(types.Content(
            role="model", parts=[types.Part(text=text)]))
        conv_store.append_model_turn(conv, text,
                                     [t.model_dump() for t in summaries])
        return self._response(conv, text, summaries, **extra)

    # -- gating --------------------------------------------------------------

    def _gate(self, name: str, conv, approved: bool, browsing: bool,
              reviewing: bool) -> dict | None:
        """Return a synthetic tool payload when a call must be blocked."""
        if name == "place_order":
            # approved checkouts run in _approve, before the model; any
            # place_order arriving here has no approved preview behind it
            if approved:
                return {"success": False, "error": {
                    "code": "invalid_confirmation",
                    "message": (
                        "There was no order preview for the user to approve. "
                        "Call preview_order, show the total and ask them to "
                        "confirm."
                    ),
                }}
            return {"success": False, "error": {
                "code": "confirmation_required",
                "message": (
                    "ORDER REQUIRES USER CONFIRMATION: show the user the "
                    "order preview (items, quantities, total) and ask them "
                    "to confirm it (for example 'confirm order'). Do NOT "
                    "call place_order; the app places the order itself."
                ),
            }}
        if name == "add_to_cart" and browsing:
            return {"success": False, "error": {
                "code": "add_not_requested",
                "message": (
                    "The user only asked to see suggestions. Do not add "
                    "anything: list the options and ask which one to add."
                ),
            }}
        if name == "track_order" and reviewing:
            return {"success": False, "error": {
                "code": "review_means_cart",
                "message": (
                    "The user wants to review what is in the cart now, not an "
                    "earlier order. Call preview_order."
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
                    preview=result_summaries.preview_summary(data),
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
        elif tool_name in _CART_CHANGES and conv.pending_confirmation:
            # cart changed after preview — the token fingerprint will reject
            # it anyway; clear local state to fail fast with a clear message
            conv.pending_confirmation = None
