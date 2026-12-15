from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from radar import db

ADMIN = os.environ.get("TEST_ADMIN_DSN", "host=/tmp port=5433 user=pgtest dbname=postgres")


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    try:
        admin = psycopg.connect(ADMIN, autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("no Postgres")
    name = f"radar_{uuid.uuid4().hex[:8]}"
    admin.execute(f"CREATE DATABASE {name}")
    c = psycopg.connect(f"{ADMIN} dbname={name}".replace("dbname=postgres dbname", "dbname"))
    db.migrate(c)
    yield c
    c.close()
    admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
    admin.close()
