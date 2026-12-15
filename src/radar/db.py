from __future__ import annotations

from collections import Counter
from importlib import resources

import psycopg
from psycopg.types.json import Jsonb

from radar import log
from radar.model import FetchResult


def connect(dsn: str) -> psycopg.Connection:
    return psycopg.connect(dsn, autocommit=False)


def migrate(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        steps = (
            ("001_core.sql", "public.raw_postings"),
            ("002_derived.sql", "public.derived"),
            ("003_search.sql", "public.embeddings"),
            ("004_job_lease.sql", "public.jobs_state_next"),
        )
        for name, marker in steps:
            cur.execute("SELECT to_regclass(%s)", (marker,))
            row = cur.fetchone()
            if not (row and row[0]):
                cur.execute(resources.files("radar.sql").joinpath(name).read_text())
    conn.commit()


def start_run(conn: psycopg.Connection, source: str, target: str) -> int:
    with conn.cursor() as cur:
        cur.execute("INSERT INTO runs (source, target) VALUES (%s, %s) RETURNING id", (source, target))
        row = cur.fetchone()
    assert row is not None
    conn.commit()
    return int(row[0])


def store(conn: psycopg.Connection, run_id: int, source: str, target_prefix: str | None, result: FetchResult, close_missing: bool) -> Counter[str]:
    """Write one fetch. Idempotent: a posting is keyed by (source, external_id) and rewritten only when its content hash changed.

    `close_missing`: for sources that list a whole board (ATS), a posting of this board that was not in the listing is marked
    closed; HN threads are never closed. Re-running the same listing changes nothing but `last_seen_run`.
    """
    counts: Counter[str] = Counter()
    with conn.cursor() as cur:
        for p in result.postings:
            cur.execute("SELECT content_hash, closed_at FROM raw_postings WHERE source = %s AND external_id = %s", (p.source, p.external_id))
            row = cur.fetchone()
            counts["seen"] += 1
            if row is None:
                cur.execute(
                    "INSERT INTO raw_postings (source, external_id, title, company, location, text, url, published, extra, content_hash, last_seen_run)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        p.source,
                        p.external_id,
                        p.title,
                        p.company,
                        p.location,
                        p.text,
                        p.url,
                        p.published,
                        Jsonb(p.extra),
                        p.content_hash,
                        run_id,
                    ),
                )
                counts["inserted"] += 1
            elif row[0] != p.content_hash or row[1] is not None:
                cur.execute(
                    "UPDATE raw_postings SET title=%s, company=%s, location=%s, text=%s, url=%s, published=%s, extra=%s, content_hash=%s,"
                    " last_changed=now(), last_seen_run=%s, closed_at=NULL WHERE source=%s AND external_id=%s",
                    (
                        p.title,
                        p.company,
                        p.location,
                        p.text,
                        p.url,
                        p.published,
                        Jsonb(p.extra),
                        p.content_hash,
                        run_id,
                        p.source,
                        p.external_id,
                    ),
                )
                counts["updated"] += 1
            else:
                cur.execute(
                    "UPDATE raw_postings SET last_seen_run=%s WHERE source=%s AND external_id=%s AND last_seen_run IS DISTINCT FROM %s",
                    (run_id, p.source, p.external_id, run_id),
                )
                counts["unchanged"] += 1
        if close_missing and target_prefix is not None:
            why = unsafe_to_close(cur, source, target_prefix, run_id, counts["seen"], result)
            if why is None:
                # compare the prefix literally: LIKE would read `_` and `%` in a board name as wildcards
                cur.execute(
                    "UPDATE raw_postings SET closed_at = now() WHERE source = %s AND left(external_id, length(%s) + 1) = %s || ':'"
                    " AND closed_at IS NULL AND last_seen_run IS DISTINCT FROM %s",
                    (source, target_prefix, target_prefix, run_id),
                )
                counts["closed"] = cur.rowcount
            else:
                counts["close_refused"] = 1
                log.event("close_refused", source=source, target=target_prefix, run=run_id, reason=why)
        for c in result.changes:
            cur.execute(
                "INSERT INTO schema_events (run_id, source, kind, field, example) VALUES (%s,%s,%s,%s,%s)",
                (run_id, c.source, c.kind, c.field, c.example),
            )
        for c in result.changes:
            log.event("schema_change", run=run_id, source=c.source, kind=c.kind, field=c.field)
        counts["skipped"] = result.skipped
        cur.execute(
            "UPDATE runs SET status='ok', finished_at=now(), seen=%s, inserted=%s, updated=%s, unchanged=%s, closed=%s, skipped=%s WHERE id=%s",
            (counts["seen"], counts["inserted"], counts["updated"], counts["unchanged"], counts["closed"], counts["skipped"], run_id),
        )
    conn.commit()
    return counts


MIN_VOLUME_RATIO = 0.5


def unsafe_to_close(cur: psycopg.Cursor, source: str, target: str, run_id: int, seen: int, result: FetchResult) -> str | None:
    """Why a listing must not be taken as "everything else was taken down", or None when closing is safe.

    A broken fetch (a changed response shape, an empty answer, a fraction of the usual size) looks exactly like a board
    that removed all its postings, and closing on it would hide the whole board until the next good run.
    """
    if any(c.kind in ("bad_type", "missing_field") and c.field in ("<root>", "jobs") for c in result.changes):
        return "the response did not have the expected shape"
    if seen == 0 and result.changes:
        return "no posting could be read and the source reported schema changes"
    cur.execute(
        "SELECT avg(seen), count(*) FROM (SELECT seen FROM runs WHERE source=%s AND target=%s AND status='ok' AND id <> %s ORDER BY id DESC LIMIT 5) h",
        (source, target, run_id),
    )
    avg, n = cur.fetchone() or (None, 0)
    if n and avg is not None and seen < float(avg) * MIN_VOLUME_RATIO:
        return f"{seen} postings now against {float(avg):.0f} on average over the last {n} runs"
    return None


def fail_run(conn: psycopg.Connection, run_id: int, error: str) -> None:
    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("UPDATE runs SET status='failed', finished_at=now(), error=%s WHERE id=%s", (error[:500], run_id))
    conn.commit()
