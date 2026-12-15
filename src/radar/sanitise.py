"""Remove personal data from posting text before anything is stored (design 3.3).

What is removed: HTML markup and entities, e-mail addresses (including "name at domain dot com" spellings), phone numbers,
links to personal profiles (LinkedIn people, X/Twitter, GitHub users, Mastodon-style handles), "@handle" mentions, and names that
follow a contact cue ("contact Jane Doe", "recruiter: John Smith", "ask for Priya"). What is kept: company names, product names,
company URLs and everything about the job.

What it cannot do: find a person's name that appears without a contact cue ("Our CTO Jane Doe founded..."). That is a stated limit;
`tests/test_sanitise.py` lists the cases that are and are not caught, and a manual review of a snapshot sample is part of M4.
"""

from __future__ import annotations

import html
import re
from collections import Counter
from dataclasses import dataclass, field

_TAG = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<\s*(?:br|/p|/li|/div|p|li|div)\b[^>]*>", re.I)
_EMAIL = re.compile(
    r"[A-Za-z0-9._%+\-]+\s?(?:@|\(at\)|\[at\])\s?[A-Za-z0-9\-]+(?:\s?(?:\.|\(dot\)|\[dot\])\s?[A-Za-z0-9\-]+)+",
    re.I,
)
_SPELLED_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+ at [A-Za-z0-9\-]+ dot [A-Za-z]{2,}(?: dot [A-Za-z]{2,})*\b", re.I)
_URL = re.compile(
    r"(?:https?://|www\.|\b(?:[a-z]{2,3}\.)?(?:linkedin|twitter|x|github|facebook|instagram|keybase|about|medium)\.(?:com|io|me)/)[^\s<>\"')\]]+",
    re.I,
)
_PROFILE_HOSTS = re.compile(
    r"(?:linkedin\.com/(?:in|pub|comm/in)/|(?:twitter|x)\.com/(?!i/|search|intent|share|hashtag)[A-Za-z0-9_]{1,15}(?:[/?#]|$)|"
    r"github\.com/[A-Za-z0-9\-]+/?(?:[?#]|$)|facebook\.com/(?!pages|groups|events)[A-Za-z0-9.]+|instagram\.com/[A-Za-z0-9_.]+|"
    r"keybase\.io/|about\.me/|medium\.com/@|[a-z0-9.\-]+/@[A-Za-z0-9_]+)",
    re.I,
)
_HANDLE = re.compile(r"(?<![\w.])@[A-Za-z0-9_]{2,30}\b")
_PHONE = re.compile(
    r"(?<![\w$€£,./-])(?:\+\d{1,3}[\s.\-]?(?:\(\d{1,4}\)[\s.\-]?)?\d{1,4}(?:[\s.\-]\d{2,5}){2,4}"  # +1 415 555 0134
    r"|\(\d{2,5}\)[\s.\-]?\d{3,4}[\s.\-]?\d{3,5}"  # (020) 7946 0958
    r"|\d{3,4}[\s.\-]\d{3,4}[\s.\-]\d{3,4})(?![\w-])"  # 415-555-0134
)
_NAME = r"(?:[A-Z][a-zA-Z'’\-]+)(?:\s+[A-Z][a-zA-Z'’\-]+){0,2}"
_CUE = re.compile(
    r"\b((?i:contact|contacting|email|e-mail|dm|reach out to|ask for|attn|attention|recruiter|hiring manager|"
    r"talent partner|sourcer|recruiting contact|posted by)\s*[:\-]?\s*)(" + _NAME + r")",
)
_SPACE = re.compile(r"[ \t ]+")
_BLANKS = re.compile(r"\n{3,}")

# Words that follow a cue but are not a person. Cues that often precede places or products ("from Berlin", "call Python") are not cues.
_NOT_A_NAME = {
    "Us",
    "Our",
    "The",
    "Team",
    "Hr",
    "HR",
    "Recruiting",
    "Careers",
    "Jobs",
    "Support",
    "Sales",
    "Info",
    "Apply",
    "Please",
    "Me",
    "You",
}


@dataclass(slots=True)
class Sanitised:
    text: str
    removed: Counter[str] = field(default_factory=Counter)


def sanitise(raw: str) -> Sanitised:
    removed: Counter[str] = Counter()
    text = _BREAK.sub("\n", raw)
    text = _TAG.sub(" ", text)
    text = html.unescape(text)  # after the tags: "&lt;b&gt;" is text, not markup

    def sub(pattern: re.Pattern[str], label: str, repl: str, s: str) -> str:
        s, n = pattern.subn(repl, s)
        removed[label] += n
        return s

    text = sub(_EMAIL, "email", "[email removed]", text)
    text = sub(_SPELLED_EMAIL, "email", "[email removed]", text)

    def url(m: re.Match[str]) -> str:
        if _PROFILE_HOSTS.search(m.group(0)):
            removed["profile_link"] += 1
            return "[profile link removed]"
        return m.group(0)

    text = _URL.sub(url, text)
    text = sub(_HANDLE, "handle", "[handle removed]", text)
    text = sub(_PHONE, "phone", "[phone removed]", text)

    def cue(m: re.Match[str]) -> str:
        words = m.group(2).split()
        while words and words[-1] in _NOT_A_NAME:
            words.pop()
        if not words or words[0] in _NOT_A_NAME:
            return m.group(0)
        removed["name"] += 1
        return m.group(1) + "[name removed]"

    text = _CUE.sub(cue, text)
    text = _SPACE.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _BLANKS.sub("\n\n", text).strip()
    return Sanitised(text, +removed)
