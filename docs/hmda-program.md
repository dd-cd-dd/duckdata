# HMDA program: scouting notes

The Home Mortgage Disclosure Act (HMDA, 1975, implemented by Regulation C) "requires many financial institutions to
collect, report, and publicly disclose information about mortgage loans" (<https://www.consumerfinance.gov/data-research/hmda/>).
Each reporting institution files a **Loan/Application Register (LAR)**, one row per application or purchased loan,
plus a **Transmittal Sheet (TS)** describing the filer. The CFPB runs the filing platform and publishes the data for
the FFIEC at <https://ffiec.cfpb.gov/>. Observed **2026-11-09** by four independent probes (site/SPA, API/frontend
repo, schema, transfer) and re-verified the same day by a fifth (`hmda-probe-refute/`: HEAD of every pattern URL
2017-2026, central directories over HTTP Range, 4 MiB inflated heads of 17 LAR zips, all 2018-2025 TS files).
Sources: <https://ffiec.cfpb.gov/data-publication/>,
<https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq>,
<https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema>,
<https://ffiec.cfpb.gov/documentation/api/data-browser/>, <https://ffiec.cfpb.gov/documentation/api/file-serving/>,
and the frontend source <https://github.com/cfpb/hmda-frontend> (commit `b011f9c`, 2026-11-03).

> **Headline: no account, login, API key or token is needed for the bulk files.** Every national LAR, TS, Panel and
> MSA/MD zip is a plain anonymous HTTPS GET on `https://files.ffiec.cfpb.gov` (Akamai NetStorage in front of S3).
> HEAD works, Range works, no redirects. The only token-gated endpoint found is the per-institution IRS report
> (Bearer token, institution users), which is not loan-level data and is out of scope.

## What it is

| Item | Detail |
|---|---|
| Unit | One LAR row = one covered loan or application acted on in the year (originated, denied, withdrawn, purchased, ...), across ~5k filers |
| Publisher | CFPB on behalf of the FFIEC; site `ffiec.cfpb.gov`, files `files.ffiec.cfpb.gov` |
| Filing cycle | Calendar-year data, filed the next spring. `timedGuards` in the frontend's `prod-config.json`, e.g. 2024: "01/01/2025 - 03/03/2025 - 12/31/2027" (filing opens - timely deadline - resubmission closes) |
| Public LAR | A modified, privacy-reduced LAR: amounts midpoint-rounded to $10k, ages bucketed, some fields dropped, CFPB-derived fields added (`derived_*`, tract/MSA demographics). 99 columns 2018-2025 (`hmda-bulk-lar-files.md`) |
| Schema eras | **2018+** (99-column public LAR, header row, LEI filer id) is one schema. **2017** is the old schema (respondent id + agency, different columns): the snapshot `2017_public_lar_{txt,csv}.zip` has 45 fields and **no header row**; the three-year 2017 pipe zip has 47 columns **with** a header. **2007-2017** "historic" data is on a different host (`files.consumerfinance.gov/hmda-historic-loan-data/`, CSV inside zip) |
| Years published (prod-config, 2026-11-09) | snapshot and dynamic 2017-2025; one-year 2017-2024 in the config, but 2017 and 2018 one-year files do not exist (FAQ, and 2018 is 404); three-year 2017-2022 |
| Licence / terms | **Not verified.** No licence or terms-of-use statement was found on the data-publication, FAQ or CFPB HMDA pages checked; the data.gov catalog entry "HMDA Public Data (Starting in 2017)" lists the licence as not specified. As a US federal government publication it is presumably public domain (17 U.S.C. 105), but no page says so; check before redistributing |

## The products (every one a separate national zip per year)

| Product | When it is captured (static FAQ) | Changes after publication? | URL family |
|---|---|---|---|
| **Snapshot** | "Typically one month after March 1" (the timely filing deadline). Freeze dates (`snapshot-dataset.jsx`): 2017 Apr 18 2018; 2018 Aug 7 2019; 2019 Apr 27 2020; 2020 May 3 2021; 2021 Apr 30 2022; 2022 May 1 2023; 2023 May 1 2024; 2024 May 19 2025; 2025 June 2 2026 | Only if regenerated, in which case "the published date ... will be updated" | `static-data/snapshot/` |
| **One Year** | "At least 12 months after" the deadline, includes resubmissions and late filings. None for 2017 or 2018; 2019 holds more than 12 months of updates | No | `static-data/one-year/` |
| **Three Year** | "At least 34 months after"; "the final dataset published for any given collection year" | No | `static-data/three-year/` |
| **Dynamic** | Rebuilt continuously: "updated on Mondays with HMDA submissions received through the previous Sunday night" (frontend `DynamicDataset.jsx`) | Yes, while the year is inside its resubmission window | `dynamic-data/` |
| Modified LAR (MLAR) | Per-institution modified LAR (`{id}.txt` / `{id}_header.txt`), plus a combined national file `modified-lar/combined-mlar/{Y}/{Y}_combined_mlar[_header].zip` (2024: 390,450,741 B) | Yes: the 2024 combined zips have Last-Modified Sun, 08 Nov 2026 17:00-17:06 GMT | out of scope |
| Aggregate / disclosure reports | Precomputed report CSVs per MSA / institution | n/a | out of scope (not loan-level) |
| Data Browser API | `https://ffiec.cfpb.gov/v2/data-browser-api/view/` (no auth): counts and `sum(loan_amount)` with at most 2 filters, or a filtered loan-level CSV via 301 to an **uncompressed** file (`nationwide/csv?years=2024` -> `files.ffiec.cfpb.gov/data-browser/datasets/2024/filtered-queries/one-year/<md5>.csv`, 4,636,615,274 B `text/csv; charset=UTF-8`; HEAD on the API is 405, use GET without following). Its CSV header uses hyphens (`derived_msa-md`, `open-end_line_of_credit`) | Uses the latest static dataset per year (2024: one-year; its action_taken counts sum to 12,259,199 = the one-year TS `sum(lar_count)`) | **never use for bulk**: ~7x the bytes of the zip; multi-year is inconsistent (`years=2023,2024` 301s to the 2023 file only; `years=2024,2023` streams a 200 `text/plain` body, contents not checked) |

What the three static products and dynamic have in common for 2018+: the same 99 LAR columns (one exception: the
2018 snapshot names column 23 `loan_to_value_ratio`), pipe and CSV variants (dynamic is pipe only), and the same TS
layout. (Three-year 2017 is the 47-column old schema.) They
differ in row counts (late filings and resubmissions): TS 2018 has 5,684 lines in the snapshot vs 5,736 in dynamic;
2025 has 4,783 vs 4,796. **Pulling every product would multiply the download about 4x for near-identical rows**, so
the extraction plan takes only snapshot and dynamic (a bare `fetch` pulls both; `--product` picks one).

### Observed update behaviour (Last-Modified, 2026-11-09)

| Files | Last-Modified | Reading |
|---|---|---|
| Snapshot 2018-2024, every kind | Fri, 21 Nov 2025 18:27:40-18:27:51 GMT (11 s apart) | A bulk re-upload; the zip members keep their original timestamps (e.g. 2024 member 2025-08-11, 2022 member 2023-05-10). Last-Modified is upload time, not publication time |
| Snapshot 2025 | Tue, 23 Jun 2026 13:29:40 GMT | Matches prod-config's announcement: 2025 national loan-level datasets released June 23, 2026 |
| Dynamic 2018-2021 | Wed, 29 Oct 2025 19:40-19:41 GMT | Frozen (outside the resubmission window) |
| Dynamic 2022 | Thu, 30 Apr 2026 15:59:58 GMT | Frozen since spring |
| Dynamic 2023 / 2024 / 2025 | Sun, 08 Nov 2026 10:00:25 / 11:00:26 / 12:00:30 GMT | Rebuilt weekly, one hour apart (inner member times 05:00 / 06:00 / 07:00 local); the cadence is the page's claim, only one week was observed |
| One-year 2019-2023 / 2024 | Wed, 15 Oct 2025 / Tue, 23 Jun 2026 | |
| Three-year 2017-2021 / 2022 | Wed, 15 Oct 2025 / Tue, 23 Jun 2026 | |
| Snapshot 2017 (txt, csv, TS, ARID crosswalk) | Mon, 24 Nov 2025 18:40:26 GMT | Another bulk re-upload; members dated 2018-04-30 |
| Historic 2007/2016/2017 (consumerfinance.gov) | 17 Mar 2026 | Not probed further |

So a scraper must decide "changed" from Last-Modified (and Content-Length), never from an assumed calendar, and a
Last-Modified change does not prove the rows changed (the November 2025 re-upload).

## Companion files

| File | What | Notes |
|---|---|---|
| **TS** (`*_ts*.zip`) | One row per filer: `activity_year, calendar_quarter, lei, tax_id, agency_code, respondent_name, respondent_state, respondent_city, respondent_zip_code, lar_count` | 175-230 KB zipped; agency_code 1 OCC, 2 FRB, 3 FDIC, 5 NCUA, 7 HUD, 9 CFPB; `calendar_quarter` is 4 in every 2018-2025 snapshot and dynamic TS **except 2022**, which also holds `1`, `3`, `12`, `1231`, `2022` (16 rows in the snapshot) |
| **Panel** (`*_panel*.zip`) | Filer attributes: RSSD ids, assets, parent and top holder | **Discontinued after 2023** (2024, 2025 are 404; site: "The Reporter Panel is no longer being produced", pointing to the Philadelphia Fed's HMDA Lender File). 16 columns 2018-2019, 15 from 2020 (`arid_2017` dropped) |
| **MSA/MD** (`*_msamd*.zip`) | `msa_md, msa_md_name, state` (2018: only `msa_md, msa_md_name`) | 5-10 KB; 2023: 413 rows + header; includes `99999\|""\|""` |
| 2017 ARID-to-LEI crosswalk | `static-data/snapshot/2017/arid2017tolei/arid2017_to_lei_xref_{csv,psv}.zip` | Only needed to bridge 2017 to 2018+ |

## Sentinels you will meet (detail in `hmda-bulk-lar-files.md`)

`NA` (not applicable), `Exempt` (partially exempt filer, free-value columns), `1111` (Exempt, coded columns), `8888`
/ `9999` (age not applicable / no co-applicant), `99999` and `0` in `derived_msa_md`, `-1` in
`tract_median_age_of_housing_units`, empty string (unused multi-slot fields, and a distinct third state in
`discount_points` / `lender_credits`), plus range-valued text (`20%-<30%`, `5-24`, `>74`). The docs list codes with
` - ` labels, but the files hold only the code.

## Open questions (not answered by the probes)

- Exact dynamic cadence: the page says weekly (Mondays), one rebuild was observed.
- Whether TS `lar_count` summed over filers equals the LAR row count of the same product and year for every year
  (a free completeness check). It does for the one whole LAR file read so far: the 2025 snapshot, 13,543,606 rows
  (`hmda-extraction-plan.md` §8). Also the 2024 one-year TS sums to 12,259,199, exactly the Data Browser's 2024 count
  over all `action_taken` values. The other years are unchecked.
- Licence wording (see table above).
