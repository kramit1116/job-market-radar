"""Shared helpers for adapters: validate a payload against a pydantic model and report every way it differs as an event."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from radar.model import SchemaChange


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
    """What an event keeps of a value: its shape (type, size, key names), never the value.

    A new field of an ATS can hold anything, a recruiter's name included, and sanitising cannot recognise every name, so
    the event records only that something of this shape appeared.
    """
    if isinstance(value, dict):
        keys = sorted(str(k) for k in value)[:12]
        return f"dict with {len(value)} keys: {', '.join(k[:30] for k in keys)}"
    if isinstance(value, list):
        return f"list of {len(value)} items"
    if isinstance(value, str):
        return f"str of {len(value)} characters"
    return type(value).__name__
