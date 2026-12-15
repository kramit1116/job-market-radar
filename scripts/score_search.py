"""nDCG@10 for keyword, vector and hybrid search with paired bootstrap differences: `python scripts/score_search.py eval/labels/search.json results/search_eval.json`."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from radar import metrics


def main(labels: str, out: str) -> None:
    data = json.loads(Path(labels).read_text())
    methods = ("keyword", "vector", "hybrid")
    scores: dict[str, list[float]] = {m: [] for m in methods}
    queries = list(data["grades"])
    for q in queries:
        for m in methods:
            scores[m].append(metrics.ndcg_at_k(data["runs"][q][m], data["grades"][q], 10))
    result = {
        "name": "search_ndcg10",
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "snapshot": data["snapshot"],
        "labeller": data["labeller"],
        "note": data["note"],
        "embedder": "hashing-512 (word overlap, not a neural model)",
        "queries": len(queries),
        "pooled_pairs": sum(len({d for m in methods for d in data["runs"][q][m][: data["depth"]]}) for q in queries),
        "graded_nonzero": sum(len(v) for v in data["grades"].values()),
        "pool_depth": data["depth"],
        "ndcg_at_10": {m: metrics.bootstrap_mean(scores[m]) for m in methods},
        "paired_differences": {
            "hybrid_minus_keyword": metrics.paired_bootstrap(scores["hybrid"], scores["keyword"]),
            "hybrid_minus_vector": metrics.paired_bootstrap(scores["hybrid"], scores["vector"]),
            "vector_minus_keyword": metrics.paired_bootstrap(scores["vector"], scores["keyword"]),
        },
        "per_query": {q: {m: round(scores[m][i], 3) for m in methods} for i, q in enumerate(queries)},
    }
    Path(out).write_text(json.dumps(result, indent=1))
    for m in methods:
        print(m, {k: round(v, 3) for k, v in result["ndcg_at_10"][m].items()})  # type: ignore[attr-defined]
    for k, v in result["paired_differences"].items():  # type: ignore[attr-defined]
        print(k, {a: round(b, 3) for a, b in v.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
