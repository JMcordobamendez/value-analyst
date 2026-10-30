"""Keep the SEC User-Agent (it holds a contact address) out of every line the program prints,
stores or raises."""

from __future__ import annotations

import re
from collections.abc import Sequence
from urllib.parse import quote, quote_plus

REDACTED = "<redacted>"
_EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")  # what is hidden: ``_redact_emails`` finds it
_DOMAIN = re.compile(r"@[\w-]+(?:\.[\w-]+)+")
_LOCAL = re.compile(r"[\w.+%-]")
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
    return _redact_emails(text)


def _redact_emails(text: str) -> str:
    """``_EMAIL.sub(REDACTED, text)`` in linear time. The pattern tries every start of a run of
    local-part characters and walks the whole run each time (a second for 20 000 letters); here each
    ``@domain`` is found once, and the local part is walked back from it, never past the last
    address hidden."""
    out, last = [], 0
    for m in _DOMAIN.finditer(text):
        start = m.start()
        while start > last and _LOCAL.match(text, start - 1):
            start -= 1
        if start == m.start():
            continue  # no local part: not an e-mail
        out += [text[last:start], REDACTED]
        last = m.end()
    out.append(text[last:])
    return "".join(out)
