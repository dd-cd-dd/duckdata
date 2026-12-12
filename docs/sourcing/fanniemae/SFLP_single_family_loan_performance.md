# SFLP: Fannie Mae Single-Family Loan Performance

Index: <https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/fannie-mae-single-family-loan-performance-data> (landing page, FAQs and file layout). Programs fetch the files from the Developer Portal's public API; people use [Data Dynamics](https://loanperformancedata.fanniemae.com/lppub/downloadMonthly.html) behind a login.

Raw lake table: `duckdata.raw.fanniemae.sflp.performance`: the 114 pipe fields of the file as text (`incubator/V25__raw_fanniemae_sflp.sql`, `dd_scrape.fanniemae.sflp.COLUMNS`), plus `filename` and the three [lineage columns](#lineage-columns). One `filename` partition per acquisition-quarter file (`2000Q1` ... `2026Q2`). **Local only**: the licence forbids redistribution, so `dd_flock` leaves the schema out of the published lake ([access](#access)).

The primary Single-Family Loan Performance dataset is the monthly history of the fixed-rate, fully amortizing, full-documentation single-family loans Fannie Mae acquired from 2000-01-01 (terms of 5 to under 35 years; ARMs, balloons, interest-only, government-insured, HARP, Refi Plus, Alt-A and some others excluded, FAQ Q2). One file per acquisition quarter holds one row per loan per monthly reporting period, origination fields repeated on every row. Every quarterly release restates every file. Estimated scale: about 106 files, 60-100 GB zipped, 650-800 GB uncompressed, about 3 billion rows (inferred from one third-party count, unverified). Meaning of the fields: [knowledge base](../../knowledge-base/fanniemae/sflp/README.md). Producer overview: [Fannie Mae](README.md).

**Status of these facts.** Our host could not reach the API (an empty CloudFront `400`, [README](README.md)). The request and response contract below is therefore documented by a third party only ([loansight](https://github.com/codeofduty3/loansight), `research/data-prototyping/scripts/sample_quarters.sh`), and marked unverified. The scraper is fail-closed: any answer it does not recognise stops the run with a message. The first run from an accepted network settles each "unverified" here; record what it shows with "observed <date>".

## Hosts and authentication

| Host | Role | What we send |
|---|---|---|
| `auth.pingone.com` | Token: `POST /4c2b23f9-52b1-4f8f-aa1f-1d477590770c/as/token`, `grant_type=client_credentials`, HTTP basic auth with the client id and secret | Observed 2026-12-12: `200`, `{"access_token", "token_type": "Bearer", "expires_in": 3600, "scope": "clientcredential"}`. Renewed 300 s before it expires; no refresh token |
| `api.fanniemae.com` (CloudFront) | The link for one quarter: `GET /v1/sf-loan-performance-data/years/<YYYY>/quarters/Q<n>`, the raw token in `x-public-access-token` (not `Authorization`), `Accept: application/json` | Unverified (third party). From our host: `400`, empty, `x-cache: Error from cloudfront`, `x-amz-cf-pop: LHR86-P2`, on every path |
| S3 (the presigned `s3Uri`) | The zip | Two ranged GETs per quarter, no credential of ours (S3 refuses a second auth mechanism, and the token stays off another host). Never a HEAD: SigV4 signs the method |

## Discovery and the listing checks

No listing endpoint is documented. The listing is the API's answer for every quarter from `2000Q1` to the current calendar quarter (108 requests at the end of 2026):

| Link answer | Meaning |
|---|---|
| `200` and `{"lphResponse": [{"s3Uri": "https://..."}]}` | Published (unverified shape) |
| `404` | Not published (unverified: what a not-yet-released quarter answers is unknown) |
| `200` with no entries or with several | Stop: a quarter with two files must not be half-loaded |
| The edge's empty `400` | Stop: `PermissionError`, run from a network Fannie Mae accepts |
| Anything else | Stop |

`dd-scrape fanniemae sflp discover` and a bare `fetch` then require that `2000Q1` is published, that no unpublished quarter precedes a published one, and that the latest published quarter is at most 3 before the current one (normally 2: the data lags four months). A bare `fetch` also checks that afterwards the lake holds exactly the quarters listed, each from the upload just seen; a partition the source no longer lists is named, not deleted.

If the first live walk stops at the first unpublished quarter on something other than a 404, the fix is one more match arm in `_source._link`.

## Change detection and download

- **The tail GET is the HEAD.** `Range: bytes=-131072` must answer `206` with `Content-Range: bytes a-b/total` ending at the object's end and a `Last-Modified`. If that equals the partition's `dd_as_at_date` the quarter is `unchanged` and no body is requested. `--force` skips the comparison. Unverified: that `Last-Modified` is stable across two links to one quarter (if each link were a fresh object, every run would download everything).
- **The central directory comes from the tail alone.** `zipfile` reads it through an offset view of those bytes. The member must be the one entry that is not a directory or `__MACOSX/`, deflated (method 8: Deflate64, method 9, is refused), unencrypted, and named after the quarter (the third party picks `<YYYYQn>*.csv`). Unverified: method, ZIP64, data descriptors and the member name.
- **One ranged GET of the body.** `Range: bytes=<local header offset>-` must start there with the tail's total and `Last-Modified` (else the object changed between requests, a release mid-upload: stop and rerun later). The 30-byte local header is checked, its own name and extra fields skipped, and exactly `compress_size` bytes are copied into `.cache/raw/fanniemae/sflp/<run start>/<YYYYQn>_<Last-Modified>.gz`: a gzip header (mtime = `Last-Modified`), the member's own deflate stream, and the central directory's CRC-32 and size. The rest of the body is never read. Nothing uncompressed and no zip ever reaches the disk, and the gzip CRC is the zip's, checked on the sink's first inflate.
- **The cache is lineage only.** Nothing reads an old run directory; delete them freely. A partial `.gz` is removed on any error (a killed process can leave one, still compressed, which nothing reads).
- **Retries.** A broken connection or body, a timeout or a 5xx repeats the quarter's whole attempt with a fresh link, up to 4 times with jittered back-off; the link is asked for seconds before both S3 GETs, so it never expires mid-attempt (the third party says links last "about an hour"). No Range resume.

## Format

| Property | Value |
|---|---|
| Container | One zip per acquisition quarter holding one CSV member ("Files are downloaded as zip files", FAQ); member name `<YYYYQn>*.csv` (third party) |
| Delimiter | `\|`, no quoting, no trailing delimiter |
| Header row | None (FAQ Q15) |
| Fields | 114 on every row of the current files: 113 pipes (third party, all 28.3 million rows of 2020Q1 in the October 2026 release). The sink refuses a file with any row of another count before the lake is opened |
| Line endings | CRLF in the public sample (observed via the Wayback Machine); the current files are unverified. Both are read, the CR stripped |
| Encoding | ASCII in the sample; read as strict UTF-8, so a Latin-1 byte fails the file |
| Missing values | No null token: an empty field is the empty string, landed as `''`. Every column is `NOT NULL` |
| Sentinels | Kept as written: `XX` (delinquency unknown), `7`/`9` (not applicable/not available), `00000` (no MSA), `-1` (loan age), and `0.00` for `current_actual_upb` in a loan's first six months |

Field-count history: 108 from the October 2020 release (acquisition and performance merged into one file per quarter; before that two files per quarter, no longer served), 110 from the October 2023 activity period (positions 109-110), 114 in current files. Positions 111-113 (classic FICO at origination, issuance, current) were announced for the April 2026 release; their names here come from a search excerpt of Fannie Mae's credit score notice and are unverified. Position 114's name is unknown (`position_114`); it was observed empty. The 5/15/2025 glossary names positions 1-110; a 118-position glossary of November 2026 is reported by the third party and not read.

### Types as landed

Every source field is `varchar`, verbatim: dates are `MMYYYY`, numbers fixed-point text (`5.375`, `55000.00`), and `loan_identifier` keeps its leading zeros. Typing is a clean layer's job. Position 94, the glossary's "Index", is `arm_index`, as `index` is a DuckDB keyword.

### Lineage columns

| Column | Value |
|---|---|
| `dd_effective_date` | Per row: the first day of the fourth month after the end of the reporting period's quarter, the four-month-lag quarterly release (FAQ Q10): `monthly_reporting_period` parsed as `MMYYYY`, truncated to its quarter, plus six months. `012000` and `032000` give 2000-07-01, `042000` gives 2000-10-01, `122025` gives 2026-04-01 (the 2026-04-30 release), `062026` gives 2026-10-01. Nominal: never moved by a restatement |
| `dd_as_at_date` | The zip's `Last-Modified` from the tail response (the body's must equal it), UTC; one value per partition |
| `dd_sourced_at` | The run's start, whole UTC seconds; an unchanged quarter keeps the earlier run's |

## Access

| Item | Value |
|---|---|
| Account | A Developer Portal app (client id and secret). Data Dynamics' interactive login is not used |
| Network | The API's CloudFront edge refused our UK egress on 2026-12-12 (empty `400`, unchanged with headers, path, protocol or token). The cause (geo, IP reputation, WAF) is unverified: ask Fannie Mae API support. Do not use a proxy to route around it |
| Licence | "distributing data to third parties without the express written consent of Fannie Mae" is prohibited: the rows stay local (`dd_flock.UNPUBLISHED`) |
| Rate limit | Only "capped at 100 files per hour" (FAQ Q17, Data Dynamics); the API licence lets Fannie Mae change limits without notice and forbids exceeding them. No rate-limit header observed on the token response. Fannie Mae's older Connect API returns `429` when over its limit |
| Our pacing | One request at a time. At least 36 s between the starts of two API requests, retries included (100 an hour); 1 s before each S3 GET. A full first pull is about 330 requests over about 5 hours (download and sink time dominate); an unchanged rerun is 1 token, 108 links and 106 tails, at least 65 minutes |
| Stop rules | The first failure stops the run, nothing skipped. A `429`, `403`, `401` or the edge's `400` is never retried and the message says not to rerun until the cause is fixed. A rerun resumes at once: landed quarters cost a link and a tail |
| Secrets | No message or log carries the token or a presigned URL's query (written `?<signature>`) |

## Quirks

- **Every release restates every file** ("Files are updated quarterly – download all files every quarter", [tutorial](https://capitalmarkets.fanniemae.com/media/9066/display)). Acquisition data is corrected, loans added or removed (FAQ Q22), MSA codes revised (FAQ Q36). So after each release every quarter is re-downloaded and every partition replaced; a run spanning a release mixes two, shown in the summary line as a range of uploads and settled by rerunning.
- **Old copies stay on disk** in the lake until snapshots are expired (a lake-wide policy, not this fetch's).
- **The six-month UPB mask:** `current_actual_upb` is `0.00`, not blank, for a loan's first six reporting periods (sample row 7 shows it lifting).
- **NA positions:** CAS/CIRT-only fields (1, 7, 11, 43, 47, 48, 50, 65-72, 75-78, 82-85, 88-101, 104, 110) are always empty in this dataset ([data dictionary](../../knowledge-base/fanniemae/sflp/sflp_data_dictionary.md)).
- **Liquidation rows** carry some fields only in the last active period (FAQ Q57), and expense and proceeds fields are updated in place after disposition (FAQ Q47).

## Update frequency and revisions

| Aspect | Value |
|---|---|
| Cadence | Quarterly, "on or after the 20th of the month following the end of the quarter" (FAQ Q10), with a four-month data lag since October 2020. Recent releases: 2026-04-30 (data through Q4 2025), 2026-07-31 (Q1 2026), October 2026 (through June 2026, from the third party's maximum period `202606`). Next expected late January 2027 (inference) |
| New files | One acquisition quarter a release |
| Are entries revised? | Yes: every file is restated at every release, and loans can be added or removed |
| Dating a release | No release field is known in the API answer (unverified); the zip's `Last-Modified` is `dd_as_at_date` |
