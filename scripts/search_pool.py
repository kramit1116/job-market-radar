"""Pool the top results of keyword, vector and hybrid search for each query, for hand grading: `python scripts/search_pool.py eval/search_queries.json OUT.json`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from radar import cli, db, search
from radar.embed import HashingEmbedder


def main(queries_file: str, out: str, depth: int = 8) -> None:
    conn = db.connect(cli.dsn())
    emb = HashingEmbedder()
    queries = json.loads(Path(queries_file).read_text())["queries"]
    pooled = {}
    for q in queries:
        runs = {
            "keyword": search.keyword(conn, q, 100),
            "vector": search.vector(conn, emb, q, 100),
        }
        runs["hybrid"] = search.hybrid(conn, emb, q, 100, depth=100)  # the function the API serves, at the depth of the other two
        pool = []
        for m in ("keyword", "vector", "hybrid"):
            for key in runs[m][:depth]:
                if key not in pool:
                    pool.append(key)
        pooled[q] = {"runs": {m: [f"{s}:{e}" for s, e in r] for m, r in runs.items()}, "pool": [f"{s}:{e}" for s, e in pool]}
    Path(out).write_text(json.dumps({"depth": depth, "pooled": pooled}, indent=1))
    print(sum(len(v["pool"]) for v in pooled.values()), "pairs to grade")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
