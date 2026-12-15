"""Start the API on port 8000 against a fresh database filled with synthetic demo data (for the browser tests)."""

from __future__ import annotations

import os
import sys

import psycopg
import uvicorn

from radar import cli

ADMIN = os.environ.get("E2E_ADMIN_DSN", "host=/tmp port=5433 user=pgtest dbname=postgres")
NAME = "radar_e2e"


def main() -> None:
    admin = psycopg.connect(ADMIN, autocommit=True)
    admin.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")
    admin.execute(f"CREATE DATABASE {NAME}")
    admin.close()
    os.environ["RADAR_DSN"] = f"{ADMIN.replace('dbname=postgres', '')} dbname={NAME}"
    if cli.main(["load-demo"]) != 0:
        sys.exit(1)
    uvicorn.run("radar.api:app_from_env", factory=True, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), log_level="warning")


if __name__ == "__main__":
    main()
