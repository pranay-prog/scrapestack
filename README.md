# ScrapeStack 🕷️

An end-to-end web scraping pipeline in Python. It **crawls** static and JavaScript-rendered sites, **cleans** the data with pandas, **stores** it as CSV, JSON and SQLite, and **serves** it through a FastAPI REST API. Everything runs locally or with Docker.

Targets are the public scraping sandboxes [books.toscrape.com](https://books.toscrape.com) and [quotes.toscrape.com](https://quotes.toscrape.com). They are built for practice, so the project is legal and reproducible.

| | Result of one full run |
|---|---|
| 📚 Books | **1,000 books** from 50 paginated catalogue pages + 1,000 detail pages (category, UPC, stock, description) |
| 💬 Quotes | **100 unique quotes** from a JS-rendered site (10 pages) and an infinite-scroll page, de-duplicated across both |
| ⚡ Async speed-up | 1,000 detail pages in **~48 s** with asyncio (≈ 21 pages/s) vs. ≈ 0.85 pages/s for the polite sync crawler |
| 🧪 Tests | 14 offline pytest tests on saved HTML fixtures |

---

## Tech stack → where it is used

| Skill | Implementation |
|---|---|
| **requests + BeautifulSoup** | [`http_client.py`](scrapestack/http_client.py), [`parsers.py`](scrapestack/parsers.py), [`books_scraper.py`](scrapestack/books_scraper.py) |
| **Playwright (dynamic pages)** | [`quotes_dynamic.py`](scrapestack/quotes_dynamic.py): waits for JS-injected DOM, clicks *Next*, handles **infinite scroll** until no new items load; blocks images/fonts to save bandwidth |
| **Pagination** | 3 styles: "next" links (books), JS button clicks (quotes `/js/`), scroll-triggered loading (quotes `/scroll`) |
| **Anti-bot basics** | rotating User-Agents + browser-like headers, random delays/jitter, retries with exponential backoff on 429/5xx (honours `Retry-After`), optional proxy (`SCRAPER_PROXY`), `robots.txt` check |
| **regex** | prices (`£51.77` → `51.77`, survives encoding junk like `Â£`), stock (`In stock (22 available)` → `22`), UPC clean-up, whitespace normalisation |
| **pandas** | [`cleaning.py`](scrapestack/cleaning.py): merge listing + detail data, dedupe, type coercion, derived `price_band`, tag normalisation and explode |
| **SQL** | SQLite schema with constraints and indexes in [`storage.py`](scrapestack/storage.py); analytic queries in [`queries.sql`](scrapestack/queries.sql) (GROUP BY, JOIN, filters) |
| **CSV / JSON / DB** | every run writes `books.csv/json`, `quotes.csv/json` and `scrapestack.db` |
| **asyncio** | [`books_async.py`](scrapestack/books_async.py): `httpx.AsyncClient` + `Semaphore` concurrency limit + jitter + retries |
| **FastAPI** | [`api.py`](scrapestack/api.py): filtering, pagination, 404s, Swagger docs at `/docs` |
| **Docker** | [`Dockerfile`](Dockerfile) (Playwright base image) + [`docker-compose.yml`](docker-compose.yml) (scrape job → API, shared volume) |
| **Testing / Git** | `pytest` with no network needed; small, focused commits |

## Architecture

```
            ┌───────────────────────┐    ┌─────────────────────┐
 books  ──▶ │ sync crawler          │──▶ │ async detail scraper │──┐
 site       │ requests + BS4        │    │ asyncio + httpx      │  │
            └───────────────────────┘    └─────────────────────┘  │   ┌──────────┐   ┌──────────────┐   ┌──────────┐
                                                                    ├──▶│ pandas   │──▶│ CSV / JSON / │──▶│ FastAPI  │
            ┌───────────────────────┐                               │   │ cleaning │   │ SQLite       │   │ REST API │
 quotes ──▶ │ Playwright            │───────────────────────────────┘   └──────────┘   └──────────────┘   └──────────┘
 site       │ JS pages + inf. scroll│
            └───────────────────────┘
```

## Quick start

```bash
git clone https://github.com/<your-username>/scrapestack.git
cd scrapestack
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

python -m scrapestack.cli all        # scrape books + quotes, then print SQL stats
python -m scrapestack.cli serve      # API on http://127.0.0.1:8000/docs
pytest -q                            # offline tests
```

Other commands:

```bash
python -m scrapestack.cli books --pages 3 --no-details   # quick partial crawl
python -m scrapestack.cli books --concurrency 20         # tune async workers
python -m scrapestack.cli quotes --headed                # watch the browser work
python -m scrapestack.cli stats                          # run queries.sql
```

### With Docker

```bash
docker compose up --build    # runs the scraper once, then serves the API on :8000
```

### Configuration (env vars)

| Variable | Default | Purpose |
|---|---|---|
| `MIN_DELAY` / `MAX_DELAY` | `0.3` / `1.0` | random delay window between sync requests (s) |
| `CONCURRENCY` | `10` | async worker limit |
| `MAX_RETRIES` | `3` | retries with exponential backoff |
| `SCRAPER_PROXY` | — | e.g. `http://user:pass@host:port` (used by requests, httpx and Playwright) |
| `BROWSER_CHANNEL` | — | `msedge` / `chrome` to use an installed browser; by default the bundled Chromium is tried first, then Edge, then Chrome |
| `SCRAPESTACK_OUTPUT` | `data/output` | output folder |

## Sample output

Full outputs are git-ignored; small samples are committed in [`data/sample/`](data/sample).

**`books_sample.csv`** (first rows, long columns trimmed)

| id | title | price | rating | category | upc | stock | price_band |
|---|---|---|---|---|---|---|---|
| 1 | A Light in the Attic | 51.77 | 3 | Poetry | a897fe39b1053632 | 22 | 50+ |
| 2 | Tipping the Velvet | 53.74 | 1 | Historical Fiction | 90fa61229261140a | 20 | 50+ |
| 3 | Soumission | 50.10 | 1 | Fiction | 6957f44c3847a760 | 20 | 50+ |

**`quotes_sample.json`**

```json
{
  "id": 1,
  "text": "The world as we have created it is a process of our thinking. It cannot be changed without changing our thinking.",
  "author": "Albert Einstein",
  "tags": ["change", "deep-thoughts", "thinking", "world"],
  "sources": "js,scroll",
  "word_count": 21
}
```

**SQL analytics** (`python -m scrapestack.cli stats`, full output in [`stats.txt`](data/sample/stats.txt))

```
== best_value_books ==            (5-star, in stock, cheapest first)
title                               category        price  rating  stock
An Abundance of Katherines          Young Adult     10.0   5       5
Greek Mythic History                Default         10.23  5       14
The Power Greens Cookbook: 140 ...  Food and Drink  11.05  5       5

== top_tags ==
tag            quotes
love           14
inspirational  13
life           13
```

**API**: `GET /books?min_rating=5&max_price=15&limit=3` ([full response](data/sample/api_books_response.json))

```json
{
  "total": 23, "limit": 3, "offset": 0,
  "items": [
    {"id": 81, "title": "Princess Jellyfish 2-in-1 Omnibus, Vol. 01 ...", "category": "Sequential Art",
     "price": 13.61, "rating": 5, "stock": 16, "url": "https://books.toscrape.com/catalogue/..."}
  ]
}
```

Endpoints: `/books` (filters: `category`, `min_rating`, `max_price`, `q`, `limit`, `offset`), `/books/{id}`, `/categories`, `/quotes` (`tag`, `author`), `/stats`, `/docs`.

## Problems solved along the way

- **Mojibake in titles** (`Entrepreneurâ€™s`): the server sends no charset, so `requests` assumed ISO-8859-1. The client now defaults to UTF-8 when the header has no charset.
- **Same data from two sources**: quotes appear on both `/js/` and `/scroll`. pandas groups them by `(text, author)` and records every source.
- **Infinite scroll end detection**: the scraper keeps scrolling while the quote count grows (`wait_for_function`) and stops when it stays the same.
- **Browser blocked by OS policy**: if the bundled Chromium can't start, the scraper falls back to the installed Edge or Chrome.
- **Windows long paths**: compiled wheels such as lxml can fail to load from very deep folders. The parser falls back to `html.parser` if lxml is unavailable.

## Project layout

```
scrapestack/
├── scrapestack/
│   ├── config.py          settings & env vars
│   ├── http_client.py     polite requests session (headers, delays, retries, proxy, robots.txt)
│   ├── parsers.py         BeautifulSoup + regex parsing (pure, unit-tested)
│   ├── books_scraper.py   sync paginated crawler
│   ├── books_async.py     asyncio detail scraper
│   ├── quotes_dynamic.py  Playwright: JS pages + infinite scroll
│   ├── cleaning.py        pandas transforms
│   ├── storage.py         CSV / JSON / SQLite
│   ├── queries.sql        analytic SQL
│   ├── api.py             FastAPI app
│   └── cli.py             command line
├── tests/                 pytest + HTML fixtures
├── data/sample/           committed sample output
├── Dockerfile, docker-compose.yml, requirements.txt
```

## Ethics

The project only scrapes sites built for scraping practice. It checks `robots.txt`, rate-limits itself (random delays plus a concurrency cap), identifies itself with normal browser headers, and doesn't load images in the headless browser. Use the same care with any real website, and respect its terms of service.
