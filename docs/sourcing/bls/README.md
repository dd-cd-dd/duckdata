# BLS: U.S. Bureau of Labor Statistics

The Bureau of Labor Statistics (<https://www.bls.gov/>) is the U.S. Department of Labor's statistical agency for employment, wages, prices and productivity. It publishes on a fixed [release calendar](https://www.bls.gov/schedule/news_release/) and offers the same statistics through three machine-readable channels: the LABSTAT `time.series` flat files on `download.bls.gov`, program-specific bulk files on `www.bls.gov` and `data.bls.gov` (QCEW zips, OEWS spreadsheets), and the Public Data API on `api.bls.gov`. No channel needs an account; only the API has an optional key. We source from flat and bulk files only. Code: `packages/dd_scrape/src/dd_scrape/bls/`; Commands: `just scrape <--from-scratch|--if-changed> bls [DATASET [SUBSET...]]`, and `uv run dd-scrape discover bls [DATASET]` for what is published.

Checked 2026-11-09 unless stated otherwise.

## Access rules common to every dataset

| Rule | Detail |
|---|---|
| User-Agent | Must identify the operator. `download.bls.gov` and `www.bls.gov` (Akamai-fronted) answer 403 to missing or generic agents (`curl`, `python-requests`, `python-httpx`, bare `Mozilla/5.0`; tested 2026-11-03). `data.bls.gov/cew/data/` accepted generic agents. We send `dd-scrape/<version> (<contact>)`, the contact from `$DD_SCRAPE_CONTACT` |
| Robot policy | [BLS robot policy](https://www.bls.gov/bls/pss.htm): excessive robot activity is prohibited; robots that download "multiple times per second", or that carry no information to contact the owner, may be blocked, possibly in real time. Use host names, not IP addresses. No numeric rate limit is published |
| Our pacing | One keep-alive session, files fetched sequentially, 1 s pause before every request, 120 s timeout (`_common.SESSION`) |
| Retries | Up to 5 with back-off on connection failures and 408/429/5xx, honouring `Retry-After`; a body broken mid-stream is re-requested up to 4 times. A 403 is never retried: it means a User-Agent or policy block. A 429 that outlasts its retries ends the run as a 403 does |
| Change detection | With `--if-changed`, one `HEAD` for each file the lake holds: a `Last-Modified` equal to the `dd_as_at_date` of any landing held, the current one or an older one, is nothing new, and nothing is downloaded. Content changed under an unchanged `Last-Modified`, and an upload replaced between two runs, are not seen. `Last-Modified` is present and accurate on all three hosts. On `download.bls.gov`, `ETag` values are shared between different files, `If-None-Match` and `Range` are ignored, and `If-Modified-Since` returns 304 for any date at or after `Last-Modified`, so none of them is used |
| robots.txt | `download.bls.gov` has none (404). [`www.bls.gov/robots.txt`](https://www.bls.gov/robots.txt) has no crawl delay and no rule for the paths we use. [`data.bls.gov/robots.txt`](https://data.bls.gov/robots.txt) is `Disallow: /`, although BLS links the QCEW download URLs itself |
| Publication | Files are overwritten in place at release time under the same name. BLS keeps no vintages, so a release we never scrape is not recoverable from these files |

Every raw row ends with three lineage columns, never null (the model and its reasons are in [ARCHITECTURE.md](../../dev/ARCHITECTURE.md#lineage)):

| Column | Type | Value |
|---|---|---|
| `dd_effective_date` | `date` | The first day of the month BLS schedules the row's first release in: its reference period plus the dataset's lag (table below). For a file with no period (a mapping table, a series catalogue, `oe.release`, a QCEW titles file) the UTC date of its `dd_as_at_date` |
| `dd_as_at_date` | `timestamptz` | The `Last-Modified` of the file that delivered the row (for an OEWS workbook or a QCEW file, of its zip). An upper bound on when the row last changed: BLS restamps files whose content did not change |
| `dd_sourced_at` | `timestamptz` | The start of the run that downloaded the row, whole UTC seconds |

| Dataset | Reference period -> `dd_effective_date` | Example |
|---|---|---|
| OEWS | May of year Y -> April Y+1 (`oe.data.*` rows by `year`; an `oe.oesm<YY>all` workbook by its file name) | `(2025, A01)` -> `2026-04-01` |
| CES, SAE | month -> the month after; the annual average `M13` of year Y -> January Y+1 | `(2026, M10)` -> `2026-11-01` |
| QCEW | Q1 -> August Y, Q2 -> December Y, Q3 -> March Y+1, Q4 and the annual file -> June Y+1 | `(2026, 1)` -> `2026-08-01` |

The date is nominal: a late release, a revision or a re-upload never moves a period row's `dd_effective_date`. Each dataset's sourcing file cites its rule. Raw downloads are kept gzipped under `.cache/raw/bls/<dataset>/<run stamp>/` (`<dataset>` is `oews`, `ces`, `sae` or `qcew`, mirroring the lake path), each named `<file name>_<Last-Modified stamp>.gz`: the run stamp is `dd_sourced_at` and the file stamp `dd_as_at_date`, both as `%Y%m%dT%H%M%SZ` (`.cache/raw/bls/ces/20261111T180000Z/ce.data.0.AllCESSeries_20261110T133000Z.gz`).

### Which upload is current

A raw table keeps every landing of its file, and readers take the current one: of the landings with the latest `dd_as_at_date`, the one with the last `dd_sourced_at` ([the rule](../../dev/ARCHITECTURE.md#landings)). Every clean build reads only that one, and a direct query of a raw table should too. For a `time.series` table (the whole table is one file):

```sql
from duckdata.raw.bls.ces.series
where dd_sourced_at = (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
          from duckdata.raw.bls.ces.series group by all))
```

A QCEW table can hold many files, told apart by `filename`, so there the current landing is one per `filename` ([QCEW](QCEW_quarterly_census_of_employment_and_wages.md#source-location-and-discovery)).

## `time.series` flat-file conventions

LABSTAT is one directory per survey under <https://download.bls.gov/pub/time.series/>, named by a two-letter prefix (`oe`, `ce`, `sm`, ...). [`overview.txt`](https://download.bls.gov/pub/time.series/overview.txt) describes the layout; each directory has its own `<xx>.txt` with the survey's file structure and update schedule. OEWS, CES and SAE are sourced this way; QCEW is not (it has no `time.series` directory).

| File | Content |
|---|---|
| `<xx>.series` | One row per series: the series ID, its component codes, and usually `begin_year`/`begin_period`/`end_year`/`end_period` |
| `<xx>.data.<n>.<Name>` | Observations: `series_id`, `year`, `period`, `value`, `footnote_codes`. Often partitioned (by industry, state, ...) alongside one all-series file that repeats the partitions |
| `<xx>.<mapping>` | Code-to-name tables (`<xx>.area`, `<xx>.industry`, `<xx>.footnote`, ...). Names and columns differ per survey |
| `<xx>.txt`, `<xx>.contacts` | Prose documentation and contacts. Can be out of date; verify against the files |

- Format: tab-separated text with one header line, no archive, served uncompressed. Quoting is not used, with rare exceptions (`oe.occupation`).
- Padding: some files pad fields with spaces, header included (`oe.series` and `oe.data.*` pad `series_id` to 30 characters and left-pad `value`). We strip every header name and value.
- Null tokens: `value` of `-` is a number that was not published; an empty `footnote_codes` is no footnote. We map only these two to null and cast everything else strictly.
- `period`: `M01`-`M12` monthly, `M13` annual average, `A01` annual. Other surveys use further codes (e.g. `Q`, `S`), unverified for the ones we do not collect.
- Series ID: the survey prefix followed by fixed-width codes; the width and layout are survey-specific and documented in each `<xx>.txt` and in our knowledge-base entries.
- Directory listing: an IIS `<pre>` index giving name, size and a timestamp in fixed UTC-5 all year (no DST). `discover` parses it. Request the directory with its trailing slash.
- Lake mapping: one table per file in its database's schema (`oe` -> `duckdata.raw.bls.oews`, `ce` -> `duckdata.raw.bls.ces`, `sm` -> `duckdata.raw.bls.sae`), named by the file name after its first dot, lowercased, `.` -> `_` (`oe.series` -> `duckdata.raw.bls.oews.series`, `ce.data.0.AllCESSeries` -> `duckdata.raw.bls.ces.data_0_allcesseries`, `sm.data_type` -> `duckdata.raw.bls.sae.data_type`), each keeping every landing of its file ([which is current](#which-upload-is-current)).

## Public Data API (alternative channel, not used)

JSON API at `https://api.bls.gov/publicAPI/v2/` that returns observations for series IDs the caller already knows. Documentation: [developers home](https://www.bls.gov/developers/), [v2 signatures](https://www.bls.gov/developers/api_signature_v2.htm), [FAQ](https://www.bls.gov/developers/api_faqs.htm), [terms of service](https://www.bls.gov/developers/termsOfService.htm). A free key ([registration](https://data.bls.gov/registrationEngine/), renewed yearly) raises the limits.

| Signature | Request |
|---|---|
| One series, last 3 years | `GET .../timeseries/data/<SERIES_ID>` (optional `?latest=true`, `?registrationkey=`) |
| Several series, year range | `POST .../timeseries/data/`, `Content-Type: application/json`, body `{"seriesid": [...], "startyear": "2025", "endyear": "2025", "catalog": false, "calculations": false, "annualaverage": false, "aspects": false, "registrationkey": "..."}`; only `seriesid` is required |
| Survey list / survey metadata | `GET .../surveys`, `GET .../surveys/<XX>` |
| Popular series | `GET .../timeseries/popular?survey=<XX>` |

Limits, from the [FAQ](https://www.bls.gov/developers/api_faqs.htm):

| | Registered (key) | Unregistered |
|---|---:|---:|
| Queries per day | 500 | 25 |
| Series per query | 50 | 25 |
| Years per query | 20 | 10 |
| Request rate | 50 per 10 s | 50 per 10 s |
| Net/percent change, annual averages, catalog | yes | no |

Behaviour observed 2026-11-03 without a key:

- Application errors come back as HTTP 200 with `status` other than `REQUEST_SUCCEEDED` (e.g. `REQUEST_NOT_PROCESSED` for an invalid key). Check `status`, not only the HTTP code. Documented HTTP codes include 429 for rate excess; no rate-limit headers are sent.
- `Results` is an object `{"series": [...]}`. Every scalar is a string (`year`, `value`, `latest: "true"`). A series without footnotes has `footnotes: [{}]`. An unknown series is returned with `data: []` and a message.
- A year range over the limit is silently truncated, with a message; `catalog`, `calculations` and `annualaverage` are silently dropped without a key.
- The terms of service allow BLS to block clients that exceed or circumvent the limits.

Why we do not use it: there is no series-discovery endpoint ("We do not currently have a catalogue of series IDs", FAQ), so the IDs must come from `<xx>.series` anyway, and the limits rule out bulk use. OEWS has 6,023,970 series: 120,480 keyed queries, about 241 days at 500 per day, against one 332 MB flat-file download. The API is suitable for spot checks of a few series against the lake.

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables | Cadence |
|---|---|---|---|---|
| OEWS, Occupational Employment and Wage Statistics (`oe`) | [OEWS](OEWS_occupational_employment_and_wage_statistics.md) | [oews](../../knowledge-base/bls/oews/README.md) | `duckdata.raw.bls.oews.*` (11 `time.series` tables and one per yearly history workbook, `oesm11all` on); derived `duckdata.data.bls.oews.national_occupation`, `national_industry`, `national_ownership`, `state`, `metro`, `metro_division`, `nonmetro` (from the workbooks) and `series` (from `time.series`) | Annual (May reference period, normally released the following spring) |
| CES National, Current Employment Statistics (`ce`) | [CES](CES_current_employment_statistics_national.md) | [ces](../../knowledge-base/bls/ces/README.md) | `duckdata.raw.bls.ces.*` (8 tables by default); derived `duckdata.data.bls.ces.monthly`, `.annual`, `.diffusion`, `.collection_rates` | Monthly, two uploads per month (Employment Situation, Real Earnings) |
| SAE, State and Metro Area Employment, Hours and Earnings (`sm`) | [SAE](SAE_state_and_metro_area_employment_hours_and_earnings.md) | [sae](../../knowledge-base/bls/sae/README.md) | `duckdata.raw.bls.sae.*` (10 tables by default); derived `duckdata.data.bls.sae.state_monthly`, `state_annual`, `metro_monthly`, `metro_annual`, `metro_division_monthly`, `metro_division_annual`, `new_york_city_monthly`, `new_york_city_annual`, `diffusion_index` | Monthly |
| QCEW, Quarterly Census of Employment and Wages (`qcew`) | [QCEW](QCEW_quarterly_census_of_employment_and_wages.md) | [qcew](../../knowledge-base/bls/qcew/README.md) | `duckdata.raw.bls.qcew.qtrly_singlefile`, `annual_singlefile`, and five `*_titles` tables; derived `duckdata.data.bls.qcew.<geography>_<grain>` (twelve tables: national, state, county, msa, microsa, csa x quarterly, annual) | Quarterly, about 5-6 months after the reference quarter |

What each dataset contains and how to query its clean tables: [BLS knowledge-base README](../../knowledge-base/bls/README.md).

All four take both modes; `just scrape --if-changed bls` covers them in turn, QCEW included (about 11 GB zipped the first time). Then `just build bls [DATASET...]`. File names keep BLS's own database codes (`oe`, `ce`, `sm`, `qcew`); commands, the lake and the cache use the dataset names (`oews`, `ces`, `sae`, `qcew`). Schemas come from `incubator/V1__lake.sql` (`duckdata.raw.bls`, `duckdata.data.bls`), the raw schemas from `V2__raw_bls_oews.sql`, `V3__raw_bls_ces.sql`, `V4__raw_bls_sae.sql` and `V5__raw_bls_qcew.sql` (which also declares the seven QCEW tables), and the derived tables from `V10__data_bls_oews_by_question.sql`, `V12__data_bls_ces_by_question.sql`, `V13__data_bls_sae_by_question.sql` and `V14__data_bls_qcew_by_geography.sql`.

## Discovering more

| Resource | Use |
|---|---|
| [`time.series` directory](https://download.bls.gov/pub/time.series/) | Every LABSTAT database as a two-letter directory; the authoritative list of what is downloadable as flat files |
| [`overview.txt`](https://download.bls.gov/pub/time.series/overview.txt) | Prefix-to-survey names and the common file layout. Incomplete: the directory holds prefixes it does not list (e.g. `ep`, `fa`) |
| `https://download.bls.gov/pub/time.series/<xx>/<xx>.txt` | Per-database file structure, field definitions and update schedule |
| [API survey list](https://api.bls.gov/publicAPI/v2/surveys) | JSON list of survey abbreviations and names known to the API; it includes surveys with no `time.series` directory (e.g. `EN`, QCEW) |
| [Databases, Tables & Calculators by Subject](https://www.bls.gov/data/) | Human index of every database by topic, with links to each one's query tools and flat files |
| [Data Retrieval Tools](https://www.bls.gov/data/tools.htm) | Index of the retrieval tools (series report, one-screen and multi-screen search) |
| [BLS Data Finder](https://www.bls.gov/bls/data_finder.htm) | Search for individual series and their IDs across surveys |
| [Series ID formats](https://www.bls.gov/help/hlpforma.htm) | Layout of the series ID for each survey |
| [Programs and surveys](https://www.bls.gov/bls/proghome.htm) | Home pages of all programs; each links its own data, documentation and notices |
| [Handbook of Methods](https://www.bls.gov/opub/hom/) | Methodology per program: concepts, sample design, estimation, revisions |
| [Release calendar](https://www.bls.gov/schedule/news_release/) | Scheduled release dates and times by month ([2026 full year](https://www.bls.gov/schedule/2026/home.htm), [archived schedules](https://www.bls.gov/bls/archived_sched.htm)) |
| [News releases](https://www.bls.gov/bls/newsrels.htm) | Current and archived releases by program |
| [Topics A-Z](https://www.bls.gov/bls/topicsaz.htm), [Glossary](https://www.bls.gov/bls/glossary.htm) | Find the program that covers a concept; standard definitions |
| [Errata](https://www.bls.gov/errata/) | Corrections to published data, across programs |

Notable BLS datasets we do not collect (prefix is the `time.series` directory, all present in the listing on 2026-11-09):

- [CPS, Current Population Survey](https://www.bls.gov/cps/) labor force statistics (`ln`; also `le` earnings, `lu` union affiliation): the household-survey unemployment rate.
- [LAUS, Local Area Unemployment Statistics](https://www.bls.gov/lau/) (`la`): state, county and city labor force and unemployment. Files, series IDs and revisions: [LAUS_local_area_unemployment_statistics.md](LAUS_local_area_unemployment_statistics.md).
- [CPI, Consumer Price Index](https://www.bls.gov/cpi/) (`cu`, `cw`, `su`; average prices in `ap`).
- [PPI, Producer Price Index](https://www.bls.gov/ppi/) (`pc`, `wp`).
- [Import/Export Price Indexes](https://www.bls.gov/mxp/) (`ei`).
- [JOLTS, Job Openings and Labor Turnover Survey](https://www.bls.gov/jlt/) (`jt`).
- [BED, Business Employment Dynamics](https://www.bls.gov/bdm/) (`bd`): gross job gains and losses, derived from QCEW.
- [ECI, Employment Cost Index](https://www.bls.gov/eci/) (`ci`) and Employer Costs for Employee Compensation (`cm`).
- [Employment Projections](https://www.bls.gov/emp/) (`ep`).
- [Productivity](https://www.bls.gov/productivity/) (`pr`, `ip`, `mp`).
- [Consumer Expenditure Surveys](https://www.bls.gov/cex/) (`cx`); public-use microdata is published separately on the program site.
- [Injuries, Illnesses and Fatalities](https://www.bls.gov/iif/) (several prefixes, e.g. `ii`, `cs`, `fw`).
- [American Time Use Survey](https://www.bls.gov/tus/) (`tu`).

Within the programs we do source, also not collected: OEWS history before May 2011 (the per-level workbooks of 1997 to 2010 among the [per-year spreadsheet zips](https://www.bls.gov/oes/tables.htm); the May 2011 to May 2025 all-data workbooks are scraped, one raw table each), the partitioned `ce.data.*` and `sm.data.*` files (their rows are in the all-series files we scrape), and the QCEW by-area, by-industry, by-size and SIC-based files. Each dataset's sourcing file lists these under "Not collected".

Adding another `time.series` database needs a `BlsDatabase` descriptor (prefix, fixed-table schemas, all-series data files, doc files; the `prefix` literal must be widened) in `_schemas.py`, a dataset module beside `_ces.py`, an entry in `cli.py`'s `DATASETS`, a `duckdata.DataSet` literal with its entry in `_common.py`'s prefix -> dataset map (the one `bls_dataset` reads), a case in `duckdata.unit_key`, and a migration creating `duckdata.raw.bls.<dataset>`; the session, raw-file store and sink in `_common.py` are shared.
