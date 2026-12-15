"""The scheduler: a job table in Postgres and a worker that claims due jobs with FOR UPDATE SKIP LOCKED.

Several workers can run at once without taking the same job. A failing job backs off exponentially and, after `max_attempts`,
is marked failed (and shows in the run report) without holding up any other source.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import psycopg
from psycopg.types.json import Jsonb

from radar import db
from radar.model import FetchResult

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
            "UPDATE jobs SET state='running' WHERE id IN (SELECT id FROM jobs WHERE state='idle' AND next_run <= now()"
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
            cur.execute("UPDATE jobs SET state='failed', attempts=%s, last_error=%s WHERE id=%s", (attempts, error[:500], job.id))
        else:
            cur.execute(
                "UPDATE jobs SET state='idle', attempts=%s, last_error=%s, next_run=now()+(%s * interval '1 second') WHERE id=%s",
                (attempts, error[:500], base_seconds * 2 ** (attempts - 1), job.id),
            )
    conn.commit()


def run_once(
    conn: psycopg.Connection, adapters: dict[str, Adapter], close_missing: set[str], max_attempts: int = 4, base_seconds: int = 60
) -> list[tuple[Job, str]]:
    """Claim and run every due job. Returns (job, outcome) pairs, outcome being "ok" or the error text."""
    done: list[tuple[Job, str]] = []
    for job in claim(conn, limit=50):
        run_id = db.start_run(conn, job.source, job.target)
        try:
            result = adapters[job.source](job.target, job.params)
            db.store(conn, run_id, job.source, job.target, result, close_missing=job.source in close_missing)
        except Exception as e:  # one failing source must not stop the others
            db.fail_run(conn, run_id, f"{type(e).__name__}: {e}")
            finish_failed(conn, job, f"{type(e).__name__}: {e}", max_attempts, base_seconds)
            done.append((job, f"{type(e).__name__}: {e}"))
        else:
            finish_ok(conn, job)
            done.append((job, "ok"))
    return done
