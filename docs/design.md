# Design

Status: written before any code (2026-12-14). The build updates it when a decision changes, and section 10
records what failed.

## 1. The problem

Someone choosing what to learn next, or a team writing a job ad, wants to know which skills employers actually
ask for, how that changes month by month, which skills come together, and how their own CV compares. Job sites
show postings one at a time and do not answer these questions; most of them also forbid automated collection.

Job Market Radar collects postings only from sources that allow automated use, extracts skills, seniority and
location, removes duplicates, and shows trends with their sample sizes, skill co-occurrence, search, and a
skill-gap view against a CV that never leaves the browser.

Fixed assumptions:

- Sources: the Hacker News API (monthly "Who is hiring" threads) and the public job-board APIs of applicant
  tracking systems (Greenhouse job board API, Lever postings API, Ashby job posting API) for a configured list of
  companies. The terms of each are recorded in `docs/sources.md` with the date they were read; a source whose
  terms do not allow this use is not added. No scraping of LinkedIn, Naukri, Indeed or any site that refuses it.
- The data is a sample of what those sources publish, mostly tech companies that use those systems. Trends
  describe that sample, not "the job market", and every chart says how many postings it is based on.
- No personal data of recruiters or posters is stored (section 3.3).
- Runs from a fresh clone with docker compose; no keys.

## 2. The rules that shape everything

1. **Allowed sources only, politely.** Each source adapter has its documented terms, rate limit, identifying
   user agent and backoff. Adding a source means adding its terms first.
2. **Every run can be repeated.** Ingestion is incremental and idempotent: a posting is keyed by
   `(source, external_id)`, a content hash decides whether it changed, and rerunning a window writes nothing new.
3. **Raw first, then derived.** The sanitised raw payload is stored, and all derived fields (skills, seniority,
   location, duplicate clusters, embeddings) can be rebuilt from it with a versioned processor. A derived row
   records the processor version that made it.
4. **Numbers come with their sample size.** No trend point is drawn without its count; points below a minimum
   count are shown as "too few postings".
5. **Measured on labelled samples, labelled honestly.** Each processing step is evaluated on a labelled sample,
   and the docs say who labelled it and how (section 5).

## 3. Architecture

```
 scheduler (Postgres-backed job table) --> source adapters (HN, Greenhouse, Lever, Ashby)
   | retries with backoff, per-source rate limits, schema validation (pydantic) -> schema-change alerts
   v
 raw_postings (sanitised payload, content hash, first/last seen)
   |
   v  processors (versioned): normalise text -> strip personal data -> near-duplicate clustering
   |                          -> skills (taxonomy) -> seniority -> location -> embeddings
   v
 postings, skills, clusters, embeddings (pgvector), full-text index (tsvector)
   |                                     data-quality checks after every run -> alerts, run report
   v
 API (FastAPI): trends, co-occurrence, search (keyword / vector / hybrid), sources and run status
   |
   v
 web (Next.js, TypeScript): trends, co-occurrence, search with saved searches (in the browser),
                            CV skill gap (CV parsed in the browser only)
```

### 3.1 Getting data from the build session

The build session's network policy blocks the source APIs and Hugging Face. So:

- tests use recorded, sanitised fixtures (a few hundred small payloads per source, with schema variants), and
  the pipeline is exercised end to end against a local fake of each API;
- real snapshots are fetched by the same adapters inside a Kaggle kernel (internet on), sanitised there, and
  returned as compressed parts of at most 3 MB through `jobs/`; embeddings for the snapshot are computed there
  too. Snapshot files are not committed to the project repo; their ids, dates and checksums are;
- on any normal machine (the owner's, or the session if the owner allows those hosts), `docker compose up` plus
  `make ingest` fetches directly.

### 3.2 Pipeline

- **Scheduling:** a job table in Postgres (`FOR UPDATE SKIP LOCKED`) with a schedule per source; the worker
  claims due jobs. HN is read by item id since the last cursor; ATS boards are listed in full and diffed (new,
  changed, closed).
- **Retries:** exponential backoff with jitter on 429/5xx and network errors, respecting `Retry-After`; a job
  that fails N times is marked failed and alerted, without blocking other sources.
- **Schema-change alerts:** payloads are validated against pydantic models. Unknown fields, missing required
  fields or type changes create a `schema_change` event (with an example) shown in the UI and as a metric; the
  payload is kept so it can be reprocessed after the adapter is fixed.
- **Data-quality checks** after every run, as SQL: count against the source's recent history, share of
  postings with no skills, null rates of key fields, duplicate share, freshness per source. Failures appear in
  the run report and as alerts.

### 3.3 No personal data

HN comments come from individuals: usernames are dropped and only the text of top-level hiring comments is kept.
In all sources, e-mail addresses, phone numbers, URLs with personal handles and "contact X" person names are
removed before storage, and ATS fields naming people (hiring managers, recruiters) are never mapped. Tests on
fixtures assert that none of these reach the database or the API.

### 3.4 Processing

- **Near-duplicates:** the same job posted on several boards, or re-posted. MinHash over word shingles of the
  normalised description, with LSH banding; candidate pairs confirmed by Jaccard over a threshold and same
  company (normalised). Clusters keep one representative; trends count clusters.
- **Skills:** a curated taxonomy (`taxonomy/skills.yaml`: canonical name, aliases, category, optional ESCO URI)
  for software and data roles. The baseline matcher uses aliases with context rules for ambiguous names ("Go",
  "R", "C", "Rust", "Swift", "Spark"). A second extractor links candidate phrases to the taxonomy by embedding
  similarity. An LLM extractor is an optional third comparison through the `anthropic` job within its budget.
  The best one by F1 becomes the default.
- **Seniority:** title rules (intern, junior, senior, staff, principal, lead, manager) plus years-of-experience
  patterns; "unknown" is a valid answer.
- **Location:** remote / hybrid / on-site, and country and city normalised against GeoNames (CC BY 4.0).

### 3.5 Search

Postgres full text (`tsvector` with weights for title and body, `websearch_to_tsquery`, `ts_rank_cd`) and
pgvector (HNSW on sentence embeddings of title plus description). Hybrid = reciprocal rank fusion of the two.
The embedding model is chosen by licence and size and recorded in `docs/models.md`; in tests a deterministic
hashing embedder stands in behind the same interface.

### 3.6 UI

- Trends: skill share over months, with counts and the minimum-count rule; filters for seniority, location,
  remote.
- Co-occurrence: for a chosen skill, the skills most often asked for with it (lift and count), as a ranked list
  and a small matrix.
- Search with filters; saved searches kept in the browser's storage (no accounts, so no personal data).
- Skill gap: the user pastes a CV; the taxonomy matcher (a TypeScript port of the baseline, tested for identical
  output to the Python one on a shared corpus) runs in the browser; the page compares the CV's skills with
  those of a chosen search. No request contains the CV text; a Playwright test checks the network log.
- Proper empty, loading and error states; restrained palette; keyboard access; 390/820/1440 px.

## 4. Choices and rejected options

| Decision | Chosen | Rejected and why |
|---|---|---|
| Orchestration | Postgres job table + worker | Airflow/Dagster/Prefect: real tools, but heavy for four sources and one database |
| Quality checks | SQL checks in the repo | Great Expectations / Soda: more setup than the checks themselves |
| Taxonomy | own curated list with ESCO links | ESCO alone: broad and weak on current tech names; O*NET: US occupations, coarse for software skills |
| Deduplication | MinHash LSH | embedding similarity alone: expensive pairwise and tuned for meaning, not copies; exact hashes: miss small edits |
| Vector store | pgvector in the same Postgres | separate vector database: another service, and hybrid joins get harder |
| Hybrid ranking | reciprocal rank fusion | learned fusion: needs more labelled queries than we have |
| Saved searches | browser storage | accounts: would store personal data for little gain |

## 5. Labelled samples and measurements (all into `results/` with date, commit and snapshot id)

The owner is away, so labels are made during the build by the build agent (an AI model) following written
guidelines in `docs/labelling.md`, with every label stored in `eval/labels/` (posting ids and labels, not
posting text). This is stated next to every number. It is not the same as a human check: an LLM extractor scored
against labels from an LLM is likely to look better than it is, so that comparison is marked as such. A human
re-check of a sub-sample is listed as an optional owner step.

- **Deduplication:** precision and recall on labelled pairs sampled across similarity buckets (so that rare
  true duplicates are found), with bootstrap intervals.
- **Skill extraction:** precision, recall, F1 (micro and per category) on about 200 labelled postings; same for
  seniority and location accuracy.
- **Search:** nDCG@10 for keyword, vector and hybrid on 24 queries (planned: about 40), with graded labels on the pooled top 8
  of all three methods (planned: top 20); paired bootstrap intervals for the differences.
- **Freshness:** time from a posting's publication (or first availability at the source) to being searchable,
  per source; run durations.

## 6. Risks

| Risk | Effect | What we do |
|---|---|---|
| Sources blocked in the session | no live data here | fixtures and fakes for tests; real snapshots through Kaggle (3.1) |
| Source terms change or forbid this use | must stop using a source | terms recorded with dates; adapters can be disabled by config |
| Sample bias (companies using these ATS, HN readership) | misleading "market" claims | wording and sample sizes everywhere; per-source breakdown |
| Agent-made labels | optimistic or biased metrics | stated next to every number; optional human re-check |
| Ambiguous skill names | false matches | context rules; measured per category |
| Personal data slips through in free text | privacy breach | stripping tests on fixtures with tricky cases; manual review of a snapshot sample |
| Embedding model download blocked here | vector search untestable here | hashing embedder for tests; real model in Kaggle and on normal machines |

## 7. Milestones, each with a check

| # | Milestone | Check that proves it |
|---|---|---|
| M0 | Scaffold: Python package (uv), Next.js app, compose with Postgres + pgvector; lint, types, tests; `docs/sources.md` with terms | `make check` passes; compose healthy |
| M1 | Source adapters with fixtures and local fakes; scheduler, retries, idempotent upserts, schema-change events | rerunning a window writes nothing new; a schema variant raises an event; 429 handling tested |
| M2 | Sanitising and personal-data stripping | fixture tests: no e-mails, phones, usernames or person names stored |
| M3 | Dedup, skills (taxonomy + context rules), seniority, location; versioned processors | unit tests per rule; reprocessing with a new version rebuilds derived rows |
| M4 | Kaggle snapshot kernel and labelled samples | snapshot collected with checksums; labels and guidelines committed; `results/processing_eval.json` |
| M5 | Search: full text, pgvector, hybrid; evaluation | `results/search_eval.json` with nDCG@10 and intervals for all three |
| M6 | API and UI: trends with counts, co-occurrence, search, saved searches, CV skill gap | Playwright flows; CV never sent (network log test); TS and Python matchers agree; layouts at 390/820/1440 px |
| M7 | Data-quality checks, run report, metrics, freshness measurement | checks fail on injected bad runs; `results/freshness.json` |
| M8 | README with screenshot, diagram, results and limits; CI | every README number traceable to `results/`; CI green on `claude/ci` in under 10 minutes |

## 8. Interview angles the design must support

How idempotent incremental ingestion works; how schema drift is caught; why MinHash for near-duplicates and how
the pair sample was drawn; why a curated taxonomy; how hybrid search was evaluated and why pooling matters; why
the CV stays in the browser; what the sample can and cannot say about the job market; who labelled the data.

## 9. Open questions (decided during the build, recorded here)

- Exact list of companies per ATS (M1), chosen for coverage and recorded with the reason.
- Embedding model (M5).

## 10. What failed

Everything below was found by looking at the first real snapshot (2026-12-15, 5,893 postings from 35 working targets) and the hand labels.

1. **Duplicate clustering chained unrelated roles.** The first MinHash design merged two postings of one company when their text was at least 80% alike.
   Large companies reuse long boilerplate, and union-find turned chains of near matches into clusters that held different roles (a forward deployed
   engineer and a finance analyst in one cluster). Measured on 100 hand-labelled pairs: precision 0.45 (95% interval 0.32 to 0.58), recall 1.0. Fix: a pair
   must also have the same role title once place names, regions, languages and bracketed parts are removed, and levels (senior, principal) and segments
   (strategic, enterprise) stay in the title. Precision became 1.0 on the same pairs and on a second sample drawn afterwards; recall fell to 0.81 and 0.85
   (titles such as "Montreal, QC" or "Pre-Sales" without brackets still split true duplicates). The rejected alternative, complete linkage inside clusters,
   would not have stopped two roles that share a title but differ in text.
2. **MinHash was too slow.** Hashing every shingle 64 times in Python cost 16.5 ms for a 400-shingle posting; one numpy matrix operation costs 0.5 ms
   (34 times faster; real postings have more shingles, so the gap is larger). Clustering all 5,864 postings now takes 11 s (`results/pipeline_timing.json`).
   Signatures changed, so the dedup version was bumped and clusters rebuilt, which is what versions are for. The slowest stage is now skill extraction, 66 s
   for 5,864 postings (11 ms each), left as is.
3. **Job seekers in a hiring thread.** The first snapshot held 29 Hacker News comments from people offering themselves (location, skills, contact line),
   which is personal data this project must not keep. Fixed in two places: the adapter keeps only comments that follow the "Company | Role | Location"
   convention and have no seeker cue, and snapshots loaded from disk pass the same filter, so an old snapshot cannot bring them back. The cost: a real
   posting that does not use the convention is lost.
4. **Skill extraction.** "R" matched inside "Résumé"; links such as `github.com/...` produced "Git"; "MongoDB is built for change" in MongoDB's own postings
   produced the skill MongoDB; "Go and TypeScript required" was missed. Fixed with tests (matcher version 3). Measured first-pass F1 0.92, after the fixes 0.95
   on the same 50 postings, which is **not** an independent figure because the fixes were made after seeing those errors.
5. **Country detection** missed most Hacker News postings (no location field) and US state codes. Accuracy 0.64 first pass, 0.90 after the fix (same caveat).
6. **Search returned the same posting several times** until results were restricted to one posting for each duplicate group.
7. **The first three real fetches behaved as modelled**: all four API shapes matched the pydantic models written from documentation; only unknown fields appeared
   (Greenhouse `education`, `application_deadline`, AI disclaimer fields; Ashby `workplaceType`). Each was reviewed; Ashby's is now used for work mode.
8. **Not done:** a neural embedding model (the vector method uses word hashing, so "vector" here means "bag of words and bigrams"), a second labeller, a schedule that
   ran for days (freshness is the pipeline's processing time, not a measured publication-to-search delay), GeoNames, the LLM extractor comparison.
