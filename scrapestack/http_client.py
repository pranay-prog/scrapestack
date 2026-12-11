"""A polite requests-based HTTP client.

Anti-bot basics implemented here:
* rotating, realistic User-Agent + browser-like headers
* randomised delay between requests (jitter)
* retries with exponential backoff on 429 / 5xx / network errors
  (honours the Retry-After header)
* optional proxy via the SCRAPER_PROXY env var
* robots.txt check before crawling
"""
from __future__ import annotations

import logging
import random
import time
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests

from . import config

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


def random_headers() -> dict[str, str]:
    return {
        "User-Agent": random.choice(config.USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": random.choice(["en-US,en;q=0.9", "en-GB,en;q=0.8", "en;q=0.7"]),
        "Connection": "keep-alive",
    }


def allowed_by_robots(url: str, user_agent: str = "*") -> bool:
    parts = urlparse(url)
    rp = robotparser.RobotFileParser()
    rp.set_url(f"{parts.scheme}://{parts.netloc}/robots.txt")
    try:
        rp.read()
    except Exception:  # no robots.txt reachable -> assume allowed
        return True
    return rp.can_fetch(user_agent, url)


class PoliteSession:
    def __init__(self, min_delay: float = config.MIN_DELAY, max_delay: float = config.MAX_DELAY,
                 max_retries: int = config.MAX_RETRIES, proxy: str | None = config.PROXY):
        self.session = requests.Session()
        self.min_delay, self.max_delay = min_delay, max_delay
        self.max_retries = max_retries
        if proxy:
            self.session.proxies.update({"http": proxy, "https": proxy})
        self._last = 0.0

    def _sleep(self) -> None:
        wait = random.uniform(self.min_delay, self.max_delay) - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)

    def get(self, url: str) -> requests.Response:
        for attempt in range(1, self.max_retries + 1):
            self._sleep()
            try:
                resp = self.session.get(url, headers=random_headers(), timeout=config.TIMEOUT)
                self._last = time.monotonic()
                if resp.status_code in RETRY_STATUSES:
                    raise requests.HTTPError(f"retryable status {resp.status_code}", response=resp)
                resp.raise_for_status()
                # no charset in Content-Type -> requests assumes ISO-8859-1 and produces mojibake
                if "charset" not in resp.headers.get("Content-Type", "").lower():
                    resp.encoding = "utf-8"
                return resp
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
                status = getattr(exc.response, "status_code", None) if hasattr(exc, "response") else None
                if status and status not in RETRY_STATUSES:
                    raise
                if attempt == self.max_retries:
                    raise
                retry_after = exc.response.headers.get("Retry-After") if getattr(exc, "response", None) is not None else None
                backoff = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt + random.random()
                log.warning("GET %s failed (%s), retry %d in %.1fs", url, exc, attempt, backoff)
                time.sleep(backoff)
        raise RuntimeError("unreachable")

    @staticmethod
    def absolute(base: str, href: str) -> str:
        return urljoin(base, href)
