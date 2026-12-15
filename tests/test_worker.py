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
    assert worker.run_once(conn, {"bad": boom}, set()) == []  # a failed job is not retried until someone looks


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
