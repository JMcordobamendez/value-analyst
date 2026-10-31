"""Disk-cached HTTP fetcher. Frozen fixtures are simply a pre-filled cache read offline."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from bisect import bisect_left
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import unquote

import httpx

from valor.redact import redact

Transport = Callable[[str, dict[str, str]], tuple[int, bytes]]


class FetchError(Exception):
    """The source answered with an error or could not be reached."""


class SourceRefused(FetchError):
    """The source refused the request (HTTP 403/429): callers must stop, not hammer on."""


class EmptyBody(FetchError):
    """HTTP 200 with a 0-byte body: nothing to cache. For some sources that is an answer (the ECB
    sends it for a window with no publication), so a caller may tell it from a failure."""


class NotJson(FetchError):
    """HTTP 200 with a body that is not JSON (a maintenance page, a truncated download); the cache
    entry was evicted by ``get_json``, so the next call asks again."""


class OfflineMiss(FetchError):
    """Offline mode and the URL is not in the cache."""


@dataclass(frozen=True)
class Fetched:
    url: str
    body: bytes
    fetched_on: date
    from_cache: bool


def cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:40]


# One rule for "this parameter is a secret", shared by the log filter and by `valor snapshot`. The
# name is read after percent-decoding (``api_ke%79`` is ``api_key``), lower-cased and without ``_ . -``.
# The FLOOR: any name that ends in ``key`` or ``token`` is a secret (``api_key``, ``x-api-key``,
# ``subscription_key``, ``csrf_token``, ``x-functions-key``...), whoever invented it. On top of that, a
# closed list of other words (``password``, ``secret``, ``sig``, ``signature``, ``auth``...).
# A name is a run of name characters (a lone or malformed ``%`` ends it) followed by ``=``, or the part
# of such a run before each ``%3D`` in it; a run may carry bracketed parts (``filter[api_key]=``,
# ``token[]=``), and the name is a secret if its base or any part is. The text is read as it is and then
# once per percent-decoding, up to ``_DECODINGS`` times: what any reading shows as a secret is hidden in
# the text as written, up to the first delimiter (``& space " '``) that is one AS WRITTEN, never one
# that only decoding shows. Out of scope, because no reading turns them into ``=``: HTML entities
# (``&#61;``), ``%u003d``, a full-width ``=``, and the colon form ``api_key:S``.
_NAME_RUN = re.compile(r"(?:[A-Za-z0-9_.\-]|%[0-9A-Fa-f]{2})+")
_BRACKETS = re.compile(r"(?:\[[^\[\]=&\s\"']*\])+")
_BRACKET_PART = re.compile(r"\[([^\[\]]*)\]")
_ENCODED_EQUALS = re.compile(r"%3[dD]")
_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")
_VALUE_END = re.compile(r"[&\s\"']")
_DECODINGS = 4
_SECRET_NAMES = frozenset({
    "password", "passwd", "pwd", "secret", "clientsecret", "sig", "signature", "auth", "authorization",
    "tokenid", "pass", "pw", "passphrase", "passcode", "jwt", "bearer", "sessionid", "credential",
    "credentials", "otp"})
_SECRET_ENDINGS = ("key", "token", "secret", "password", "signature")

# Names that end in ``key`` or ``token`` and are no secret: sort keys and pagination cursors. Only
# ``valor snapshot`` (the URL it prints and writes into the run file) may let them through, so a
# page can still be told apart by them; the log filter has NO exceptions (hiding too much in a log
# costs nothing). Lower-case, without ``_ . -``.
BENIGN_PARAMETERS = frozenset({
    "sortkey", "monkey", "pagetoken", "nextpagetoken", "continuationtoken", "cursortoken"})


def _is_secret_name(raw_name: str, allow: frozenset[str]) -> bool:
    decoded = unquote(raw_name)
    last = re.split(r"[^A-Za-z0-9_.\-]", decoded)[-1]  # ``next%3Fkey`` is the parameter ``key``
    name = re.sub(r"[_.\-]", "", last.lower())
    if name in allow:
        return False
    return name in _SECRET_NAMES or name.endswith(_SECRET_ENDINGS)


def _assignments(text: str) -> Iterator[tuple[list[str], int]]:
    """``(names, start of its value)`` for every ``name=`` and ``name%3D`` in ``text``; ``names`` is the
    name and, for ``name[a][b]=``, its bracketed parts too."""
    for run in _NAME_RUN.finditer(text):
        start, end = run.span()
        for eq in _ENCODED_EQUALS.finditer(text, start, end):
            yield [text[start:eq.start()]], eq.end()
            start = eq.end()
        if text.startswith("=", end):
            yield [text[start:end]], end + 1
        elif text.startswith("[", end) and (brackets := _BRACKETS.match(text, end)):
            if text.startswith("=", brackets.end()):  # ``[...]%3D`` is read once decoded
                parts = _BRACKET_PART.findall(text, end, brackets.end())
                yield [text[start:end], *parts], brackets.end() + 1


def _secret_values(text: str, allow: frozenset[str]) -> Iterator[int]:
    """Where the value of every secret parameter in ``text`` starts."""
    for names, after in _assignments(text):
        if any(_is_secret_name(name, allow) for name in names):
            yield after


def _value_end(delimiters: list[int], start: int, length: int) -> int:
    """The first delimiter as written at or after ``start`` (``delimiters`` is sorted)."""
    i = bisect_left(delimiters, start)
    return delimiters[i] if i < len(delimiters) else length


def _decode(text: str, starts: list[int]) -> tuple[str, list[int]]:
    """One percent-decoding of ``text`` (each ``%XX`` is one character), with, for each character of
    the result, where it starts in the text as written."""
    chars: list[str] = []
    new_starts: list[int] = []
    pos = 0
    for m in _ESCAPE.finditer(text):
        chars.append(text[pos:m.start()])
        new_starts += starts[pos:m.start()]
        chars.append(chr(int(m.group()[1:], 16)))
        new_starts.append(starts[m.start()])
        pos = m.end()
    chars.append(text[pos:])
    new_starts += starts[pos:]
    return "".join(chars), new_starts


def redact_url_secrets(text: str, *, allow: frozenset[str] = frozenset()) -> str:
    """``text`` with the value of every parameter named like a secret replaced by ``<redacted>``,
    wherever a URL appears in it (query, fragment, or inside another parameter's value), however many
    times it is percent-encoded. ``allow`` are names (lower-case, without ``_ . -``) that are not to be
    hidden; by default there are none. Where a reading after ``_DECODINGS`` decodings could still be
    decoded again, everything from its first escape on is hidden: too deep to tell, so hide. Bracketed
    names (``token[]=``, ``filter[api_key]=``) are read too. Out of scope: HTML entities (``&#61;``),
    ``%u003d``, a full-width ``=`` and ``api_key:S``."""
    delimiters = [m.start() for m in _VALUE_END.finditer(text)]  # once: a value never searches again
    reading, starts = text, list(range(len(text)))
    values = [after for after in _secret_values(text, allow) if after < len(text)]
    for _ in range(_DECODINGS):
        if not _ESCAPE.search(reading):
            break
        reading, starts = _decode(reading, starts)
        values += [starts[a] for a in _secret_values(reading, allow) if a < len(reading)]
    spans = [(start, end) for start in values if (end := _value_end(delimiters, start, len(text))) > start]
    deeper = _ESCAPE.search(reading)  # still escaped after the last decoding: too deep to tell, hide
    if deeper:
        spans.append((starts[deeper.start()], len(text)))
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out: list[str] = []
    pos = 0
    for start, end in merged:
        out += [text[pos:start], "<redacted>"]
        pos = end
    out.append(text[pos:])
    return "".join(out)


class RedactingFilter(logging.Filter):
    """httpx logs the full URL of every request at INFO, and the Alpha Vantage URL carries the key in
    its query. Whatever the level somebody sets, the value of a parameter whose name ends in ``key`` or
    ``token`` (``sortkey`` and ``pageToken`` too: no exceptions here), or is ``password``, ``secret``,
    ``sig``, ``signature``, ``auth``..., is hidden, also percent-encoded however many times (``%3D``,
    ``%253D``, ``api_ke%79``), and so is anything that looks like an e-mail. Other parameter names are
    not recognised."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(redact_url_secrets(record.getMessage()), [])
        record.args = ()
        return True


def silence_http_logging() -> None:
    """Keep httpx and httpcore at WARNING and put the redacting filter on httpx (once). It overrides
    any other level the application set for those two libraries, at import and at every request."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    log = logging.getLogger("httpx")
    if not any(isinstance(f, RedactingFilter) for f in log.filters):
        log.addFilter(RedactingFilter())


silence_http_logging()


_GUARD: ContextVar[Callable[[str], None] | None] = ContextVar("valor_url_guard", default=None)


@contextmanager
def guarding(guard: Callable[[str], None]) -> Iterator[None]:
    """While it runs, every address a request ends in (and every hop) is shown to ``guard``, which may
    raise to refuse the response before it is cached or stored."""
    token = _GUARD.set(guard)
    try:
        yield
    finally:
        _GUARD.reset(token)


def _httpx_transport(url: str, headers: dict[str, str],
                     guard: Callable[[str], None] | None = None) -> tuple[int, bytes]:
    """GET following redirects. ``guard`` sees the address the request ended in and every hop, and may
    raise to refuse the response (a short link that leads to a source that is never kept)."""
    silence_http_logging()  # somebody may have lowered the level since the import
    try:
        r = httpx.get(url, headers=headers, timeout=60.0, follow_redirects=True)
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise FetchError(redact(f"{url}: {exc}", [headers.get("User-Agent")])) from exc
    if (check := guard or _GUARD.get()) is not None:
        for hop in (*r.history, r):
            check(str(hop.url))
    return r.status_code, r.content


class CachedFetcher:
    """GET with an on-disk cache that remembers the fetch date.

    ``max_age_days=None`` means the entry never goes stale (immutable filings).
    Offline mode never touches the network: a miss raises ``OfflineMiss``.
    """

    def __init__(
        self,
        cache_dir: Path,
        *,
        user_agent: str | None = None,
        offline: bool = False,
        min_interval: float = 0.11,  # SEC allows 10 requests per second
        transport: Transport = _httpx_transport,
        today: Callable[[], date] = date.today,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.offline = offline
        self.min_interval = min_interval
        self._transport = transport
        self._today = today
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_call: float | None = None

    def _paths(self, url: str) -> tuple[Path, Path]:
        key = cache_key(url)
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.meta.json"

    def _read_entry(self, body_path: Path, meta_path: Path) -> date | None:
        """The entry's fetch date, or None if there is no usable entry."""
        try:
            fetched_on = date.fromisoformat(json.loads(meta_path.read_text())["fetched_on"])
            if not body_path.is_file():
                return None
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return fetched_on

    def get(self, url: str, *, max_age_days: int | None = 7) -> Fetched:
        body_path, meta_path = self._paths(url)
        fetched_on = self._read_entry(body_path, meta_path)
        if fetched_on is not None:
            fresh = max_age_days is None or (self._today() - fetched_on).days <= max_age_days
            if self.offline or fresh:
                return Fetched(url, body_path.read_bytes(), fetched_on, True)
        if self.offline:
            if meta_path.exists() or body_path.exists():
                raise OfflineMiss(f"{url}: unreadable cache entry {meta_path}; delete it")
            raise OfflineMiss(url)
        return self._download(url, body_path, meta_path)

    def get_json(self, url: str, *, max_age_days: int | None = 7) -> object:
        got = self.get(url, max_age_days=max_age_days)
        try:
            return json.loads(got.body)
        except ValueError as exc:  # truncated download, or an HTML page where JSON was expected
            body_path, meta_path = self._paths(url)
            if self.offline:  # a frozen fixture is never destroyed
                action = "left in place (offline)"
            else:
                try:
                    for path in (meta_path, body_path):
                        path.unlink(missing_ok=True)
                    action = "evicted"
                except OSError as rm_exc:
                    action = (f"could not be removed ({type(rm_exc).__name__}: {rm_exc}); "
                              "delete it by hand")
            raise NotJson(f"{url}: the body is not valid JSON ({exc}); cache entry "
                             f"{body_path} {action} (fetched {got.fetched_on})") from exc

    def _download(self, url: str, body_path: Path, meta_path: Path) -> Fetched:
        headers = {"Accept-Encoding": "gzip, deflate"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent
        if self._last_call is not None:
            wait = self.min_interval - (self._monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
        self._last_call = self._monotonic()
        try:
            status, body = self._transport(url, headers)
        except FetchError as exc:  # a library may echo the header it refused: never the contact
            raise type(exc)(redact(str(exc), [self.user_agent])) from exc  # the class stays
        if status in (403, 429):
            raise SourceRefused(f"{url}: HTTP {status}; the source refused the request (check "
                                "VALOR_SEC_USER_AGENT, and do not retry in a loop)")
        if status != 200:
            raise FetchError(f"{url}: HTTP {status}")
        if not body:
            raise EmptyBody(f"{url}: HTTP 200 with an empty body; not cached")
        fetched_on = self._today()
        _write_entry(self.cache_dir, url, body, fetched_on.isoformat())
        return Fetched(url, body, fetched_on, False)


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _write_entry(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Body first, meta last: an entry only exists once its meta is in place."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = cache_key(url)
    _atomic_write(cache_dir / f"{key}.body", body)
    _atomic_write(cache_dir / f"{key}.meta.json",
                  json.dumps({"url": url, "fetched_on": fetched_on}).encode("utf-8"))


def seed_cache(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Write one entry of a frozen cache (used to build fixtures)."""
    _write_entry(cache_dir, url, body, fetched_on)
