from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from radar.http import PoliteClient
from radar.model import FetchResult, RawPosting, SchemaChange
from radar.sanitise import sanitise
from radar.sources.base import validate

SOURCE = "lever"
URL = "https://api.lever.co/v0/postings/{company}"


class Categories(BaseModel):
    model_config = ConfigDict(extra="allow")
    commitment: str | None = None
    department: str | None = None
    location: str | None = None
    team: str | None = None
    allLocations: list[str] = []  # noqa: N815 - the API's own name


class Posting(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    text: str  # the job title
    hostedUrl: str  # noqa: N815
    createdAt: int | None = None  # noqa: N815 - milliseconds since the epoch
    categories: Categories = Categories()
    descriptionPlain: str = ""  # noqa: N815
    additionalPlain: str = ""  # noqa: N815
    workplaceType: str | None = None  # noqa: N815


KNOWN_IGNORED = {
    "applyUrl",
    "description",
    "descriptionBody",
    "descriptionBodyPlain",
    "opening",
    "openingPlain",
    "lists",
    "additional",
    "country",
    "salaryRange",
    "salaryDescription",
    "salaryDescriptionPlain",
}


def fetch_company(client: PoliteClient, company: str, display: str) -> FetchResult:
    out = FetchResult()
    data = client.get_json(URL.format(company=company), {"mode": "json"})
    if not isinstance(data, list):
        out.changes.append(SchemaChange(SOURCE, "bad_type", "<root>", str(data)[:200]))
        return out
    for raw in data:
        if not isinstance(raw, dict):
            out.skipped += 1
            continue
        payload: dict[str, Any] = {k: v for k, v in raw.items() if k not in KNOWN_IGNORED}
        p = validate(SOURCE, Posting, payload, out.changes)
        if p is None:
            out.skipped += 1
            continue
        published = datetime.fromtimestamp(p.createdAt / 1000, UTC).isoformat() if p.createdAt else None
        text = sanitise(f"{p.descriptionPlain}\n\n{p.additionalPlain}").text
        extra = {
            k: v
            for k, v in {
                "department": p.categories.department,
                "team": p.categories.team,
                "commitment": p.categories.commitment,
                "workplace": p.workplaceType,
            }.items()
            if v
        }
        out.postings.append(
            RawPosting(
                SOURCE, f"{company}:{p.id}", p.text.strip(), display, text, p.hostedUrl, published, p.categories.location or "", extra
            )
        )
    return out
