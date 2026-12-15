"""Seniority from the title first, then from years of experience; "unknown" is a valid answer."""

from __future__ import annotations

import re
from dataclasses import dataclass

VERSION = 1
LEVELS = ("intern", "junior", "mid", "senior", "staff", "principal", "lead", "manager", "director", "executive", "unknown")

_TITLE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("intern", re.compile(r"\b(intern|internship|working student|apprentice|co-?op)\b", re.I)),
    ("executive", re.compile(r"\b(vp|vice president|chief|cto|cio|head of engineering)\b", re.I)),
    ("director", re.compile(r"\b(director|head of)\b", re.I)),
    ("manager", re.compile(r"\b(engineering manager|manager|managing)\b", re.I)),
    ("principal", re.compile(r"\b(principal|distinguished|fellow)\b", re.I)),
    ("staff", re.compile(r"\bstaff\b", re.I)),
    ("lead", re.compile(r"\b(lead|tech lead|team lead)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?|iii|level 3|l5)\b", re.I)),
    ("junior", re.compile(r"\b(junior|jr\.?|entry[- ]level|graduate|grad|associate|trainee|new grad)\b", re.I)),
    ("mid", re.compile(r"\b(mid[- ]level|intermediate|ii|level 2)\b", re.I)),
]
_YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2})?\s*(?:years?|yrs?)\b[^.]{0,40}\bexperience|experience[^.]{0,30}?(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)


@dataclass(frozen=True, slots=True)
class Seniority:
    level: str
    basis: str  # "title" | "years" | "unknown"


def classify(title: str, text: str = "") -> Seniority:
    for level, pattern in _TITLE_RULES:
        if pattern.search(title):
            return Seniority(level, "title")
    years = [int(g) for m in _YEARS.finditer(text[:6000]) for g in m.groups() if g]
    if years:
        y = min(years)  # the lowest stated requirement is what the posting asks for at least
        return Seniority("junior" if y <= 2 else "mid" if y <= 4 else "senior", "years")
    return Seniority("unknown", "unknown")
