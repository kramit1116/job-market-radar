"""Score the current duplicate clusters against the hand-labelled pairs: `python scripts/score_dedup.py eval/labels/dedup_pairs.json OUT.json`."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from radar import cli, db, dedup, evaluation


def main(labels: str, out: str) -> None:
    conn = db.connect(cli.dsn())
    same = {f"{s}:{e}": c for s, e, c in conn.execute("SELECT source, external_id, cluster_id FROM clusters")}
    data = json.loads(Path(labels).read_text())
    scores = evaluation.dedup_scores(data["pairs"], same)
    total = conn.execute("SELECT count(*), count(*) FILTER (WHERE is_representative) FROM clusters").fetchone()
    result = {
        "name": "dedup",
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "snapshot": data["snapshot"],
        "labeller": data["labeller"],
        "dedup_version": dedup.VERSION,
        "postings": total[0] if total else 0,
        "clusters": total[1] if total else 0,
        "scores": scores,
    }
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
