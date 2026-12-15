from __future__ import annotations

import math

import psycopg
import pytest

from radar import db, embed, metrics, search
from radar.model import FetchResult, RawPosting


def load(conn: psycopg.Connection, rows: list[tuple[str, str, str]]) -> None:
    posts = [RawPosting("t", str(i), t, "Acme", x, f"https://x/{i}", None) for i, (t, x, _) in enumerate(rows)]
    rid = db.start_run(conn, "t", "t")
    db.store(conn, rid, "t", None, FetchResult(postings=posts), close_missing=False)


ROWS = [
    ("Backend Engineer", "We build payment services in Go and PostgreSQL. Kubernetes experience helps.", ""),
    ("Data Scientist", "Train machine learning models in Python with PyTorch and evaluate them.", ""),
    ("Frontend Engineer", "React and TypeScript single page applications, design systems.", ""),
    ("Machine Learning Engineer", "Deploy deep learning models with PyTorch and Kubernetes at scale.", ""),
]


def test_keyword_search_ranks_title_matches_and_handles_odd_input(conn: psycopg.Connection) -> None:
    load(conn, ROWS)
    assert search.keyword(conn, "pytorch") == [("t", "1"), ("t", "3")]  # equal rank: ordered by id
    assert search.keyword(conn, "frontend")[0] == ("t", "2")
    assert search.keyword(conn, '"unterminated OR -') == []  # user text never raises a syntax error
    assert search.keyword(conn, "") == []


def test_a_closed_posting_is_not_found(conn: psycopg.Connection) -> None:
    load(conn, ROWS)
    conn.execute("UPDATE raw_postings SET closed_at = now() WHERE external_id = '2'")
    assert ("t", "2") not in search.keyword(conn, "react typescript")


def test_vector_search_finds_overlapping_text_and_indexing_is_incremental(conn: psycopg.Connection) -> None:
    load(conn, ROWS)
    e = embed.HashingEmbedder(256)
    assert search.index_embeddings(conn, e) == 4
    assert search.index_embeddings(conn, e) == 0
    assert search.vector(conn, e, "machine learning pytorch models", 2)[0] in {("t", "3"), ("t", "1")}
    assert search.vector(conn, e, "react typescript", 1) == [("t", "2")]


def test_hashing_embedder_is_deterministic_and_normalised() -> None:
    e = embed.HashingEmbedder(128)
    a, b = e.encode(["Python and SQL"]), e.encode(["Python and SQL"])
    assert (a == b).all()
    assert abs(float((a[0] ** 2).sum()) - 1.0) < 1e-5
    assert float(e.encode([""])[0].sum()) == 0.0


def test_rrf_prefers_documents_both_methods_like() -> None:
    a = [("t", "1"), ("t", "2"), ("t", "3")]
    b = [("t", "3"), ("t", "2"), ("t", "9")]
    assert search.rrf([a, b], 3) == [("t", "3"), ("t", "2"), ("t", "1")]  # 3 is first and last-but-one, 2 is second in both
    assert search.rrf([a], 5) == a


def test_ndcg_known_values() -> None:
    grades = {"a": 3, "b": 2, "c": 0}
    assert metrics.ndcg_at_k(["a", "b"], grades) == pytest.approx(1.0)
    worse = metrics.ndcg_at_k(["b", "a"], grades)
    assert 0 < worse < 1
    assert metrics.ndcg_at_k(["x", "y"], grades) == 0.0
    assert metrics.ndcg_at_k(["a"], {}) == 0.0
    expect = ((2**2 - 1) / 1 + (2**3 - 1) / math.log2(3)) / ((2**3 - 1) / 1 + (2**2 - 1) / math.log2(3))
    assert worse == pytest.approx(expect)


def test_paired_bootstrap_detects_a_clear_difference_and_a_null() -> None:
    a = [0.9, 0.8, 0.85, 0.95, 0.9, 0.88, 0.92, 0.8]
    b = [0.3, 0.4, 0.35, 0.5, 0.2, 0.4, 0.3, 0.45]
    r = metrics.paired_bootstrap(a, b)
    assert r["lo"] > 0
    same = metrics.paired_bootstrap(a, a)
    assert same["mean_diff"] == 0 and same["lo"] == 0 == same["hi"]


def test_search_returns_one_posting_for_each_group_of_duplicates(conn: psycopg.Connection) -> None:
    from radar import process

    text = "Senior Site Reliability Engineer. We run Kubernetes and Terraform on AWS and need someone to keep the platform reliable every day of the week."
    posts = [RawPosting("t", str(i), "Senior Site Reliability Engineer", "Acme", text, f"https://x/{i}", None, f"City {i}") for i in range(3)]
    rid = db.start_run(conn, "t", "t")
    db.store(conn, rid, "t", None, FetchResult(postings=posts), close_missing=False)
    process.process_clusters(conn)
    e = embed.HashingEmbedder(256)
    search.index_embeddings(conn, e)
    assert len(search.keyword(conn, "site reliability engineer")) == 1
    assert len(search.vector(conn, e, "site reliability engineer")) == 1
