# Job Market Radar

Shows which skills employers ask for, from public job postings that allow automated use. It collects postings, removes duplicates, extracts skills, seniority
and location, and offers trends (with sample sizes), skill co-occurrence, keyword/vector/hybrid search, and a skill-gap view against a pasted CV that never
leaves the browser.

![Trends from the 2026-12-15 snapshot](docs/screenshots/trends.png)

The screenshot is the real UI on the real snapshot (4,609 distinct postings). It shows counts only.

## What the data is, and is not

- **Sources:** Hacker News "Who is hiring?" (official API) and the public job-board APIs of Greenhouse, Lever and Ashby for a configured list of companies
  (`kaggle/snapshot/config.json`). Terms per source: `docs/sources.md`. No LinkedIn, Naukri, Indeed or any site that refuses automated use.
- **One snapshot, taken 2026-12-15** in a private Kaggle kernel (the build session could not reach the sources): 5,893 postings fetched, 5,864 kept after
  dropping 29 Hacker News comments from job seekers, 4,609 after counting duplicates once. 35 of 42 targets answered with postings; 3 boards returned 404 and 3 were empty
  (`eval/snapshots/`). The data is mostly technology companies. **It describes this sample, not the job market.**
- **Months are not a history.** A posting sits in the month its source dates it (first published, or last updated) and only postings open at snapshot time are
  included, so old months hold survivors. A real trend needs repeated snapshots; none has been taken.
- **No personal data:** e-mail, phone, profile links and cued names are stripped, usernames are never read, and job-seeker comments are dropped (`docs/design.md` section 3.3 and 10).
  Snapshot files are not committed.

## Results

Every number comes from a file in `results/` made by a script in `scripts/`. **All labels were made by an AI model (the build agent), not by a human, with written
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
| Search nDCG@10 | 24 queries, 428 graded pairs, title-only grades | keyword 0.61, vector 0.46, hybrid 0.71 | `results/search_eval.json` |
| Pipeline speed | 5,864 postings, 4 shared cores | load 12 s, skills etc. 66 s, clusters 11 s, embeddings 10 s | `results/pipeline_timing.json` |

Reading them honestly:

- Hybrid beat keyword by 0.10 nDCG@10 (paired bootstrap 0.02 to 0.18). The "vector" method is a **hashing embedder** (word and bigram overlap), not a neural model, so it
  says nothing about neural embeddings. Grades are on the pooled top 8 of each method, so ranks 9 and 10 are mostly unjudged and count as 0 for all methods.
- The skill extractor is rule-based on a 68-skill taxonomy written by the same agent that labelled: expect a human to find lower scores. 2,242 of 5,864 postings
  (38%) have no skill at all, mostly sales, legal and finance roles the taxonomy does not cover.
- Duplicate recall depends on title wording; titles such as "Montreal, QC" still split true duplicates. The 100 pairs were also used to find the fix.
- Not measured: freshness over a schedule (only processing time), the LLM extractor comparison, a neural embedding model, a human re-check.

## Quickstart

```
python -m venv .venv && . .venv/bin/activate && make install     # Python 3.12+
make check                                                       # ruff, mypy, pytest (needs Postgres, see tests/conftest.py)
make web-check                                                   # TypeScript types and tests (the CV matcher equals the Python one on a shared corpus)
make demo        # docker compose: Postgres+pgvector, API, web app, then 240 SYNTHETIC postings -> http://127.0.0.1:3000
make ingest      # fetch real postings with the adapters (needs network access to the sources) and load them
```

`make demo` data is generated from templates and says so; it is for looking at the UI. Docker images are built in CI; they were not built in the build session.

## Architecture

```
snapshot / scheduler -> adapters (HN, Greenhouse, Lever, Ashby), polite client, pydantic validation -> schema-change events
   -> raw_postings (sanitised) -> versioned processors: skills, seniority, location, MinHash duplicate clusters, embeddings
   -> FastAPI (read-only): trends, co-occurrence, search, sources, taxonomy -> Next.js (CV matched in the browser)
```

`docs/design.md` has the choices, rejected options and what failed. `src/radar/` code, `tests/` 136 Python tests, `web/` UI with vitest and Playwright
(7 flows at 1440, 820 and 390 px, including a test that the CV text appears in no request), `eval/` labels (ids and values, no posting text), `taxonomy/`.

## Limitations

- One snapshot; sources are tech-heavy; 38% of postings have no extracted skill.
- Saved searches live in the browser only; there are no accounts.
- pgvector is in compose and CI but the API's vector search is exact cosine in Python over stored vectors (fine to tens of thousands of postings).
- The gazetteer for places is a small built-in list, not GeoNames.

MIT licence, Amit Kumar Verma.
