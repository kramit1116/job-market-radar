"""Near-duplicate postings: MinHash over word shingles with LSH banding, confirmed by exact Jaccard and the same company."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

VERSION = 1
PERMS = 64
BANDS = 16  # 16 bands of 4 rows: a pair with Jaccard s is a candidate with probability 1 - (1 - s^4)^16
SHINGLE = 3
THRESHOLD = 0.8
_WORD = re.compile(r"[a-z0-9+#]+")
_COMPANY_NOISE = re.compile(r"\b(inc|llc|ltd|gmbh|corp|co|plc|ag|sa|bv|limited|incorporated|the)\b|[^a-z0-9 ]")


def normalise_company(name: str) -> str:
    return " ".join(_COMPANY_NOISE.sub(" ", name.lower()).split())


def shingles(text: str) -> frozenset[str]:
    words = _WORD.findall(text.lower())
    if len(words) < SHINGLE:
        return frozenset([" ".join(words)]) if words else frozenset()
    return frozenset(" ".join(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1))


def _h(seed: int, s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8, salt=seed.to_bytes(8, "little")).digest(), "little")


def minhash(sh: frozenset[str]) -> tuple[int, ...]:
    if not sh:
        return (0,) * PERMS
    return tuple(min(_h(seed, s) for s in sh) for seed in range(PERMS))


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


@dataclass(frozen=True, slots=True)
class Doc:
    key: str
    company: str
    text: str


def clusters(docs: Sequence[Doc], threshold: float = THRESHOLD) -> list[list[str]]:
    """Groups of keys that are copies of each other. Every key appears in exactly one group (singletons included)."""
    sh = {d.key: shingles(d.text) for d in docs}
    sig = {k: minhash(v) for k, v in sh.items()}
    company = {d.key: normalise_company(d.company) for d in docs}
    buckets: dict[tuple[int, tuple[int, ...]], list[str]] = defaultdict(list)
    rows = PERMS // BANDS
    for k, s in sig.items():
        for band in range(BANDS):
            buckets[(band, s[band * rows : (band + 1) * rows])].append(k)
    parent = {d.key: d.key for d in docs}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    seen: set[tuple[str, str]] = set()
    for members in buckets.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                pair = (a, b) if a < b else (b, a)
                if pair in seen:
                    continue
                seen.add(pair)
                if company[a] == company[b] and jaccard(sh[a], sh[b]) >= threshold:
                    parent[find(a)] = find(b)
    groups: dict[str, list[str]] = defaultdict(list)
    for d in docs:
        groups[find(d.key)].append(d.key)
    return list(groups.values())
