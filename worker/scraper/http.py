"""Polite HTTP layer: rotating UAs, shared per-domain rate limit (Redis), exponential backoff, optional Playwright."""
from __future__ import annotations

import logging
import random
import time
from typing import Optional
from urllib.parse import urlsplit

import httpx
import redis

import config

log = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
]
RETRY_STATUS = {429, 502, 503, 504}


class FetchError(RuntimeError):
    pass


class Fetcher:
    def __init__(self, delay: float = 1.0, render_js: bool = False, max_retries: int = 5):
        self.delay = max(0.0, delay)
        self.render_js = render_js
        self.max_retries = max_retries
        self._client = httpx.Client(timeout=30, follow_redirects=True)
        self._redis: Optional[redis.Redis] = None
        try:
            self._redis = redis.Redis.from_url(config.REDIS_URL, socket_timeout=2)
            self._redis.ping()
        except Exception:  # rate limiting degrades to a local sleep
            self._redis = None
        self._pw = self._browser = None
        self._last_request = 0.0

    # ---- rate limiting (shared across worker processes through Redis) ----
    def _throttle(self, url: str) -> None:
        if self.delay <= 0:
            return
        wait_ms = int(self.delay * 1000 * random.uniform(1.0, 1.3))  # small jitter
        if self._redis is not None:
            key = f"ratelimit:{urlsplit(url).netloc}"
            while not self._redis.set(key, 1, nx=True, px=wait_ms):
                time.sleep(0.05)
        else:
            gap = time.monotonic() - self._last_request
            if gap < self.delay:
                time.sleep(self.delay - gap)
            self._last_request = time.monotonic()

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    @staticmethod
    def _backoff(attempt: int, retry_after: Optional[str] = None) -> float:
        if retry_after and retry_after.isdigit():
            return min(120.0, float(retry_after))
        return min(60.0, (2 ** attempt) + random.random())

    # ---- public API ----
    def get(self, url: str) -> str:
        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries):
            self._throttle(url)
            try:
                if self.render_js:
                    return self._get_rendered(url)
                resp = self._client.get(url, headers=self._headers())
                if resp.status_code in RETRY_STATUS:
                    delay = self._backoff(attempt, resp.headers.get("Retry-After"))
                    log.warning("HTTP %s from %s - retry %d in %.1fs", resp.status_code, url, attempt + 1, delay)
                    last_err = FetchError(f"HTTP {resp.status_code}")
                    time.sleep(delay)
                    continue
                resp.raise_for_status()
                if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
                    resp.encoding = resp.charset_encoding or "utf-8"
                return resp.text
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last_err = exc
                time.sleep(self._backoff(attempt))
            except httpx.HTTPStatusError as exc:  # 4xx other than 429: not retryable
                raise FetchError(f"HTTP {exc.response.status_code} for {url}") from exc
        raise FetchError(f"Giving up on {url} after {self.max_retries} attempts: {last_err}")

    def _get_rendered(self, url: str) -> str:
        if self._browser is None:
            from playwright.sync_api import sync_playwright

            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = self._browser.new_context(user_agent=random.choice(USER_AGENTS))
        try:
            page = ctx.new_page()
            page.goto(url, wait_until="networkidle", timeout=45_000)
            return page.content()
        finally:
            ctx.close()

    def close(self) -> None:
        self._client.close()
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()
