from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from radar.http import PoliteClient
from radar.model import FetchResult, RawPosting, SchemaChange
from radar.sanitise import sanitise
from radar.sources.base import excerpt, validate

SOURCE = "ashby"
URL = "https://api.ashbyhq.com/posting-api/job-board/{board}"


class Job(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    title: str
    jobUrl: str  # noqa: N815
    publishedAt: str | None = None  # noqa: N815
    location: str = ""
    isRemote: bool | None = None  # noqa: N815
    department: str | None = None
    team: str | None = None
    employmentType: str | None = None  # noqa: N815
    descriptionPlain: str = ""  # noqa: N815
    isListed: bool = True  # noqa: N815
    workplaceType: str | None = None  # noqa: N815  # "Remote" / "Hybrid" / "OnSite": seen in the first real fetch, useful for work mode


KNOWN_IGNORED = {"descriptionHtml", "applyUrl", "address", "secondaryLocations", "compensation", "shouldDisplayCompensationOnJobPostings"}


def fetch_board(client: PoliteClient, board: str, display: str) -> FetchResult:
    out = FetchResult()
    data = client.get_json(URL.format(board=board))
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list):
        out.changes.append(SchemaChange(SOURCE, "missing_field", "jobs", excerpt(data)))
        return out
    for raw in jobs:
        if not isinstance(raw, dict):
            out.skipped += 1
            continue
        payload: dict[str, Any] = {k: v for k, v in raw.items() if k not in KNOWN_IGNORED}
        j = validate(SOURCE, Job, payload, out.changes)
        if j is None or not j.isListed:
            out.skipped += 1
            continue
        extra = {
            k: v
            for k, v in {"department": j.department, "team": j.team, "employment": j.employmentType, "remote": j.isRemote, "workplace": j.workplaceType}.items()
            if v is not None and v != ""
        }
        out.postings.append(
            RawPosting(
                SOURCE,
                f"{board}:{j.id}",
                j.title.strip(),
                display,
                sanitise(j.descriptionPlain).text,
                j.jobUrl,
                j.publishedAt,
                j.location,
                extra,
            )
        )
    return out
