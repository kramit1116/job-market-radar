"""One JSON line per event on the `radar` logger: runs, schema changes, refused closings, failed checks, API requests.

Lines carry names, counts and timings, never posting text.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from typing import Any

logger = logging.getLogger("radar")


def event(name: str, **fields: Any) -> None:
    logger.info(json.dumps({"ts": round(time.time(), 3), "event": name, **fields}, sort_keys=True, default=str))


def setup(stream: Any = None) -> None:
    """Send the `radar` logger to stderr as bare JSON lines (called by the CLI and the API process)."""
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.handlers[:] = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
