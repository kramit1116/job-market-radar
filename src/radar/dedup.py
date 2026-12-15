"""Near-duplicate postings: MinHash over word shingles with LSH banding, confirmed by exact Jaccard and the same company."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

VERSION = 2  # 2: numpy universal-hash MinHash (different signatures, same method)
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


_P = (1 << 31) - 1  # a Mersenne prime: (a * x + b) mod P is a universal hash family; with a, x < 2^31 the product fits in 64 bits
_rng = np.random.default_rng(20261215)  # fixed: signatures must be the same in every process
_A = _rng.integers(1, _P, size=PERMS, dtype=np.uint64)
_B = _rng.integers(0, _P, size=PERMS, dtype=np.uint64)


def _base(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "little") % _P


def minhash(sh: frozenset[str]) -> tuple[int, ...]:
    """One hash per shingle, then PERMS universal hashes of it; the minimum per permutation is the signature (numpy, one matrix operation).
    The first version hashed every shingle PERMS times in Python and took minutes for a few thousand postings."""
    if not sh:
        return (0,) * PERMS
    x = np.fromiter((_base(s) for s in sh), dtype=np.uint64, count=len(sh))
    sig = ((_A[:, None] * x[None, :] + _B[:, None]) % np.uint64(_P)).min(axis=1)
    return tuple(int(v) for v in sig)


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
