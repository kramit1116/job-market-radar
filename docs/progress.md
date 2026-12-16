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

## M3 (processors) and M7 (checks) done (2026-12-15)
- `radar.skills` + `taxonomy/skills.yaml` (68 skills, ambiguous names with context rules), `radar.seniority`, `radar.location` (built-in gazetteer as a stand-in for GeoNames),
  `radar.dedup` (MinHash 64 permutations, 16 bands, Jaccard 0.8, same company), `radar.process` (derived rows carry processor versions, reprocessing, clusters), `radar.quality` (SQL checks).
- 93 tests. These are rule tests on invented examples: they show the rules do what they say, not how accurate they are on real postings. Accuracy needs M4 (labelled samples).

## Next
- M4: Kaggle snapshot kernel (the adapters fetch, sanitise and return compressed parts under 3 MB), then labelled samples and guidelines (`docs/labelling.md`, `eval/labels/`) and `results/processing_eval.json`.
- M5: search (full text now; pgvector in CI and Kaggle; hashing embedder for tests), nDCG evaluation.
- M6: FastAPI + Next.js UI with the CV skill-gap in the browser (TypeScript port of the matcher, tested against the Python one).
- M8: README, CI. Freshness measurement needs real runs.

## Build stage finished (2026-12-15)
- M4 snapshot (Kaggle, 5,893 postings), labels and results (dedup, skills, seniority/mode/country), M5 search and evaluation, M6 API and UI with Playwright, M7 timing, M8 README and CI.
- Fixes found by real data: dedup chaining, MinHash speed, job-seeker comments, matcher bugs, country detection, duplicate search results (docs/design.md section 10).
- Not run: CI on claude/ci (never pushed this stage), docker build. Next: reviewer; then measure stage = optional neural embeddings on Kaggle, human re-check of labels.

## Fix round 1 (review 60302f3)
- 1 worker: `radar worker`, lease reclaim, failed-job cool-down, processing and checks after each pass, compose `worker` service (profile `live`). Freshness is still not measured (never run against real sources); the README says so.
- 2 broken fetch and short fetch close nothing; board prefix compared literally. 3 terms not verified: stated in README and docs/sources.md, listed as an owner task. 4 JSON logs, `/metrics`.
- 5 skills resolve through the taxonomy (404 when unknown). 6 evaluation docs match the files; served hybrid depth equals the evaluated one (100). 7 events keep the shape of a value. 8 rerun commands and snapshot availability in the README.
- 146 tests. CI not pushed: the three `claude/ci` pushes of 2026-12-15 are used; push once on the next day and record the run.

## Measure stage (2026-12-15)
- N1 done (egg-info untracked). N2 not done: the three claude/ci pushes of today are used; push once tomorrow and record the run id. Neural embeddings, LLM extractor and freshness stay unmeasured and the README says so.


## Fix round 2 (final check part 2, 2026-12-16)
- F3: an unknown skill still gets a 404 from the API; the Trends and Co-occurrence pages now show "not a skill in the taxonomy" instead of an error box. The e2e tests assert that state (21 passed in the session, all three widths).
- F4: ruff 0.17.7 and mypy 2.4.1 are pinned in the dev extra; code formatted with that ruff; ruff, mypy and 146 tests pass in the session.
