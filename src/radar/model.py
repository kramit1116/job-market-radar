from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class RawPosting:
    """One posting as the source gave it, after validation and sanitising, before any derived field."""

    source: str
    external_id: str
    title: str
    company: str
    text: str  # sanitised plain text
    url: str  # the public posting URL (company page, not a person)
    published: str | None  # ISO date or datetime as given by the source, if any
    location: str = ""
    extra: dict[str, Any] = field(default_factory=dict)  # small source-specific facts (department, commitment, ...)

    @property
    def content_hash(self) -> str:
        body = {"t": self.title, "c": self.company, "x": self.text, "l": self.location, "e": self.extra}
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class SchemaChange:
    """The source sent something the adapter's model does not describe."""

    source: str
    kind: str  # "unknown_field" | "missing_field" | "bad_type"
    field: str
    example: str  # a short sanitised excerpt, so the event can be understood without the payload


@dataclass(slots=True)
class FetchResult:
    postings: list[RawPosting] = field(default_factory=list)
    changes: list[SchemaChange] = field(default_factory=list)
    skipped: int = 0  # items that were not postings (deleted, dead, not hiring comments, ...)
    cursor: str | None = None
