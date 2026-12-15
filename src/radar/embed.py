"""Embedders behind one interface. The hashing embedder is deterministic and needs no download: it is what tests and the offline
build use. It captures word overlap, not meaning, so a vector-search result measured with it says nothing about a neural model."""

from __future__ import annotations

import hashlib
import re
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

TOKEN = re.compile(r"[a-z0-9+#.]{2,}")


class Embedder(Protocol):
    name: str
    dim: int

    def encode(self, texts: list[str]) -> NDArray[np.float32]: ...


class HashingEmbedder:
    """Signed feature hashing of unigrams and bigrams into `dim` buckets, then L2 normalisation."""

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _features(self, text: str) -> list[str]:
        words = TOKEN.findall(text.lower())
        return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]

    def encode(self, texts: list[str]) -> NDArray[np.float32]:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for f in self._features(t):
                h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
                out[i, h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
            n = float(np.linalg.norm(out[i]))
            if n > 0:
                out[i] /= n
        return out
