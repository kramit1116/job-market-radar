from __future__ import annotations

import gzip
import json
import random
from pathlib import Path

import pytest

from radar import snapshot
from radar.http import PoliteClient
from radar.model import RawPosting


def make(i: int, words: int = 30, rng: random.Random | None = None) -> RawPosting:
    r = rng or random.Random(i)
    text = " ".join(f"w{r.randrange(10**6)}" for _ in range(words))
    return RawPosting("greenhouse", f"b:{i}", f"Engineer {i}", "Acme", text, f"https://x/{i}", "2026-01-01", "Remote", {"department": "eng"})


def test_round_trip_and_checksums(tmp_path: Path) -> None:
    posts = [make(i) for i in range(50)]
    m = snapshot.write_parts(posts, tmp_path, snapshot_id="t1")
    assert m["postings"] == 50 and m["snapshot_id"] == "t1"
    assert list(snapshot.read_parts(tmp_path)) == posts


def test_parts_respect_the_size_limit_even_for_incompressible_text(tmp_path: Path) -> None:
    posts = [make(i, words=2000, rng=random.Random(i)) for i in range(60)]
    m = snapshot.write_parts(posts, tmp_path, max_bytes=100_000)
    assert len(m["parts"]) > 1
    assert all(p["bytes"] <= 100_000 for p in m["parts"])
    assert sum(p["postings"] for p in m["parts"]) == 60
    assert len(list(snapshot.read_parts(tmp_path))) == 60


def test_tampered_part_is_detected(tmp_path: Path) -> None:
    snapshot.write_parts([make(1)], tmp_path)
    part = next(tmp_path.glob("part-*.gz"))
    part.write_bytes(gzip.compress(b'{"x": 1}\n'))
    with pytest.raises(ValueError, match="checksum"):
        list(snapshot.read_parts(tmp_path))


def test_collect_survives_a_failing_target() -> None:
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if "bad" in str(request.url):
            return httpx.Response(404)
        return httpx.Response(
            200, json={"jobs": [{"id": 1, "title": "Backend Engineer", "absolute_url": "https://x/1", "content": "Python and SQL", "location": {"name": "Remote"}}]}
        )

    c = PoliteClient(min_gap=0, retries=0, transport=httpx.MockTransport(handler), sleep=lambda s: None)
    posts, report = snapshot.collect({"greenhouse": ["good", "bad"]}, {"greenhouse": c})
    assert len(posts) == 1
    t = report["targets"]
    assert t["greenhouse:good"]["status"] == "ok" and t["greenhouse:bad"]["status"] == "failed"
    json.dumps(report)  # the report must be serialisable


def test_old_snapshots_cannot_bring_in_job_seeker_comments(tmp_path: Path) -> None:
    seeker = RawPosting("hn", "1", "Location: Berlin", "", "Location: Berlin\nRemote: yes\nWilling to relocate: yes", "https://news.ycombinator.com/item?id=1", None)
    employer = RawPosting("hn", "2", "Acme | Engineer", "Acme", "Acme | Engineer | Remote\nWe hire.", "https://news.ycombinator.com/item?id=2", None)
    snapshot.write_parts([seeker, employer], tmp_path)
    assert [p.external_id for p in snapshot.read_parts(tmp_path)] == ["2"]
