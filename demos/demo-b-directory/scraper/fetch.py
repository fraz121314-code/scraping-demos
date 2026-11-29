# scraper/fetch.py
import hashlib
import logging
import random
import time
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx
from tenacity import (before_sleep_log, retry, retry_if_exception,
                      stop_after_attempt, wait_exponential_jitter)

UA = "directory-scraper-demo/1.0 (portfolio demo; add a contact address for client work)"
RETRY_STATUS = {429, 500, 502, 503, 504}
log = logging.getLogger("scraper")
_backoff = wait_exponential_jitter(initial=2, max=60)


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRY_STATUS
    return isinstance(exc, httpx.TransportError)  # timeouts, resets, DNS


def _wait(state) -> float:
    """Retry-After (seconds form) when the server sends it, else exponential backoff + jitter."""
    exc = state.outcome.exception()
    if isinstance(exc, httpx.HTTPStatusError):
        retry_after = exc.response.headers.get("Retry-After", "")
        if retry_after.isdigit():
            return float(retry_after)
    return _backoff(state)


def load_robots(http: httpx.Client, base: str) -> RobotFileParser:
    rp = RobotFileParser()
    r = http.get(urljoin(base, "/robots.txt"))
    if r.status_code == 200:
        rp.parse(r.text.splitlines())
    elif r.status_code in (404, 410):
        rp.parse([])  # no robots.txt = no rules
    else:  # 401/403/5xx: you may already be blocked
        raise RuntimeError(f"robots.txt returned {r.status_code}; check by hand before crawling")
    return rp


class PoliteClient:
    def __init__(self, base: str, min_delay: float = 1.0, max_delay: float = 2.0,
                 cache_dir: Path | None = None):
        self.http = httpx.Client(
            headers={"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.8"},  # match the site's market
            timeout=30, follow_redirects=True)
        self.robots = load_robots(self.http, base)
        crawl_delay = self.robots.crawl_delay(UA) or 0
        self.min_delay, self.max_delay = max(min_delay, crawl_delay), max(max_delay, crawl_delay)
        self.cache_dir = cache_dir
        self._last = 0.0

    def throttle(self, url: str) -> None:
        """robots.txt check + delay. Runs before every request, Playwright ones included."""
        if not self.robots.can_fetch(UA, url):
            raise PermissionError(f"robots.txt disallows {url}")
        pause = self._last + random.uniform(self.min_delay, self.max_delay) - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        self._last = time.monotonic()

    @retry(retry=retry_if_exception(_retryable), wait=_wait, stop=stop_after_attempt(5),
           before_sleep=before_sleep_log(log, logging.WARNING), reraise=True)
    def get(self, url: str) -> httpx.Response:
        self.throttle(url)
        r = self.http.get(url)
        r.raise_for_status()
        return r

    def get_text(self, url: str) -> str:
        """get() with an optional disk cache. Build phase only: a cached monitor never sees changes."""
        if self.cache_dir is None:
            return self.get(url).text
        path = self.cache_dir / f"{hashlib.sha256(url.encode()).hexdigest()[:32]}.html"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.get(url).text, encoding="utf-8")
        return path.read_text(encoding="utf-8")
