# FEC campaign finance data (not collected)

Found through the [FEC Browse data page](https://www.fec.gov/data/browse-data/?tab=bulk-data). Not in the lake yet.

One row per itemized receipt, disbursement or independent expenditure, plus one-row-per-candidate and per-committee files. Federal candidates' committees, parties, PACs and other spenders file the reports under the Federal Election Campaign Act ([52 U.S.C. 30104](https://www.law.cornell.edu/uscode/text/52/30104)). Bulk files start with the 1979-1980 cycle, the database dumps in 1975.

## Coverage and limitations

- **Scope:** House, Senate and presidential races only. Filings the FEC could not verify are [kept out of searches and statistics](https://www.fec.gov/campaign-finance-data/unverified-filers-file-description/) and listed in their own file.
- **Small donors:** the law requires itemizing a donor only above $200 in total, per election cycle for candidates and per calendar year for PACs and parties. The [individual contributions file](https://www.fec.gov/campaign-finance-data/contributions-individuals-file-description/) is a subset of itemized contributions, and its rule changed: $500 or more per reporting period in 1975-1988, $200 or more in 1989-2014, over $200 cumulative since 2015.
- **Start dates differ:** candidate-committee links start in 1999-2000, [operating expenditures](https://www.fec.gov/campaign-finance-data/operating-expenditures-file-description/) in 2003-2004 (paper filers October 2005), [24/48-hour independent expenditures](https://www.fec.gov/campaign-finance-data/independent-expenditures-file-description/) in 2009-2010. [Receipts captured](https://www.fec.gov/campaign-finance-data/about-campaign-finance-data/about-receipts-data/) also vary by form, line and filing method.
- **Paper and electronic:** e-filing has been [mandatory above $50,000 a year](https://www.fec.gov/updates/mandatory-electronic-filing/) since 2001, but for Senate filers only [since September 2018](https://www.fec.gov/updates/fec-welcomes-new-senate-electronic-filing-requirement/). `TRAN_ID` exists only for electronic filings.
- **Double counting, earmarks:** a political committee acting as conduit [reports an earmarked gift](https://www.fec.gov/updates/earmarked-contributions/), and so does the recipient. The individual file holds both [transaction types](https://www.fec.gov/campaign-finance-data/transaction-type-code-descriptions/) (such as `15E` and `24T`) and memo rows (`MEMO_CD` = `X`) left out of the report's totals.
- **Double counting, amendments:** the [independent expenditures CSV](https://www.fec.gov/campaign-finance-data/independent-expenditures-file-description/) keeps rows from an original report after it is amended.
- **Quality:** many errors [start with the filer](https://www.fec.gov/about/reports-about-fec/agency-operations/e-filing-study-2016/e-filing-process/). An [FEC Inspector General audit](https://www.fec.gov/about/reports-about-fec/oig-reports/executive-summary-audit-commissions-public-disclosure-process/) (2002-2005) found PAC gifts reported by donors and by candidates did not match, $1.2 million apart across 50 candidates.
- **Joins:** `CMTE_ID` is fixed per committee; `CAND_ID` is stable only [while the candidate runs for the same office](https://www.fec.gov/campaign-finance-data/candidate-master-file-description/). Individual donors have no ID, only name, city, state, ZIP, employer and occupation.

## Links

| Link | Why |
|---|---|
| [Browse data, bulk tab](https://www.fec.gov/data/browse-data/?tab=bulk-data) | Official landing page: every file, its cycles, description and header file |
| [About campaign finance data](https://www.fec.gov/campaign-finance-data/about-campaign-finance-data/) | Earliest year captured for each form; retired forms |
| [About receipts data](https://www.fec.gov/campaign-finance-data/about-campaign-finance-data/about-receipts-data/) | Which Schedule A lines were captured, by form, year and filing method |
| [Methodology](https://www.fec.gov/campaign-finance-data/about-campaign-finance-data/methodology/) | How the FEC flags a receipt as an individual contribution (`is_individual`) |
| [Individual contributions](https://www.fec.gov/campaign-finance-data/contributions-individuals-file-description/) | Fields of the `indiv` file, 21 columns, and its inclusion thresholds |
| [Committee to candidate](https://www.fec.gov/campaign-finance-data/contributions-committees-candidates-file-description/) | Fields of the `pas2` file, a subset of the next one |
| [Committee to committee](https://www.fec.gov/campaign-finance-data/any-transaction-one-committee-another-file-description/) | Fields of the `oth` file |
| [Candidate master](https://www.fec.gov/campaign-finance-data/candidate-master-file-description/) | Fields of the `cn` file; `CAND_ID` rule |
| [Committee master](https://www.fec.gov/campaign-finance-data/committee-master-file-description/) | Fields of the `cm` file: type, party, connected organization, candidate |
| [Candidate-committee linkage](https://www.fec.gov/campaign-finance-data/candidate-committee-linkage-file-description/) | Fields of the `ccl` file, which joins `CAND_ID` to `CMTE_ID` |
| [Transaction types](https://www.fec.gov/campaign-finance-data/transaction-type-code-descriptions/) | Code list, including earmarked and memo types |
| [FEC forms](https://www.fec.gov/help-candidates-and-committees/forms/) | Forms and instructions behind the records (3, 3P, 3X, 5 and others) |
| [52 U.S.C. 30111](https://www.law.cornell.edu/uscode/text/52/30111) | Publication within 48 hours and the limit on selling or using what is copied |
| [E-filing study, 2016](https://www.fec.gov/about/reports-about-fec/agency-operations/e-filing-study-2016/) | 18F study for the FEC: how filer confusion causes data errors |
| [GAO-20-66R](https://www.gao.gov/products/gao-20-66r) | Campaign finance framework; notes FEC trouble getting complete, accurate filings. One of two requests returned 403 to curl |
| [DIME v4.0](https://data.stanford.edu/dime) | Stanford: cleaned, geocoded federal, state and local gifts, 1979-2024, with donor IDs |
| [fecfile](https://github.com/esonderegger/fecfile) | Python parser for raw `.fec` filings; notes bulk files omit street addresses |
| [FastFEC](https://github.com/washingtonpost/FastFEC) | C parser from the Washington Post: `.fec` to one CSV per form type |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Maps members of Congress to their FEC candidate IDs and Bioguide IDs |

## Access

Easy: anonymous HTTPS ZIPs of pipe-delimited text, one set per two-year cycle, from a public S3 bucket that can be listed. The 218 main ZIPs for 1979-80 to 2025-26 total 24.5 GB; line items outside those files need the 133 GB PostgreSQL dumps or the raw filings.

Paths below are relative to `https://www.fec.gov/files/bulk-downloads/`, which answers 302 to `https://cg-519a459a-0ea3-42c2-b7bc-fa1143481f74.s3-us-gov-west-1.amazonaws.com/bulk-downloads/`.

| Channel | Result | Notes |
|---|---|---|
| [Bucket listing](https://cg-519a459a-0ea3-42c2-b7bc-fa1143481f74.s3-us-gov-west-1.amazonaws.com/?list-type=2&prefix=bulk-downloads/2026/) | 200, XML | Key, size, `LastModified` and `ETag` of every object: 48,142 keys, 758 GB, in 49 requests. Includes files the page does not link |
| Cycle ZIPs, `<yyyy>/<file><yy>.zip` | 200; ranges work; `If-None-Match` gives 304 | `indiv`, `oth`, `pas2`, `cn`, `cm`, `weball`, `webl`, `webk`; `ccl` from 2000, `oppexp` from 2004 (404 before). Pipe-delimited, no header, LF, ASCII in every sample. No quoting: a `"` is literal |
| [`indiv26.zip`](https://www.fec.gov/files/bulk-downloads/2026/indiv26.zip) | 200, 2.73 GB, stamped 2026-12-13 | Headers and ranges only. `itcont.txt` is 7.39 GB, about 38 million rows (inferred from row length), 21 fields. 2024: 4.24 GB, 11.0 GB unzipped. Largest: 2020, 5.87 GB |
| [`indiv80.zip`](https://www.fec.gov/files/bulk-downloads/1980/indiv80.zip) | 200, 8.1 MB, stamped 2017-08-31 | 308,696 rows, the same 21 fields, mostly dated 1979-1980. `SUB_ID` unique |
| [`pas226.zip`](https://www.fec.gov/files/bulk-downloads/2026/pas226.zip) | 200, 9.9 MB | 261,172 rows, 22 fields, dates to 2026-11-23, 2,940 blank. `SUB_ID` unique |
| [`cn26.zip`](https://www.fec.gov/files/bulk-downloads/2026/cn26.zip), [`cm26.zip`](https://www.fec.gov/files/bulk-downloads/2026/cm26.zip), [`ccl26.zip`](https://www.fec.gov/files/bulk-downloads/2026/ccl26.zip) | 200, under 1 MB each | 9,030 candidates, 21,229 committees, 8,493 linkages |
| Header files, `data_dictionaries/<file>_header_file.csv` | 200 | One line of names each, e.g. [`indiv`](https://www.fec.gov/files/bulk-downloads/data_dictionaries/indiv_header_file.csv). For `cn`, `cm`, `ccl`, `indiv`, `pas2`, `oth`, `oppexp`; the `web*` columns are only on their description pages |
| CSVs, e.g. [`independent_expenditure_2026.csv`](https://www.fec.gov/files/bulk-downloads/2026/independent_expenditure_2026.csv) | 200, 13.9 MB | 52,041 rows, 23 columns, comma-delimited, quoted, header, `DD-MON-YY` dates, received to 2026-12-17. Candidate and committee summaries, Form 1 and 2 filers, communication costs, electioneering and lobbyist files are CSV too |
| `1978/can78.txt`, `1978/pac78.txt` | 200, 0.2 and 4.4 MB | Fixed-width text, oldest cycle folder in the bucket, not linked from the page |
| [Database dumps](https://www.fec.gov/files/bulk-downloads/index.html?prefix=bulk-downloads/data-dump/schedules/) | 200; `fec_fitem_sched_a.dump` 92.5 GB, `_b` 40.6 GB, `_e` 44 MB, `ofec_committee_history` 14 MB | `pg_dump` custom format; first 3 MB read, not restored. Schedule A is partitioned 1975-76 to 2025-26. The [README](https://cg-519a459a-0ea3-42c2-b7bc-fa1143481f74.s3-us-gov-west-1.amazonaws.com/bulk-downloads/data-dump/schedules/README.txt) asks for 300 GB of disk, or 2 TB with indexes, when Schedule A was half today's size |
| Electronic filings, `electronic/<yyyymmdd>.zip` | 200; 9,332 ZIPs, 98.2 GB for all years | Daily, 2001-04-04 to 2026-12-19, plus two range ZIPs back to 1997, a stray `20001015.zip` and three second files named `_2`. Largest 2.98 GB; largest cycles 21.8 GB (2021-22, 2025-26). One `.fec` per filing: 67 in the newest |
| Paper filings, `paper/<yyyymmdd>.zip` | 200; 0.6 GB | 2005-12-08 to 2026-10-09. Days without filings are `<yyyymmdd>.nofiles.zip`, 0 or 1 byte and not valid ZIPs |
| Single filing, [`.fec`](https://docquery.fec.gov/dcdev/posted/2061576.fec) and [`.csv`](https://docquery.fec.gov/csv/576/2061576.csv) | 200 | `https://docquery.fec.gov/dcdev/posted/<file_number>.fec`; `Last-Modified` and `ETag` present |
| [OpenFEC API](https://api.open.fec.gov/developers/) | 200 with `DEMO_KEY`, 403 without a key | JSON, 101 paths in the [spec](https://api.open.fec.gov/swagger/). `/v1/schedules/schedule_a/` estimates 209.7 million rows for 2025-26 and has 13,642 for 1975-76 |
| Search export, [receipts](https://www.fec.gov/data/receipts/) | Page 200, export not run | For people only, see [Policy](#policy). [Source code](https://raw.githubusercontent.com/fecgov/openFEC/develop/webservices/resources/download.py) refuses more than 500,000 records and queues a CSV |

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Bulk files, `www.fec.gov/files/bulk-downloads/` | [Allows](https://www.fec.gov/robots.txt), 10 s delay | [11 CFR 104.15](https://www.law.cornell.edu/cfr/text/11/104.15), [FEC guidance](https://www.fec.gov/updates/sale-or-use-contributor-information/) | Use, with conditions |
| The same files, S3 bucket | None (404) | Same | Use, with conditions |
| Raw filings, `docquery.fec.gov` | [Allows](https://docquery.fec.gov/robots.txt), 10 s delay | Same | Use, with conditions |
| API, `api.open.fec.gov/v1/` | [Disallows](https://api.open.fec.gov/robots.txt) | Same, plus [terms](https://github.com/fecgov/FEC/blob/master/TERMS-OF-SERVICE.md) and [acceptable use](https://github.com/fecgov/FEC/blob/master/ACCEPTABLE-USE-POLICY.md), which permit it | Use, with conditions |
| Search export, `www.fec.gov/data/*/?*` and the API's `/download/` | Disallows | Same as the API. The FEC [limits exports to its own website's key](https://github.com/fecgov/openFEC/issues/3651), [in production since April 2019](https://github.com/fecgov/openFEC/issues/3711) | Do not script; a person can export in the browser |

Conditions:

- **All:** no sale, soliciting or commercial use of data copied from reports. The FEC applies this to individual contributors. Newspapers, magazines, books and "other similar communications" may use the data if their main purpose is neither.
- **AI:** the API's policy counts model training as commercial use, and names data "disclosed on fec.gov" too.
- **Pace:** 10 seconds between requests where robots.txt asks. No FEC scraping policy found.
- **API:** a person signs up and accepts the terms, which include indemnifying the FEC; one key, not shared; stay within its limit; credit "openFEC API"; do not present modified data as the FEC's.

### Keys and accounts

None for the files. The API needs a key:

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| API key | [api.data.gov/signup](https://api.data.gov/signup/) | Free | First name, last name, email, agreement to terms | 1,000 calls an hour, 100 results a page |
| Higher limit | Email to the address in the [API docs](https://api.open.fec.gov/developers/) | Free (unverified) | Unverified | 7,200 calls an hour |

### Difficulties

- **`indiv` holds the data twice** from 2012 on: `itcont.txt`, and the same rows split by date under `by_date/` (inferred: in 2012, 2024 and 2026 the split files add up to exactly the size of `itcont.txt`). Read only `itcont.txt`. It is zip64 in 2024 and 2026.
- **The API is too slow for a full pull:** Schedule A for 2025-26 alone is about 2.1 million calls, 87 days at 1,000 an hour (inferred). `page` is ignored there; paging needs `last_indexes`.
- **`DEMO_KEY`** returned `X-RateLimit-Limit: 10`; the [documentation](https://api.data.gov/docs/developer-manual/) says 30 an hour and 50 a day.
- **Layouts** held in samples from 1980 to 2026, but `TRAN_ID` is empty in the 1990 and 2000 samples and partly in 2004. `oppexp` rows end in an extra pipe: 26 fields for 25 names. Its dates are `MM/DD/YYYY`, where `indiv` and `pas2` use `MMDDYYYY`.
- **`.fec` layouts vary by version:** 2.02 with a `/* Header` block and 3.00 with commas in 2001, 8.5 with the 0x1C separator in 2026. Layouts are in [`eFilingFormats.zip`](https://cg-519a459a-0ea3-42c2-b7bc-fa1143481f74.s3-us-gov-west-1.amazonaws.com/bulk-downloads/electronic/eFilingFormats.zip) (12.7 MB, size only).
- **Dates include typing errors:** `by_date` names run to the year 3312, and each split has an `invalid_dates` file.

Observed 2026-12-20. No bot check was met with curl's default agent.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | "Daily to weekly" (bulk data page). Stamped 2026-12-20: `cn`, `cm`, `ccl`, `web*` and the CSVs. Stamped Sunday 2026-12-13: `indiv`, `oth`, `pas2`, `oppexp`. Dumps: `sched_a` 2026-12-13, the others 2026-12-20. The last three daily filing ZIPs appeared about 00:48 UTC the next day |
| Cycles refreshed | Transaction files: 2022, 2024 and 2026. Older ones are frozen, with stamps from 2017-08-31 (1980 to 2006) to 2024-12-29 (2020). `weball`, `webl` and `webk` are still rebuilt from 2016 on |
| Publication lag | Processed data takes [days for electronic filings, weeks for paper](https://www.fec.gov/data/receipts/). The API listed a filing loaded the same day |
| Revised in place | Yes, files are overwritten. `indiv26_delete.zip` (31,637 rows) and `indiv26_insert.zip` (361,844 rows), also published for 2024, share 22,650 `SUB_ID`s: rows that changed. They appear to cover one week (inferred) |
| Removed | Yes: the other 8,987 deleted `SUB_ID`s are not in the insert file. Whether superseded amendments are always dropped is unverified |
| Raw filings | An amendment is a new filing with its own number. 493 daily electronic ZIPs since 2018 carry a stamp more than five days after their date, 200 of them stamped in May 2025 |
| Vintages | None found for the bulk files. Only the latest insert and delete files are kept |
