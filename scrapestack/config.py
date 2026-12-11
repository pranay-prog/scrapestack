"""Central settings. Anything sensitive or environment-specific comes from env vars."""
import os
from pathlib import Path

BOOKS_BASE = "https://books.toscrape.com/"
QUOTES_BASE = "https://quotes.toscrape.com/"

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = Path(os.getenv("SCRAPESTACK_OUTPUT", ROOT / "data" / "output"))
DB_PATH = Path(os.getenv("SCRAPESTACK_DB", OUTPUT_DIR / "scrapestack.db"))

# Politeness / anti-bot basics
MIN_DELAY = float(os.getenv("MIN_DELAY", "0.3"))   # seconds between requests (sync)
MAX_DELAY = float(os.getenv("MAX_DELAY", "1.0"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
TIMEOUT = float(os.getenv("TIMEOUT", "20"))
CONCURRENCY = int(os.getenv("CONCURRENCY", "10"))  # async worker limit

# Playwright browser: empty = bundled Chromium (falls back to msedge/chrome); or "msedge" / "chrome"
BROWSER_CHANNEL = os.getenv("BROWSER_CHANNEL") or None

# Optional proxy, e.g. http://user:pass@host:port
PROXY = os.getenv("SCRAPER_PROXY") or None

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:131.0) Gecko/20100101 Firefox/131.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 Edg/130.0",
]
