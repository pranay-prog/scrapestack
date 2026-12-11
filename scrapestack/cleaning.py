"""pandas cleaning / enrichment."""
from __future__ import annotations

import pandas as pd


def clean_books(listing: list[dict], details: list[dict]) -> pd.DataFrame:
    lst = pd.DataFrame(listing)
    det = pd.DataFrame(details)
    df = lst.merge(det.drop(columns=["title", "price", "rating"], errors="ignore"), on="url", how="left") \
        if not det.empty else lst
    df = df.drop_duplicates(subset="url").reset_index(drop=True)
    for col in ("title", "category", "description"):
        if col in df:
            df[col] = df[col].fillna("").astype(str).str.strip()
    df["price"] = pd.to_numeric(df["price"], errors="coerce").round(2)
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce").astype("Int64")
    if "stock" in df:
        df["stock"] = pd.to_numeric(df["stock"], errors="coerce").fillna(0).astype(int)
    if "num_reviews" in df:
        df["num_reviews"] = pd.to_numeric(df["num_reviews"], errors="coerce").fillna(0).astype(int)
    df["price_band"] = pd.cut(df["price"], bins=[0, 20, 35, 50, 1000],
                              labels=["<20", "20-35", "35-50", "50+"], right=False).astype(str)
    df.insert(0, "id", range(1, len(df) + 1))
    return df


def clean_quotes(quotes: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(quotes)
    if df.empty:
        return df
    df["text"] = df["text"].str.strip()
    df["author"] = df["author"].str.strip()
    df["tags"] = df["tags"].apply(lambda t: sorted({x.lower() for x in t}))
    # the same quote appears in both /js and /scroll: keep one row and record every source
    df = (df.groupby(["text", "author"], as_index=False, sort=False)
            .agg(tags=("tags", "first"), sources=("source", lambda s: ",".join(sorted(set(s))))))
    df.insert(0, "id", range(1, len(df) + 1))
    df["word_count"] = df["text"].str.split().str.len()
    return df


def explode_tags(quotes_df: pd.DataFrame) -> pd.DataFrame:
    return quotes_df[["id", "tags"]].explode("tags").dropna().rename(columns={"id": "quote_id", "tags": "tag"})
