from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest

from radar import cli, snapshot
from radar.demo import synthetic_postings
from tests.conftest import ADMIN


def test_demo_data_is_deterministic_and_flagged_as_demo() -> None:
    a, b = synthetic_postings(30), synthetic_postings(30)
    assert a == b and {p.source for p in a} == {"demo"}
    assert all("example.invalid" in p.url for p in a)  # never a real address


def test_load_snapshot_then_process_is_idempotent(conn: psycopg.Connection, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot.write_parts(synthetic_postings(60), tmp_path)
    monkeypatch.setenv("RADAR_DSN", f"{ADMIN} dbname={conn.info.dbname}".replace("dbname=postgres dbname", "dbname"))
    assert cli.main(["load-snapshot", str(tmp_path)]) == 0
    n = conn.execute("SELECT count(*) FROM raw_postings").fetchone()
    assert n == (60,)
    assert conn.execute("SELECT count(*) FROM embeddings").fetchone() == (60,)
    assert cli.main(["load-snapshot", str(tmp_path)]) == 0  # again: nothing new
    assert conn.execute("SELECT count(*) FROM raw_postings").fetchone() == (60,)
    assert conn.execute("SELECT count(*) FROM embeddings").fetchone() == (60,)
    assert os.environ["RADAR_DSN"]
