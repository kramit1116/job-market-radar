"""Accuracy of seniority, work mode and country against hand labels: `python scripts/score_place.py eval/labels/place_seniority.json results/place_seniority_eval.json`."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from radar import cli, db, evaluation, location, seniority


def main(labels: str, out: str) -> None:
    conn = db.connect(cli.dsn())
    data = json.loads(Path(labels).read_text())
    derived = {
        f"{s}:{e}": {"seniority": a, "work_mode": b, "country": c}
        for s, e, a, b, c in conn.execute("SELECT source, external_id, seniority, work_mode, country FROM derived")
    }
    result: dict[str, object] = {
        "name": "seniority_work_mode_country",
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "snapshot": data["snapshot"],
        "labeller": data["labeller"],
        "versions": {"seniority": seniority.VERSION, "location": location.VERSION},
        "postings": len(data["labels"]),
    }
    for field in ("seniority", "work_mode", "country"):
        gold = {k: v[field] for k, v in data["labels"].items()}
        pred = {k: derived[k][field] for k in gold}
        confusion = Counter((gold[k], pred[k]) for k in gold if gold[k] != pred[k])
        result[field] = {**evaluation.accuracy(gold, pred), "errors": [{"gold": g, "predicted": p, "count": n} for (g, p), n in confusion.most_common()]}
        a = result[field]
        print(field, {k: round(v, 3) for k, v in a.items() if k != "errors"})  # type: ignore[attr-defined]
    Path(out).write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
