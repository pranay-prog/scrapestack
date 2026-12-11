"""Synchronous catalogue crawler: requests + BeautifulSoup, follows 'next' pagination."""
from __future__ import annotations

import logging

from . import config
from .http_client import PoliteSession, allowed_by_robots
from .parsers import parse_book_listing

log = logging.getLogger(__name__)


def scrape_catalogue(max_pages: int | None = None, session: PoliteSession | None = None) -> list[dict]:
    url = config.BOOKS_BASE + "catalogue/page-1.html"
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt disallows {url}")
    session = session or PoliteSession()
    books, page = [], 0
    while url and (max_pages is None or page < max_pages):
        page += 1
        resp = session.get(url)
        items, url = parse_book_listing(resp.text, resp.url)
        books.extend(items)
        log.info("catalogue page %d: %d books (total %d)", page, len(items), len(books))
    return books
