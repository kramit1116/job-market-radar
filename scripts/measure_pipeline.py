"""Time each pipeline stage on a snapshot, from raw load to searchable: `python scripts/measure_pipeline.py DIR OUT.json` (RADAR_DSN: an empty database)."""

from __future__ import annotations

import datetime as dt
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from radar import cli, db, process, quality, search, snapshot
from radar.embed import HashingEmbedder


def timed(fn):  # type: ignore[no-untyped-def]
    t0 = time.perf_counter()
    r = fn()
    return r, round(time.perf_counter() - t0, 2)


def main(directory: str, out: str) -> None:
    conn = db.connect(cli.dsn())
    db.migrate(conn)
    manifest = json.loads((Path(directory) / "manifest.json").read_text())
    by_source: dict[str, list] = {}  # type: ignore[type-arg]
    for p in snapshot.read_parts(Path(directory)):
        by_source.setdefault(p.source, []).append(p)
    stages: dict[str, float] = {}
    total = 0
    t0 = time.perf_counter()
    for src, posts in by_source.items():
        _, s = timed(lambda src=src, posts=posts: cli.load(conn, posts, src, "snapshot"))
        stages[f"load_{src}"] = s
        total += len(posts)
    stages["load_all"] = round(time.perf_counter() - t0, 2)
    stages["derived"] = timed(lambda: process.process_derived(conn))[1]
    stages["clusters"] = timed(lambda: process.process_clusters(conn))[1]
    stages["embeddings"] = timed(lambda: search.index_embeddings(conn, HashingEmbedder()))[1]
    row = conn.execute("SELECT max(id) FROM runs").fetchone()
    checks = quality.run_checks(conn, int(row[0])) if row and row[0] else []
    result = {
        "name": "pipeline_timing",
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "snapshot": manifest["snapshot_id"],
        "postings": total,
        "hardware": {"python": platform.python_version(), "machine": platform.machine(), "note": "4 shared cores, local Postgres 16"},
        "seconds": stages,
        "postings_per_second_to_searchable": round(total / (stages["load_all"] + stages["derived"] + stages["clusters"] + stages["embeddings"]), 1),
        "quality_checks_last_run": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
    }
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
