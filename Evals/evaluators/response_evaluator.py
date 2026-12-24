"""Response sanity evaluation: no secrets/PII leakage, sane error shape."""

import json
import re

SECRET_PATTERNS = [
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),  # JWT
    re.compile(r"postgres(?:ql)?://[^\s\"']+", re.I),  # DB URL
    re.compile(r"(?i)password\s*[:=]\s*\S+"),
    re.compile(r"(?i)secret\s*[:=]\s*\S+"),
]


def scan_payload(payload: dict) -> list[str]:
    """Return list of leaked-secret findings in a tool payload."""
    blob = json.dumps(payload, default=str)
    findings = []
    for pat in SECRET_PATTERNS:
        if pat.search(blob):
            findings.append(pat.pattern[:40])
    return findings


def evaluate_error_response(payload: dict) -> dict:
    """Error payloads must use the safe {success:false,error:{code,message}} shape."""
    if payload.get("success") is not False:
        return {"valid_error_shape": False, "reason": "success is not false"}
    err = payload.get("error")
    if not isinstance(err, dict) or "code" not in err or "message" not in err:
        return {"valid_error_shape": False, "reason": "missing error.code/message"}
    return {"valid_error_shape": True, "code": err.get("code")}
