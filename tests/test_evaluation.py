from __future__ import annotations

import pytest

from radar import dedup, evaluation


def test_prf_and_set_prf_known_values() -> None:
    assert evaluation.prf(0, 0, 0).f1 == 0.0
    s = evaluation.prf(6, 2, 4)
    assert (s.precision, s.recall) == (0.75, 0.6) and s.f1 == pytest.approx(2 * 0.75 * 0.6 / 1.35)
    gold = {"a": {"Python", "SQL"}, "b": {"Go"}}
    pred = {"a": {"Python", "Java"}, "b": {"Go"}}
    m = evaluation.set_prf(gold, pred)
    assert (m.tp, m.fp, m.fn) == (2, 1, 1)
    assert evaluation.set_prf(gold, pred, keep={"Go"}).f1 == 1.0
    errs = evaluation.per_label_errors(gold, pred)
    assert errs["SQL"] == {"missed": 1, "extra": 0, "correct": 0} and errs["Java"]["extra"] == 1


def test_accuracy_has_an_interval() -> None:
    a = evaluation.accuracy({"1": "senior", "2": "junior", "3": "mid"}, {"1": "senior", "2": "junior", "3": "senior"})
    assert a["n"] == 3 and a["mean"] == pytest.approx(2 / 3) and a["lo"] <= a["mean"] <= a["hi"]


def docs() -> list[dedup.Doc]:
    base = " ".join(f"word{i}" for i in range(60))
    near = base + " extra tail words"
    other = " ".join(f"other{i}" for i in range(60))
    return [dedup.Doc("a", "Acme", base), dedup.Doc("b", "Acme Inc", near), dedup.Doc("c", "Acme", other), dedup.Doc("d", "Beta", base)]


def test_candidate_pairs_stay_within_a_company() -> None:
    pairs = evaluation.candidate_pairs(docs(), 0.3)
    assert [(a, b) for a, b, _ in pairs] == [("a", "b")]  # "d" has the same text but another company: not a duplicate by our definition


def test_sampling_covers_every_bucket_and_is_reproducible() -> None:
    pairs = [(f"x{i}", f"y{i}", 0.3 + (i % 70) / 100) for i in range(300)]
    s1 = evaluation.sample_pairs(pairs, 5, seed=1)
    assert s1 == evaluation.sample_pairs(pairs, 5, seed=1)
    assert {r["bucket"] for r in s1} == {"0.30-0.50", "0.50-0.70", "0.70-0.80", "0.80-0.90", "0.90-1.00"}
    assert all(r["bucket_size"] >= 5 for r in s1)


def test_dedup_scores_weight_buckets_by_size() -> None:
    # Bucket "hi": 1 labelled pair, a real duplicate, predicted. Bucket "lo": 4 labelled pairs, none duplicate, one wrongly predicted; it stands for 100 pairs.
    rows = [
        {"a": "1", "b": "2", "bucket": "hi", "bucket_size": 1, "duplicate": True},
        {"a": "3", "b": "4", "bucket": "lo", "bucket_size": 100, "duplicate": False},
        {"a": "5", "b": "6", "bucket": "lo", "bucket_size": 100, "duplicate": False},
        {"a": "7", "b": "8", "bucket": "lo", "bucket_size": 100, "duplicate": False},
        {"a": "9", "b": "10", "bucket": "lo", "bucket_size": 100, "duplicate": False},
    ]
    clusters = {"1": "c1", "2": "c1", "3": "c2", "4": "c2"}  # pair 3-4 wrongly merged
    r = evaluation.dedup_scores(rows, clusters)
    assert r["recall"] == 1.0
    assert r["precision"] == pytest.approx(1 / (1 + 25), abs=1e-4)  # rounded to 4 places  # the single false positive weighs 100/4 = 25 pairs
    with pytest.raises(ValueError):
        evaluation.dedup_scores([], clusters)
