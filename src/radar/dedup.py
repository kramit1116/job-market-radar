"""Near-duplicate postings: MinHash over word shingles with LSH banding, confirmed by exact Jaccard and the same company."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

VERSION = 3  # 2: numpy MinHash; 3: a pair must also have the same title once places, regions, languages and bracketed parts are removed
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


# Words that make two titles of one role differ only by where it is or who it is for. They are removed before titles are compared.
# (A real deployment would use GeoNames; this list covers what the first snapshot contained and the common regions.)
_VARIANT = {
    "apac", "apj", "emea", "amer", "latam", "dach", "uki", "cee", "nordics", "nordic", "benelux", "anz", "na", "mea", "global", "international", "us", "uk", "eu",
    "north", "south", "east", "west", "midwest", "northeast", "southeast", "southwest", "northwest", "central", "metro", "area", "region", "remote", "hybrid",
    "distributed", "onsite", "speaking", "speaker", "fluent", "market", "markets", "polish", "swedish", "hebrew", "spanish", "portuguese", "german", "french",
    "italian", "dutch", "japanese", "korean", "mandarin", "chinese", "arabic", "turkish", "danish", "norwegian", "finnish", "czech", "greek", "hindi",
    "united", "states", "kingdom", "korea", "hong", "kong", "new", "york", "san", "francisco", "los", "angeles", "washington", "dc", "uae", "saudi",
}  # fmt: skip
_TITLE_TOKEN = re.compile(r"[a-z0-9+#]+")


def _place_words() -> set[str]:
    from radar import (
        location,  # imported here: location is only needed for its gazetteer
        places,
    )

    words: set[str] = set(_VARIANT) | places.ALL
    for name in (*location.COUNTRIES, *location.CITIES):
        words.update(_TITLE_TOKEN.findall(name))
    return words


_PLACES = _place_words()


def title_key(title: str) -> frozenset[str]:
    """The role a title names, without where or for whom: bracketed parts and a trailing " - place" go, place and region words go.

    Level words (senior, principal, staff, intern, II ...) stay, so "Senior X" and "Principal X" are different roles, and so are "Strategic" and "Enterprise" segments.
    """
    t = re.sub(r"\([^)]*\)", " ", title.lower())
    return frozenset(w for w in _TITLE_TOKEN.findall(t) if w not in _PLACES)


@dataclass(frozen=True, slots=True)
class Doc:
    key: str
    company: str
    text: str
    title: str = ""


def clusters(docs: Sequence[Doc], threshold: float = THRESHOLD) -> list[list[str]]:
    """Groups of keys that are copies of each other. Every key appears in exactly one group (singletons included)."""
    sh = {d.key: shingles(d.text) for d in docs}
    sig = {k: minhash(v) for k, v in sh.items()}
    company = {d.key: normalise_company(d.company) for d in docs}
    role = {d.key: title_key(d.title) for d in docs}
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
                if company[a] == company[b] and role[a] == role[b] and jaccard(sh[a], sh[b]) >= threshold:
                    parent[find(a)] = find(b)
    groups: dict[str, list[str]] = defaultdict(list)
    for d in docs:
        groups[find(d.key)].append(d.key)
    return list(groups.values())
