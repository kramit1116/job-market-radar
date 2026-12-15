# How the evaluation labels are made

**Who labels:** an AI model (the build agent), because the project owner was away during the build. Labels are made by reading
the posting text against the guidelines below and are stored as ids and values in `eval/labels/` (never posting text). This is
not a human check. Every number in the README that depends on these labels says so. An optional human re-check of a
sub-sample is listed in the control repo as an owner step; until it happens the numbers are "agent-labelled".

**Why this matters:** a labeller and an extractor that share blind spots agree more than either agrees with the truth. In
particular the rule-based extractor and the labeller both read the same text with the same idea of a "skill", so the extraction
F1 below is likely higher than a human would find. The comparison is marked wherever it appears.

## Samples

| What | How it is drawn | Size |
|---|---|---|
| Skill extraction, seniority, location | random sample of open postings, stratified by source, sample ids in `eval/sample_skills.json` | see `results/skills_eval_*.json` and `results/place_seniority_eval_*.json` |
| Duplicate pairs | same-company pairs with Jaccard >= 0.3, drawn per similarity bucket (0.3-0.5, 0.5-0.7, 0.7-0.8, 0.8-0.9, 0.9-1.0); the estimate weights each bucket by its size | see `results/dedup_v3_*.json` |
| Search queries | written from skills and role names in the taxonomy and the snapshot; 24 queries, graded on the pooled top 8 of all three methods (428 pairs, 349 above zero) | `results/search_eval.json` |

The snapshot id and the commit are recorded next to every result.

## Guidelines

**Skills.** List every technology, language, framework, database, tool or method from the taxonomy (`taxonomy/skills.yaml`)
that the posting *asks for or says the team uses*. A skill named only as something the company sells ("our customers use
Kubernetes") counts only if the candidate would use it. Words that are skill names in another sense (Go the verb, R&D, Series C,
Spark as in "spark joy") do not count. A skill the taxonomy does not contain is not labelled: coverage of the taxonomy is a
separate limit, stated in the README. Names inside a list of "nice to have" count (the task is "which skills appear").

**Seniority.** `intern`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager`, or `unknown`. Take the title first;
if the title has no level, use stated years of experience (0-2 junior, 3-5 mid, 6+ senior); if neither, `unknown`. `unknown` is a valid, correct label.

**Work mode.** `remote`, `hybrid`, `onsite` or `unknown`, from the posting text and location field. "Remote-friendly" or "remote within the EU"
is `remote`; "some office days" is `hybrid`. **Country** is the country of the primary location, or `unknown`.

**Duplicates.** Two postings are duplicates if they advertise the same role at the same company with the same text apart from
small edits (a date, a location line, a footer). Two roles at one company with a shared boilerplate paragraph are *not* duplicates. The same text
posted for two different locations is a duplicate for this purpose (trends should count the role once) and is noted in the label.

**Search relevance** (0-3). 3: the posting is clearly what the query asks for. 2: a good match with a differing detail. 1: related. 0: not relevant.
Grades are given without seeing which method returned the posting.

## Limits

One labeller, no second pass, so no agreement figure exists. Labels were made quickly and some will be wrong. The sample is small: intervals are shown for that reason.
