# Consumer Complaint Database (not collected)

Found through the [CFPB Consumer Complaint Database page](https://www.consumerfinance.gov/data-research/consumer-complaints/). Not in the lake yet.

One row per complaint the CFPB sent to a company, received since 2011-12-01: product, issue, company name, consumer state and ZIP, company response. Fifteen columns, key `Complaint ID`. No LEI: a [HMDA](../ffiec/HMDA_home_mortgage_disclosure_act.md) join rests on state or company-name matching (unverified).

The only bulk file is `complaints.csv.zip`: 378 MB, one 6.0 GB `complaints.csv` (zip64), 19.8 million rows by the API count, unsorted. It is rebuilt at the same URL, generally daily, with no change date: revisions need a full diff on `Complaint ID`. Detect change with `Last-Modified`; `If-None-Match` returned 200. Narratives were removed in September 2026 (archive below), the consent and dispute columns in June 2026; the bulk JSON returns 404.

The API needs no key and documents no rate limit. Paging needs `search_after` from `_meta.break_points`; `frm` alone does nothing and is capped at 10,000. `format=csv` exports at most 100,000 rows (400 above).

Both hosts returned 403 to a missing, browser or bare unknown User-Agent and 200 to HTTP-library defaults or one naming a bot or contact (cause unverified).

Researched 2026-12-12; sizes, counts and status codes observed that day.

## Links

| Link | Why |
|---|---|
| [Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/) | Landing page: publication rules, download link, product and issue updates |
| [complaints.csv.zip](https://files.consumerfinance.gov/ccdb/complaints.csv.zip) | Full bulk CSV: `YYYY-MM-DD` dates, empty for missing; range requests work |
| [complaints.json.zip](https://files.consumerfinance.gov/ccdb/complaints.json.zip) | Former bulk JSON: 404; last archived copy 2025-12-10; removal date unverified |
| [Search API](https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/) | JSON search; append a `Complaint ID` for one complaint; gzip on request |
| [API docs](https://cfpb.github.io/ccdb5-api/documentation/) | Swagger UI over the spec in the next row |
| [swagger-config.yaml](https://raw.githubusercontent.com/cfpb/ccdb5-api/main/swagger-config.yaml) | OpenAPI spec; says `size` max 100 and `frm` max 100,000, live differs |
| [cfpb/ccdb5-api](https://github.com/cfpb/ccdb5-api) | API source code and issue tracker |
| [Issue 292](https://github.com/cfpb/cfpb.github.io/issues/292) | Worked `search_after` pagination example from the maintainers |
| [Search tool](https://www.consumerfinance.gov/data-research/consumer-complaints/search/) | Browser front end; its CSV export writes timestamps and `None` for blanks |
| [Narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/) | FOIA Reading Room: the withdrawn narratives, 21 CSV zips split by date received |
| [CCDB_Export_21_August_2026.zip](https://files.consumerfinance.gov/f/documents/CCDB_Export_21_August_2026.zip) | One of the 21: 1.4 GB in all, 17.5 million rows, the 15 columns plus narrative |
| [Press release, 2026-08-14](https://www.consumerfinance.gov/about-us/newsroom/the-cfpb-to-cease-discretionary-publication-of-complaint-narratives-and-visualizations/) | Why narratives were withdrawn; calls those published public domain for FOIA |
| [Field reference](https://cfpb.github.io/api/ccdb/fields.html) | The 15 fields, ZIP truncation rule, 180-day public response window |
| [Release notes](https://cfpb.github.io/api/ccdb/release-notes.html) | Releases 1 to 24: coverage start dates, column, export and narrative changes |
| [How we share complaint data](https://www.consumerfinance.gov/complaint/data-use/) | What is published per complaint and what personal data is withheld |
| [Narrative Scrubbing Standard](https://files.consumerfinance.gov/a/assets/201503_cfpb_Narrative-Scrubbing-Standard.pdf) | March 2015 scrubbing rules for the narratives published until Release 24 |
| [80 FR 15572](https://www.federalregister.gov/documents/full_text/text/2015/03/24/2015-06722.txt) | 2015 narrative policy: consent, withdrawal, scrubbing, removal disclaimer |
| [78 FR 21218](https://www.federalregister.gov/documents/full_text/text/2013/04/10/2013-07569.txt) | 2013 disclosure policy: inclusion criteria, 15 and 60 day rules, daily posting |
| [Product and issue options 2026](https://files.consumerfinance.gov/f/documents/cfpb_consumer-complaint-form-product-issue-options_2026.pdf) | Current product, sub-product, issue and sub-issue values |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | "Generally updates daily" (landing page). File `Last-Modified` 2026-12-11 10:15 GMT, a Friday; unchanged on Saturday 2026-12-12 09:23 GMT |
| Publication lag | After the company responds or after 15 days, whichever comes first (landing page) |
| Revised in place | Yes. `In progress` is overwritten by the final response, due within 60 days (78 FR 21218); rows received as far back as 2026-07-28 still showed it. A company public response can be added up to 180 days after sending (field reference) |
| Removed | "We remove complaints if they don't meet all of the publication criteria": database disclaimer quoted in 80 FR 15572. Current practice unverified |
| Narratives | Frozen: archive files stamped 2026-09-14, complaints received to 2026-08-31, 22% with a narrative. Join to the live file on `Complaint ID` |
| Vintages | None published: one file, overwritten. The API detail endpoint returns `date_indexed`: 2026-09-28 on complaints 1 and 2046, 2026-12-11 on 3630742 and 35210995. Whether it marks the last change is unverified |
