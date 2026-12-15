"""Trends and co-occurrence. Duplicates are counted once (only cluster representatives), every figure comes with its sample size,
and a point under `min_count` postings is flagged instead of drawn as a number."""

from __future__ import annotations

from typing import Any

import psycopg

MONTH = "COALESCE(NULLIF(substr(r.published, 1, 7), ''), to_char(r.first_seen, 'YYYY-MM'))"
# derived rows of representative, open postings: the unit all statistics count
BASE = (
    "FROM raw_postings r JOIN derived d USING (source, external_id) LEFT JOIN clusters c USING (source, external_id)"
    " WHERE r.closed_at IS NULL AND COALESCE(c.is_representative, true)"
)
FILTER_SQL = " AND (%(seniority)s::text IS NULL OR d.seniority = %(seniority)s) AND (%(work_mode)s::text IS NULL OR d.work_mode = %(work_mode)s)"


def _f(seniority: str | None, work_mode: str | None) -> dict[str, Any]:
    return {"seniority": seniority, "work_mode": work_mode}


def trends(
    conn: psycopg.Connection, skill: str, seniority: str | None = None, work_mode: str | None = None, min_count: int = 20, months: int | None = None
) -> list[dict[str, Any]]:
    """Share of postings per month that ask for `skill`: share = with_skill / total, both returned. `months` keeps only the latest N months.

    The month is the date the source gives (first published, or last updated for sources that give only that), for postings that are open now.
    So this is not a history of what was advertised: old months hold only the postings that are still open (survivors).
    """
    cur = conn.execute(
        f"SELECT {MONTH} AS month, count(*) AS total, count(*) FILTER (WHERE %(skill)s = ANY(d.skills)) AS with_skill {BASE}{FILTER_SQL} GROUP BY 1 ORDER BY 1",
        {"skill": skill, **_f(seniority, work_mode)},
    )
    out = []
    for month, total, with_skill in cur.fetchall():
        enough = total >= min_count
        out.append({"month": month, "total": total, "with_skill": with_skill, "share": round(with_skill / total, 4) if enough else None, "enough": enough})
    return out[-months:] if months else out


def top_skills(conn: psycopg.Connection, limit: int = 30, seniority: str | None = None, work_mode: str | None = None) -> dict[str, Any]:
    total = conn.execute(f"SELECT count(*) {BASE}{FILTER_SQL}", _f(seniority, work_mode)).fetchone()
    n = int(total[0]) if total else 0
    rows = _top(conn, limit, seniority, work_mode)
    return {"total": n, "skills": [{"skill": s, "postings": c, "share": round(c / n, 4) if n else None} for s, c in rows]}


def _top(conn: psycopg.Connection, limit: int, seniority: str | None, work_mode: str | None) -> list[tuple[str, int]]:
    cur = conn.execute(
        "SELECT s, count(*) FROM (SELECT unnest(d.skills) AS s " + BASE + FILTER_SQL + ") t GROUP BY s ORDER BY 2 DESC, 1 LIMIT %(limit)s",
        {**_f(seniority, work_mode), "limit": limit},
    )
    return [(r[0], int(r[1])) for r in cur.fetchall()]


def cooccurrence(conn: psycopg.Connection, skill: str, limit: int = 15, min_count: int = 3) -> dict[str, Any]:
    """Skills asked for together with `skill`: count, and lift = P(b | a) / P(b). Lift above 1 means they travel together more than chance."""
    row = conn.execute(f"SELECT count(*), count(*) FILTER (WHERE %(s)s = ANY(d.skills)) {BASE}", {"s": skill}).fetchone()
    total, with_a = (int(row[0]), int(row[1])) if row else (0, 0)
    if not with_a:
        return {"skill": skill, "total": total, "with_skill": 0, "others": []}
    cur = conn.execute(
        "SELECT b, count(*) FILTER (WHERE has_a) AS together, count(*) AS overall FROM (SELECT unnest(d.skills) AS b, %(s)s = ANY(d.skills) AS has_a "
        + BASE
        + ") t WHERE b <> %(s)s GROUP BY b",
        {"s": skill},
    )
    others = []
    for b, together, overall in cur.fetchall():
        if together < min_count:
            continue
        lift = (together / with_a) / (overall / total)
        others.append({"skill": b, "together": int(together), "overall": int(overall), "lift": round(lift, 3)})
    others.sort(key=lambda x: (-x["together"], x["skill"]))
    return {"skill": skill, "total": total, "with_skill": with_a, "others": others[:limit]}


def sources_status(conn: psycopg.Connection) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT source, count(*) FILTER (WHERE closed_at IS NULL) AS open, count(*) AS total, max(first_seen) AS newest FROM raw_postings GROUP BY source ORDER BY source"
    )
    return [{"source": s, "open": int(o), "total": int(t), "newest_seen": n.isoformat() if n else None} for s, o, t, n in cur.fetchall()]


def source_gauges(conn: psycopg.Connection) -> dict[str, Any]:
    """For /metrics: open postings and the age of the last successful run per source (the honest freshness signal), jobs by state."""
    cur = conn.execute(
        "SELECT p.source, p.open, extract(epoch FROM now() - r.last_ok) FROM"
        " (SELECT source, count(*) FILTER (WHERE closed_at IS NULL) AS open FROM raw_postings GROUP BY source) p"
        " LEFT JOIN (SELECT source, max(finished_at) AS last_ok FROM runs WHERE status = 'ok' GROUP BY source) r USING (source) ORDER BY p.source"
    )
    sources = [{"source": s, "open": int(o), "since_ok": float(a) if a is not None else None} for s, o, a in cur.fetchall()]
    jobs = {state: int(n) for state, n in conn.execute("SELECT state, count(*) FROM jobs GROUP BY state").fetchall()}
    return {"sources": sources, "jobs": jobs}
