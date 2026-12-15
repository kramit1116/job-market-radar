"""Score the skill extractor against the hand-labelled excerpts: `python scripts/score_skills.py eval/labels/skills.json results/skills_eval.json`."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from radar import cli, db, evaluation, skills


def main(labels: str, out: str) -> None:
    conn = db.connect(cli.dsn())
    data = json.loads(Path(labels).read_text())
    tax = skills.default_taxonomy()
    category = {s.name: s.category for s in tax.skills}
    gold: dict[str, set[str]] = {}
    pred: dict[str, set[str]] = {}
    sources: dict[str, str] = {}
    for key, labelled in data["labels"].items():
        source, ext = key.split(":", 1)
        title, text, company = conn.execute("SELECT title, text, company FROM raw_postings WHERE source=%s AND external_id=%s", (source, ext)).fetchone()
        gold[key] = set(labelled)
        pred[key] = set(skills.extract(f"{title}\n{evaluation.excerpt(text)}", tax, company, title))
        sources[key] = source
    overall = evaluation.set_prf(gold, pred)
    cats = sorted(set(category.values()))
    per_cat = {c: evaluation.set_prf(gold, pred, {n for n, k in category.items() if k == c}) for c in cats}
    per_source = {s: evaluation.set_prf({k: v for k, v in gold.items() if sources[k] == s}, pred) for s in sorted(set(sources.values()))}
    errors = evaluation.per_label_errors(gold, pred)
    result = {
        "name": "skills",
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "snapshot": data["snapshot"],
        "labeller": data["labeller"],
        "matcher_version": skills.MATCHER_VERSION,
        "taxonomy_version": tax.version,
        "postings": len(gold),
        "postings_with_any_label": sum(1 for v in gold.values() if v),
        "micro": dataclasses.asdict(overall) | {"n_gold": overall.tp + overall.fn},
        "per_category": {c: dataclasses.asdict(v) for c, v in per_cat.items() if v.tp + v.fn + v.fp},
        "per_source": {s: dataclasses.asdict(v) for s, v in per_source.items()},
        "errors_by_skill": dict(sorted(errors.items(), key=lambda kv: -(kv[1]["missed"] + kv[1]["extra"]))),
        "disagreements": [{"posting": k, "missed": sorted(gold[k] - pred[k]), "extra": sorted(pred[k] - gold[k])} for k in gold if gold[k] != pred[k]],
    }
    Path(out).write_text(json.dumps(result, indent=1))
    m = result["micro"]
    print(f"micro P={m['precision']:.3f} R={m['recall']:.3f} F1={m['f1']:.3f} (tp {m['tp']} fp {m['fp']} fn {m['fn']}) on {len(gold)} postings")
    for d in result["disagreements"]:
        print(d)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
