from __future__ import annotations

import psycopg

from radar import analytics, db, process
from radar.model import FetchResult, RawPosting


def seed(conn: psycopg.Connection, n_jan: int, n_feb: int) -> None:
    posts = []
    for i in range(n_jan + n_feb):
        month = "2026-01-15" if i < n_jan else "2026-02-15"
        py = i % 2 == 0
        text = ("Python and PostgreSQL. " if py else "TypeScript and React. ") + ("Docker. " if i % 4 == 0 else "") + f"Unique words {i} {i * 7919} zzz{i}."
        posts.append(RawPosting("t", str(i), "Senior Engineer" if i % 3 == 0 else "Engineer", f"Co{i}", text, f"https://x/{i}", month))
    rid = db.start_run(conn, "t", "t")
    db.store(conn, rid, "t", None, FetchResult(postings=posts), close_missing=False)
    process.process_derived(conn)
    process.process_clusters(conn)


def test_trends_report_counts_and_hide_shares_for_small_months(conn: psycopg.Connection) -> None:
    seed(conn, 40, 6)
    t = analytics.trends(conn, "Python", min_count=20)
    assert t[0] == {"month": "2026-01", "total": 40, "with_skill": 20, "share": 0.5, "enough": True}
    assert t[1]["total"] == 6 and t[1]["share"] is None and t[1]["enough"] is False and t[1]["with_skill"] == 3


def test_filters_change_the_denominator(conn: psycopg.Connection) -> None:
    seed(conn, 30, 0)
    all_t = analytics.trends(conn, "Python", min_count=1)[0]["total"]
    senior = analytics.trends(conn, "Python", seniority="senior", min_count=1)[0]["total"]
    assert senior == 10 and all_t == 30


def test_duplicates_are_counted_once(conn: psycopg.Connection) -> None:
    text = "Python and PostgreSQL engineer wanted for the payments platform team, building services and pipelines every day."
    rid = db.start_run(conn, "t", "t")
    posts = [RawPosting("t", str(i), "Engineer", "Acme", text, f"https://x/{i}", "2026-01-10") for i in range(3)]
    db.store(conn, rid, "t", None, FetchResult(postings=posts), close_missing=False)
    process.process_derived(conn)
    process.process_clusters(conn)
    assert analytics.trends(conn, "Python", min_count=1)[0]["total"] == 1


def test_cooccurrence_lift(conn: psycopg.Connection) -> None:
    seed(conn, 40, 0)
    r = analytics.cooccurrence(conn, "Python", min_count=1)
    by = {o["skill"]: o for o in r["others"]}
    assert r["with_skill"] == 20
    assert by["PostgreSQL"]["together"] == 20 and by["PostgreSQL"]["lift"] == 2.0  # always together, appears in half of all postings
    assert "TypeScript" not in by
    assert analytics.cooccurrence(conn, "COBOL")["others"] == []


def test_top_skills_and_sources(conn: psycopg.Connection) -> None:
    seed(conn, 10, 0)
    top = analytics.top_skills(conn, 3)
    assert top["total"] == 10 and top["skills"][0]["postings"] >= top["skills"][-1]["postings"]
    assert analytics.sources_status(conn)[0]["open"] == 10


def test_trends_can_be_limited_to_the_latest_months(conn: psycopg.Connection) -> None:
    seed(conn, 30, 30)
    assert [p["month"] for p in analytics.trends(conn, "Python", min_count=1, months=1)] == ["2026-02"]
    assert len(analytics.trends(conn, "Python", min_count=1)) == 2
