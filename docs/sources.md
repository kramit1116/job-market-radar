# Sources and their terms

Rule 1 of the design: a source is used only if it publishes an interface meant for automated use, and its terms are written down
here *before* its adapter exists. The "terms checked" column records the official documentation and terms read on 2026-12-16, with one
exact quoted sentence per source. Nothing here is legal advice.

| Source | Interface | Auth | What the documentation allows | Our limits | Terms checked |
|---|---|---|---|---|---|
| Hacker News, "Ask HN: Who is hiring?" | Official API at `hacker-news.firebaseio.com/v0` (items, user-less) | none | Public read API published by Y Combinator for developers. Comments are written by individuals: usernames and contact details are never stored (design 3.3). | 2 requests per second, one identifying user agent, cursor by item id | 2026-12-16, https://github.com/HackerNews/API : "There is currently no rate limit." Site terms (https://www.ycombinator.com/legal/) limit scraping of the site itself: "you will not engage in or use any data mining, robots, scraping or similar data gathering or extraction methods." Verdict: **allowed with limits** (use only the official API, never the site pages) |
| Greenhouse job boards | `boards-api.greenhouse.io/v1/boards/<token>/jobs` (public Job Board API) | none for reading | Documented as the way a company's public jobs are read by third parties; only boards of companies we list by token. | 1 request per second per board, listed boards only | 2026-12-16, https://docs.greenhouse.io/job-board.html : "Only the application submission endpoint (`POST ...`) requires Basic Auth." (the page elides the URL); also "Requests may be rate limited for security and traffic reasons." The page has no terms-of-use text and no explicit permission for third parties. Verdict: **allowed with limits** |
| Lever postings | `api.lever.co/v0/postings/<company>?mode=json` | none | Public postings API documented for reading a company's open jobs. | 1 request per second per company | 2026-12-16, https://github.com/lever/postings-api : "These jobs may be scraped by third parties." Lever's own terms page was not read. Verdict: **allowed** |
| Ashby job boards | `api.ashbyhq.com/posting-api/job-board/<name>` | none | Public job-board API documented by Ashby for displaying jobs. | 1 request per second per board | 2026-12-16, https://developers.ashbyhq.com/docs/public-job-posting-api : "If you host your own careers page, you can use this data to populate it." The page is written for an organization reading its own board and gives no explicit permission or ban for third parties; Ashby's terms (https://www.ashbyhq.com/terms) do not address the API. Verdict: **allowed with limits, least clear of the four** (no stated permission for third-party reading; the Ashby adapter can be switched off) |

Not used, on purpose: LinkedIn, Naukri, Indeed and any other site whose terms refuse automated access or that needs a login.

Every request carries the user agent `job-market-radar/<version> (research project; see repository)` and honours `Retry-After` on
429 and 503. Each adapter can be switched off in the configuration.

**Result of the terms check (2026-12-16):** none of the four sources is "not allowed". Hacker News, Greenhouse and Ashby are
"allowed with limits" and Lever is "allowed" on the pages listed above. Only the quoted pages were read: Greenhouse, Lever and Ashby publish
no terms text for their job-board APIs on those pages, and Y Combinator's site terms forbid scraping the website, so the Hacker News data is read only through the official API. Keep the board list
to companies that publish their roles for this purpose.
