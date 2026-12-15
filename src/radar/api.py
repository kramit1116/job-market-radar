"""The HTTP API. Read-only. There is no endpoint that accepts a CV: the skill-gap view runs in the browser, and the only
thing the browser needs from the server is the taxonomy (public data) and the skills of a search."""

from __future__ import annotations

import os
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal

import psycopg
import yaml
from fastapi import FastAPI, HTTPException, Query, Request, Response

from radar import analytics, db, log, search
from radar.embed import HashingEmbedder
from radar.skills import TAXONOMY_PATH, resolve_skill

Mode = Literal["keyword", "vector", "hybrid"]
MAX_QUERY = 300


def create_app(connect: Callable[[], psycopg.Connection] | None = None) -> FastAPI:
    app = FastAPI(title="Job Market Radar", version="0.1.0")
    embedder = HashingEmbedder()
    get = connect or (lambda: db.connect(os.environ.get("RADAR_DSN", "postgresql://radar:radar@localhost:5432/radar")))

    requests: Counter[tuple[str, str, int]] = Counter()  # (method, route, status)
    seconds: dict[str, float] = {}

    @app.middleware("http")
    async def measure(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "unmatched")
            took = time.perf_counter() - started
            requests[(request.method, route, status)] += 1
            seconds[route] = seconds.get(route, 0.0) + took
            if route != "/metrics":
                log.event("request", method=request.method, route=route, status=status, ms=round(took * 1000, 1))

    def known(skill: str) -> str:
        name = resolve_skill(skill)
        if name is None:
            raise HTTPException(404, f"unknown skill {skill!r}; see /api/taxonomy for the names and aliases")
        return name

    def run[T](fn: Callable[[psycopg.Connection], T]) -> T:
        conn = get()
        try:
            return fn(conn)
        finally:
            conn.close()

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz(response: Response) -> dict[str, str]:
        try:
            run(lambda c: c.execute("SELECT 1").fetchone())
        except psycopg.Error:
            response.status_code = 503
            return {"status": "database unavailable"}
        return {"status": "ready"}

    @app.get("/metrics")
    def metrics() -> Response:
        lines = ["# TYPE radar_requests_total counter"]
        for (method, route, status), n in sorted(requests.items()):
            lines.append(f'radar_requests_total{{method="{method}",route="{route}",status="{status}"}} {n}')
        lines.append("# TYPE radar_request_seconds_total counter")
        lines += [f'radar_request_seconds_total{{route="{r}"}} {t:.4f}' for r, t in sorted(seconds.items())]
        try:
            rows = run(analytics.source_gauges)
            lines += ["# TYPE radar_open_postings gauge", "# TYPE radar_seconds_since_last_ok_run gauge", "# TYPE radar_jobs gauge"]
            for r in rows["sources"]:
                lines.append(f'radar_open_postings{{source="{r["source"]}"}} {r["open"]}')
                if r["since_ok"] is not None:
                    lines.append(f'radar_seconds_since_last_ok_run{{source="{r["source"]}"}} {r["since_ok"]:.0f}')
            for state, n in rows["jobs"].items():
                lines.append(f'radar_jobs{{state="{state}"}} {n}')
        except psycopg.Error:
            lines.append("radar_database_up 0")
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    @app.get("/api/sources")
    def sources() -> list[dict[str, Any]]:
        return run(analytics.sources_status)

    @app.get("/api/skills")
    def top(limit: Annotated[int, Query(ge=1, le=100)] = 30, seniority: str | None = None, work_mode: str | None = None) -> dict[str, Any]:
        return run(lambda c: analytics.top_skills(c, limit, seniority, work_mode))

    @app.get("/api/trends")
    def trends(
        skill: Annotated[str, Query(min_length=1, max_length=60)],
        seniority: str | None = None,
        work_mode: str | None = None,
        min_count: Annotated[int, Query(ge=1, le=1000)] = 20,
        months: Annotated[int, Query(ge=1, le=240)] = 12,
    ) -> dict[str, Any]:
        name = known(skill)
        return {"skill": name, "min_count": min_count, "points": run(lambda c: analytics.trends(c, name, seniority, work_mode, min_count, months))}

    @app.get("/api/cooccurrence")
    def cooccurrence(skill: Annotated[str, Query(min_length=1, max_length=60)], limit: Annotated[int, Query(ge=1, le=50)] = 15) -> dict[str, Any]:
        name = known(skill)
        return run(lambda c: analytics.cooccurrence(c, name, limit))

    @app.get("/api/search")
    def search_(q: Annotated[str, Query(min_length=1, max_length=MAX_QUERY)], mode: Mode = "hybrid", limit: Annotated[int, Query(ge=1, le=50)] = 20) -> dict[str, Any]:
        def go(c: psycopg.Connection) -> list[search.Key]:
            if mode == "keyword":
                return search.keyword(c, q, limit)
            if mode == "vector":
                return search.vector(c, embedder, q, limit)
            return search.hybrid(c, embedder, q, limit)

        def fetch(c: psycopg.Connection) -> dict[str, Any]:
            keys = go(c)
            out = []
            for source, ext in keys:
                row = c.execute(
                    "SELECT r.title, r.company, r.location, r.url, r.published, d.skills, d.seniority, d.work_mode FROM raw_postings r"
                    " LEFT JOIN derived d USING (source, external_id) WHERE r.source = %s AND r.external_id = %s",
                    (source, ext),
                ).fetchone()
                if row:
                    out.append(
                        {
                            "id": f"{source}:{ext}",
                            "title": row[0],
                            "company": row[1],
                            "location": row[2],
                            "url": row[3],
                            "published": row[4],
                            "skills": row[5] or [],
                            "seniority": row[6],
                            "work_mode": row[7],
                        }
                    )
            return {"query": q, "mode": mode, "count": len(out), "results": out}

        return run(fetch)

    @app.get("/api/taxonomy")
    def taxonomy() -> dict[str, Any]:
        """The public skill list, so the browser can match a CV locally. Same file the Python matcher uses."""
        data = yaml.safe_load(TAXONOMY_PATH.read_text())
        if not isinstance(data, dict):
            raise HTTPException(500, "taxonomy unreadable")
        return data

    return app


def app_from_env() -> FastAPI:  # for `uvicorn radar.api:app_from_env --factory`
    return create_app()
