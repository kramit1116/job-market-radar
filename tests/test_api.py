from __future__ import annotations

from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from radar import api, db, embed, search
from tests.conftest import ADMIN
from tests.test_analytics import seed


@pytest.fixture
def client(conn: psycopg.Connection) -> Iterator[TestClient]:
    seed(conn, 30, 5)
    search.index_embeddings(conn, embed.HashingEmbedder())

    def connect() -> psycopg.Connection:
        return db.connect(f"{ADMIN} dbname={conn.info.dbname}".replace("dbname=postgres dbname", "dbname"))

    yield TestClient(api.create_app(connect))


def test_health_and_ready(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200


def test_not_ready_without_a_database() -> None:
    def broken() -> psycopg.Connection:
        return psycopg.connect("host=/nonexistent port=1 connect_timeout=1")

    r = TestClient(api.create_app(broken)).get("/readyz")
    assert r.status_code == 503


def test_trends_carry_counts(client: TestClient) -> None:
    r = client.get("/api/trends", params={"skill": "Python", "min_count": 20}).json()
    assert r["points"][0]["total"] == 30 and r["points"][0]["share"] == 0.5
    assert r["points"][1]["share"] is None and r["points"][1]["total"] == 5


def test_search_modes_return_the_same_shape(client: TestClient) -> None:
    for mode in ("keyword", "vector", "hybrid"):
        r = client.get("/api/search", params={"q": "python postgresql", "mode": mode}).json()
        assert r["mode"] == mode and r["count"] == len(r["results"]) > 0
        assert {"id", "title", "company", "url", "skills"} <= set(r["results"][0])


def test_bad_input_is_a_422_not_a_500(client: TestClient) -> None:
    assert client.get("/api/search", params={"q": ""}).status_code == 422
    assert client.get("/api/search", params={"q": "x" * 301}).status_code == 422
    assert client.get("/api/search", params={"q": "x", "mode": "magic"}).status_code == 422
    assert client.get("/api/trends", params={"skill": "Python", "min_count": 0}).status_code == 422
    assert client.get("/api/search", params={"q": "'; DROP TABLE raw_postings; --"}).status_code == 200


def test_cooccurrence_skills_taxonomy_and_sources(client: TestClient) -> None:
    assert client.get("/api/cooccurrence", params={"skill": "Python"}).json()["with_skill"] > 0
    assert client.get("/api/skills", params={"limit": 3}).json()["total"] > 0
    tax = client.get("/api/taxonomy").json()
    assert "skills" in tax or len(tax) > 0
    assert client.get("/api/sources").json()[0]["source"] == "t"


def test_no_endpoint_accepts_a_cv() -> None:
    methods = {m for r in api.create_app(lambda: None).routes for m in (getattr(r, "methods", None) or set())}  # type: ignore[arg-type, return-value]
    assert methods <= {"GET", "HEAD", "OPTIONS"}  # read-only: nothing can receive a CV (or anything else)


def test_skill_names_are_case_insensitive_and_unknown_ones_are_404(client: TestClient) -> None:
    lower = client.get("/api/trends", params={"skill": "python", "min_count": 20}).json()
    assert lower["skill"] == "Python" and lower["points"][0]["share"] == 0.5
    assert client.get("/api/cooccurrence", params={"skill": "python"}).json()["with_skill"] > 0
    r = client.get("/api/trends", params={"skill": "notaskill"})
    assert r.status_code == 404 and "taxonomy" in r.json()["detail"]
    assert client.get("/api/cooccurrence", params={"skill": "notaskill"}).status_code == 404


def test_metrics_count_requests_and_show_source_gauges(client: TestClient) -> None:
    client.get("/api/skills")
    client.get("/api/trends", params={"skill": "nope"})
    text = client.get("/metrics").text
    assert 'radar_requests_total{method="GET",route="/api/skills",status="200"} 1' in text
    assert 'route="/api/trends",status="404"' in text
    assert "radar_open_postings{source=" in text


def test_requests_are_logged_as_json_lines(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    import json
    import logging

    caplog.set_level(logging.INFO, logger="radar")
    client.get("/api/skills")
    lines = [json.loads(r.message) for r in caplog.records if r.name == "radar"]
    assert lines and lines[-1]["event"] == "request" and lines[-1]["route"] == "/api/skills" and lines[-1]["status"] == 200
