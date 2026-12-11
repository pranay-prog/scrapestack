"""Command line entry point.

    python -m scrapestack.cli books   [--pages N] [--no-details]
    python -m scrapestack.cli quotes  [--headed]
    python -m scrapestack.cli all
    python -m scrapestack.cli stats
    python -m scrapestack.cli serve   [--port 8000]
"""
from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from . import config


def cmd_books(args) -> None:
    from .books_async import scrape_details
    from .books_scraper import scrape_catalogue
    from .cleaning import clean_books
    from .storage import save_books

    t0 = time.perf_counter()
    listing = scrape_catalogue(max_pages=args.pages)
    t1 = time.perf_counter()
    details = [] if args.no_details else scrape_details([b["url"] for b in listing], args.concurrency)
    t2 = time.perf_counter()
    df = clean_books(listing, details)
    save_books(df)
    print(f"[books] {len(listing)} listed from catalogue in {t1 - t0:.1f}s (sync, polite delays)")
    if details:
        print(f"[books] {len(details)} detail pages in {t2 - t1:.1f}s (async, concurrency={args.concurrency})")
    print(f"[books] saved {len(df)} rows -> {config.OUTPUT_DIR}")


def cmd_quotes(args) -> None:
    from .cleaning import clean_quotes
    from .quotes_dynamic import scrape_quotes
    from .storage import save_quotes

    t0 = time.perf_counter()
    raw = scrape_quotes(headless=not args.headed)
    df = clean_quotes(raw)
    save_quotes(df)
    print(f"[quotes] {len(raw)} raw quotes from /js + /scroll in {time.perf_counter() - t0:.1f}s, "
          f"{len(df)} unique saved -> {config.OUTPUT_DIR}")


def cmd_stats(args) -> None:
    from .storage import connect, run_named_queries

    with connect() as con:
        for name, rows in run_named_queries(con, Path(__file__).with_name("queries.sql")).items():
            print(f"\n== {name} ==")
            if rows:
                cols = list(rows[0])
                widths = [max(len(str(c)), *(len(str(r[c])[:45]) for r in rows)) for c in cols]
                print("  ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
                for r in rows:
                    print("  ".join(str(r[c])[:45].ljust(w) for c, w in zip(cols, widths)))


def cmd_serve(args) -> None:
    import uvicorn
    uvicorn.run("scrapestack.api:app", host=args.host, port=args.port)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="scrapestack", description="Web scraping pipeline demo")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("books", help="scrape books.toscrape.com")
    b.add_argument("--pages", type=int, default=None, help="limit catalogue pages (default: all 50)")
    b.add_argument("--no-details", action="store_true", help="skip async detail-page scraping")
    b.add_argument("--concurrency", type=int, default=config.CONCURRENCY)
    q = sub.add_parser("quotes", help="scrape quotes.toscrape.com (JS + infinite scroll) with Playwright")
    q.add_argument("--headed", action="store_true", help="show the browser")
    a = sub.add_parser("all", help="books + quotes + stats")
    a.add_argument("--pages", type=int, default=None)
    a.add_argument("--concurrency", type=int, default=config.CONCURRENCY)
    a.add_argument("--headed", action="store_true")
    sub.add_parser("stats", help="run analytic SQL over the SQLite DB")
    s = sub.add_parser("serve", help="start the FastAPI server")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request is too noisy
    if args.cmd == "all":
        args.no_details = False
        cmd_books(args); cmd_quotes(args); cmd_stats(args)
    else:
        {"books": cmd_books, "quotes": cmd_quotes, "stats": cmd_stats, "serve": cmd_serve}[args.cmd](args)


if __name__ == "__main__":
    main()
