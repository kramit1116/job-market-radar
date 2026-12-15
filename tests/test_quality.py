import psycopg

from radar import db, process, quality
from radar.model import FetchResult, RawPosting


def ingest(conn: psycopg.Connection, n: int, text: str = "Python and Postgres on Kubernetes", target: str = "acme") -> int:
    rid = db.start_run(conn, "gh", target)
    posts = [
        RawPosting("gh", f"{target}:{i}", f"Engineer {i}", "Acme", f"{text} {i} unique words {i * 7919}", f"https://x/{i}", None, "Berlin, Germany") for i in range(n)
    ]
    db.store(conn, rid, "gh", target, FetchResult(postings=posts), close_missing=True)
    process.process_derived(conn)
    process.process_clusters(conn)
    return rid


def failed(checks: list[quality.Check]) -> set[str]:
    return {c.name for c in checks if not c.ok}


def test_a_healthy_run_passes_every_check(conn: psycopg.Connection) -> None:
    ingest(conn, 10)
    rid = ingest(conn, 10)
    assert failed(quality.run_checks(conn, rid)) == set()


def test_a_run_that_returns_a_fraction_of_the_usual_postings_fails_the_volume_check(conn: psycopg.Connection) -> None:
    for _ in range(3):
        ingest(conn, 20)
    rid = ingest(conn, 4)  # the source suddenly lists 4 instead of 20
    assert "volume against history" in failed(quality.run_checks(conn, rid))


def test_postings_without_any_skill_fail_the_skill_check(conn: psycopg.Connection) -> None:
    rid = ingest(conn, 10, text="We sell insurance and need friendly people for the front desk")
    assert "share of postings without skills" in failed(quality.run_checks(conn, rid))


def test_schema_events_and_failed_runs_are_reported(conn: psycopg.Connection) -> None:
    rid = db.start_run(conn, "gh", "acme")
    result = FetchResult(changes=[__import__("radar.model", fromlist=["SchemaChange"]).SchemaChange("gh", "unknown_field", "x", "y")])
    db.store(conn, rid, "gh", "acme", result, close_missing=False)
    assert "no schema changes" in failed(quality.run_checks(conn, rid))
    bad = db.start_run(conn, "gh", "acme")
    db.fail_run(conn, bad, "boom")
    assert "run finished ok" in failed(quality.run_checks(conn, bad))


def test_report_lists_failures_first_class(conn: psycopg.Connection) -> None:
    rid = ingest(conn, 10, text="We sell insurance")
    text = quality.report(quality.run_checks(conn, rid))
    assert "FAIL share of postings without skills" in text
