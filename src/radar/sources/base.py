"""Shared helpers for adapters: validate a payload against a pydantic model and report every way it differs as an event."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from radar.model import SchemaChange
from radar.sanitise import sanitise


def validate[M: BaseModel](source: str, model: type[M], payload: dict[str, Any], changes: list[SchemaChange]) -> M | None:
    """Return the model, or None when required fields are missing or have the wrong type. Unknown fields become events.

    Models are declared with `extra="allow"`: a new field never stops ingestion, but it is reported once per payload so
    someone looks at it (it may be a field worth mapping, or a sign the API changed).
    """
    try:
        obj = model.model_validate(payload)
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(p) for p in err["loc"])
            kind = "missing_field" if err["type"] == "missing" else "bad_type"
            changes.append(SchemaChange(source, kind, loc, excerpt(payload)))
        return None
    for name in obj.model_extra or {}:
        changes.append(SchemaChange(source, "unknown_field", name, excerpt(payload.get(name))))
    return obj


def excerpt(value: object) -> str:
    """A short example for an event. It is sanitised like any text: an event must not become a place personal data is kept."""
    return sanitise(str(value)).text[:200]
