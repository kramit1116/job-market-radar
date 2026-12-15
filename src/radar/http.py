"""A polite HTTP client: identifying user agent, a minimum gap between requests, retries with backoff and `Retry-After`."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from radar import USER_AGENT

RETRY_STATUS = {429, 500, 502, 503, 504}


class SourceError(Exception):
    """A request failed for good (not retriable, or retries ran out)."""


@dataclass
class PoliteClient:
    min_gap: float = 1.0  # seconds between two requests to this source
    retries: int = 4
    base_delay: float = 1.0
    max_delay: float = 60.0
    transport: httpx.BaseTransport | None = None
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[float], float] | None = None
    _last: float = field(default=0.0, init=False)
    attempts_log: list[tuple[str, int | str, float]] = field(default_factory=list, init=False)  # (url, status or error, wait before next)

    def __post_init__(self) -> None:
        self._client = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, transport=self.transport, follow_redirects=False)

    def get_json(self, url: str, params: dict[str, str] | None = None) -> object:
        last_error = "no attempt"
        for attempt in range(self.retries + 1):
            gap = self.min_gap - (time.monotonic() - self._last)
            if gap > 0:
                self.sleep(gap)
            self._last = time.monotonic()
            try:
                r = self._client.get(url, params=params)
            except httpx.TransportError as e:
                last_error = type(e).__name__
                wait = self._backoff(attempt, None)
                self.attempts_log.append((url, last_error, wait))
            else:
                if r.status_code == 200:
                    try:
                        return r.json()
                    except ValueError as e:
                        raise SourceError(f"{url}: the answer is not JSON") from e
                if r.status_code not in RETRY_STATUS:
                    raise SourceError(f"{url}: HTTP {r.status_code}")
                last_error = f"HTTP {r.status_code}"
                wait = self._backoff(attempt, r.headers.get("Retry-After"))
                self.attempts_log.append((url, r.status_code, wait))
            if attempt < self.retries:
                self.sleep(wait)
        raise SourceError(f"{url}: gave up after {self.retries + 1} attempts ({last_error})")

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after and retry_after.strip().isdigit():
            return min(self.max_delay, float(retry_after))  # the server said when to come back: do that, not our own guess
        return float(min(self.max_delay, self.base_delay * 2**attempt) * (0.5 + random.random() / 2))

    def close(self) -> None:
        self._client.close()
