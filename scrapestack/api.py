"""FastAPI service exposing the scraped data stored in SQLite.

Run: uvicorn scrapestack.api:app --reload    then open http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query

from . import config
from .storage import connect, run_named_queries

app = FastAPI(title="ScrapeStack API", version="1.0.0",
              description="Books and quotes scraped from the toscrape.com sandbox sites.")


def get_db():
    con = connect(config.DB_PATH)
    try:
        yield con
    finally:
        con.close()


@app.get("/")
def root():
    return {"endpoints": ["/books", "/books/{id}", "/categories", "/quotes", "/stats", "/docs"]}


@app.get("/books")
def list_books(category: str | None = None, min_rating: int | None = Query(None, ge=1, le=5),
               max_price: float | None = Query(None, gt=0), q: str | None = None,
               limit: int = Query(20, ge=1, le=200), offset: int = Query(0, ge=0), con=Depends(get_db)):
    sql, args = "SELECT id, title, category, price, rating, stock, url FROM books WHERE 1=1", []
    if category:
        sql += " AND category = ? COLLATE NOCASE"; args.append(category)
    if min_rating:
        sql += " AND rating >= ?"; args.append(min_rating)
    if max_price:
        sql += " AND price <= ?"; args.append(max_price)
    if q:
        sql += " AND title LIKE ?"; args.append(f"%{q}%")
    total = con.execute(f"SELECT COUNT(*) FROM ({sql})", args).fetchone()[0]
    rows = con.execute(sql + " ORDER BY id LIMIT ? OFFSET ?", [*args, limit, offset]).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [dict(r) for r in rows]}


@app.get("/books/{book_id}")
def get_book(book_id: int, con=Depends(get_db)):
    row = con.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not row:
        raise HTTPException(404, "book not found")
    return dict(row)


@app.get("/categories")
def categories(con=Depends(get_db)):
    rows = con.execute("SELECT category, COUNT(*) AS books FROM books GROUP BY category ORDER BY category")
    return [dict(r) for r in rows]


@app.get("/quotes")
def list_quotes(tag: str | None = None, author: str | None = None,
                limit: int = Query(20, ge=1, le=200), con=Depends(get_db)):
    sql, args = "SELECT DISTINCT q.id, q.text, q.author FROM quotes q LEFT JOIN quote_tags t ON t.quote_id = q.id WHERE 1=1", []
    if tag:
        sql += " AND t.tag = ?"; args.append(tag.lower())
    if author:
        sql += " AND q.author LIKE ?"; args.append(f"%{author}%")
    rows = con.execute(sql + " ORDER BY q.id LIMIT ?", [*args, limit]).fetchall()
    items = []
    for r in rows:
        tags = [t[0] for t in con.execute("SELECT tag FROM quote_tags WHERE quote_id = ? ORDER BY tag", (r["id"],))]
        items.append({**dict(r), "tags": tags})
    return {"count": len(items), "items": items}


@app.get("/stats")
def stats(con=Depends(get_db)):
    return run_named_queries(con, Path(__file__).with_name("queries.sql"))
