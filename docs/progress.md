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

## M1 done (2026-12-15)
- `radar.http.PoliteClient` (user agent, minimum gap, exponential backoff with jitter, `Retry-After`), adapters for HN, Greenhouse, Lever and Ashby
  validated by pydantic models with schema-change events (unknown, missing and wrongly typed fields, sanitised excerpts only), `radar.db.store` (idempotent upsert by
  `(source, external_id)` and content hash, closing of missing postings, schema events stored with the run), `radar.worker` (Postgres job table, SKIP LOCKED, backoff, failed after N).
- Tests: 31, including "rerunning a window writes nothing new", a 429 with Retry-After, a schema variant raising an event, two workers never sharing a job, and no personal data in the database.
- The sanitiser test found a real gap while writing the Greenhouse test: bare profile links without a scheme (`linkedin.com/in/...`) were not removed. Fixed with a test.
- Fixtures are small inline payloads written from the public documentation, not recorded from the real APIs (hosts are blocked here): their shape is an assumption until the first real run (Kaggle snapshot).
