from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from radar import db, demo, online
from tests.conftest import ADMIN

KEY = {"Authorization": "Bearer test-secret"}


@pytest.fixture
def client(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CRON_SECRET", "test-secret")

    def connect() -> psycopg.Connection:
        return db.connect(f"{ADMIN} dbname={conn.info.dbname}".replace("dbname=postgres dbname", "dbname"))

    yield TestClient(online.create_online_app(connect))


def test_only_the_months_move_with_today() -> None:
    assert demo.months_until(date(2027, 2, 3)) == ["2026-10", "2026-11", "2026-12", "2027-01", "2027-02"]
    old, new = demo.synthetic_postings(50), demo.synthetic_postings(50, today=date(2027, 2, 3))
    assert [(p.title, p.text, p.location) for p in old] == [(p.title, p.text, p.location) for p in new]
    assert max(p.published or "" for p in new) <= "2027-02-03"


def test_refresh_needs_the_secret(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.get("/internal/refresh-demo").status_code == 401
    assert client.get("/internal/refresh-demo", headers={"Authorization": "Bearer wrong"}).status_code == 401
    monkeypatch.delenv("CRON_SECRET")
    assert client.get("/internal/refresh-demo", headers={"Authorization": "Bearer "}).status_code == 401


def test_refresh_fills_the_demo_and_can_be_repeated(client: TestClient, conn: psycopg.Connection) -> None:
    first = client.get("/internal/refresh-demo", headers=KEY).json()
    assert first["inserted"] == 240 and first["embedded"] == 240
    conn.execute("UPDATE raw_postings SET published = '2020-01-15'")  # as if months had passed
    conn.commit()
    again = client.get("/internal/refresh-demo", headers=KEY).json()
    assert again["unchanged"] == 240 and again["derived"] == 0
    assert conn.execute("SELECT count(*), min(published) > '2020-01-15' FROM raw_postings").fetchone() == (240, True)
    assert [s["source"] for s in client.get("/api/sources").json()] == ["demo"]


def test_good_answers_may_be_cached_and_others_may_not(client: TestClient) -> None:
    client.get("/internal/refresh-demo", headers=KEY)
    assert "s-maxage" in client.get("/api/skills").headers["cache-control"]
    assert client.get("/api/trends", params={"skill": "nope"}).headers["cache-control"] == "no-store"
    assert client.get("/internal/refresh-demo").headers["cache-control"] == "no-store"


def test_a_sleeping_database_is_a_503() -> None:
    def broken() -> psycopg.Connection:
        raise psycopg.OperationalError("down")

    r = TestClient(online.create_online_app(broken)).get("/api/skills")
    assert r.status_code == 503 and "Try again" in r.json()["detail"]


def test_it_refuses_to_start_without_a_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        online.create_online_app()
