# Lobbying Disclosure Act filings (not collected)

Found through the [LDA.gov filing search](https://lda.gov/filings/public/filing/search/). Not in the lake yet.

One record is a registration (LD-1), activity report (LD-2) or contribution report (LD-203). Lobbying firms and organisations with in-house lobbyists file all three; each listed lobbyist also files an LD-203. They go to the Senate and the House under the [Lobbying Disclosure Act of 1995](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), effective 1996. Online filings start with 1999.

## Coverage and limitations

- **In:** paid lobbying of Congress and covered executive branch officials. A lobbyist makes more than one contact and spends at least 20% of their time for the client on lobbying ([2 USC 1602](https://uscode.house.gov/us/usc/t2/s1602/)).
- **Out:** state and local lobbying, except inside some expense totals (Methods B and C); agents of foreign governments and parties, who fall under FARA; advisers below the 20% test ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf)).
- **Thresholds:** since 2025 a firm registers above $3,500 income per client per quarter, an organisation above $16,000 expenses ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf)). Before: [$3,000 and $14,000](https://www.insidepoliticallaw.com/2025/03/10/ldas-registration-thresholds-increase-for-lobbyist-employers-and-lobbying-firms/); reset every four years.
- **Breaks:** LD-2 was semiannual until 2008, then quarterly ([2 USC 1604](https://uscode.house.gov/us/usc/t2/s1604/)). LD-203 starts with [mid-2008](https://lda.gov/api/). Filings posted before 2021-02-14 list agencies per filing, not per issue ([API docs](https://lda.gov/api/redoc/v1/)).
- **Amounts:** rounded to $10,000, or only "less than $5,000". An organisation's expenses include fees it pays to firms that report them too, and amendments are separate filings, so plain sums double count ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), [lobbyR](https://cran.r-project.org/web/packages/lobbyR/readme/README.html)).
- **Quality:** for 2024, GAO estimated that 21% of LD-2 reports missed a lobbyist's past government post and 5% of LD-203 reports omitted a contribution ([GAO-25-107523](https://files.gao.gov/reports/GAO-25-107523/index.html)).
- **Joins:** registrants have Senate and House IDs. A lobbyist ID covers one name at one registrant ([API docs](https://lda.gov/api/redoc/v1/)). Client names are free text with many variants ([LobbyView paper](https://arxiv.org/html/2503.11745v2)). Bills appear only in issue text.

## Links

| Link | Why |
|---|---|
| [LDA.gov API page](https://lda.gov/api/) | Official landing page for data users, with contacts for both offices |
| [API documentation](https://lda.gov/api/redoc/v1/) | Field definitions, change log, limitations, `lda.senate.gov` shutdown notice |
| [OpenAPI file](https://lda.gov/api/openapi/v1/) | The same as YAML, 242 KB |
| [API terms of service](https://lda.gov/api/tos/) | Last modified 2019-08-22; what it asks of us is under [Policy](#policy) |
| [Filing types](https://lda.gov/api/v1/constants/filing/filingtypes/) | Codes for reports, amendments, terminations and no-activity filings |
| [Issue area codes](https://lda.gov/api/v1/constants/filing/lobbyingactivityissues/) | The general issue codes used on LD-1 and LD-2 |
| [Contribution search](https://lda.gov/filings/public/contribution/search/) | LD-203 reports; filing years 2008 to 2026 |
| [Registrant and client ID lookup](https://lda.gov/registrants/public/registrant-client/lookup/) | Matches Senate and House IDs; House IDs on older records are not shown |
| [House Clerk lobbying site](https://lobbyingdisclosure.house.gov/) | Filing notices, deadlines, law and guidance |
| [House download page](https://disclosurespreview.house.gov/) | House ZIPs; its notice closes everything else there from 2026-07-31 |
| [LDA guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf) | Revised 2025-02-28: who registers, rounding, Methods A, B and C, LD-203 rules |
| [2 USC 1603](https://uscode.house.gov/us/usc/t2/s1603/) | Registration: thresholds, contents, foreign entities |
| [2 USC 1604](https://uscode.house.gov/us/usc/t2/s1604/) | LD-2 and LD-203: deadlines, contents, $200 contribution floor |
| [2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/) | Public access duty; records kept at least six years |
| [HLOGA, Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm) | 2007 amendments: quarterly reports, LD-203, online access |
| [JACK Act notice](https://lobbyingdisclosure.house.gov/Notice_re_JACK_Act.pdf) | Lobbyist convictions disclosed since January 2019 |
| [LD-203 FAQ](https://lobbyingdisclosure.house.gov/FAQ_CR.html) | Contribution reports and lobbyist accounts |
| [GAO-25-107523](https://files.gao.gov/reports/GAO-25-107523/index.html) | Compliance audit of 2023-2024 filings, with estimates back to 2015 |
| [GAO-26-108486](https://www.gao.gov/products/gao-26-108486) | Latest audit, June 2026; 403 to curl, so its figures are not used here |
| [Clemens, validity of LDA data](https://www.cambridge.org/core/journals/business-and-politics/article/abs/all-politics-is-local-but-lobbying-is-federal-and-local-the-validity-of-lda-data/D2D66F2C0F95856E55E37BCBE516AD72) | Why some organisations' totals include state lobbying (abstract free) |
| [LobbyView datasets](https://www.lobbyview.org/data-download/datasets/) | Cleaned copy by report, client, bill and issue; the [paper](https://arxiv.org/html/2503.11745v2) describes links to Compustat and Orbis |

## Access

The LDA.gov REST API is the only route found to the full set from 1999, and it works without a key: about 107,000 requests, so roughly 5 days anonymous or 15 hours with a free key. The House Clerk's ZIPs are the only bulk files found (151 files, 2.8 GB) and are far quicker, but hold little LD-1/LD-2 data before the 4th quarter of 2012.

| Channel | Result | Notes |
|---|---|---|
| [API: filings (LD-1, LD-2)](https://lda.gov/api/v1/filings/) | 200, JSON | 2,005,473 filings, 1999 to 2026. `https://lda.gov/api/v1/filings/?filing_year={yyyy}&page={n}`. Nested registrant, client, activities, lobbyists. Key `filing_uuid`. 1998 and 2027 return 400 |
| [API: contributions (LD-203)](https://lda.gov/api/v1/contributions/) | 200, JSON | 677,503 reports, 2008 to 2026. Same parameters and key. 2007 and 2027 return 400 |
| API: [registrants](https://lda.gov/api/v1/registrants/), [clients](https://lda.gov/api/v1/clients/), [lobbyists](https://lda.gov/api/v1/lobbyists/) | 200, JSON | 17,611, 137,911 and 89,222 rows. These page without a filter |
| House Clerk ZIPs: [LD list](https://disclosurespreview.house.gov/data/LD/LdSearchPastFilings.json), [LC (LD-203) list](https://disclosurespreview.house.gov/data/LC/LcSearchPastFilings.json) | 200, ZIP of XML | 113 LD files, 2,297 MB; 38 LC files, 471 MB. `https://disclosurespreview.house.gov/data/{LD,LC}/{file}`, with `file` from the list, such as `2026_3rdQuarter_XML.zip`, `2026_Registrations_XML.zip` or `2007_YearEnd_XML.zip`. One XML file per filing, named by House document ID |
| House ZIP samples | Opened | LD 2026 3rd quarter: 50 MB, 26,096 files, 335 MB unzipped. LD 2026 registrations: 5,720 files. LD 2008 1st quarter: 10 files. LC 2008 mid-year: 20,216 files |
| [Filing search](https://lda.gov/filings/public/filing/search/) | 200, HTML | Plain GET: `?search=search&registrant={name}&report_year={yyyy}`. One test gave all 1,264 rows on one page, the API's count. No export button |
| Filing documents | 200 | `https://lda.gov/filings/public/filing/{filing_uuid}/print/` and `.../contribution/{filing_uuid}/print/`. [2026 sample](https://lda.gov/filings/public/filing/a934e791-d564-4fd3-8b78-041f8cfcf115/print/): HTML. [1999 sample](https://lda.gov/filings/public/filing/455edc06-55d1-41ed-878e-70a4040f953c/print/): PDF of page images |
| `lda.senate.gov`, `soprweb.senate.gov` (former API and bulk XML) | DNS: no such host | The [senate.gov download page](https://www.senate.gov/legislative/Public_Disclosure/database_download.htm) returned 403 |

Check totals against `count` in any response. By filing year, filings: 31,498 (1999), 52,390 (2007), 94,010 (2008), 72,193 (2016), 109,253 (2025), 84,801 (2026 so far). Contributions: 39,442 (2008), 33,129 (2016), 40,637 (2025), 20,446 (2026 so far).

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| `lda.gov/api/v1/` | [Allows](https://lda.gov/robots.txt), 4-second delay | [API terms](https://lda.gov/api/tos/) | Use, with conditions |
| `lda.gov/filings/public/` (search, documents) | Same | Same terms, for data "accessed through LDA.gov" | Use, with conditions |
| `disclosurespreview.house.gov/data/` (ZIPs) | Unreadable (500) | No access policy found. The [site](https://disclosurespreview.house.gov/) offers the ZIPs for download; [2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/) requires free, downloadable public access. The central [house.gov terms](https://www.house.gov/terms-of-use) call government-produced material there copyright-free and are silent on scripts | Use |
| `www.senate.gov` download page | Not read | [Reuse allowed](https://web.archive.org/web/20261219133457/https://www.senate.gov/general/privacy.htm) (archived 2026-12-19); silent on scripts | Not by script: 403 |

Conditions for `lda.gov`:

- Wait 4 seconds between requests (15 a minute), `/print/` documents included, as robots.txt covers the whole host. A key allows 120 API requests a minute. Do not work around the limits: the Senate may block access.
- Cite the access date, and state: "Senate Office of Public Records cannot vouch for the data or analyses derived from these data after the data have been retrieved from LDA.gov."
- Do not cite LDA.gov as the source of modified data. Do not use the Senate seal.
- Access is "subject to your acceptance" of the terms, which include an indemnity, even without a key.

### Keys and accounts

Nothing is required. One optional key:

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| LDA.gov API key | [Register](https://lda.gov/api/register/) | Free | Email, name, user name, password, reCAPTCHA; organisation optional; agreement to the [terms](https://lda.gov/api/tos/) | 120 requests a minute instead of 15 |

### Difficulties

- **Rate limit.** Counted per IP address without a key, per user with one ([limits](#policy)). `/constants/` and `/print/` do not count. Successful responses carry no rate headers. The documentation says a 429 comes with `Retry-After`; none was triggered.
- **Page size is 25.** `page_size=100` still returned 25. All years take 80,231 requests for filings and 27,109 for contributions (calculated). Pages took 1.1 to 2.6 seconds.
- **Paging needs a filter.** `/filings/?page=2` returns 400 without one; `filing_year` is enough. The last 2026 page (3,393) loaded, and the next returned 404.
- **Volume.** Filing pages were mostly 65 to 141 KB, so about 8 GB of JSON in all and 0.5 GB for 2025 (estimated from the first page of each year and a few more). One page of recent filings was 377 KB. Gzip cut one page from 86 KB to 9 KB.
- **Old filings are thin.** In the first 25 filings for 1999, 3 had an income or expense figure and all 25 documents were PDFs. Amounts missing from the JSON would need OCR (inferred from one PDF). One `dt_posted` reads 1905.
- **House gaps.** LD files total under 2 MB a year to 2010, and 3 from 2002 and 2003 are empty ZIPs. Quarterly files jump from 4 MB to 33 MB at the 4th quarter of 2012.
- **House XML varies.** Some files start with a UTF-8 byte order mark, and many older ones declare no encoding. There is no `filing_uuid`; `senateID` and `houseID` repeat across filings.

Observed 2026-12-20. The [LDA.gov home page](https://lda.gov/) returned a 403 firewall page to curl, while its API, search and document pages returned 200.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | API: continuous; the newest filing was posted at 06:11 Eastern on the day of the check. House ZIPs: all 151 had a `Last-Modified` of that day, so probably rebuilt daily (inferred from one day) |
| Publication lag | LD-2 reports are [due 20 days after the quarter](https://lobbyingdisclosure.house.gov/): 20 October 2026 for the 3rd quarter. LD-203 for July to December 2026 is due 1 February 2027 |
| Finding new filings | API: `filing_dt_posted_after={yyyy-mm-dd}&ordering=dt_posted`; one week gave 334 filings. No `ETag` or `Last-Modified` |
| Finding changed House files | Use the time in each `name` in the JSON lists. It matched the newest XML file inside the ZIPs checked; the HTTP `Last-Modified` reflects the rebuild |
| Revisions | Amendments are separate filings with their own type (`1A`, `RA`). Old periods still change: the House 2017 3rd quarter file was last changed on 11 December 2026 |
| Edits in place, removals | Registrant records carry `dt_updated`; filings do not. Whether filings are edited or removed is unverified |
| Vintages | None found |
