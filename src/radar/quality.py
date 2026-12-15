"""Data-quality checks, run as SQL after every run. A failed check is an alert in the run report, never a silent pass."""

from __future__ import annotations

from dataclasses import dataclass

import psycopg


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ok: bool
    detail: str


def run_checks(
    conn: psycopg.Connection, run_id: int, *, min_history_ratio: float = 0.5, max_no_skills: float = 0.5, max_null_location: float = 0.9, max_duplicates: float = 0.6
) -> list[Check]:
    out: list[Check] = []
    with conn.cursor() as cur:
        cur.execute("SELECT source, target, status, seen, inserted FROM runs WHERE id = %s", (run_id,))
        row = cur.fetchone()
        if row is None:
            return [Check("run exists", False, f"no run {run_id}")]
        source, target, status, seen, _inserted = row
        out.append(Check("run finished ok", status == "ok", f"status {status}"))

        # 1. volume against the source's recent history: a board that suddenly lists a fraction of its usual postings is a broken fetch
        cur.execute(
            "SELECT avg(seen), count(*) FROM (SELECT seen FROM runs WHERE source=%s AND target=%s AND status='ok' AND id <> %s ORDER BY id DESC LIMIT 5) h",
            (source, target, run_id),
        )
        avg, n = cur.fetchone() or (None, 0)
        if n:
            out.append(
                Check("volume against history", seen >= float(avg) * min_history_ratio, f"{seen} postings now, {float(avg):.0f} on average over the last {n} runs")
            )
        else:
            out.append(Check("volume against history", True, "no earlier run to compare with"))

        # 2. derived-field health over postings of this source
        cur.execute(
            "SELECT count(*), count(*) FILTER (WHERE cardinality(d.skills) = 0), count(*) FILTER (WHERE d.work_mode = 'unknown' OR d.country = '') "
            "FROM raw_postings r JOIN derived d USING (source, external_id) WHERE r.source = %s AND r.closed_at IS NULL",
            (source,),
        )
        total, no_skills, no_place = cur.fetchone() or (0, 0, 0)
        if total:
            out.append(Check("share of postings without skills", no_skills / total <= max_no_skills, f"{no_skills}/{total}"))
            out.append(Check("share of postings without a country or mode", no_place / total <= max_null_location, f"{no_place}/{total}"))
        # 3. key fields never empty
        cur.execute(
            "SELECT count(*) FILTER (WHERE title = ''), count(*) FILTER (WHERE url = ''), count(*) FILTER (WHERE text = '') FROM raw_postings WHERE source = %s",
            (source,),
        )
        t, u, x = cur.fetchone() or (0, 0, 0)
        out.append(Check("title, url and text present", t == u == x == 0, f"empty: title {t}, url {u}, text {x}"))
        # 4. duplicate share
        cur.execute("SELECT count(*), count(*) FILTER (WHERE NOT is_representative) FROM clusters WHERE source = %s", (source,))
        c_total, dups = cur.fetchone() or (0, 0)
        if c_total:
            out.append(Check("duplicate share", dups / c_total <= max_duplicates, f"{dups}/{c_total}"))
        # 5. schema events of this run
        cur.execute("SELECT count(*) FROM schema_events WHERE run_id = %s", (run_id,))
        ev = (cur.fetchone() or (0,))[0]
        out.append(Check("no schema changes", ev == 0, f"{ev} schema events"))
    return out


def report(checks: list[Check]) -> str:
    return "\n".join(f"{'ok  ' if c.ok else 'FAIL'} {c.name}: {c.detail}" for c in checks)
