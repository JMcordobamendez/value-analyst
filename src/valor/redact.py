"""Keep the SEC User-Agent (it holds a contact address) out of every line the program prints,
stores or raises."""

from __future__ import annotations

import re
from collections.abc import Sequence
from urllib.parse import quote, quote_plus

REDACTED = "<redacted>"
_EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
_MIN_SECRET = 8  # shorter strings without an "@" would mangle ordinary words ("a", "valor")


def redact(text: str, secrets: Sequence[str | None], tokens: Sequence[str | None] = ()) -> str:
    """Hide the configured secrets in the spellings a library error may use, and anything that
    looks like an e-mail. A secret is only replaced when it could be a User-Agent that
    ``require_user_agent`` accepts (an "@", or 8+ characters). ``tokens`` are exact secrets (an API
    key) replaced whatever their length, also in the spellings a URL gives them (percent-encoded and
    ``quote_plus``)."""
    for token in sorted({t.strip() for t in tokens if t and t.strip()}, key=len, reverse=True):
        for form in (token, quote(token, safe=""), quote_plus(token), repr(token)[1:-1]):
            text = text.replace(form, REDACTED)
    wanted = {s.strip() for s in secrets if s and s.strip()}
    for secret in sorted((s for s in wanted if "@" in s or len(s) >= _MIN_SECRET),
                         key=len, reverse=True):
        for form in (secret, repr(secret)[1:-1], secret.encode("unicode_escape").decode()):
            text = text.replace(form, REDACTED)
    return _EMAIL.sub(REDACTED, text)
