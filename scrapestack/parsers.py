"""Pure parsing functions (BeautifulSoup + regex). No network here, so they are unit-tested."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

PRICE_RE = re.compile(r"(?P<currency>[£$€])\s*(?P<amount>\d+(?:[.,]\d{1,2})?)")
STOCK_RE = re.compile(r"\((\d+)\s+available\)", re.I)
RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
WHITESPACE_RE = re.compile(r"\s+")


def clean_text(text: str | None) -> str:
    return WHITESPACE_RE.sub(" ", text or "").strip()


def parse_price(text: str) -> float | None:
    """'£51.77' -> 51.77 ; also handles stray encoding junk like 'Â£51.77'."""
    m = PRICE_RE.search(text or "")
    return float(m.group("amount").replace(",", ".")) if m else None


def parse_stock(text: str) -> int:
    """'In stock (22 available)' -> 22 ; 'Out of stock' -> 0."""
    m = STOCK_RE.search(text or "")
    if m:
        return int(m.group(1))
    return 0 if "out of stock" in (text or "").lower() else 1


def parse_rating(class_list: list[str]) -> int | None:
    """['star-rating', 'Three'] -> 3"""
    for cls in class_list or []:
        if cls in RATING_WORDS:
            return RATING_WORDS[cls]
    return None


try:  # lxml is much faster; fall back to the stdlib parser if it is unavailable
    import lxml  # noqa: F401
    _PARSER = "lxml"
except ImportError:  # pragma: no cover
    _PARSER = "html.parser"


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, _PARSER)


# ---------- books.toscrape.com ----------

def parse_book_listing(html: str, page_url: str) -> tuple[list[dict], str | None]:
    """Return (books on this catalogue page, absolute URL of next page or None)."""
    soup = soup_of(html)
    books = []
    for art in soup.select("article.product_pod"):
        a = art.select_one("h3 a")
        books.append({
            "title": clean_text(a["title"]),
            "url": urljoin(page_url, a["href"]),
            "price": parse_price(art.select_one(".price_color").get_text()),
            "rating": parse_rating(art.select_one("p.star-rating")["class"]),
            "in_stock": "in stock" in art.select_one(".availability").get_text().lower(),
            "image_url": urljoin(page_url, art.select_one("img")["src"]),
        })
    nxt = soup.select_one("li.next a")
    return books, (urljoin(page_url, nxt["href"]) if nxt else None)


def parse_book_detail(html: str, url: str) -> dict:
    soup = soup_of(html)
    table = {clean_text(th.get_text()): clean_text(td.get_text())
             for th, td in (row.find_all(["th", "td"]) for row in soup.select("table.table tr"))}
    crumbs = soup.select("ul.breadcrumb li a")
    desc = soup.select_one("#product_description + p")
    return {
        "url": url,
        "title": clean_text(soup.select_one(".product_main h1").get_text()),
        "category": clean_text(crumbs[-1].get_text()) if len(crumbs) >= 3 else None,
        "upc": re.sub(r"[^0-9a-f]", "", table.get("UPC", "").lower()) or None,
        "price": parse_price(table.get("Price (incl. tax)", "")),
        "price_excl_tax": parse_price(table.get("Price (excl. tax)", "")),
        "stock": parse_stock(table.get("Availability", "")),
        "num_reviews": int(table.get("Number of reviews", "0") or 0),
        "rating": parse_rating(soup.select_one(".product_main p.star-rating")["class"]),
        "description": clean_text(desc.get_text()) if desc else "",
    }


# ---------- quotes.toscrape.com ----------

def parse_quotes(html: str, source: str = "") -> list[dict]:
    soup = soup_of(html)
    out = []
    for q in soup.select("div.quote"):
        text = clean_text(q.select_one("span.text").get_text())
        out.append({
            "text": text.strip("“”\""),
            "author": clean_text(q.select_one(".author").get_text()),
            "tags": [clean_text(t.get_text()) for t in q.select(".tag")],
            "source": source,
        })
    return out
