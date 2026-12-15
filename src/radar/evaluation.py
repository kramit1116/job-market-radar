"""Scoring against hand-checked labels. Labels are stored as ids and values only (never posting text), see docs/labelling.md."""

from __future__ import annotations

import random
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from radar import dedup
from radar.metrics import bootstrap_mean


@dataclass(frozen=True, slots=True)
class PRF:
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int


def prf(tp: int, fp: int, fn: int) -> PRF:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return PRF(p, r, 2 * p * r / (p + r) if p + r else 0.0, tp, fp, fn)


def set_prf(gold: Mapping[str, set[str]], pred: Mapping[str, set[str]], keep: set[str] | None = None) -> PRF:
    """Micro-averaged over documents. `keep` limits the comparison to some labels (a category)."""
    tp = fp = fn = 0
    for doc, g in gold.items():
        p = pred.get(doc, set())
        if keep is not None:
            g, p = g & keep, p & keep
        tp += len(g & p)
        fp += len(p - g)
        fn += len(g - p)
    return prf(tp, fp, fn)


def per_label_errors(gold: Mapping[str, set[str]], pred: Mapping[str, set[str]]) -> dict[str, dict[str, int]]:
    """For each label: how often it was missed and how often it was added wrongly. Shows where the extractor fails."""
    out: dict[str, dict[str, int]] = defaultdict(lambda: {"missed": 0, "extra": 0, "correct": 0})
    for doc, g in gold.items():
        p = pred.get(doc, set())
        for s in g - p:
            out[s]["missed"] += 1
        for s in p - g:
            out[s]["extra"] += 1
        for s in g & p:
            out[s]["correct"] += 1
    return dict(out)


def accuracy(gold: Mapping[str, str], pred: Mapping[str, str]) -> dict[str, float]:
    hits = [1.0 if pred.get(k) == v else 0.0 for k, v in gold.items()]
    return {"n": float(len(hits)), **bootstrap_mean(hits)} if hits else {"n": 0.0, "mean": 0.0, "lo": 0.0, "hi": 0.0}


# --- deduplication ---------------------------------------------------------------------------------------------------------------------


def candidate_pairs(docs: Sequence[dedup.Doc], min_jaccard: float = 0.3) -> list[tuple[str, str, float]]:
    """All same-company pairs with Jaccard >= min_jaccard (exact, quadratic within a company: companies have few postings)."""
    by_co: dict[str, list[dedup.Doc]] = defaultdict(list)
    for d in docs:
        by_co[dedup.normalise_company(d.company)].append(d)
    sh = {d.key: dedup.shingles(d.text) for d in docs}
    out = []
    for group in by_co.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                j = dedup.jaccard(sh[a.key], sh[b.key])
                if j >= min_jaccard:
                    out.append((a.key, b.key, j))
    return out


def sample_pairs(
    pairs: Sequence[tuple[str, str, float]], per_bucket: int, edges: Sequence[float] = (0.3, 0.5, 0.7, 0.8, 0.9, 1.01), seed: int = 0
) -> list[dict[str, object]]:
    """Draw up to `per_bucket` pairs from each Jaccard bucket, so rare true duplicates are found instead of drowned by the many unrelated pairs."""
    rng = random.Random(seed)
    out: list[dict[str, object]] = []
    for lo, hi in zip(edges, edges[1:], strict=False):
        pool = [p for p in pairs if lo <= p[2] < hi]
        rng.shuffle(pool)
        for a, b, j in pool[:per_bucket]:
            out.append({"a": a, "b": b, "bucket": f"{lo:.2f}-{min(hi, 1.0):.2f}", "jaccard": round(j, 3), "bucket_size": len(pool)})
    return out


def dedup_scores(labelled: Iterable[Mapping[str, object]], same_cluster: Mapping[str, str], seed: int = 0) -> dict[str, object]:
    """Pair-level precision and recall, with each bucket weighted by its size so the sampling does not distort the estimate.

    `labelled` rows have a, b, bucket, bucket_size and `duplicate` (bool, the hand label). A pair counts as predicted when both
    postings are in one cluster. Within a bucket the sampled pairs stand for `bucket_size` pairs. Intervals resample the labelled pairs.
    """
    rows = [r for r in labelled if r.get("duplicate") is not None]
    if not rows:
        raise ValueError("no labelled pairs")
    by_bucket: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for r in rows:
        by_bucket[str(r["bucket"])].append(r)

    def estimate(sample: Sequence[Mapping[str, object]]) -> tuple[float, float]:
        tp = fp = fn = 0.0
        groups: dict[str, list[Mapping[str, object]]] = defaultdict(list)
        for r in sample:
            groups[str(r["bucket"])].append(r)
        for items in groups.values():
            size = float(str(items[0]["bucket_size"]))
            w = size / len(items)
            for r in items:
                pred = same_cluster.get(str(r["a"])) == same_cluster.get(str(r["b"])) and str(r["a"]) in same_cluster
                if r["duplicate"] and pred:
                    tp += w
                elif pred:
                    fp += w
                elif r["duplicate"]:
                    fn += w
        return (tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn) if tp + fn else 0.0)

    prec, rec = estimate(rows)
    rng = random.Random(seed)
    ps, rs = [], []
    for _ in range(1000):
        resample: list[Mapping[str, object]] = []
        for items in by_bucket.values():
            resample += [items[rng.randrange(len(items))] for _ in items]
        bp, br = estimate(resample)
        ps.append(bp)
        rs.append(br)
    ps.sort()
    rs.sort()
    return {
        "pairs_labelled": len(rows),
        "true_duplicates_in_sample": sum(1 for r in rows if r["duplicate"]),
        "precision": round(prec, 4),
        "precision_95": [round(ps[25], 4), round(ps[974], 4)],
        "recall": round(rec, 4),
        "recall_95": [round(rs[25], 4), round(rs[974], 4)],
    }


# --- the text the skill labels refer to ------------------------------------------------------------------------------------------------

_BOILERPLATE = re.compile(
    r"equal opportunity|accommodation|pay transparency|polygraph|export control|privacy|salary range|base pay"
    r"|compensation|benefits|401|candidate privacy|protected by|without regard",
    re.I,
)
_MARKER = re.compile(r"responsibilit|requirement|qualification|what you|you will|you have|looking for|about you|minimum|preferred|must have|tech stack|stack:", re.I)


def excerpt(text: str) -> str:
    """The part of a posting that was shown to the labeller: whitespace collapsed, legal and pay boilerplate sentences dropped, then the whole text if
    it is under 1,900 characters, otherwise its first 400 characters plus 1,500 characters from the first requirements-like marker. Labels apply to this
    excerpt, so the extractor is scored on the same text (a limit: skills mentioned only in the part that was cut are neither labelled nor found)."""
    flat = re.sub(r"\s+", " ", text)
    kept = " ".join(s for s in re.split(r"(?<=[.!?]) ", flat) if not _BOILERPLATE.search(s))
    if len(kept) <= 1900:
        return kept
    m = _MARKER.search(kept)
    if m and m.start() > 400:
        return kept[:400] + " [...] " + kept[m.start() : m.start() + 1500]
    return kept[:1900]
