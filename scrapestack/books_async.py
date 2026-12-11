"""Async detail-page scraper: asyncio + httpx with a concurrency limit, jitter and retries."""
from __future__ import annotations

import asyncio
import logging
import random

import httpx

from . import config
from .http_client import RETRY_STATUSES, random_headers
from .parsers import parse_book_detail

log = logging.getLogger(__name__)


async def _fetch(client: httpx.AsyncClient, sem: asyncio.Semaphore, url: str) -> dict | None:
    async with sem:
        for attempt in range(1, config.MAX_RETRIES + 1):
            await asyncio.sleep(random.uniform(0.05, 0.3))  # jitter so requests are not in lock-step
            try:
                r = await client.get(url, headers=random_headers())
                if r.status_code in RETRY_STATUSES:
                    raise httpx.HTTPStatusError("retryable", request=r.request, response=r)
                r.raise_for_status()
                return parse_book_detail(r.content.decode("utf-8", "replace"), str(r.url))
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                if attempt == config.MAX_RETRIES:
                    log.error("giving up on %s: %s", url, exc)
                    return None
                await asyncio.sleep(2 ** attempt + random.random())
    return None


async def scrape_details_async(urls: list[str], concurrency: int = config.CONCURRENCY) -> list[dict]:
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(timeout=config.TIMEOUT, proxy=config.PROXY, follow_redirects=True) as client:
        tasks = [_fetch(client, sem, u) for u in urls]
        results = []
        for i, coro in enumerate(asyncio.as_completed(tasks), 1):
            res = await coro
            if res:
                results.append(res)
            if i % 100 == 0:
                log.info("details: %d/%d", i, len(urls))
    return results


def scrape_details(urls: list[str], concurrency: int = config.CONCURRENCY) -> list[dict]:
    return asyncio.run(scrape_details_async(urls, concurrency))
