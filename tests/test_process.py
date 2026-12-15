import psycopg

from radar import process, skills
from radar.model import FetchResult, RawPosting
from radar import db


def add(conn: psycopg.Connection, *postings: RawPosting) -> None:
    rid = db.start_run(conn, "t", "t")
    db.store(conn, rid, "t", None, FetchResult(postings=list(postings)), close_missing=False)


P1 = RawPosting("t", "1", "Senior Backend Engineer", "Acme", "Python, Postgres and Kubernetes. Remote OK. 8 years of experience.", "https://x/1", None, "Berlin, Germany")
P2 = RawPosting(
    "t", "2", "Senior Backend Engineer", "ACME Inc", "Python, Postgres and Kubernetes. Remote OK. 8 years of experience. Apply now.", "https://x/2", None, "Berlin"
)


def test_derived_rows_are_built_and_not_rebuilt_without_a_reason(conn: psycopg.Connection) -> None:
    add(conn, P1, P2)
    assert process.process_derived(conn) == 2
    row = conn.execute("SELECT skills, seniority, work_mode, country FROM derived WHERE external_id = '1'").fetchone()
    assert row == (["Python", "PostgreSQL", "Kubernetes"], "senior", "remote", "DE")
    assert process.process_derived(conn) == 0  # same versions, same content: nothing to do


def test_a_new_taxonomy_version_rebuilds_derived_rows(conn: psycopg.Connection) -> None:
    add(conn, P1)
    process.process_derived(conn)
    tax = skills.default_taxonomy()
    newer = skills.Taxonomy(tax.version + 1, [s for s in tax.skills if s.name != "Kubernetes"], [(s, p) for s, p in tax.patterns if s.name != "Kubernetes"])
    assert process.process_derived(conn, newer) == 1
    row = conn.execute("SELECT skills, versions->>'taxonomy' FROM derived").fetchone()
    assert row == (["Python", "PostgreSQL"], "2")


def test_a_changed_posting_is_reprocessed(conn: psycopg.Connection) -> None:
    add(conn, P1)
    process.process_derived(conn)
    add(conn, RawPosting("t", "1", "Senior Backend Engineer", "Acme", "Now we use Go with Kubernetes and gRPC.", "https://x/1", None, "Berlin"))
    assert process.process_derived(conn) == 1
    assert conn.execute("SELECT skills FROM derived").fetchone() == (["Go", "Kubernetes", "gRPC"],)


def test_clusters_pick_the_first_seen_as_representative(conn: psycopg.Connection) -> None:
    add(conn, P1)
    add(conn, P2)
    assert process.process_clusters(conn) == 2
    rows = conn.execute("SELECT external_id, cluster_id, is_representative FROM clusters ORDER BY 1").fetchall()
    assert rows == [("1", "t:1", True), ("2", "t:1", False)]
    assert process.process_clusters(conn) == 0
