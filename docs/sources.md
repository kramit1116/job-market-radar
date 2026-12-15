# Sources and their terms

Rule 1 of the design: a source is used only if it publishes an interface meant for automated use, and its terms are written down
here *before* its adapter exists. **The build session could not open any of these sites** (network policy), so what is recorded
below is what the sites' own documentation said when last read by whoever wrote the adapter, and each entry says what still has
to be confirmed on the first real run. Nothing here is legal advice.

| Source | Interface | Auth | What the documentation allows (to confirm on first run) | Our limits |
|---|---|---|---|---|
| Hacker News, "Ask HN: Who is hiring?" | Official API at `hacker-news.firebaseio.com/v0` (items, user-less) | none | Public read API published by Y Combinator for developers. No stated rate limit; we stay far below any reasonable one. Comments are written by individuals: usernames and contact details are never stored (design 3.3). | 2 requests per second, one identifying user agent, cursor by item id |
| Greenhouse job boards | `boards-api.greenhouse.io/v1/boards/<token>/jobs` (public Job Board API) | none for reading | Documented as the way a company's public jobs are read by third parties; only boards of companies we list by token. | 1 request per second per board, listed boards only |
| Lever postings | `api.lever.co/v0/postings/<company>?mode=json` | none | Public postings API documented for reading a company's open jobs. | 1 request per second per company |
| Ashby job boards | `api.ashbyhq.com/posting-api/job-board/<name>` | none | Public job-board API documented by Ashby for displaying jobs. | 1 request per second per board |

Not used, on purpose: LinkedIn, Naukri, Indeed and any other site whose terms refuse automated access or that needs a login.

Every request carries the user agent `job-market-radar/<version> (research project; see repository)` and honours `Retry-After` on
429 and 503. Each adapter can be switched off in the configuration. **Before the first real run, re-read each source's terms page,
write the date and the quoted sentence that permits this use into the "terms checked" column, and keep the board list to
companies that publish their roles for this purpose.** **Status (2026-12-15): this was not done.** The real run happened without it. The terms pages were not fetched, so
no quoted sentence or date can be given; the table above states what the documentation said when the adapters were written, nothing more. The real-data results
are therefore for a private demonstration only, and the check is listed as an owner task in the control notes. Do not publish snapshot data or run the live worker
at scale before it is done.
