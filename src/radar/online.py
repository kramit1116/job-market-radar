"""The API as it runs in the public demo: no collector, no scheduler, only the generated demo postings.

The real postings may not be republished, so the database behind this app holds nothing but `radar.demo`. A daily call to
/internal/refresh-demo creates the tables when they are missing and moves the demo dates along, so the last month is always this month.
"""

from __future__ import annotations

import hmac
import os
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated

import psycopg
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from radar import api, cli, db, demo, log

LOCK = 20261224  # any fixed number: two refreshes at once wait for each other
# The answers change once a day, so the CDN may keep them for an hour. Browsers ask again each time.
CACHE = "public, max-age=0, s-maxage=3600, stale-while-revalidate=86400"


def database_urls() -> tuple[str, str]:
    """For reading, and for the refresh. The refresh holds a session lock, which a connection pooler in between would lose."""
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url, os.environ.get("DATABASE_URL_UNPOOLED") or url


def refresh(conn: psycopg.Connection) -> dict[str, int]:
    """Create the tables if needed and load the demo postings, dated relative to today. Repeating it changes nothing but dates."""
    conn.execute("SELECT pg_advisory_lock(%s)", (LOCK,))
    try:
        db.migrate(conn)
        postings = demo.synthetic_postings(today=datetime.now(UTC).date())
        counts = cli.load(conn, postings, "demo", "synthetic")
        with conn.cursor() as cur:  # the date is not part of the content hash, so `load` alone would leave old dates in place
            cur.executemany("UPDATE raw_postings SET published = %s WHERE source = 'demo' AND external_id = %s", [(p.published, p.external_id) for p in postings])
        conn.commit()
        return counts | cli.build_derived(conn)
    finally:
        conn.rollback()
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        conn.commit()


def create_online_app(connect: Callable[[], psycopg.Connection] | None = None) -> FastAPI:
    log.setup()
    url, direct = ("", "") if connect else database_urls()  # fail at start, not at the first visitor
    get = connect or (lambda: db.connect(url))
    get_direct = connect or (lambda: db.connect(direct))
    app = api.create_app(get)

    @app.middleware("http")
    async def cache(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        cacheable = request.method == "GET" and request.url.path.startswith("/api/") and response.status_code == 200
        response.headers["Cache-Control"] = CACHE if cacheable else "no-store"
        return response

    @app.exception_handler(psycopg.Error)
    async def database_down(_: Request, error: Exception) -> JSONResponse:
        log.event("database_error", error=type(error).__name__)
        return JSONResponse({"detail": "The database did not answer. Try again in a moment."}, 503)

    @app.get("/internal/refresh-demo")
    def refresh_demo(authorization: Annotated[str, Header()] = "") -> dict[str, int]:
        secret = os.environ.get("CRON_SECRET", "")
        if not secret or not hmac.compare_digest(authorization.encode(), f"Bearer {secret}".encode()):
            raise HTTPException(401, "not allowed")
        conn = get_direct()
        try:
            return refresh(conn)
        finally:
            conn.close()

    return app
