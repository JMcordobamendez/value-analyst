"""Keep the SEC User-Agent (it holds a contact address) out of every line the program prints,
stores or raises."""

from __future__ import annotations

import re
from collections.abc import Sequence

REDACTED = "<redacted>"
_EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
_MIN_SECRET = 8  # shorter strings without an "@" would mangle ordinary words ("a", "valor")


def redact(text: str, secrets: Sequence[str | None]) -> str:
    """Hide the configured secrets in the spellings a library error may use, and anything that
    looks like an e-mail. A secret is only replaced when it could be a User-Agent that
    ``require_user_agent`` accepts (an "@", or 8+ characters)."""
    wanted = {s.strip() for s in secrets if s and s.strip()}
    for secret in sorted((s for s in wanted if "@" in s or len(s) >= _MIN_SECRET),
                         key=len, reverse=True):
        for form in (secret, repr(secret)[1:-1], secret.encode("unicode_escape").decode()):
            text = text.replace(form, REDACTED)
    return _EMAIL.sub(REDACTED, text)
