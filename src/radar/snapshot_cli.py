"""Command line for taking a snapshot: `python -m radar.snapshot_cli --config boards.json --out dir`."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from radar import snapshot
from radar.http import PoliteClient


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gap", type=float, default=1.0, help="seconds between two requests to the same source")
    ap.add_argument("--hn-gap", type=float, default=0.5)
    ap.add_argument("--max-per-target", type=int, default=400)
    a = ap.parse_args()
    config = json.loads(Path(a.config).read_text())
    clients = {s: PoliteClient(min_gap=a.hn_gap if s == "hn" else a.gap) for s in ("greenhouse", "lever", "ashby", "hn")}
    postings, report = snapshot.collect(config, clients, a.max_per_target)
    out = Path(a.out)
    manifest = snapshot.write_parts(postings, out)
    report["snapshot_id"] = manifest["snapshot_id"]
    report["postings"] = manifest["postings"]
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({"postings": manifest["postings"], "parts": len(manifest["parts"]), "targets": report["targets"]}, indent=1))


if __name__ == "__main__":
    main()
