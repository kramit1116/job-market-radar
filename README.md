# Job Market Radar

[![CI](https://github.com/kramit1116/job-market-radar/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kramit1116/job-market-radar/actions/workflows/ci.yml)

Shows which skills employers ask for, from public job postings that allow automated use. It collects postings, removes duplicates, extracts skills, seniority
and location, and offers trends (with sample sizes), skill co-occurrence, keyword/vector/hybrid search, and a skill-gap view against a pasted CV that never
leaves the browser.

**Try it online:** https://job-market-radar-nine.vercel.app (start with *Skill gap*, it has a sample CV). The public demo runs on 240 generated postings from invented companies and says so on
every page, because the real postings may not be republished. The collector and the scheduler run only on your own machine.

![Trends from the 2026-12-15 snapshot](docs/screenshots/trends.png)

The screenshot is the real UI on the real snapshot (4,609 distinct postings). It shows counts only.

## What the data is, and is not

- **Sources:** Hacker News "Who is hiring?" (official API) and the public job-board APIs of Greenhouse, Lever and Ashby for a configured list of companies
  (`kaggle/snapshot/config.json`). Terms per source: `docs/sources.md`. No LinkedIn, Naukri, Indeed or any site that refuses automated use.
  The terms of each source were checked on 2026-12-16, see `docs/sources.md`. The snapshot is private and is not in this repository.
- **One snapshot, taken 2026-12-15** in a private Kaggle kernel: 5,893 postings fetched, 5,864 kept after
  dropping 29 Hacker News comments from job seekers, 4,609 after counting duplicates once. 35 of 42 targets answered with postings; 3 boards returned 404 and 3 were empty
  (`eval/snapshots/`). The data is mostly technology companies. **It describes this sample, not the job market.**
- **Months are not a history.** A posting sits in the month its source dates it (first published, or last updated) and only postings open at snapshot time are
  included, so old months hold survivors. A real trend needs repeated snapshots; none has been taken.
- **No personal data:** e-mail, phone, profile links and cued names are stripped, usernames are never read, and job-seeker comments are dropped (`docs/design.md` section 3.3 and 10).
  Snapshot files are not committed.

## Results

Every number comes from a file in `results/` made by a script in `scripts/`. **All labels were made by an AI model, not by a human, with written
guidelines** (`docs/labelling.md`); samples are small, so intervals are wide. Numbers marked *tuned* were measured after fixing errors found on the same sample and
are not independent.

| What | Sample | Result | File |
|---|---|---|---|
| Duplicates, first design | 100 pairs, 5 similarity buckets | precision 0.45 (0.32 to 0.58), recall 1.00 | `results/dedup_v2_before_fix.json` |
| Duplicates, with same-title rule (*tuned*) | same 100 pairs | precision 1.00, recall 0.81 (0.64 to 0.95) | `results/dedup_v3_same_sample.json` |
| Duplicates, holdout drawn after the fix | 56 pairs with Jaccard >= 0.5 | precision 1.00 (no false merge seen), recall 0.85 (0.68 to 1.00) | `results/dedup_v3_holdout.json` |
| Skills, first pass | 50 postings, 80 labels, text excerpt of about 1,900 characters | precision 0.875, recall 0.963, F1 0.917 | `results/skills_eval_first_pass.json` |
| Skills after fixes (*tuned*) | same | precision 0.919, recall 0.988, F1 0.952 | `results/skills_eval_after_fixes.json` |
| Seniority / work mode / country, first pass | same 50 | accuracy 0.78 / 0.82 / 0.64 | `results/place_seniority_eval_first_pass.json` |
| Country after fixes (*tuned*) | same 50 | 0.90 (0.82 to 0.98) | `results/place_seniority_eval_after_fixes.json` |
| Search nDCG@10 | 24 queries, 428 pooled pairs (349 graded above 0), title-only grades | keyword 0.61, vector 0.46, hybrid 0.71 | `results/search_eval.json` |
| Pipeline speed | 5,864 postings, 4 shared cores | load 12 s, skills etc. 66 s, clusters 11 s, embeddings 10 s | `results/pipeline_timing.json` |

Reading them honestly:

- Hybrid beat keyword by 0.10 nDCG@10 (paired bootstrap 0.02 to 0.18). The "vector" method is a **hashing embedder** (word and bigram overlap), not a neural model, so it
  says nothing about neural embeddings. Grades are on the pooled top 8 of each method, so ranks 9 and 10 are mostly unjudged and count as 0 for all methods.
- The skill extractor is rule-based on a 68-skill taxonomy written by the same AI model that labelled: expect a human to find lower scores. 2,242 of 5,864 postings
  (38%) have no skill at all, mostly sales, legal and finance roles the taxonomy does not cover.
- Duplicate recall depends on title wording; titles such as "Montreal, QC" still split true duplicates. The 100 pairs were also used to find the fix.
- Not measured: freshness over a schedule (only processing time; the worker below exists and has run only against fakes in tests, never against the real sources,
  so no real delay from publication to searchable has been measured), the LLM extractor comparison, a neural embedding model, a human re-check.

**Rerunning.** From a fresh clone you can rerun the search scoring (`python scripts/score_search.py eval/labels/search.json results/search_eval.json`). The other results
need the snapshot `20261215T050717Z`, which exists only as a private Kaggle output (sha256 of every part in `eval/snapshots/*.manifest.json`); a new snapshot (`make ingest`)
holds different postings, and the labels in `eval/labels/` are ids of this one, so they would not apply. With the snapshot loaded (`radar.cli load-snapshot`):
`python scripts/score_skills.py`, `score_place.py`, `score_dedup.py` and `measure_pipeline.py` regenerate the other files in `results/` (each script's first line says its arguments).

## Quickstart

```
python -m venv .venv && . .venv/bin/activate && make install     # Python 3.12+
make check                                                       # ruff, mypy, pytest (needs Postgres, see tests/conftest.py)
make web-check                                                   # TypeScript types and tests (the CV matcher equals the Python one on a shared corpus)
make demo        # docker compose: Postgres+pgvector, API, web app, then 240 SYNTHETIC postings -> http://127.0.0.1:3000
make ingest      # fetch real postings with the adapters (needs network access to the sources) and load them
docker compose --profile live up worker   # the scheduler: fetches due boards every 6 hours (HN every 12), processes, runs the quality checks
```

The worker (`python -m radar.cli worker`, one pass with `--once`) keeps one job per configured board in Postgres, claims due jobs without two workers taking the same
one, backs failing sources off and retries a failed one after six hours, reclaims a job whose worker died (lease of 30 minutes), and after each pass rebuilds the derived
tables and runs the quality checks of every new run. A fetch that failed to parse, or that lists under half of a board's usual size, never closes the board's postings.
Logs are JSON lines on stderr (`run`, `schema_change`, `close_refused`, `quality_check_failed`, `request`); the API serves `/metrics` (requests per route,
open postings per source, seconds since the last successful run per source, jobs by state).

`make demo` data is generated from templates and says so; it is for looking at the UI. Docker images are built in CI ([green run on main](https://github.com/kramit1116/job-market-radar/actions/runs/49738231202)).

## The public demo

`vercel.json` puts the Next.js app and the API on one address as two Vercel services. `vercel_app.py` starts `radar.online`, which is the same read-only API plus one
protected route, `/internal/refresh-demo`: once a day it creates the tables if they are missing and moves the generated postings along, so the newest month is
always the current one. It needs `DATABASE_URL` (any Postgres; pgvector is not used), `DATABASE_URL_UNPOOLED` when the first one goes through a pooler, and
`CRON_SECRET`. Fill it the first time with:

```
curl -H "Authorization: Bearer $CRON_SECRET" https://<address>/internal/refresh-demo
```

## Architecture

```
snapshot / scheduler -> adapters (HN, Greenhouse, Lever, Ashby), polite client, pydantic validation -> schema-change events
   -> raw_postings (sanitised) -> versioned processors: skills, seniority, location, MinHash duplicate clusters, embeddings
   -> FastAPI (read-only): trends, co-occurrence, search, sources, taxonomy -> Next.js (CV matched in the browser)
```

`docs/design.md` has the choices, rejected options and what failed. `src/radar/` code, `tests/` 152 Python tests, `web/` UI with vitest and Playwright
(9 flows at 1440, 820 and 390 px, including a test that the CV text appears in no request), `eval/` labels (ids and values, no posting text), `taxonomy/`.

## Limitations

- One snapshot; sources are tech-heavy; 38% of postings have no extracted skill.
- Saved searches live in the browser only; there are no accounts.
- pgvector is in compose and CI but the API's vector search is exact cosine in Python over stored vectors (fine to tens of thousands of postings).
- The gazetteer for places is a small built-in list, not GeoNames.

MIT licence, Amit Kumar Verma.
