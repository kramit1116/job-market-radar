"""Fetch a snapshot of public postings with the normal adapters and write it as compressed parts of at most `max_bytes`.

Used inside a Kaggle kernel (the build session cannot reach the sources) and on any machine with network access. The postings are
already sanitised by the adapters. Each part is gzip JSON Lines; `manifest.json` lists the parts with their sha256 so that a
snapshot can be verified after it travels through the job runner.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path
from typing import Any

from radar.http import PoliteClient, SourceError
from radar.model import FetchResult, RawPosting
from radar.sources import ashby, greenhouse, hn, lever

Fetcher = Callable[[PoliteClient], FetchResult]


@dataclasses.dataclass(slots=True)
class Target:
    source: str
    name: str
    fetch: Fetcher


def targets(config: dict[str, list[str]]) -> Iterator[Target]:
    """`config` maps a source to its list of board tokens (for hn: "latest" or a thread id)."""
    for tok in config.get("greenhouse", []):
        yield Target("greenhouse", tok, partial(_board, greenhouse.fetch_board, tok))
    for tok in config.get("lever", []):
        yield Target("lever", tok, partial(_board, lever.fetch_company, tok))
    for tok in config.get("ashby", []):
        yield Target("ashby", tok, partial(_board, ashby.fetch_board, tok))
    for tok in config.get("hn", []):
        yield Target("hn", tok, partial(_hn, spec=tok))


def _board(fn: Callable[[PoliteClient, str, str], FetchResult], token: str, client: PoliteClient) -> FetchResult:
    return fn(client, token, token)


def _hn(client: PoliteClient, *, spec: str) -> FetchResult:
    ids = hn.thread_ids(client, 1) if spec == "latest" else [int(spec)]
    out = FetchResult()
    for i in ids:
        r = hn.fetch_thread(client, i)
        out.postings += r.postings
        out.changes += r.changes
        out.skipped += r.skipped
    return out


def collect(config: dict[str, list[str]], clients: dict[str, PoliteClient], max_per_target: int = 400) -> tuple[list[RawPosting], dict[str, Any]]:
    """Run every target. One failing target is recorded and does not stop the others."""
    postings: list[RawPosting] = []
    per_target: dict[str, Any] = {}
    changes: Counter[str] = Counter()
    for t in targets(config):
        key = f"{t.source}:{t.name}"
        try:
            r = t.fetch(clients[t.source])
        except SourceError as e:
            per_target[key] = {"status": "failed", "error": str(e)[:200]}
            continue
        kept = r.postings[:max_per_target]
        postings += kept
        for c in r.changes:
            changes[f"{c.source}/{c.kind}/{c.field}"] += 1
        per_target[key] = {"status": "ok", "postings": len(kept), "listed": len(r.postings), "skipped": r.skipped}
    return postings, {"targets": per_target, "schema_changes": dict(changes)}


def write_parts(postings: Iterable[RawPosting], out: Path, max_bytes: int = 2_500_000, snapshot_id: str | None = None) -> dict[str, Any]:
    """Write gzip JSONL parts, each at most `max_bytes` compressed, and a manifest. Returns the manifest."""
    out.mkdir(parents=True, exist_ok=True)
    parts: list[dict[str, Any]] = []
    buf: list[bytes] = []
    size_est = 0

    def flush() -> None:
        nonlocal buf, size_est
        if not buf:
            return
        data = gzip.compress(b"".join(buf), mtime=0)
        name = f"part-{len(parts):03d}.jsonl.gz"
        (out / name).write_bytes(data)
        parts.append({"file": name, "bytes": len(data), "postings": len(buf), "sha256": hashlib.sha256(data).hexdigest()})
        buf, size_est = [], 0

    for p in postings:
        line = (json.dumps(dataclasses.asdict(p), ensure_ascii=False, sort_keys=True) + "\n").encode()
        # text compresses roughly 3x or better; flush early on the raw size so a part cannot pass the limit
        if buf and size_est + len(line) > max_bytes * 2.2:
            flush()
        buf.append(line)
        size_est += len(line)
        if size_est > max_bytes * 2.2:
            flush()
    flush()
    # a part that still came out too large (poorly compressible text) is split in two, until it fits
    changed = True
    while changed:
        changed = False
        for part in list(parts):
            if part["bytes"] > max_bytes:
                _split(out, parts, part)
                changed = True
                break
    count = sum(p["postings"] for p in parts)
    manifest: dict[str, Any] = {
        "snapshot_id": snapshot_id or dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"),
        "created": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "postings": count,
        "parts": parts,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def _split(out: Path, parts: list[dict[str, Any]], part: dict[str, Any]) -> None:
    path = out / str(part["file"])
    lines = gzip.decompress(path.read_bytes()).splitlines(keepends=True)
    if len(lines) < 2:
        raise ValueError("a single posting does not fit in one part")
    half = len(lines) // 2
    idx = parts.index(part)
    new = []
    for k, chunk in enumerate((lines[:half], lines[half:])):
        data = gzip.compress(b"".join(chunk), mtime=0)
        name = f"{path.stem.removesuffix('.jsonl')}-{k}.jsonl.gz"
        (out / name).write_bytes(data)
        new.append({"file": name, "bytes": len(data), "postings": len(chunk), "sha256": hashlib.sha256(data).hexdigest()})
    path.unlink()
    parts[idx : idx + 1] = new


def read_parts(directory: Path, verify: bool = True) -> Iterator[RawPosting]:
    manifest = json.loads((directory / "manifest.json").read_text())
    for part in manifest["parts"]:
        data = (directory / part["file"]).read_bytes()
        if verify and hashlib.sha256(data).hexdigest() != part["sha256"]:
            raise ValueError(f"checksum mismatch: {part['file']}")
        for line in gzip.decompress(data).decode().splitlines():
            d = json.loads(line)
            if d["source"] == "hn" and not hn.is_employer_post(d["text"]):
                continue  # snapshots taken before this rule existed may hold job seekers' comments: never load those
            yield RawPosting(**d)


def adapters(clients: dict[str, PoliteClient]) -> dict[str, Callable[[str, dict[str, Any]], FetchResult]]:
    """Job adapters for the worker: one function per source that fetches a target (board token, or `latest` for hn)."""

    def make(source: str) -> Callable[[str, dict[str, Any]], FetchResult]:
        def fetch(target: str, params: dict[str, Any]) -> FetchResult:
            for t in targets({source: [target]}):
                return t.fetch(clients[source])
            raise ValueError(f"unknown source {source}")

        return fetch

    return {s: make(s) for s in ("greenhouse", "lever", "ashby", "hn")}
