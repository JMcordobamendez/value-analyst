"""Disk-cached HTTP fetcher. Frozen fixtures are simply a pre-filled cache read offline."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx

Transport = Callable[[str, dict[str, str]], tuple[int, bytes]]


class FetchError(Exception):
    """The source answered with an error or could not be reached."""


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


def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    try:
        r = httpx.get(url, headers=headers, timeout=60.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        raise FetchError(f"{url}: {exc}") from exc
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

    def get(self, url: str, *, max_age_days: int | None = 7) -> Fetched:
        body_path, meta_path = self._paths(url)
        if body_path.is_file() and meta_path.is_file():
            fetched_on = date.fromisoformat(json.loads(meta_path.read_text())["fetched_on"])
            fresh = max_age_days is None or (self._today() - fetched_on).days <= max_age_days
            if self.offline or fresh:
                return Fetched(url, body_path.read_bytes(), fetched_on, True)
        if self.offline:
            raise OfflineMiss(url)
        return self._download(url, body_path, meta_path)

    def get_json(self, url: str, *, max_age_days: int | None = 7) -> object:
        got = self.get(url, max_age_days=max_age_days)
        try:
            return json.loads(got.body)
        except ValueError as exc:  # truncated download, or an HTML page where JSON was expected
            raise FetchError(f"{url}: the body is not valid JSON ({exc}); delete the cache entry "
                             f"(fetched {got.fetched_on}) and retry") from exc

    def _download(self, url: str, body_path: Path, meta_path: Path) -> Fetched:
        headers = {"Accept-Encoding": "gzip, deflate"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent
        if self._last_call is not None:
            wait = self.min_interval - (self._monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
        self._last_call = self._monotonic()
        status, body = self._transport(url, headers)
        if status in (403, 429):
            raise FetchError(f"{url}: HTTP {status}; the source refused the request (check "
                             "VALOR_SEC_USER_AGENT, and do not retry in a loop)")
        if status != 200:
            raise FetchError(f"{url}: HTTP {status}")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        body_path.write_bytes(body)
        fetched_on = self._today()
        meta_path.write_text(json.dumps({"url": url, "fetched_on": fetched_on.isoformat()}))
        return Fetched(url, body, fetched_on, False)


def seed_cache(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Write one entry of a frozen cache (used to build fixtures)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = cache_key(url)
    (cache_dir / f"{key}.body").write_bytes(body)
    (cache_dir / f"{key}.meta.json").write_text(
        json.dumps({"url": url, "fetched_on": fetched_on}))
