# FIXME

Open issues found while verifying and tightening the docs. Each was re-checked on 2026-12-04 against the published
lake (`duckdata`, mallard.fish), the source listings (`dd-scrape ... discover`, read-only) and the files named. Doc
nits already fixed are not listed. Delete an item when it is resolved.

## Cross-cutting

### 1. Nothing schedules a fetch

- Where: every `dd-scrape` fetch; the published lake.
- Problem: the lake was refreshed and republished on 2026-12-04 (SAE to 2026-10, QCEW to 2026 Q2, HMDA dynamic
  2023-2025 to the 2026-11-29 rebuild), but only by hand. CES missed that day's Employment Situation (fetched at
  01:31 UTC, before the release). BLS and the CFPB overwrite files in place, so an upload that is never fetched
  cannot be recovered. The five dataset chains run in parallel, as `README.md` advises, hit "database is locked" on
  the SQLite catalog.
- Resolution: schedule the HEAD-based fetches (they download only when `Last-Modified` changes) after each release,
  or daily, followed by build and publish, serially or with a busy-timeout on the catalog.

### 7. `docs/sourcing/bls/README.md` is missing two producer-wide facts and misstates one

- Where: "Access rules common to every dataset" and the Format bullet (line 46) of "`time.series` flat-file
  conventions".
- Problem: the Format bullet says files are "served uncompressed", but the OEWS, CES and SAE sourcing files record
  gzip transfer encoding when the client accepts it (`sm.data.1.AllData` transfers as 47,121,660 bytes). The
  public-domain / citation-requested reuse terms apply to every BLS dataset but appear only in the OEWS, SAE and CES
  sourcing files (OEWS line 12, SAE line 145, CES line 160).
- Resolution: reword the bullet to "stored uncompressed; gzip-encoded in transit when the client accepts it", add a
  "Reuse terms" row, then delete the duplicates from the three sourcing files.

## OEWS

### 15. The `99999` employment placeholder is kept as a number

- Where: `packages/dd_clean/src/dd_clean/bls/_oews.py`; `data.bls.oews.national_ownership` (26 rows, 2011),
  `national_industry` (1 row, 2012), `national_occupation` (4 rows, 2013).
- Problem: the build nulls the `mean_prse = -100` placeholder but keeps `employment = 99999`, so an unfiltered sum
  is wrong (the docs give 2013 detailed occupations summing 100,089 above All Occupations). The warnings are in
  `docs/knowledge-base/bls/oews/clean_tables.md` (the Decode rules bullet, about line 118, and the Using the tables
  bullet, about line 219), `docs/knowledge-base/bls/README.md` line 136,
  `docs/knowledge-base/bls/oews/methodology_and_comparability.md` line 29 and
  `docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md` lines 30-31 (`employment` and `employment_rse_pct`
  rows). They are also in `incubator/V10__data_bls_oews_by_question.sql` line 17 and in
  `packages/dd_clean/tests/test_clean_oews.py` lines 212-216.
- Resolution: null it in the build, then cut the warnings to one line and change the V10 comment and the test to
  match.

### 17. Dictionary lists five `occupation_group` values for tables that hold three

- Where: `docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md`, shared columns, `occupation_group` row
  (line 29).
- Problem: `state` and `metro` hold only `total`, `major` and `detailed` (verified; the verify stage found the same
  for `metro_division` and `nonmetro`). `minor` and `broad` exist only on the three national tables, so
  `where occupation_group = 'broad'` on an area table returns nothing.
- Resolution: add "`minor` and `broad` on the national tables only" to the Presence cell.

### 18. D16 NAICS count is 500, not 499

- Where: `docs/knowledge-base/bls/oews/methodology_and_comparability.md`, `## methodology_code` table (line 73),
  `D16` row.
- Problem: on `duckdata.raw.bls.oews.oesm16all`, `count(distinct (naics, own_code))` is 500; 499 results only from
  `naics || own_code`, which drops the `999000` rows whose `own_code` is null (1,154 rows). The apparent change
  from 500 in 2015 is an artifact.
- Resolution: write 500, or note the null `own_code` of `999000` that year.

### 19. "One consistent panel" overstates comparability within a `methodology_code`

- Where: `docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md` line 26 (`methodology_code` row),
  `docs/dev/clean-table-patterns.md` line 47, header comment of `incubator/V10__data_bls_oews_by_question.sql`
  lines 27-28, `packages/dd_clean/README.md` lines 32-33 ("one code is one consistent panel").
- Problem: the same docs say each May estimate pools six semiannual panels and adjacent years share four, and that
  BLS discourages time-series use. The phrase reads as a licence for year-on-year analysis.
- Resolution: reword to "rows of one code share estimator, wage ceiling and SOC/NAICS vintage; adjacent years
  still share four of six panels, so changes are smoothed".

### 20. Two non-New-England metros also miss the QCEW join; other match rates were carried over unmeasured

- Where: `oews/identifiers_and_crosswalks.md`, Areas; `data.bls.oews.metro` against `data.bls.qcew.msa_annual`.
- Problem: in 2023, 373 of 396 metro codes join. The docs name only the 21 NECTAs; the other two are `21420` Enid,
  OK and `46300` Twin Falls, ID (anti-join on the published lake). The `national_industry` rates by NAICS level,
  the May 2011 misses and the "22 matched codes cover other counties" claim were moved between files without being
  re-run.
- Resolution: name the two codes and the reason: Enid misses from 2017 and Twin Falls from 2019, and both are in
  `qcew.microsa_annual` as `C2142`/`C4630` through 2023. Re-run the carried-over joins once against the clean QCEW
  tables.

## QCEW

### 21. Dated figures cite a URL that always serves the current release

- Where: `qcew/clean_tables.md`
  [Reference figures a correct build reproduces](docs/knowledge-base/bls/qcew/clean_tables.md#reference-figures-a-correct-build-reproduces)
  row 1 (line 211), `qcew/methodology_and_comparability.md` line 176.
- Problem: `https://www.bls.gov/news.release/cewqtr.nr0.htm` is cited as the "Q1 2026 release" for 154.8 million
  and $1,654, but the page always serves the current release: it now serves the 2026-12-02 Q2 2026 release
  (157.3 million, $1,500), so the citation no longer shows those figures. The verify stage also found the API
  series cited as equal now return revised 2026 Q1 values.
- Resolution: cite the archived release (`www.bls.gov/news.release/archives/cewqtr_08282026.htm`, which exists and
  carries the Q1 2026 figures) and tie reference figures to finalized periods (2025) or to the revisions CSV.

## SAE

### 24. New Mexico correction note lists an adjusted series that does not exist

- Where: `docs/knowledge-base/bls/sae/methodology_and_comparability.md` line 148 (2026-04-22 row).
- Problem: it lists `90931611` among codes corrected "(S and U)". In raw, footnote `C` is on
  `SMU35000009093161101` only (4 rows); there is no `SMS` series for that code.
- Resolution: "`00000000`, `07000000`, `90000000`, `90930000` (S and U) and `90931611` (U only)".

## HMDA

### 27. No clean layer

- Where: `incubator/` (only `V6__raw_ffiec_hmda.sql`); `raw.ffiec.hmda.lar` and `.ts`; no
  `docs/knowledge-base/ffiec/hmda/clean_tables.md` or clean data dictionary.
- Problem: the only dataset without `data` tables. Every column but `activity_year` and `lar_count` is text with
  in-band tokens (`NA`, `Exempt`, `1111`, `8888`, `9999`, `99999`, empty), number formats vary by file, and both
  captures of each year sit in one table: an unfiltered count is 2x (16 partitions per table, 8 snapshot and 8
  dynamic). Every query needs a `filename` filter and `try_cast`.
- Resolution: build `data.ffiec.hmda`: a typed LAR with tokens nulled per column plus an exemption flag, one
  capture per table or an explicit capture column, upper-cased `lei`, and a typed TS. Until then the producer
  READMEs document the raw tables (already done: `docs/knowledge-base/ffiec/README.md` lines 11 and 26,
  `docs/knowledge-base/ffiec/hmda/README.md` lines 19 and 25).

### 28. TS `lei` case differs from the LAR, so the documented join drops rows

- Where: `raw.ffiec.hmda.ts` (`hmda.snapshot_2018_ts`, `hmda.snapshot_2020_ts`); join recipe in
  `docs/knowledge-base/ffiec/hmda/relationships_and_crosswalks.md` (section "LAR to TS"),
  `docs/knowledge-base/ffiec/hmda/README.md` (line 26),
  `docs/knowledge-base/ffiec/hmda/hmda_ts_data_dictionary.md` (`lei` row, line 7).
- Problem: joining the 2018 snapshot on exact `lei` leaves 84 LAR filers (106,554 rows) unmatched; on
  `upper(lei)` none are. The verify stage found 25 filers (25,735 rows) in the 2020 snapshot. No HMDA doc mentions
  case.
- Resolution: document the join as `upper(t.lei) = upper(l.lei)`; upper-case in the clean layer (item 27).

### 29. LAR and TS counts differ in three partitions; the cause is known but the docs say "not checked"

- Where: `docs/knowledge-base/ffiec/hmda/hmda_ts_data_dictionary.md` line 14 (`lar_count` row);
  `docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md` line 92, quirk "TS vs LAR row count";
  `docs/knowledge-base/ffiec/hmda/hmda_lar_data_dictionary.md` line 8 ("20 characters on every row in the lake" is
  wrong for the empty-string `lei` rows).
- Problem: 2018 snapshot: 5 TS filers (`lar_count` sum 549) have no LAR rows (the verify stage attributes the other
  13 of the 562 to 18 filers whose counts differ). 2018 dynamic: the empty-string `lei` (`''`, 1,961 rows in
  `dynamic_2018_lar`) has no TS row, and 1,961 - 549 = the 1,412 excess. 2019 dynamic: the empty-string `lei`
  (21 rows in `dynamic_2019_lar`) has no TS row, the whole excess. So it is source-side. Nothing in the code
  reports it.
- Resolution: record the cause in the `lar_count` row and drop "cause not checked"; add a non-fatal LAR-count
  against `sum(lar_count)` check per file.
