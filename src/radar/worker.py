"""The scheduler: a job table in Postgres and a worker that claims due jobs with FOR UPDATE SKIP LOCKED.

Several workers can run at once without taking the same job. A failing job backs off exponentially and, after `max_attempts`,
is marked failed (and shows in the run report) without holding up any other source; a failed job is tried again after a
cool-down (`FAILED_RETRY`). A job whose worker died is reclaimed once its lease (`LEASE`) has run out. `serve` is the loop
that `python -m radar.cli worker` runs: jobs, then the derived tables, then the quality checks of every new run.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import psycopg
from psycopg.types.json import Jsonb

from radar import db, log, process, quality, search
from radar.embed import HashingEmbedder
from radar.model import FetchResult

LEASE = "30 minutes"  # a job that has been `running` longer than this belongs to a dead worker
FAILED_RETRY = "6 hours"  # a failed job is tried again after this, so one bad night does not retire a source for good

Adapter = Callable[[str, dict[str, object]], FetchResult]  # (target, params) -> result


@dataclass(frozen=True, slots=True)
class Job:
    id: int
    source: str
    target: str
    params: dict[str, object]
    attempts: int


def add_job(conn: psycopg.Connection, source: str, target: str, every: str, params: dict[str, object] | None = None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO jobs (source, target, params, every) VALUES (%s, %s, %s, %s::interval) ON CONFLICT (source, target) DO NOTHING",
            (source, target, Jsonb(params or {}), every),
        )
    conn.commit()


def claim(conn: psycopg.Connection, limit: int = 1) -> list[Job]:
    """Take due jobs. The row lock is held only for the claim; the state column keeps the job taken afterwards."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE jobs SET state='running', claimed_at=now() WHERE id IN (SELECT id FROM jobs WHERE state IN ('idle', 'failed') AND next_run <= now()"
            " ORDER BY next_run FOR UPDATE SKIP LOCKED LIMIT %s) RETURNING id, source, target, params, attempts",
            (limit,),
        )
        rows = cur.fetchall()
    conn.commit()
    return [Job(r[0], r[1], r[2], r[3], r[4]) for r in rows]


def finish_ok(conn: psycopg.Connection, job: Job) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE jobs SET state='idle', attempts=0, last_error=NULL, next_run=now()+every WHERE id=%s", (job.id,))
    conn.commit()


def finish_failed(conn: psycopg.Connection, job: Job, error: str, max_attempts: int, base_seconds: int) -> None:
    attempts = job.attempts + 1
    with conn.cursor() as cur:
        if attempts >= max_attempts:
            cur.execute(
                "UPDATE jobs SET state='failed', attempts=%s, last_error=%s, next_run=now()+%s::interval WHERE id=%s",
                (attempts, error[:500], FAILED_RETRY, job.id),
            )
        else:
            cur.execute(
                "UPDATE jobs SET state='idle', attempts=%s, last_error=%s, next_run=now()+(%s * interval '1 second') WHERE id=%s",
                (attempts, error[:500], base_seconds * 2 ** (attempts - 1), job.id),
            )
    conn.commit()


def reclaim_stale(conn: psycopg.Connection, lease: str = LEASE) -> int:
    """Give back jobs whose worker died while holding them. Returns how many."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE jobs SET state='idle', attempts=attempts+1, last_error='worker lost: the lease ran out', next_run=now()"
            " WHERE state='running' AND claimed_at < now() - %s::interval",
            (lease,),
        )
        n = cur.rowcount
    conn.commit()
    if n:
        log.event("jobs_reclaimed", count=n)
    return n


def run_once(conn: psycopg.Connection, adapters: dict[str, Adapter], close_missing: set[str], max_attempts: int = 4, base_seconds: int = 60) -> list[tuple[Job, str]]:
    """Claim and run every due job. Returns (job, outcome) pairs, outcome being "ok" or the error text."""
    done: list[tuple[Job, str]] = []
    reclaim_stale(conn)
    for job in claim(conn, limit=50):
        run_id = db.start_run(conn, job.source, job.target)
        started = time.monotonic()
        try:
            result = adapters[job.source](job.target, job.params)
            counts = db.store(conn, run_id, job.source, job.target, result, close_missing=job.source in close_missing)
        except Exception as e:  # one failing source must not stop the others
            db.fail_run(conn, run_id, f"{type(e).__name__}: {e}")
            finish_failed(conn, job, f"{type(e).__name__}: {e}", max_attempts, base_seconds)
            done.append((job, f"{type(e).__name__}: {e}"))
            log.event("run", run=run_id, source=job.source, target=job.target, outcome="failed", error=type(e).__name__, seconds=round(time.monotonic() - started, 2))
        else:
            finish_ok(conn, job)
            done.append((job, "ok"))
            log.event("run", run=run_id, source=job.source, target=job.target, outcome="ok", seconds=round(time.monotonic() - started, 2), **dict(counts))
    return done


def seed_jobs(conn: psycopg.Connection, config: dict[str, list[str]], every: dict[str, str]) -> int:
    """One job per configured target (idempotent: an existing job is left as it is). Returns the number of targets."""
    n = 0
    for source, names in config.items():
        for name in names:
            add_job(conn, source, name, every.get(source, "6 hours"))
            n += 1
    return n


def after_runs(conn: psycopg.Connection, since_run: int) -> dict[str, int]:
    """Rebuild the derived tables for what changed and check every run since `since_run`. Failed checks are logged."""
    derived = process.process_derived(conn)
    clustered = process.process_clusters(conn)
    embedded = search.index_embeddings(conn, HashingEmbedder())
    failed = 0
    for (run_id,) in conn.execute("SELECT id FROM runs WHERE id > %s AND status = 'ok' ORDER BY id", (since_run,)).fetchall():
        for check in quality.run_checks(conn, int(run_id)):
            if not check.ok:
                failed += 1
                log.event("quality_check_failed", run=run_id, check=check.name, detail=check.detail)
    return {"derived": derived, "clustered": clustered, "embedded": embedded, "failed_checks": failed}


def serve(
    conn: psycopg.Connection,
    adapters: dict[str, Adapter],
    close_missing: set[str],
    *,
    sleep: float = 60.0,
    once: bool = False,
    stop: Callable[[], bool] = lambda: False,
) -> None:
    """Run due jobs, process what they stored, sleep, repeat. `once` does a single pass (cron-style use and tests)."""
    while not stop():
        row = conn.execute("SELECT coalesce(max(id), 0) FROM runs").fetchone()
        last = int(row[0]) if row else 0
        conn.commit()
        done = run_once(conn, adapters, close_missing)
        if done:
            log.event("processed", **after_runs(conn, last))
        if once:
            return
        time.sleep(sleep)
