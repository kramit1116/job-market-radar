"""Rebuild derived rows from the raw postings with the current processor versions."""

from __future__ import annotations

import json

import psycopg
from psycopg.types.json import Jsonb

from radar import dedup, location, seniority, skills


def current_versions(tax: skills.Taxonomy | None = None) -> dict[str, int]:
    tax = tax or skills.default_taxonomy()
    return {"matcher": skills.MATCHER_VERSION, "taxonomy": tax.version, "seniority": seniority.VERSION, "location": location.VERSION}


def process_derived(conn: psycopg.Connection, tax: skills.Taxonomy | None = None) -> int:
    """(Re)compute derived rows that are missing or were made by other processor versions. Returns how many rows were written."""
    tax = tax or skills.default_taxonomy()
    want = current_versions(tax)
    n = 0
    with conn.cursor() as cur:
        cur.execute(
            "SELECT r.source, r.external_id, r.title, r.text, r.location, r.company FROM raw_postings r LEFT JOIN derived d USING (source, external_id)"
            " WHERE d.source IS NULL OR d.versions <> %s::jsonb OR d.computed_at < r.last_changed",
            (json.dumps(want),),
        )
        for source, ext, title, text, loc, company in cur.fetchall():
            sen = seniority.classify(title, text)
            place = location.classify(loc, title, text)
            found = skills.extract(f"{title}\n{text}", tax, company, title)
            cur.execute(
                "INSERT INTO derived (source, external_id, skills, seniority, seniority_basis, work_mode, country, versions) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
                " ON CONFLICT (source, external_id) DO UPDATE SET skills=EXCLUDED.skills, seniority=EXCLUDED.seniority, seniority_basis=EXCLUDED.seniority_basis,"
                " work_mode=EXCLUDED.work_mode, country=EXCLUDED.country, versions=EXCLUDED.versions, computed_at=now()",
                (source, ext, found, sen.level, sen.basis, place.mode, place.country, Jsonb(want)),
            )
            n += 1
    conn.commit()
    return n


def process_clusters(conn: psycopg.Connection) -> int:
    """Recompute duplicate clusters over every open posting when the dedup version changed or postings were added or changed."""
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FILTER (WHERE version = %s), count(*) FROM clusters", (dedup.VERSION,))
        current, total = cur.fetchone() or (0, 0)
        cur.execute("SELECT count(*) FROM raw_postings WHERE closed_at IS NULL")
        open_count = (cur.fetchone() or (0,))[0]
        cur.execute("SELECT source, external_id, company, text, first_seen, title FROM raw_postings WHERE closed_at IS NULL ORDER BY first_seen, source, external_id")
        rows = cur.fetchall()
        if total == open_count and current == total and total:
            return 0  # nothing added, removed or re-versioned since the last run
        docs = [dedup.Doc(f"{r[0]}:{r[1]}", r[2], r[3], r[5]) for r in rows]
        groups = dedup.clusters(docs)
        order = {f"{r[0]}:{r[1]}": i for i, r in enumerate(rows)}
        cur.execute("DELETE FROM clusters")
        for g in groups:
            rep = min(g, key=order.__getitem__)  # the posting seen first represents the group
            for key in g:
                source, ext = key.split(":", 1)
                cur.execute("INSERT INTO clusters VALUES (%s,%s,%s,%s,%s)", (source, ext, rep, key == rep, dedup.VERSION))
    conn.commit()
    return len(rows)
