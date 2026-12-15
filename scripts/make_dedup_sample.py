"""Draw the duplicate-pair sample for hand labelling: `python scripts/make_dedup_sample.py` (RADAR_DSN points at the database)."""

from __future__ import annotations

import json
from pathlib import Path

from radar import cli, db, dedup, evaluation

ROOT = Path(__file__).resolve().parents[1]


def main(per_bucket: int = 20) -> None:
    conn = db.connect(cli.dsn())
    rows = conn.execute("SELECT source, external_id, company, text, title FROM raw_postings WHERE closed_at IS NULL ORDER BY source, external_id").fetchall()
    docs = [dedup.Doc(f"{s}:{e}", c, t, ti) for s, e, c, t, ti in rows]
    pairs = evaluation.candidate_pairs(docs, 0.3)
    sample = evaluation.sample_pairs(pairs, per_bucket, seed=20261215)
    out = {"snapshot": "20261215T050717Z", "candidate_pairs": len(pairs), "per_bucket": per_bucket, "pairs": sample}
    (ROOT / "eval/dedup_pairs.json").write_text(json.dumps(out, indent=1))
    print(len(pairs), "candidate pairs;", len(sample), "sampled")


if __name__ == "__main__":
    main()
