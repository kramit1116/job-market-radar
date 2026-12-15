import psycopg

from radar import worker
from radar.model import FetchResult, RawPosting
from tests.conftest import ADMIN


def ok_adapter(target: str, params: dict) -> FetchResult:  # type: ignore[type-arg]
    return FetchResult(postings=[RawPosting("a", f"{target}:1", "T", "C", "text", "https://x", None)])


def boom(target: str, params: dict) -> FetchResult:  # type: ignore[type-arg]
    raise RuntimeError("source down")


def test_due_jobs_run_and_are_rescheduled(conn: psycopg.Connection) -> None:
    worker.add_job(conn, "a", "t1", "1 hour")
    out = worker.run_once(conn, {"a": ok_adapter}, set())
    assert [o for _, o in out] == ["ok"]
    assert conn.execute("SELECT state, next_run > now() FROM jobs").fetchone() == ("idle", True)
    assert worker.run_once(conn, {"a": ok_adapter}, set()) == []  # not due again yet
    assert conn.execute("SELECT status, inserted FROM runs").fetchone() == ("ok", 1)


def test_a_failing_source_backs_off_then_is_marked_failed_and_does_not_block_others(conn: psycopg.Connection) -> None:
    worker.add_job(conn, "bad", "t", "1 hour")
    worker.add_job(conn, "a", "t2", "1 hour")
    out = worker.run_once(conn, {"bad": boom, "a": ok_adapter}, set(), max_attempts=3, base_seconds=0)
    assert sorted(o == "ok" for _, o in out) == [False, True]
    for _ in range(2):  # base 0: due again at once
        worker.run_once(conn, {"bad": boom, "a": ok_adapter}, set(), max_attempts=3, base_seconds=0)
    row = conn.execute("SELECT state, attempts, last_error FROM jobs WHERE source = 'bad'").fetchone()
    assert row == ("failed", 3, "RuntimeError: source down")
    assert conn.execute("SELECT count(*) FROM runs WHERE status = 'failed'").fetchone()[0] == 3
    assert worker.run_once(conn, {"bad": boom}, set()) == []  # a failed job waits for its cool-down


def test_two_workers_never_take_the_same_job(conn: psycopg.Connection) -> None:
    for i in range(6):
        worker.add_job(conn, "a", f"t{i}", "1 hour")
    other = psycopg.connect(f"{ADMIN} dbname={conn.info.dbname}".replace("dbname=postgres dbname", "dbname"))  # a second connection to the same database
    try:
        first = worker.claim(conn, limit=4)
        second = worker.claim(other, limit=4)
        assert len(first) == 4 and len(second) == 2
        assert {j.id for j in first}.isdisjoint({j.id for j in second})
    finally:
        other.close()


def test_a_failed_job_is_tried_again_after_the_cool_down(conn: psycopg.Connection) -> None:
    worker.add_job(conn, "bad", "t", "1 hour")
    worker.run_once(conn, {"bad": boom}, set(), max_attempts=1, base_seconds=0)
    assert conn.execute("SELECT state FROM jobs").fetchone() == ("failed",)
    conn.execute("UPDATE jobs SET next_run = now() - interval '1 minute'")
    conn.commit()
    out = worker.run_once(conn, {"bad": ok_adapter}, set())
    assert [o for _, o in out] == ["ok"]
    assert conn.execute("SELECT state, attempts FROM jobs").fetchone() == ("idle", 0)


def test_a_job_held_by_a_dead_worker_is_reclaimed(conn: psycopg.Connection) -> None:
    worker.add_job(conn, "a", "t", "1 hour")
    assert len(worker.claim(conn)) == 1  # the worker takes it and dies
    assert worker.run_once(conn, {"a": ok_adapter}, set()) == []  # still within the lease: someone may be working on it
    conn.execute("UPDATE jobs SET claimed_at = now() - interval '2 hours'")
    conn.commit()
    out = worker.run_once(conn, {"a": ok_adapter}, set())
    assert [o for _, o in out] == ["ok"]


def test_serve_runs_jobs_then_processes_and_checks(conn: psycopg.Connection, caplog) -> None:  # type: ignore[no-untyped-def]
    import json
    import logging

    caplog.set_level(logging.INFO, logger="radar")
    worker.seed_jobs(conn, {"a": ["t1", "t2"]}, {"a": "1 hour"})
    worker.serve(conn, {"a": ok_adapter}, set(), once=True)
    assert conn.execute("SELECT count(*) FROM raw_postings").fetchone()[0] == 2
    assert conn.execute("SELECT count(*) FROM derived").fetchone()[0] == 2  # processing ran after the jobs
    events = [json.loads(r.message) for r in caplog.records if r.name == "radar"]
    assert [e["event"] for e in events].count("run") == 2 and "processed" in {e["event"] for e in events}
    run = next(e for e in events if e["event"] == "run")
    assert {"run", "source", "target", "outcome", "seconds", "seen", "inserted"} <= set(run)
    worker.serve(conn, {"a": ok_adapter}, set(), once=True)  # nothing due: a second pass changes nothing
    assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 2
