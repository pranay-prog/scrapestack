"""Persist DataFrames to CSV, JSON and SQLite."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from . import config
from .cleaning import explode_tags

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, url TEXT UNIQUE NOT NULL, category TEXT,
    upc TEXT, price REAL, price_excl_tax REAL, price_band TEXT, rating INTEGER,
    in_stock INTEGER, stock INTEGER, num_reviews INTEGER, image_url TEXT, description TEXT
);
CREATE TABLE IF NOT EXISTS quotes (
    id INTEGER PRIMARY KEY, text TEXT NOT NULL, author TEXT NOT NULL, sources TEXT, word_count INTEGER,
    UNIQUE(text, author)
);
CREATE TABLE IF NOT EXISTS quote_tags (
    quote_id INTEGER REFERENCES quotes(id), tag TEXT, PRIMARY KEY (quote_id, tag)
);
CREATE INDEX IF NOT EXISTS idx_books_category ON books(category);
CREATE INDEX IF NOT EXISTS idx_tags_tag ON quote_tags(tag);
"""


def connect(db_path: Path = config.DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _upsert(con: sqlite3.Connection, table: str, df: pd.DataFrame, cols: list[str]) -> None:
    cols = [c for c in cols if c in df.columns]
    rows = [tuple(None if pd.isna(v) else (int(v) if isinstance(v, bool) else v) for v in r)
            for r in df[cols].astype(object).itertuples(index=False)]
    sql = f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
    con.executemany(sql, rows)


def save_books(df: pd.DataFrame, out_dir: Path = config.OUTPUT_DIR, db_path: Path = config.DB_PATH) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "books.csv", index=False, encoding="utf-8")
    df.to_json(out_dir / "books.json", orient="records", indent=2, force_ascii=False)
    with connect(db_path) as con:
        con.execute("DELETE FROM books")
        _upsert(con, "books", df, ["id", "title", "url", "category", "upc", "price", "price_excl_tax",
                                   "price_band", "rating", "in_stock", "stock", "num_reviews",
                                   "image_url", "description"])


def save_quotes(df: pd.DataFrame, out_dir: Path = config.OUTPUT_DIR, db_path: Path = config.DB_PATH) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "quotes.csv", index=False, encoding="utf-8")
    (out_dir / "quotes.json").write_text(
        json.dumps(df.to_dict(orient="records"), indent=2, ensure_ascii=False), encoding="utf-8")
    with connect(db_path) as con:
        con.execute("DELETE FROM quote_tags")
        con.execute("DELETE FROM quotes")
        _upsert(con, "quotes", df, ["id", "text", "author", "sources", "word_count"])
        _upsert(con, "quote_tags", explode_tags(df), ["quote_id", "tag"])


def run_named_queries(con: sqlite3.Connection, sql_path: Path) -> dict[str, list[dict]]:
    """queries.sql holds blocks that start with '-- name: <name>'."""
    results, name, buf = {}, None, []
    for line in sql_path.read_text(encoding="utf-8").splitlines() + ["-- name: __end__"]:
        if line.startswith("-- name:"):
            if name and "".join(buf).strip():
                results[name] = [dict(r) for r in con.execute("\n".join(buf)).fetchall()]
            name, buf = line.split(":", 1)[1].strip(), []
        else:
            buf.append(line)
    return results
