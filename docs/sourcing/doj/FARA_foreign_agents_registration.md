# FARA eFile (not collected)

Found through the [FARA bulk data page](https://efile.fara.gov/ords/fara/f?p=107%3A21). Not in the lake yet.

Four linked lists: registrants, their foreign principals, short-form individuals, and filed documents with PDF links. Agents of foreign principals file with the Department of Justice under the [Foreign Agents Registration Act of 1938](https://www.justice.gov/nsd-fara/fara-index-and-act), then report activities and money [every six months](https://www.justice.gov/nsd-fara/frequently-asked-questions). Bulk records start in 1942.

## Coverage and limitations

- **In:** agents doing [political, public relations, fundraising or government-facing work](https://www.govinfo.gov/link/uscode/22/611) in the US for a foreign principal, public or private. DOJ counted [560 active registrants, 871 foreign principals and 2,648 short forms](https://www.justice.gov/media/1477076/dl?inline) for January to June 2026.
- **Out:** [exempt agents](https://www.law.cornell.edu/uscode/text/22/613), who [need not tell DOJ](https://www.everycrsreport.com/reports/R46435.html): diplomats, commercial, academic and legal work. Since [1996](https://www.govinfo.gov/link/uscode/22/611), also agents registered under the Lobbying Disclosure Act, unless a [foreign government or party is the principal beneficiary](https://www.law.cornell.edu/cfr/text/28/5.307).
- **Not in the bulk files:** money, activities and contacts. Two CSV exports (see Access) give political contributions and activities with contacts, for active registrants only. Receipts and disbursements are only in the [supplemental statement](https://www.justice.gov/media/1461356/dl?inline) PDFs; DOJ's [semi-annual reports](https://www.justice.gov/nsd-fara/fara-reports-congress), also PDF, print one receipts total per registrant and principal.
- **Documents over time:** of registrants from before 1980, 9% have any document listed in the 2026-12-20 bulk files; 1980s, 35%; from 1990, 98% or more. Informational materials are almost all 2017 onward. [Some documents](https://efile.fara.gov/ords/fara/f?p=1235:10) are only at the public office.
- **Late or missing filings:** a 2016 [Inspector General audit](https://www.oversight.gov/sites/default/files/oig-reports/a1624.pdf) of 78 registrants, not a random sample, found half late with supplemental statements. It found 15% had stopped filing or were over six months behind, so "active" can be stale.
- **Values as filed:** [spelling and country are the registrant's own](https://www.justice.gov/media/1477076/dl?inline). Former states such as USSR and Zaire remain. A [2025 study](https://bush.tamu.edu/wp-content/uploads/2025/06/Taylor_Final-Report_DataDisclosure-Discrepancies-FARA_24-25.pdf) found renamed parties split in two and mismatches with the semi-annual reports.
- **Joins:** `Registration Number` links all four files; one number (5769) appears twice in the registrants file. Foreign principals and individuals have names only, and no file carries a lobbying, FEC or company identifier.

## Links

| Link | Why |
|---|---|
| [FARA home](https://www.justice.gov/nsd-fara) | Official landing page, with outage notices |
| [API endpoints](https://efile.fara.gov/ords/fara/r/fara_ws/api/endpoints) | Every endpoint, the throttle, and "do not currently require any authorization" |
| [Browse Filings](https://efile.fara.gov/ords/fara/f?p=1381:1) | Active, new, terminated and historical lists by registrant, individual or principal |
| [FAQ](https://www.justice.gov/nsd-fara/frequently-asked-questions) | Who registers, exemptions, deadlines: 10 days to register, 48 hours for materials |
| [eFile FAQ](https://www.justice.gov/nsd-fara/fara-efile-frequently-asked-questions) | Online forms required for new registrants from 2019-09-23; others migrated by mid-2022 |
| [Forms](https://www.justice.gov/nsd-fara/fara-forms) | Sample of every form; no field dictionary for the bulk files was found |
| [Exhibit A](https://www.justice.gov/media/1461391/dl?inline) | Form describing the foreign principal |
| [Exhibit B](https://www.justice.gov/media/1461396/dl?inline) | Form describing the agreement with the foreign principal |
| [CSV import templates](https://www.justice.gov/nsd-fara/efile-import-csv-data) | Columns filers use for receipts, disbursements, contributions and activities |
| [The Act](https://www.justice.gov/nsd-fara/fara-index-and-act) | 22 U.S.C. 611 to 621 |
| [28 CFR 5.202](https://www.law.cornell.edu/cfr/text/28/5.202) | Which staff file a short form and which are excused |
| [Public Law 110-81, section 212](https://www.govinfo.gov/link/plaw/110/public/81) | 2007 amendment requiring electronic filing and a public database |
| [Proposed rule, 2025-01-02](https://www.govinfo.gov/content/pkg/FR-2025-01-02/html/2024-30871.htm) | Would change exemptions and labelling |
| [Rulemaking status, August 2026](https://www.fara.us/final-rules-finally) | Law-firm note: DOJ is considering a final rule, no date given |
| [CRS report R46435](https://www.everycrsreport.com/reports/R46435.html) | History of the Act, each section summarised, pending bills |
| [Half-yearly counts, 2021 to 2026](https://www.fara.us/fara-first-semi-annual-report-2026-statistics-and-trends-2021-2026) | Registrants, principals and short forms from each DOJ report, for checking totals |
| [simonw/fara-history](https://github.com/simonw/fara-history) | Git history of the bulk CSVs; last commit 2023-08-03 |
| [OpenSanctions copy](https://www.opensanctions.org/datasets/us_fara_filings/) | Cleaned registrants and principals as entities, updated weekly; CC BY-NC |
| [Foreign Agents Register](https://morvs.ai/voidly/foreign-agents/) | Third-party parse of the 2024 and 2025 reports: money by registrant and principal |

## Access

Easy for the metadata: four CSV ZIPs, 5.2 MB together, hold all 1942-2026 records, with no key, account or session. The documents are 127,537 separate PDFs, roughly 100 GB (estimate).

| Channel | Result | Notes |
|---|---|---|
| [`FARA_All_Registrants.csv.zip`](https://efile.fara.gov/bulk/zip/FARA_All_Registrants.csv.zip) | 200, 249 KB | 7,117 rows, 10 columns, 539 without a termination date. Registered 1942-07-03 to 2026-12-11. `Registration Number` is unique except 5769 |
| [`FARA_All_ForeignPrincipals.csv.zip`](https://efile.fara.gov/bulk/zip/FARA_All_ForeignPrincipals.csv.zip) | 200, 706 KB | 17,822 rows, 12 columns, 1942-07-03 to 2026-12-17. No row ID |
| [`FARA_All_ShortForms.csv.zip`](https://efile.fara.gov/bulk/zip/FARA_All_ShortForms.csv.zip) | 200, 944 KB | 44,835 rows, 12 columns, to 2026-12-18. No row ID; 30 blank dates |
| [`FARA_All_RegistrantDocs.csv.zip`](https://efile.fara.gov/bulk/zip/FARA_All_RegistrantDocs.csv.zip) | 200, 3.3 MB (24.7 MB open) | 155,368 rows, 8 columns, stamped 1942-07-01 to 2026-12-18. `URL` is the nearest thing to a key |
| Same four as XML: `/bulk/zip/FARA_All_<name>.xml.zip` | 200, 0.3-4.0 MB | Same row counts as CSV |
| API: `/api/v1/Registrants/{csv,xml,json}/{Active,Terminated}` | 200; 429 when throttled | 539 and 6,578 rows, matching the bulk file. `https://efile.fara.gov/api` without a path is 404 |
| API: `/api/v1/Registrants/json/New?from=MM-DD-YYYY&to=MM-DD-YYYY` | 302, then 200 | Both dates required. 1942 gave 141 rows, December 2026 gave 3 |
| API: `/api/v1/RegDocs/json/<number>`, `/ForeignPrincipals/<format>/Active/<number>`, `/ShortFormRegistrants/<format>/Active/<number>` | 200, after a 302 for `RegDocs`; 429 when throttled | One registrant per call. Registrant 2244: 1,011 documents, as in bulk |
| [Contributions report](https://efile.fara.gov/ords/fara/f?p=1381:2:0) as CSV: `/ords/fara/f?p=1381:2:0:CSV:NO::` | 200, 3.2 MB | Not in bulk. 30,040 rows, 161 active registrants, mostly 2021-2026: donor, recipient, amount. [Short-form version](https://efile.fara.gov/ords/fara/f?p=1381:3:0:CSV:NO::): 2,145 rows |
| [Political activities report](https://efile.fara.gov/ords/fara/f?p=1381:133:0) as CSV: `/ords/fara/f?p=1381:133:0:CSV:NO::` | 200, 60 MB in about 30 s | Not in bulk. 291,977 rows, 253 active registrants, mostly 2021-2026: date, contact, method, purpose |
| [Field search](https://efile.fara.gov/ords/fara/f?p=1235:10) | 200 | Form post with session fields, 200 results per page. Registrant 55: 232 results, as in bulk. The `CSV` request returned HTML |
| [Full-text search](https://search.justice.gov/search?query=tourism&op=Search&affiliate=justice_fara) | 202, empty body | Separate host behind an AWS bot challenge (`x-amzn-waf-action: challenge`), so browser only |
| PDFs: `https://efile.fara.gov/docs/<number>-<type>-<YYYYMMDD>-<n>.pdf` | 200 | [1942](https://efile.fara.gov/docs/55-Exhibit-AB-19420701-CXMAYE01.pdf) and [2026-12-18](https://efile.fara.gov/docs/2244-Short-Form-20261218-25.pdf) opened; 36 of 36 random links answered. Take names from the `URL` column; the directory listing is 403 |
| [`robots.txt`](https://efile.fara.gov/robots.txt) | 404 | None published |

Bulk CSVs are comma-delimited, every field quoted, CRLF, with a header and `MM/DD/YYYY` dates. All eight ZIPs send `Last-Modified` and `ETag`; `If-Modified-Since` returned 304.

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Bulk ZIPs, `efile.fara.gov/bulk/zip/` | 404 | [Bulk page](https://efile.fara.gov/ords/fara/f?p=107%3A21) offers them for download; DOJ's data.gov record for eFile is [labelled public domain](https://catalog.data.gov/dataset/foreign-agent-registration-act-efile-system) | Use, with conditions |
| API, `efile.fara.gov/api/` | 404 | [Throttle](https://efile.fara.gov/ords/fara/r/fara_ws/api/endpoints); [built for unattended use](https://efile.fara.gov/ords/fara/r/fara_ws/api/fara-api) | Use, with conditions |
| Report CSVs and field search, `efile.fara.gov/ords/fara/f?p=` | 404 | No access policy | Use, with conditions |
| PDFs, `efile.fara.gov/docs/` | 404 | No access policy; [22 U.S.C. 616](https://www.law.cornell.edu/uscode/text/22/616) requires a free, downloadable public database | Use, with conditions |
| Semi-annual reports, `www.justice.gov` | [Allows](https://www.justice.gov/robots.txt), `Crawl-delay: 10` | [DOJ legal policies](https://www.justice.gov/legalpolicies) | Use, with conditions |
| Full-text search, `search.justice.gov` | Unreadable: bot challenge | [SearchGov terms](https://digital.gov/guides/search/about#terms-of-service), written for agency customers; no rule on scripted searches | Do not script: bot challenge. Not needed |

- **API:** at most 5 requests per rolling 10 seconds, across all endpoints. Space calls 15 seconds apart, the pace that drew no 429.
- **`www.justice.gov`:** 10 seconds between requests.
- **Reuse:** DOJ's policy calls information on its websites public domain "unless otherwise indicated"; it does not say whether it covers `efile.fara.gov`, so we follow it there too. Cite DOJ ("appreciated"), do not use its seals, and get permission for material credited to others, which filings may contain.
- **Filer sign-in:** stay out; its [notice](https://efile.fara.gov/ords/fara/f?p=2000:57) says "U.S. Government-authorized use only".

### Difficulties

- **Throttle:** the API documents [5 requests per rolling 10 seconds](https://efile.fara.gov/ords/fara/r/fara_ws/api/endpoints), but 4 of 7 calls made about 5 seconds apart got 429 `Request rate too high`, with no `Retry-After` (cause unverified). All 5 calls made 15 seconds apart passed. Fetching principals and short forms by API would take about 28,000 calls: 16 hours at the documented rate, 5 days at 15 seconds.
- **Encoding:** the site says ISO-8859-1, but the bulk files hold Windows-1252 bytes. The XML declares no encoding, so a standard parser rejects all four files; decoded as Windows-1252 first, they parse. The report exports and some API JSON are not valid UTF-8 either.
- **Broken CSV quoting:** inner quotes are not escaped, which gives 15 foreign principal rows the wrong column count. The XML has those values intact. Some fields contain line breaks.
- **Missing documents:** 27,814 rows, all 2008 or earlier, have `Available-FARA-Public-Office` instead of a URL: 25,682 short forms and 2,132 registration statements.
- **Scans:** all seven PDFs opened are page images. Those from 2016 and 2026 carry OCR text; the four from 1942-2008 have only a metadata page as text and need OCR.
- **PDF volume:** the 36 sampled average 0.8 MB (median 0.3 MB); the ten from 2017 on average 2.2 MB, or about 13 GB a year, so the 100 GB total may be too low. At the API's documented rate a full pull is about 71 hours; whether PDFs are throttled is unverified.
- **Bad dates and duplicates:** years such as 0200 in documents, 1900 in short forms, and 0018 and 3033 in the report exports. 442 document rows and 22,135 activity rows are exact repeats.

Observed 2026-12-20. Column names differ between the bulk files, the API and the report exports, and some API calls return ISO dates. Keep cookies for the reports: they set a session cookie and redirect.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | [Daily](https://efile.fara.gov/ords/fara/f?p=107%3A21). All eight files were stamped 2026-12-20 10:15 GMT, a Sunday |
| Publication lag | The newest document was stamped Friday 2026-12-18, two days before. Some arrive late: of 617 document rows added since the 2026-11-09 file, 65 were stamped before that day, the earliest in January 2026 |
| Revised in place | Yes. Against an [archived 2023-06-20 file](https://web.archive.org/web/20230621022950id_/https://efile.fara.gov/bulk/zip/FARA_All_Registrants.csv.zip), 318 of 6,701 registrant rows had changed, 229 of them in the termination date; no registration number was gone |
| Removed | Rarely. 6 of the 107,025 document URLs in the [2023-06-20 file](https://web.archive.org/web/20230621023232id_/https://efile.fara.gov/bulk/zip/FARA_All_RegistrantDocs.csv.zip) are gone; none from the [2026-11-09 file](https://web.archive.org/web/20261109181015id_/https://efile.fara.gov/bulk/zip/FARA_All_RegistrantDocs.csv.zip) |
| Vintages | None published: the files are overwritten and have no change date per row. The Wayback Machine has scattered copies from August 2021 |
| Contribution and activity reports | Active registrants only, so rows presumably leave when a registrant terminates (inferred) |
