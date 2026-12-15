from __future__ import annotations

import html
from typing import Any

from pydantic import BaseModel, ConfigDict

from radar.http import PoliteClient
from radar.model import FetchResult, RawPosting
from radar.sanitise import sanitise
from radar.sources.base import excerpt, validate

SOURCE = "greenhouse"
URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


class Location(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str = ""


class Named(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str = ""


class Job(BaseModel):
    """What we rely on. Anything else the API sends is reported, not used. Recruiter or hiring-manager fields are never mapped."""

    model_config = ConfigDict(extra="allow")
    id: int
    title: str
    absolute_url: str
    updated_at: str | None = None
    first_published: str | None = None
    location: Location | None = None
    content: str = ""
    departments: list[Named] = []
    company_name: str | None = None


# Fields we know exist and deliberately ignore: they would show up as "unknown" otherwise on every run.
# The last six were reported as unknown fields by the first real fetch (2026-12-15) and looked at: none is needed.
KNOWN_IGNORED = {
    "internal_job_id", "requisition_id", "metadata", "offices", "data_compliance", "language",
    "education", "application_deadline", "ai_disclaimer", "include_ai_disclaimer", "ai_opt_out_request_url", "employment",
}  # fmt: skip


def fetch_board(client: PoliteClient, token: str, company: str) -> FetchResult:
    out = FetchResult()
    data = client.get_json(URL.format(token=token), {"content": "true"})
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list):
        from radar.model import SchemaChange

        out.changes.append(SchemaChange(SOURCE, "missing_field", "jobs", excerpt(data)))
        return out
    for raw in jobs:
        if not isinstance(raw, dict):
            out.skipped += 1
            continue
        payload: dict[str, Any] = {k: v for k, v in raw.items() if k not in KNOWN_IGNORED}
        job = validate(SOURCE, Job, payload, out.changes)
        if job is None:
            out.skipped += 1
            continue
        # the API returns the description as escaped HTML: unescape once, then sanitise (which strips the markup)
        text = sanitise(html.unescape(job.content)).text
        out.postings.append(
            RawPosting(
                SOURCE, f"{token}:{job.id}", job.title.strip(), job.company_name or company, text, job.absolute_url,
                job.first_published or job.updated_at, job.location.name if job.location else "",
                {"department": job.departments[0].name} if job.departments else {},
            )
        )  # fmt: skip
    return out
