"""Shared adapter for OpenAI-style chat-completions APIs.

Converts the agent's history (google-genai Content turns) and tool
declarations to the OpenAI wire format, and converts replies back into a
`ModelTurn` so the orchestrator needs no provider-specific logic.
"""

import json
import logging
import re
import uuid

import httpx
from google.genai import types

from ..exceptions import (
    EmptyModelResponseError,
    InvalidAPIKeyError,
    ModelUnavailableError,
    PermissionDeniedError,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRequestError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuotaExhaustedError,
    RateLimitError,
)
from .. import tool_registry
from .base import FunctionCall, ModelTurn, is_set

# httpx logs full request URLs at INFO (Cloudflare's contains the account id)
logging.getLogger("httpx").setLevel(logging.WARNING)

# Gemini requires a thought signature on replayed function calls; this is the
# documented placeholder for calls that another model produced.
_FOREIGN_SIGNATURE = b"skip_thought_signature_validator"

_DAILY_MARKERS = ("per day", "per_day", "per-day", "perday", "daily",
                  "(rpd)", "(tpd)")

# a tool call written out as prose instead of a structured tool_calls entry
_TEXT_TOOL_CALL_RE = re.compile(
    r"<function[=\s/>]|<tool_call>|<\|python_tag\|>|"
    r"^\s*(?:```(?:json)?\s*)?\{\s*\"(?:type\"\s*:\s*\"function|name\"\s*:)",
)
_THINK_RE = re.compile(r"<think>.*?</think>", re.S)


# -- history and tool conversion -------------------------------------------

def to_openai_messages(contents: list, system_instruction: str | None) -> list[dict]:
    """Content turns -> OpenAI messages, keeping call/result pairs intact.

    The API rejects a tool result without its call and a call without a
    result, so orphans (possible after history trimming) are repaired.
    """
    messages: list[dict] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    unanswered: list[tuple[str, str]] = []  # (call_id, tool name)
    counter = 0

    def close_unanswered() -> None:
        for call_id, _name in unanswered:
            messages.append({
                "role": "tool", "tool_call_id": call_id,
                "content": json.dumps({"success": False,
                                       "error": "No result was recorded."}),
            })
        unanswered.clear()

    for content in contents:
        parts = [p for p in (getattr(content, "parts", None) or [])
                 if not getattr(p, "thought", False)]
        text = "".join(p.text for p in parts if getattr(p, "text", None))
        calls = [p.function_call for p in parts
                 if getattr(p, "function_call", None)]
        responses = [p.function_response for p in parts
                     if getattr(p, "function_response", None)]

        if content.role == "model":
            close_unanswered()
            if not text and not calls:
                continue
            message = {"role": "assistant", "content": text}
            if calls:
                wire = []
                for fc in calls:
                    counter += 1
                    call_id = fc.id or f"call_{counter}"
                    unanswered.append((call_id, fc.name))
                    wire.append({
                        "id": call_id, "type": "function",
                        "function": {"name": fc.name,
                                     "arguments": json.dumps(dict(fc.args or {}))},
                    })
                message["tool_calls"] = wire
            messages.append(message)
            continue

        for fr in responses:
            match = next((c for c in unanswered if c[1] == fr.name), None)
            if match is None:
                continue  # its call was trimmed away
            unanswered.remove(match)
            body = (fr.response or {}).get("result", fr.response)
            messages.append({"role": "tool", "tool_call_id": match[0],
                             "content": json.dumps(body, default=str)})
        if text:
            close_unanswered()
            messages.append({"role": "user", "content": text})

    close_unanswered()
    return messages


def to_openai_tools(tools: list | None) -> list[dict]:
    """google-genai Tools -> OpenAI tools, using the exact MCP JSON schemas."""
    if not tools:
        return []
    schemas = tool_registry.tool_schemas()
    result = []
    for tool in tools:
        for decl in tool.function_declarations or []:
            schema = schemas.get(decl.name) or {}
            result.append({"type": "function", "function": {
                "name": decl.name,
                "description": decl.description or decl.name,
                "parameters": {
                    "type": "object",
                    "properties": schema.get("properties") or {},
                    "required": schema.get("required") or [],
                    **({"$defs": schema["$defs"]} if "$defs" in schema else {}),
                },
            }})
    return result


# -- provider --------------------------------------------------------------

class OpenAICompatibleProvider:
    name = ""
    label = ""

    def __init__(self, api_key: str | None, model: str | None,
                 timeout: float = 25.0, client: httpx.Client | None = None):
        self.api_key = (api_key or "").strip()
        self.model = (model or "").strip()
        self.timeout = timeout
        self._client = client

    @property
    def configured(self) -> bool:
        return is_set(self.api_key) and is_set(self.model)

    @property
    def url(self) -> str:
        raise NotImplementedError

    def _payload_extras(self, has_tools: bool) -> dict:
        return {}

    def generate(self, contents: list, tools: list | None = None,
                 system_instruction: str | None = None,
                 max_output_tokens: int = 2048,
                 temperature: float = 0.3) -> ModelTurn:
        """One HTTP call. Retries and fallback belong to the manager."""
        if not self.configured:
            raise ProviderNotConfiguredError(f"{self.label} is not configured")
        payload = {
            "model": self.model,
            "messages": to_openai_messages(contents, system_instruction),
            "max_tokens": max_output_tokens,
            "temperature": temperature,
        }
        wire_tools = to_openai_tools(tools)
        if wire_tools:
            payload["tools"] = wire_tools
            payload["tool_choice"] = "auto"
        payload.update(self._payload_extras(bool(wire_tools)))

        if self._client is None:
            self._client = httpx.Client()
        try:
            response = self._client.post(
                self.url, json=payload, timeout=self.timeout,
                headers={"Authorization": f"Bearer {self.api_key}"})
        except httpx.TimeoutException:
            raise ProviderTimeoutError(f"{self.label} request timed out") from None
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(
                f"{self.label} connection error ({type(exc).__name__})") from None

        if response.status_code >= 400:
            raise self._map_error(response.status_code, response.text,
                                  response.headers)
        try:
            data = response.json()
        except ValueError:
            raise ProviderUnavailableError(
                f"{self.label} returned a non-JSON response") from None
        return self._normalize(data, bool(wire_tools))

    def _map_error(self, status: int, body: str, headers=None) -> ProviderError:
        """Classify a failure. The upstream body is read, never re-raised."""
        text = (body or "").lower()
        label = self.label
        try:
            retry_after = float((headers or {}).get("retry-after"))
        except (TypeError, ValueError):
            retry_after = None

        if status == 401:
            return InvalidAPIKeyError(f"{label} rejected the credentials")
        if status == 403:
            return PermissionDeniedError(f"{label} denied access")
        if status == 402:
            return QuotaExhaustedError(f"{label} has no remaining credit")
        if status == 404:
            return ModelUnavailableError(f"{label} model is unavailable")
        if status == 408:
            return ProviderTimeoutError(f"{label} request timed out")
        if status == 413:
            return ProviderRequestError(f"{label}: request too large",
                                        category="request_too_large")
        if status == 429:
            if any(marker in text for marker in _DAILY_MARKERS):
                return QuotaExhaustedError(f"{label} daily quota exhausted",
                                           retry_after=retry_after)
            return RateLimitError(f"{label} rate limit exceeded",
                                  retry_after=retry_after)
        if status >= 500:
            return ProviderUnavailableError(f"{label} HTTP {status}")
        # remaining 4xx
        if "tool_use_failed" in text:
            return EmptyModelResponseError(f"{label} produced a malformed tool call")
        if "support tool" in text or "tool calling is not supported" in text \
                or "tools is not supported" in text:
            return ModelUnavailableError(f"{label} model cannot call tools")
        if "model" in text and any(m in text for m in (
                "not found", "decommissioned", "does not exist",
                "not a valid model", "no such model")):
            return ModelUnavailableError(f"{label} model is unavailable")
        if "api key" in text or "api_key" in text:
            return InvalidAPIKeyError(f"{label} rejected the credentials")
        return ProviderRequestError(f"{label} HTTP {status}")

    def _normalize(self, data: dict, had_tools: bool) -> ModelTurn:
        if not isinstance(data, dict):
            raise EmptyModelResponseError(f"{self.label} returned no choices")
        error = data.get("error")
        if error:  # some gateways report upstream failures with HTTP 200
            code = error.get("code") if isinstance(error, dict) else None
            status = code if isinstance(code, int) and code >= 400 else 502
            raise self._map_error(status, json.dumps(error, default=str))
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError):
            raise EmptyModelResponseError(
                f"{self.label} returned no choices") from None

        text = message.get("content") or ""
        if isinstance(text, list):
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
        if not isinstance(text, str):
            text = json.dumps(text)
        text = _THINK_RE.sub("", text).strip()

        calls = []
        for raw in message.get("tool_calls") or []:
            fn = raw.get("function") or {}
            args = fn.get("arguments")
            try:
                if isinstance(args, str):
                    args = json.loads(args) if args.strip() else {}
                args = {} if args is None else args
                if not fn.get("name") or not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                raise EmptyModelResponseError(
                    f"{self.label} produced a malformed tool call") from None
            calls.append(FunctionCall(
                name=fn["name"], args=args,
                call_id=raw.get("id") or f"call_{uuid.uuid4().hex[:12]}"))

        if had_tools and not calls and _TEXT_TOOL_CALL_RE.search(text):
            raise EmptyModelResponseError(
                f"{self.label} wrote a tool call as plain text")
        if not text and not calls:
            raise EmptyModelResponseError(f"{self.label} returned an empty response")

        parts = [types.Part(text=text)] if text else []
        parts += [types.Part(
            function_call=types.FunctionCall(id=c.call_id, name=c.name,
                                             args=c.args),
            thought_signature=_FOREIGN_SIGNATURE,
        ) for c in calls]
        return ModelTurn(
            text=text,
            function_calls=calls,
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage"),
            raw_content=types.Content(role="model", parts=parts),
        )
