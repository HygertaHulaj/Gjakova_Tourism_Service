"""Last checks before anything is sent to an AI provider.

Tourism content is public, but visitors may type personal details into a question (Phase 12), and a bug could
place a secret in a prompt. So:
* `redact_personal_data` replaces e-mail addresses and phone numbers in visitor text before it is used;
* `check_outbound` refuses (sends nothing) when a request is too large or contains something that looks like
  a credential.
"""

from __future__ import annotations

import re

from app.ai.provider import LLMRequest
from app.core.errors import BusinessRuleError

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# International or local numbers with at least 8 digits, allowing spaces, dots, dashes and brackets.
_PHONE = re.compile(r"(?<![\w])(?:\+|00)?\d(?:[\s().-]*\d){7,14}(?![\w])")
_SECRETS = re.compile(
    r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}"  # JWT
    r"|\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"  # common API key prefixes
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|postgres(?:ql)?(?:\+\w+)?://[^\s:]+:[^\s@]+@"  # connection string with a password
)


class AIRequestRejected(BusinessRuleError):
    code = "ai_request_rejected"


def redact_personal_data(text: str) -> str:
    return _PHONE.sub("[phone]", _EMAIL.sub("[email]", text))


def check_outbound(request: LLMRequest, *, max_input_chars: int) -> int:
    """Returns the number of characters that will be sent; raises (nothing is sent) on any problem."""
    total = sum(len(m.content) for m in request.messages)
    if total > max_input_chars:
        raise AIRequestRejected("The AI request is too large.", details={"reason": "too_large"})
    for message in request.messages:
        if _SECRETS.search(message.content):
            raise AIRequestRejected("The AI request was blocked.", details={"reason": "secret_detected"})
        if "\x00" in message.content:
            raise AIRequestRejected("The AI request was blocked.", details={"reason": "binary_content"})
    return total
