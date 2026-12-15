"""`python -m radar.cli <command>`: migrate, load a snapshot or demo data, process, index, ingest live, serve."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import psycopg

from radar import analytics, db, demo, log, process, quality, search, snapshot, worker
from radar.embed import HashingEmbedder
from radar.http import PoliteClient
from radar.model import FetchResult, RawPosting


def dsn() -> str:
    return os.environ.get("RADAR_DSN", "postgresql://postgres:dev@localhost:5432/radar")


def load(conn: psycopg.Connection, postings: list[RawPosting], source: str, target: str) -> dict[str, int]:
    run_id = db.start_run(conn, source, target)
    counts = db.store(conn, run_id, source, None, FetchResult(postings=postings), close_missing=False)
    return dict(counts)


def build_derived(conn: psycopg.Connection) -> dict[str, int]:
    d = process.process_derived(conn)
    c = process.process_clusters(conn)
    e = search.index_embeddings(conn, HashingEmbedder())
    return {"derived": d, "clustered": c, "embedded": e}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="radar")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    p = sub.add_parser("load-snapshot")
    p.add_argument("directory")
    sub.add_parser("load-demo")
    sub.add_parser("process")
    sub.add_parser("report")
    w = sub.add_parser("worker", help="run the scheduler: fetch due sources, process, check; repeat")
    w.add_argument("--config", default="kaggle/snapshot/config.json", help="JSON {source: [targets]} to seed jobs from")
    w.add_argument("--every", default="6 hours", help="interval for ATS boards (hn uses 12 hours)")
    w.add_argument("--sleep", type=float, default=60.0, help="seconds between passes")
    w.add_argument("--once", action="store_true", help="one pass, then exit")
    a = ap.parse_args(argv)
    log.setup()
    conn = db.connect(dsn())
    db.migrate(conn)
    if a.cmd == "migrate":
        print("migrated")
    elif a.cmd == "load-snapshot":
        by_source: dict[str, list[RawPosting]] = {}
        for post in snapshot.read_parts(Path(a.directory)):
            by_source.setdefault(post.source, []).append(post)
        for src, posts in by_source.items():
            print(src, load(conn, posts, src, "snapshot"))
        print(build_derived(conn))
    elif a.cmd == "load-demo":
        print(load(conn, demo.synthetic_postings(), "demo", "synthetic"))
        print(build_derived(conn))
    elif a.cmd == "process":
        print(build_derived(conn))
    elif a.cmd == "worker":
        config = json.loads(Path(a.config).read_text())
        n = worker.seed_jobs(conn, config, {"greenhouse": a.every, "lever": a.every, "ashby": a.every, "hn": "12 hours"})
        clients = {s: PoliteClient(min_gap=0.5 if s == "hn" else 1.0) for s in ("greenhouse", "lever", "ashby", "hn")}
        log.event("worker_started", targets=n, once=a.once)
        worker.serve(conn, snapshot.adapters(clients), {"greenhouse", "lever", "ashby"}, sleep=a.sleep, once=a.once)
    elif a.cmd == "report":
        row = conn.execute("SELECT max(id) FROM runs").fetchone()
        if not row or row[0] is None:
            print("no runs yet")
            return 1
        checks = quality.run_checks(conn, int(row[0]))
        print(quality.report(checks))
        print(analytics.sources_status(conn))
        return 0 if all(c.ok for c in checks) else 2
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
