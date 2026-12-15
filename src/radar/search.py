"""Keyword (Postgres full text), vector (cosine over stored embeddings) and hybrid (reciprocal rank fusion) search."""

from __future__ import annotations

import numpy as np
import psycopg

from radar.embed import Embedder

Key = tuple[str, str]  # (source, external_id)

FTS_VECTOR = "(setweight(to_tsvector('english', r.title), 'A') || setweight(to_tsvector('english', r.company), 'B') || setweight(to_tsvector('english', r.text), 'C'))"


def keyword(conn: psycopg.Connection, query: str, k: int = 20) -> list[Key]:
    """Only open postings, and only one posting for each group of duplicates (its representative). `websearch_to_tsquery` takes user text safely (quotes, minus, or); `ts_rank_cd` rewards covering terms close together."""
    cur = conn.execute(
        f"SELECT source, external_id FROM raw_postings r LEFT JOIN clusters c USING (source, external_id)"
        f" WHERE r.closed_at IS NULL AND COALESCE(c.is_representative, true) AND {FTS_VECTOR} @@ websearch_to_tsquery('english', %s)"
        f" ORDER BY ts_rank_cd({FTS_VECTOR}, websearch_to_tsquery('english', %s), 1) DESC, source, external_id LIMIT %s",
        (query, query, k),
    )
    return [(r[0], r[1]) for r in cur.fetchall()]


def index_embeddings(conn: psycopg.Connection, embedder: Embedder, batch: int = 64) -> int:
    """Embed title plus the start of the description for postings that have no vector from this model yet."""
    rows = conn.execute(
        "SELECT r.source, r.external_id, r.title, r.text FROM raw_postings r LEFT JOIN embeddings e"
        " ON e.source = r.source AND e.external_id = r.external_id AND e.model = %s WHERE e.source IS NULL",
        (embedder.name,),
    ).fetchall()
    for i in range(0, len(rows), batch):
        chunk = rows[i : i + batch]
        vecs = embedder.encode([f"{t}\n{x[:2000]}" for _, _, t, x in chunk])
        with conn.cursor() as cur:
            for (s, e, _, _), v in zip(chunk, vecs, strict=True):
                cur.execute("INSERT INTO embeddings (source, external_id, model, vec) VALUES (%s,%s,%s,%s)", (s, e, embedder.name, v.tolist()))
    conn.commit()
    return len(rows)


def vector(conn: psycopg.Connection, embedder: Embedder, query: str, k: int = 20) -> list[Key]:
    """Exact cosine similarity over all stored vectors (brute force: fine to tens of thousands of postings; the compose file
    adds pgvector with HNSW for more, and the stored vectors are the same)."""
    rows = conn.execute(
        "SELECT e.source, e.external_id, e.vec FROM embeddings e JOIN raw_postings r USING (source, external_id)"
        " LEFT JOIN clusters c USING (source, external_id) WHERE e.model = %s AND r.closed_at IS NULL AND COALESCE(c.is_representative, true)",
        (embedder.name,),
    ).fetchall()
    if not rows:
        return []
    mat = np.asarray([r[2] for r in rows], dtype=np.float32)
    q = embedder.encode([query])[0]
    sims = mat @ q
    order = sorted(range(len(rows)), key=lambda i: (-float(sims[i]), rows[i][0], rows[i][1]))[:k]
    return [(rows[i][0], rows[i][1]) for i in order if sims[i] > 0]


def rrf(rankings: list[list[Key]], k: int = 20, c: int = 60) -> list[Key]:
    """Reciprocal rank fusion: score = sum of 1/(c + rank). It needs no score scaling and no training data."""
    score: dict[Key, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking, start=1):
            score[key] = score.get(key, 0.0) + 1.0 / (c + rank)
    return sorted(score, key=lambda x: (-score[x], x))[:k]


def hybrid(conn: psycopg.Connection, embedder: Embedder, query: str, k: int = 20, depth: int = 50) -> list[Key]:
    return rrf([keyword(conn, query, depth), vector(conn, embedder, query, depth)], k)
