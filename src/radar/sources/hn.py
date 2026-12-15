"""Hacker News "Ask HN: Who is hiring?" comments. Usernames are never read into our model; only the text of top-level comments."""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from pydantic import BaseModel, ConfigDict

from radar.http import PoliteClient, SourceError
from radar.model import FetchResult, RawPosting
from radar.sanitise import sanitise
from radar.sources.base import validate

SOURCE = "hn"
API = "https://hacker-news.firebaseio.com/v0"


class Item(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: int
    type: str = "comment"
    parent: int | None = None
    kids: list[int] = []
    text: str | None = None
    time: int | None = None
    deleted: bool = False
    dead: bool = False


KNOWN_IGNORED = {"by", "score", "descendants", "title", "url", "poll", "parts"}  # `by` is the username: dropped here, never modelled


def thread_ids(client: PoliteClient, limit: int = 3) -> list[int]:
    """The newest "Who is hiring?" threads, from the monthly bot account's submissions (a public organisation account)."""
    user = client.get_json(f"{API}/user/whoishiring.json")
    if not isinstance(user, dict) or not isinstance(user.get("submitted"), list):
        raise SourceError("whoishiring: unexpected answer")
    found: list[int] = []
    for item_id in user["submitted"][:12]:
        item = client.get_json(f"{API}/item/{item_id}.json")
        if isinstance(item, dict) and str(item.get("title", "")).startswith("Ask HN: Who is hiring?"):
            found.append(int(item_id))
        if len(found) >= limit:
            break
    return found


SEEKER = re.compile(
    r"seeking work|seeking freelance|willing to relocate|available for hire|looking for (?:a )?(?:job|work|opportunit)"
    r"|r[ée]sum[ée]\s*/\s*cv|\bcv:|\bresume:|open to (?:full|part)[- ]time",
    re.I,
)


def is_employer_post(text: str) -> bool:
    """Keep only comments that follow the "Company | Role | Location" convention and are not people offering themselves.

    Job seekers sometimes post in a hiring thread; their comment describes a person (skills, city, contact), which this project does not store.
    A real posting that does not use the convention is lost with this rule: a deliberate trade for not keeping personal data.
    """
    first = text.split("\n", 1)[0]
    return "|" in first and not SEEKER.search(text[:600])


def parse_comment(item: Item) -> RawPosting | None:
    text = sanitise(item.text or "").text
    first = text.split("\n", 1)[0].strip()
    if not first or not is_employer_post(text):
        return None
    parts = [p.strip() for p in first.split("|")]
    company = parts[0][:120] if len(parts) > 1 else ""
    published = dt.datetime.fromtimestamp(item.time, dt.UTC).isoformat() if item.time else None
    # No URL of the comment's author; the public item page is the only link we keep.
    return RawPosting(SOURCE, str(item.id), first[:200], company, text, f"https://news.ycombinator.com/item?id={item.id}", published)


def fetch_thread(client: PoliteClient, thread: int, seen: set[int] | None = None) -> FetchResult:
    out = FetchResult()
    head = client.get_json(f"{API}/item/{thread}.json")
    kids = head.get("kids") if isinstance(head, dict) else None
    if not isinstance(kids, list):
        raise SourceError(f"thread {thread}: no comments")
    for kid in kids:  # top-level comments only: replies are discussion, not postings
        if seen is not None and kid in seen:
            continue
        raw = client.get_json(f"{API}/item/{kid}.json")
        if not isinstance(raw, dict):
            out.skipped += 1
            continue
        payload: dict[str, Any] = {k: v for k, v in raw.items() if k not in KNOWN_IGNORED}
        item = validate(SOURCE, Item, payload, out.changes)
        if item is None or item.deleted or item.dead or item.parent != thread:
            out.skipped += 1
            continue
        posting = parse_comment(item)
        if posting is None:
            out.skipped += 1
            continue
        out.postings.append(posting)
    out.cursor = str(max(kids)) if kids else None
    return out
