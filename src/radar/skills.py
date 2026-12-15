"""Taxonomy skill matcher (baseline extractor). Aliases match case-insensitively on whole tokens; ambiguous names ("Go", "R", "C",
"Rust", "Swift", "Spark", ...) match only with the exact capitalisation and a context word within a few tokens, and never in
phrases such as "go to market", "R&D", "Series C". The matcher version is stored on every derived row."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

MATCHER_VERSION = 3  # 2: a one-letter name next to an accented letter is not a hit; 3: URLs are ignored, an employer's own name is not a skill unless in the title
CONTEXT_WINDOW = 8  # tokens on each side
_TOKEN = re.compile(r"[A-Za-z0-9+#.\-/]+")
_NOT_AFTER = {
    "series",
    "plan",
    "type",
    "vitamin",
    "grade",
    "class",
    "option",
    "tier",
    "hepatitis",
    "level",
    "category",
    "phase",
    "stage",
    "round",
    "part",
    "section",
    "vision",
}
_NOT_BEFORE = {"to", "live", "above", "beyond", "the", "further", "ahead", "through", "getter", "for", "out", "back", "wild", "forward", "big", "after", "along"}


@dataclass(frozen=True, slots=True)
class Skill:
    name: str
    category: str
    aliases: tuple[str, ...]
    ambiguous: tuple[str, ...]
    context: frozenset[str]
    deny: tuple[str, ...]


@dataclass(slots=True)
class Taxonomy:
    version: int
    skills: list[Skill]
    patterns: list[tuple[Skill, re.Pattern[str]]] = field(default_factory=list)


def load_taxonomy(path: Path) -> Taxonomy:
    data: dict[str, Any] = yaml.safe_load(path.read_text())
    skills = [
        Skill(
            s["name"], s["category"], tuple(a.lower() for a in s.get("aliases", [])), tuple(s.get("ambiguous_alias", [])),
            frozenset(c.lower() for c in s.get("context", [])), tuple(s.get("deny", [])),
        )
        for s in data["skills"]
    ]  # fmt: skip
    names = [s.name for s in skills]
    if len(set(names)) != len(names):
        raise ValueError("duplicate skill names in the taxonomy")
    t = Taxonomy(int(data["version"]), skills)
    for s in skills:
        if s.aliases:
            alt = "|".join(re.escape(a) for a in sorted(s.aliases, key=len, reverse=True))
            t.patterns.append((s, re.compile(rf"(?<![A-Za-z0-9+#]){'(?:' + alt + ')'}(?![A-Za-z0-9+#])", re.I)))
    return t


TAXONOMY_PATH = Path(__file__).resolve().parents[2] / "taxonomy" / "skills.yaml"


@lru_cache(maxsize=1)
def default_taxonomy() -> Taxonomy:
    return load_taxonomy(TAXONOMY_PATH)


def _words(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def _ambiguous_hits(skill: Skill, text: str, words: list[tuple[str, int, int]]) -> bool:
    for alias in skill.ambiguous:
        for i, (w, start, end) in enumerate(words):
            token = w.strip(".,;:()-/")
            if token != alias:
                continue
            nxt = text[end : end + 1]
            if nxt.isalpha() or text[max(0, start - 1) : start].isalpha():
                continue  # the token is part of a word with non-ASCII letters ("Résumé" -> R, sum)
            if nxt in {"&"} or text[max(0, start - 1) : start] in {"&", "-"}:
                continue  # R&D, R-squared written with a dash, Q&R
            if i > 0 and words[i - 1][0].lower().strip(".,;:()") in _NOT_AFTER:
                continue
            if i + 1 < len(words) and words[i + 1][0].lower().strip(".,;:()") in _NOT_BEFORE | {"suite", "level"}:
                continue
            lo, hi = max(0, i - CONTEXT_WINDOW), min(len(words), i + CONTEXT_WINDOW + 1)
            near = {words[j][0].lower().strip(".,;:()") for j in range(lo, hi) if j != i}
            near |= {n.replace("/", " ") for n in near}
            if near & skill.context or any(c in " ".join(near) for c in skill.context if " " in c):
                return True
    return False


_URL = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|io|ai|dev)\b(?:/\S*)?", re.I)


def extract(text: str, tax: Taxonomy | None = None, employer: str = "", title: str = "") -> list[str]:
    """Canonical skill names found in the text, in taxonomy order, each once.

    Web addresses are removed first ("github.com/..." is a link, not a skill). `employer`: a skill that is the employer's own name
    ("MongoDB is built for change" in a MongoDB posting) counts only if the title mentions it.
    """
    tax = tax or default_taxonomy()
    text = _URL.sub(" ", text)
    words = _words(text)
    found: dict[str, None] = {}
    lowered = text.lower()
    for skill, pattern in tax.patterns:
        for m in pattern.finditer(text):
            if any(re.search(d, lowered[max(0, m.start() - 12) : m.end() + 12]) for d in skill.deny):
                continue
            found[skill.name] = None
            break
    for skill in tax.skills:
        if skill.ambiguous and skill.name not in found and _ambiguous_hits(skill, text, words):
            found[skill.name] = None
    if employer:
        own = employer.strip().lower()
        for name in [n for n in found if n.lower() == own]:
            if name.lower() not in title.lower():
                del found[name]
    order = {s.name: i for i, s in enumerate(tax.skills)}
    return sorted(found, key=order.__getitem__)


def resolve_skill(name: str, tax: Taxonomy | None = None) -> str | None:
    """The canonical skill name for a name or alias in any letter case, or None when the taxonomy does not know it."""
    tax = tax or default_taxonomy()
    wanted = name.strip().lower()
    for skill in tax.skills:
        if wanted == skill.name.lower() or wanted in skill.aliases:
            return skill.name
    return None
