"""Dynamic pages with Playwright.

* /js/     -> quotes are injected by JavaScript; we wait for the DOM, then click 'Next'.
* /scroll  -> infinite scroll; we scroll until the number of quotes stops growing.
"""
from __future__ import annotations

import logging
import random

from playwright.sync_api import sync_playwright

from . import config
from .parsers import parse_quotes

log = logging.getLogger(__name__)


def _new_page(browser):
    ctx = browser.new_context(
        user_agent=random.choice(config.USER_AGENTS),
        viewport={"width": 1366, "height": 900},
        proxy={"server": config.PROXY} if config.PROXY else None,
    )
    # block images/fonts: faster and lighter on the target
    ctx.route("**/*.{png,jpg,jpeg,gif,svg,woff,woff2}", lambda route: route.abort())
    return ctx.new_page()


def scrape_js_pages(page, max_pages: int | None = None) -> list[dict]:
    page.goto(config.QUOTES_BASE + "js/")
    quotes, n = [], 0
    while True:
        n += 1
        page.wait_for_selector("div.quote")
        quotes.extend(parse_quotes(page.content(), source="js"))
        log.info("js page %d: total %d quotes", n, len(quotes))
        nxt = page.query_selector("li.next a")
        if not nxt or (max_pages and n >= max_pages):
            break
        nxt.click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(random.randint(300, 800))
    return quotes


def scrape_infinite_scroll(page, max_rounds: int = 30) -> list[dict]:
    page.goto(config.QUOTES_BASE + "scroll")
    page.wait_for_selector("div.quote")
    last = -1
    for _ in range(max_rounds):
        count = page.locator("div.quote").count()
        if count == last:
            break
        last = count
        page.mouse.wheel(0, 20000)
        try:  # wait for more quotes to be appended
            page.wait_for_function(f"document.querySelectorAll('div.quote').length > {count}", timeout=4000)
        except Exception:
            pass
    quotes = parse_quotes(page.content(), source="scroll")
    log.info("scroll: %d quotes", len(quotes))
    return quotes


def _launch(p, headless: bool):
    """Use BROWSER_CHANNEL if set; otherwise try bundled Chromium, then installed Edge / Chrome."""
    channels = [config.BROWSER_CHANNEL] if config.BROWSER_CHANNEL else [None, "msedge", "chrome"]
    last_exc = None
    for channel in channels:
        try:
            return p.chromium.launch(headless=headless, channel=channel)
        except Exception as exc:  # binary missing or blocked by OS policy
            log.warning("could not launch %s: %s", channel or "bundled chromium", str(exc).splitlines()[0])
            last_exc = exc
    raise last_exc


def scrape_quotes(headless: bool = True) -> list[dict]:
    with sync_playwright() as p:
        browser = _launch(p, headless)
        try:
            page = _new_page(browser)
            return scrape_js_pages(page) + scrape_infinite_scroll(page)
        finally:
            browser.close()
