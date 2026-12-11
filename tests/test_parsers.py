from pathlib import Path

import pandas as pd
import pytest

from scrapestack.cleaning import clean_books, clean_quotes, explode_tags
from scrapestack.parsers import (parse_book_detail, parse_book_listing, parse_price, parse_quotes,
                                 parse_rating, parse_stock)

FIX = Path(__file__).parent / "fixtures"
read = lambda n: (FIX / n).read_bytes().decode("utf-8")


@pytest.mark.parametrize("text,expected", [("£51.77", 51.77), ("Â£13.99", 13.99), ("$ 5", 5.0), ("€3,50", 3.5), ("n/a", None)])
def test_parse_price(text, expected):
    assert parse_price(text) == expected


@pytest.mark.parametrize("text,expected", [("In stock (22 available)", 22), ("Out of stock", 0), ("In stock", 1)])
def test_parse_stock(text, expected):
    assert parse_stock(text) == expected


def test_parse_rating():
    assert parse_rating(["star-rating", "Three"]) == 3
    assert parse_rating(["star-rating"]) is None


def test_book_listing_and_pagination():
    url = "https://books.toscrape.com/catalogue/page-1.html"
    books, nxt = parse_book_listing(read("books_listing.html"), url)
    assert len(books) == 20
    assert nxt == "https://books.toscrape.com/catalogue/page-2.html"
    first = books[0]
    assert first["title"] == "A Light in the Attic"
    assert first["price"] == 51.77 and first["rating"] == 3 and first["in_stock"]
    assert first["url"].startswith("https://books.toscrape.com/catalogue/")


def test_book_detail():
    d = parse_book_detail(read("book_detail.html"), "https://x/")
    assert d["category"] == "Poetry"
    assert d["upc"] == "a897fe39b1053632"
    assert d["stock"] == 22 and d["price"] == 51.77 and d["rating"] == 3
    assert d["description"]


def test_quotes():
    qs = parse_quotes(read("quotes_page.html"), source="test")
    assert len(qs) == 10
    assert qs[0]["author"] == "Albert Einstein"
    assert "change" in qs[0]["tags"]
    assert not qs[0]["text"].startswith("“")


def test_clean_quotes_dedupes_across_sources():
    raw = [{"text": "Hi", "author": "A", "tags": ["X", "y"], "source": "js"},
           {"text": "Hi", "author": "A", "tags": ["x", "y"], "source": "scroll"}]
    df = clean_quotes(raw)
    assert len(df) == 1 and df.loc[0, "sources"] == "js,scroll"
    assert df.loc[0, "tags"] == ["x", "y"]
    assert list(explode_tags(df)["tag"]) == ["x", "y"]


def test_clean_books_merges_and_bands():
    listing = [{"title": " T ", "url": "u1", "price": 12.5, "rating": 4, "in_stock": True, "image_url": ""},
               {"title": "T", "url": "u1", "price": 12.5, "rating": 4, "in_stock": True, "image_url": ""}]
    details = [{"url": "u1", "title": "T", "category": "Poetry", "stock": 3, "num_reviews": 0, "price": 12.5, "rating": 4}]
    df = clean_books(listing, details)
    assert len(df) == 1
    assert df.loc[0, "title"] == "T" and df.loc[0, "category"] == "Poetry"
    assert df.loc[0, "price_band"] == "<20"
