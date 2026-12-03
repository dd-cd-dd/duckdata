# FIXME

Open issues found while verifying and tightening the docs. Each was re-checked on 2026-12-03 against the published
lake (`duckdata`, mallard.fish), the source listings (`dd-scrape ... discover`, read-only) and the files named. Doc
nits already fixed are not listed. Delete an item when it is resolved.

## Cross-cutting

### 1. The published lake is behind the source for SAE, QCEW and HMDA dynamic; nothing schedules a fetch

- Where: `duckdata.{raw,data}.bls.sae.*`, `duckdata.{raw,data}.bls.qcew.*`, `duckdata.raw.ffiec.hmda.{lar,ts}`.
- Problem: the lake's `dd_as_at_date` against the source's `Last-Modified` today:

  | Dataset | Lake | Source | Effect |
  |---|---|---|---|
  | SAE | 2026-10-20, data to 2026-09 | `sm.data.1.AllData` 2026-11-20 | October 2026 missing, while `ces.monthly` reaches 2026-10 |
  | QCEW | 2026-08-21, latest quarter 2026 Q1 | `2026_qtrly_singlefile.zip` 2026-11-18 | 2026 Q2 and the first revision of 2026 Q1 missing |
  | HMDA dynamic 2023-2025 | 2026-11-08 | 2026-11-29 | three weekly rebuilds behind; earlier weekly states are not kept at source |

  CES is current (2026-11-10 on both sides); its next upload is the Employment Situation of 2026-12-04. BLS and the
  CFPB overwrite files in place, so an upload that is never fetched cannot be recovered.
- Resolution: fetch, build and republish the three now. Then schedule the HEAD-based fetches (they download only when
  `Last-Modified` changes) after each release, or daily, followed by build and publish.

### 2. Docs hard-code counts from one upload and nothing detects when they go stale

- Where: `docs/knowledge-base/bls/{ces,sae,qcew}/*.md` (row counts, `P` counts, latest-period coverage, reference
  figures), `packages/dd_clean/README.md` (CES figures "from the 2026-11-10 upload", SAE from 2026-10-20).
- Problem: every figure matches the lake today only because the lake has not moved. Each fetch and build replaces
  the tables whole, so item 1's refresh invalidates most of them with no doc change and no warning.
- Resolution: keep one "reference vintage" block per dataset (the reference-figures section of `clean_tables.md`)
  and a read-only script that re-runs its queries and diffs them against the doc after each build; drop
  vintage-bound counts from prose, dictionary cells and `packages/dd_clean/README.md` (link instead).

### 3. `lake.` in the dataset docs, `duckdata.` on the published lake

- Where: every `docs/knowledge-base/<producer>/<dataset>/*.md` and sourcing file; `incubator/*.sql` comments.
- Problem: SQL copied from the dataset docs fails with a catalog error after the documented attach
  (`... as duckdata`). The mapping is stated in the OEWS, SAE and HMDA READMEs but not in the CES or QCEW docs
  (`grep duckdata` finds nothing there). `docs/CLAUDE.md` now records the convention (producer README uses
  `duckdata.`, dataset docs use the local `lake.`).
- Resolution: state the mapping once in each producer README and remove the per-dataset notes; or attach the
  published catalog `as lake` in the documented statement so one prefix works everywhere.

### 4. `information_schema` on the published lake drops the layer

- Where: `duckdata` catalog, `information_schema.columns` / `.tables`.
- Problem: `table_schema` is reported as `oews`, `ces`, `sae` for both layers, so `raw.bls.oews.series` and
  `data.bls.oews.series` appear as one table (36 columns under `oews.series`; 14 under `ces.series`, 16 under
  `sae.series`).
- Resolution: tell readers in the producer READMEs to use `describe duckdata.<layer>.<source>.<dataset>.<table>`;
  check whether DuckLake exposes the full schema path elsewhere.

### 5. Fetching a `timestamptz` to Python fails: `pytz` is not installed

- Where: the repo's uv environment; `duckdata.open_lake("read")`.
- Problem: `con.sql("select max(dd_as_at_date) from lake.data.bls.ces.monthly").fetchall()` raises
  `Invalid Input Error: Required module 'pytz' failed to import`. `pytz` is in no `pyproject.toml` or `uv.lock`.
  Every table has two `timestamptz` lineage columns.
- Resolution: add `pytz` to the workspace dependencies, or document reading lineage through polars/arrow or a
  `::varchar` cast.

### 6. Code and dev docs cite doc sections by number, and two are already wrong

- Where: `packages/dd_clean/src/dd_clean/bls/_qcew.py` lines 10-11 ("measured_file_facts.md section 7", now
  "4. All years, 1990-2026"); `docs/dev/clean-table-patterns.md` line 47 (QCEW delineation query "clean_tables.md
  section 7", now in `qcew/methodology_and_comparability.md#metro-delineations`). Still correct but fragile:
  `_oews_series.py` line 8, `_qcew.py` line 224, `packages/dd_clean/README.md` lines 125, 148, 273.
- Resolution: fix the two and cite anchors or file names, not section numbers. (A relative-link and anchor check over
  `docs/**/*.md` and `packages/*/README.md` found 0 broken links on 2026-12-03; the producer READMEs' links into the
  dictionaries still need that check once their sections are filled.)

### 7. `docs/sourcing/bls/README.md` is missing two producer-wide facts and misstates one

- Where: "Access rules common to every dataset" and the Format bullet of "`time.series` flat-file conventions".
- Problem: the Format bullet says files are "served uncompressed", but the OEWS and SAE sourcing files record gzip
  transfer encoding when the client accepts it (`sm.data.1.AllData` transfers as 47,121,660 bytes). The
  public-domain / citation-requested reuse terms apply to every BLS dataset but appear only in the OEWS and SAE
  sourcing files.
- Resolution: reword the bullet to "stored uncompressed; gzip-encoded in transit when the client accepts it", add a
  "Reuse terms" row, then delete the duplicates from the two sourcing files.

### 8. `docs/CLAUDE.md` does not settle three dictionary conventions

- Where: `qcew_data_dictionary.md` (90 near-identical `lq_*`/`oty_*` rows), `hmda_lar_data_dictionary.md` (23
  repeat-slot rows: `ethnicity_2-5`, `race_2-5`, `aus_2-5`, `denial_reason_2-4`), `ces_clean_data_dictionary.md` (27
  annual measure rows), `ces_data_dictionary.md` (lineage rows consolidated into one section).
- Problem: "one row per field" blocked the proposed merges in three files, while the CES raw dictionary merged its
  lineage rows anyway. It is also undecided whether details files carry their own references table.
- Resolution: decide whether a pattern row naming every column in backticks counts as one row per field and whether
  lineage columns may be documented once per dictionary; write it into `docs/CLAUDE.md` and apply it uniformly.

### 9. Rejected patterns recorded only in dataset docs

- Where: `docs/dev/clean-table-patterns.md`.
- Problem: no row for a `latest` view, parent columns such as `sector_code` on QCEW, `metro_code` on MicroSA
  tables, reading the quarterly 12-month sum into the annual build (all in `qcew/clean_tables.md` section 4), or
  the OEWS whole-number guard on `employment` (dropped from the docs).
- Resolution: add a row for each that should not be retried on another dataset.

## CES

### 10. No vintage history: first-print and revision questions cannot be answered

- Where: `raw.bls.ces.*`, `data.bls.ces.*` (replaced whole); `docs/dev/clean-table-patterns.md` row "Keeping every
  vintage" (Not done).
- Problem: BLS keeps no earlier values in the flat files and the published lake is expired to its latest snapshot,
  so "how much was August revised?" has no answer in the lake.
- Resolution: decide explicitly. Either keep raw vintages (a table partitioned by `dd_as_at_date`, with item 1's
  schedule), or source BLS's vintage product `cesvinall.zip` (listed under "Not collected" in the sourcing file).

### 11. The CES to OEWS join mixes ownership for education and hospitals

- Where: `data.bls.ces.{monthly,annual}.naics_code` joined to `data.bls.oews.national_industry`
  (`ces/clean_tables.md#joins`).
- Problem: CES industries with a `naics_code` are private; OEWS rows for sector 61, 611xxx and 622xxx are all-owner.
  May 2025: CES `65610000` Private educational services (4,085,900 unadjusted) joins OEWS sector `61` at 13,852,050.
  The key matches and neither table warns.
- Resolution: null `naics_code` for sector 61 and the 16 611xxx/622xxx codes and expose a separate key for the
  `national_ownership` join, or add an ownership-scope column; at minimum a `dd_clean` test pinning the documented
  309 matches.

### 12. The parent of an industry is not in the lake

- Where: `raw.bls.ces.industry` (no parent column); `ces/identifiers_and_crosswalks.md#display_level-and-sort_sequence`.
- Problem: the authoritative parent is the "Next Highest Published Level" column of BLS's CES Published Series
  page, which is not sourced. The clean tables carry only the level-2 parent; the docs report that children of 36
  of 280 parents do not sum to it.
- Resolution: source `cesseriespub` (HTML/XLSX) as a small raw table and derive `parent_industry_code`, or keep the
  documented restriction to `display_level = 2` sums.

### 13. Sourcing-file sizes and row counts are from the 2026-11-06 upload

- Where: `docs/sourcing/bls/CES_current_employment_statistics_national.md`, "Files fetched by default" and "The
  full directory".
- Problem: `ce.data.0.AllCESSeries` is given as 352,986,134 B and 8,403,729 rows; the lake and today's listing are
  on 2026-11-10 (352,998,862 B, 8,404,025 rows). The directory total reads 786,771,217 B; the listing gives
  786,809,401 B. File counts still hold (64 files, 55 `ce.data.*`).
- Resolution: refresh both tables from one `dd-scrape bls discover --db ce` and date them with the knowledge base's
  upload, or keep byte sizes only as orders of magnitude.

### 14. Claims still marked unverified

- Where: `ces/identifiers_and_crosswalks.md` line 24, `ces/methodology_and_comparability.md` lines 186 and 193, the
  sourcing file lines 90 and 196.
- Problem: no public statement found for the exclusion of Puerto Rico and the Virgin Islands from the national
  total, the level effect of the 2007 tips change, BLS's adoption timing of NAICS 2027, or whether a correction
  reaches the flat files on announcement or at the next publish. The 54 subset files have not been anti-joined
  against `AllCESSeries`.
- Resolution: the anti-join is one scratch fetch and one query. The rest need a BLS statement; leave them marked.

## OEWS

### 15. The `99999` employment placeholder is kept as a number

- Where: `packages/dd_clean/src/dd_clean/bls/_oews.py`; `data.bls.oews.national_ownership` (26 rows, 2011),
  `national_industry` (1 row, 2012), `national_occupation` (4 rows, 2013).
- Problem: the build nulls the `mean_prse = -100` placeholder but keeps `employment = 99999`, so an unfiltered sum
  is wrong (the docs give 2013 detailed occupations summing 100,089 above All Occupations). Four doc passages warn
  about it.
- Resolution: null it in the build, then cut the warnings to one line.

### 16. `dd_effective_date` is about six weeks earlier than the real release

- Where: `data.bls.oews.*.dd_effective_date` (`incubator/V10__data_bls_oews_by_question.sql`).
- Problem: May 2025 rows read `2026-04-01`, but BLS published them on 2026-05-15 (`dd_as_at_date`). An
  as-known-on filter treats the estimates as available before they existed. `dd_as_at_date` cannot substitute:
  every year's zip is re-posted at each release, so 2024 rows carry 2026-05-15 too.
- Resolution: populate it from the actual release date (raw `release` table or the BLS calendar), or state in the
  dictionary and the producer README that it is nominal and unusable for point-in-time work. The same nominal rule
  applies to every BLS dataset (`docs/sourcing/bls/README.md`).

### 17. Dictionary lists five `occupation_group` values for tables that hold three

- Where: `oews/oews_clean_data_dictionary.md`, shared columns, `occupation_group` row.
- Problem: `state` and `metro` hold only `total`, `major` and `detailed` (verified; the verify stage found the same
  for `metro_division` and `nonmetro`). `minor` and `broad` exist only on the three national tables, so
  `where occupation_group = 'broad'` on an area table returns nothing.
- Resolution: add "`minor` and `broad` on the national tables only" to the Presence cell.

### 18. D16 NAICS count is 500, not 499

- Where: `oews/methodology_and_comparability.md`, `methodology_code` table, `D16` row.
- Problem: on `raw.bls.oews.oesm16all`, `count(distinct (naics, own_code))` is 500; 499 results only from
  `naics || own_code`, which drops the `999000` rows whose `own_code` is null (1,154 rows). The apparent change
  from 500 in 2015 is an artifact.
- Resolution: write 500, or note the null `own_code` of `999000` that year.

### 19. "One consistent panel" overstates comparability within a `methodology_code`

- Where: `oews/oews_clean_data_dictionary.md` (`methodology_code` row), `docs/dev/clean-table-patterns.md` line 47,
  header comment of `incubator/V10__data_bls_oews_by_question.sql` line 28.
- Problem: the same docs say each May estimate pools six semiannual panels and adjacent years share four, and that
  BLS discourages time-series use. The phrase reads as a licence for year-on-year analysis.
- Resolution: reword to "rows of one code share estimator, wage ceiling and SOC/NAICS vintage; adjacent years
  still share four of six panels, so changes are smoothed".

### 20. Two non-New-England metros also miss the QCEW join; other match rates were carried over unmeasured

- Where: `oews/identifiers_and_crosswalks.md`, Areas; `data.bls.oews.metro` against `data.bls.qcew.msa_annual`.
- Problem: in 2023, 373 of 396 metro codes join. The docs name only the 21 NECTAs; the other two are `21420` Enid,
  OK and `46300` Twin Falls, ID (anti-join on the published lake). Years 2015-2022 were not anti-joined. The state
  rate (53 of 54), the `national_industry` rates by NAICS level, the May 2011 misses and the "22 matched codes
  cover other counties" claim were moved between files without being re-run.
- Resolution: name the two codes and the reason (probably a delineation mismatch; unverified), and re-run the
  carried-over joins once against the clean QCEW tables.

## QCEW

### 21. Dated figures cite a URL that always serves the current release

- Where: `qcew/clean_tables.md` section 8 row 1 (line 211), `qcew/methodology_and_comparability.md` line 176.
- Problem: `https://www.bls.gov/news.release/cewqtr.nr0.htm` is cited as the "Q1 2026 release" for 154.8 million
  and $1,654, but the page always serves the current release: the verify stage read 2026 Q2 there (the 2026 quarterly zip
  was restamped 2026-11-18), so the citation no longer shows those figures. It also found the API series cited as equal now return
  revised 2026 Q1 values.
- Resolution: cite the archived release (`www.bls.gov/news.release/archives/cewqtr_08282026.htm` form) and tie
  reference figures to finalized periods (2025) or to the revisions CSV.

### 22. Q&A 13 attribution about location quotients in 1990 and 2001 is unconfirmed

- Where: `qcew/qcew_data_dictionary.md`, `lq_qtrly_estabs` row.
- Problem: the row says BLS's Q&A 13 states the 1990 and 2001 files carry no LQs, while the files have them (only
  the OTY columns are empty). The BLS page was not re-read, so either the attribution or BLS is wrong.
- Resolution: re-read Q&A 13. If it speaks only of OTY, drop the LQ remark.

### 23. Small inconsistencies left in place

- Where: `qcew/README.md` line 41; `packages/dd_scrape/src/dd_scrape/bls/_qcew.py` lines 93 and 99.
- Problem: the README says establishment counts fall "1-2%" on revision; the verify stage read -2.3%, -1.7%, -1.6%
  and -1.1% for 2025 Q1-Q4 from the revisions CSV. The schema docstrings say 43 and 39 columns; the lake tables
  have 46 and 42 with the three `dd_*` columns.
- Resolution: write "about 1-2.5%"; say "before the three `dd_*` lineage columns" in the docstrings.

## SAE

### 24. New Mexico correction note lists an adjusted series that does not exist

- Where: `sae/methodology_and_comparability.md` line 148 (2026-04-22 row).
- Problem: it lists `90931611` among codes corrected "(S and U)". In raw, footnote `C` is on
  `SMU35000009093161101` only (4 rows); there is no `SMS` series for that code.
- Resolution: "`00000000`, `07000000`, `90000000`, `90930000` (S and U) and `90931611` (U only)".

### 25. No queryable metropolitan division to MSA map

- Where: `data.bls.sae.metro_division_*`; `sae/identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa`.
- Problem: the 37-row map exists only as a markdown table, so divisions cannot be rolled up or joined to
  `metro_*` in SQL. Recorded as deliberate (no BLS file gives it).
- Resolution: accept, or ship the 37 rows as a small reference table sourced from the OMB delineation file.

### 26. Two sourcing claims still unverified

- Where: `docs/sourcing/bls/SAE_state_and_metro_area_employment_hours_and_earnings.md` lines 79 and 173.
- Problem: that `sm.data.1.AllData` contains every row of the 85 other `sm.data.*` files rests on byte arithmetic
  and a partial comparison. Whether an erratum reaches the files on announcement or at the next monthly publish is
  unknown, so a mid-month correction could be missed.
- Resolution: fetch the 61 state files once into a scratch database and anti-join them. A daily HEAD-based fetch
  (item 1) answers the second: the first off-cycle restamp shows it.

## HMDA

### 27. No clean layer

- Where: `incubator/` (only `V6__raw_ffiec_hmda.sql`); `raw.ffiec.hmda.lar` and `.ts`; no
  `docs/knowledge-base/ffiec/hmda/clean_tables.md` or clean data dictionary.
- Problem: the only dataset without `data` tables. Every column but `activity_year` and `lar_count` is text with
  in-band tokens (`NA`, `Exempt`, `1111`, `8888`, `9999`, `99999`, empty), number formats vary by file, and both
  captures of each year sit in one table: an unfiltered count is 2x (16 partitions per table, 8 snapshot and 8
  dynamic). Every query needs a `filename` filter and `try_cast`.
- Resolution: build `data.ffiec.hmda`: a typed LAR with tokens nulled per column plus an exemption flag, one
  capture per table or an explicit capture column, upper-cased `lei`, and a typed TS. Until then the producer README
  documents the raw tables.

### 28. TS `lei` case differs from the LAR, so the documented join drops rows

- Where: `raw.ffiec.hmda.ts` (`hmda.snapshot_2018_ts`, `hmda.snapshot_2020_ts`); join recipe in
  `hmda/relationships_and_crosswalks.md`, `hmda/README.md`, `hmda_ts_data_dictionary.md` (`lei`).
- Problem: joining the 2018 snapshot on exact `lei` leaves 84 LAR filers (106,554 rows) unmatched; on
  `upper(lei)` none are. The verify stage found 25 filers (25,735 rows) in the 2020 snapshot. No HMDA doc mentions
  case.
- Resolution: document the join as `upper(t.lei) = upper(l.lei)`; upper-case in the clean layer (item 27).

### 29. LAR and TS counts differ in three partitions; the cause is known but the docs say "not checked"

- Where: `hmda_ts_data_dictionary.md` (`lar_count` row); the HMDA sourcing file, quirk "TS vs LAR row count".
- Problem: measured with a case-insensitive join. 2018 snapshot: 5 TS filers (`lar_count` sum 549) have no LAR rows
  (the verify stage attributes the other 13 of the 562 to 18 filers whose counts differ). 2018 dynamic: one LAR
  `lei` with 1,961 rows has no TS row, and 1,961 - 549 = the 1,412 excess. 2019 dynamic: one LAR `lei` with 21 rows
  has no TS row, the whole excess. So it is source-side. Nothing in the code reports it.
- Resolution: record the cause in the `lar_count` row and drop "cause not checked"; add a non-fatal LAR-count
  against `sum(lar_count)` check per file.

### 30. Statements still marked unverified

- Where: `hmda/geography_and_comparability.md` (8 marks), `derived_fields.md`,
  `public_file_modifications_and_sentinels.md`.
- Problem: not resolvable from the lake: the OMB delineation used for 2018 and 2019-2020 data, the 2025 tract ACS
  vintage, the FFIEC tract income cut-offs (`www.ffiec.gov` returns 403 to automated requests), the meaning of
  empty `discount_points` / `lender_credits`, whether age exactly 62 is "Yes", the first data year affected by the
  2022 threshold vacatur, and whether the 2025-11-21 snapshot re-upload changed any rows.
- Resolution: check the FFIEC census pages and the hmda-platform source by hand. For re-uploads, have a fetch
  compare a per-partition row hash before and after a `Last-Modified` change.
