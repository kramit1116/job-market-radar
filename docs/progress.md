# Progress

## Done
- Design (docs/design.md).
- M0 (partly): Python package `radar`, Makefile (`make check`), compose with pgvector Postgres, `docs/sources.md` with the terms of each source and
  what still has to be confirmed on the first real run. The Next.js app is not scaffolded yet.
- M2: `radar.sanitise` (HTML, e-mail, phone, profile links, handles, cued names) with 16 tests including the stated limit (an uncued name is kept).

## Next
- M1: source adapters (HN, Greenhouse, Lever, Ashby) with fixtures and local fakes, the job table and worker, idempotent upserts, retries and schema-change events.
- Then M3 processors, M4 Kaggle snapshot, M5 search, M6 UI.

## Known problems
- No Postgres with pgvector in the build session; DB tests will use the plain Postgres 16 available locally for tables and full text, and CI for pgvector.
- Source terms were not re-read in the session (hosts blocked): see docs/sources.md.
