# CES clean prototype (stage 2 of the `lake.bls.data` CES build)

What a throwaway narwhals pipeline over `lake.bls.raw.ce_*` showed about the shape of the clean CES tables. Input
facts and traps are in [ces-clean-notes.md](ces-clean-notes.md); semantics in the
[CES knowledge base](../knowledge-base/bls/ces/README.md). Nothing here is a final schema: column names, the measure
set and the write strategy are for the schema stage to settle. Every number below was measured on the lake copy
holding the files stamped 2026-11-06 13:30 GMT (8,403,729 data rows).

## What the prototype does

The script, `prototypes/ces_clean_prototype.py`, was deleted once `dd_clean/bls/_ces.py` held the build (it is in the
git history). It took an output directory and any of six shapes: `monthly annual core paired long special`.

Lazy end to end, in the style of `dd_clean.bls._oews`: `scan` (schema-verified) -> narwhals expressions -> one DuckDB
query per shape, staged into a temp table and copied to `OUT_DIR/ces_<shape>.parquet`. It never writes to the lake.

1. **`observations`**: `ce.data.0.AllCESSeries` with the `series_id` cut into columns: `seasonally_adjusted`
   (`series_id[2] == "S"`), `industry_code` (8 chars from 3), `data_type_code` (2 chars from 11). `ce.series` is not
   joined: stage 1 checked the id equals the catalogue columns on all 22,049 series.
2. **`month_of`**: drops `M13`, turns `period` into `date` (first of the month; `concat_str` + `str.to_date`).
3. **`pivot`**: `group_by(key)` with one `when(data_type == code).then(value).max()` per measure (the OEWS pattern),
   `preliminary` = any observation of the row carries footnote `P` (`str.contains`, so a comma list would still
   match), lineage = `max` of both `dd_*` columns. The three employment columns become whole jobs:
   `(value * 1000).round().cast(Int64)`.
4. **Labels**: left join `ce.industry` (name, `display_level` as `industry_level`, `naics_code` verbatim) and
   `ce.supersector` on the first two characters of the industry code.
5. Sort by the key.

Six shapes come out of the same three functions:

| Shape | Key | Rows | Columns | Staged in | Parquet (zstd) |
|---|---|---:|---:|---:|---:|
| `monthly` (27 measures) | `date`, `industry_code`, `seasonally_adjusted` | 808,868 | 38 | 0.7 s | 19.6 MB |
| `core` (17 measures, no aggregates or indexes) | same | 808,868 | 28 | 0.5 s | 13.0 MB |
| `annual` (`M13`, 27 measures) | `year`, `industry_code` | 33,152 | 36 | 0.2 s | 0.9 MB |
| `paired` (`U` and `_sa` columns) | `date`, `industry_code` | 405,671 | 65 | 0.9 s | 20.0 MB |
| `long` (one row per observation, labelled) | `date`, `industry_code`, `seasonally_adjusted`, `data_type_code` | 8,069,588 | 13 | 1.2 s | 27.7 MB |
| `special` (diffusion indexes, survey rates) | `date`, `data_type_code`, `industry_code`, `seasonally_adjusted` | 5,292 | 8 | 0.1 s | <0.1 MB |

Cost, `/usr/bin/time -v` on a 16-core, 31 GB machine, warm page cache:

| Run | Wall | User CPU | Peak RSS |
|---|---:|---:|---:|
| `monthly` + `annual` (the recommended pair) | 1.9 s | 8.6 s | 1.30 GB |
| all six shapes | 5.7 s | 41.4 s | 3.24 GB |

Not measured: the write into a DuckLake table, a cold cache, a memory- or thread-limited DuckDB. Those belong to the
validation stage.

## Sample output

`monthly` (17 of 38 columns; `lvl` = `industry_level`, `ss` = `supersector_code`, `sa` = `seasonally_adjusted`):

| date | industry_code | industry_name | lvl | ss | naics_code | sa | employment | production_employment | women_employment | avg_weekly_hours | avg_hourly_earnings | avg_weekly_earnings | real_avg_hourly_earnings | aggregate_weekly_hours_thousands | preliminary |
|---|---|---|--:|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|---|
| 1990-01-01 | 65621100 | Offices of physicians | 5 | 65 | 6211 | false | 1,215,200 | 1,019,700 | 976,400 | | | | | | false |
| 2025-10-01 | 05000000 | Total private | 1 | 05 | - | true | 135,018,000 | 109,849,000 | 65,469,000 | 34.2 | 36.85 | 1260.27 | | 4,617,616 | false |
| 2026-09-01 | 00000000 | Total nonfarm | 0 | 00 | - | true | 159,128,000 | | 79,702,000 | | | | | | true |
| 2026-09-01 | 30000000 | Manufacturing | 2 | 30 | - | false | 12,676,000 | 8,765,000 | 3,648,000 | 40.3 | 37.03 | 1492.31 | 10.99 | 510,843 | true |
| 2026-09-01 | 30000000 | Manufacturing | 2 | 30 | - | true | 12,662,000 | 8,754,000 | 3,636,000 | 40.5 | 37.06 | 1500.93 | 11.02 | 512,811 | true |
| 2026-10-01 | 42000000 | Retail trade | 3 | 42 | - | true | 15,501,300 | 13,403,000 | 7,475,100 | 30.2 | 26.55 | 801.81 | | 468,139 | true |

Blank = null. The rows show the four kinds of null at once: a measure not published for the industry (total nonfarm
has no hours or earnings), a measure that starts later (all-employee hours and earnings before 2006), the permanent
October 2025 real-earnings gap, and a measure not yet released (real earnings for the latest month).

`annual` (BLS's own `M13` averages, unadjusted):

| year | industry_code | industry_name | employment | women_employment | avg_weekly_hours | avg_hourly_earnings | avg_weekly_earnings | real_avg_weekly_earnings |
|--:|---|---|--:|--:|--:|--:|--:|--:|
| 2024 | 00000000 | Total nonfarm | 157,693,000 | 78,702,000 | | | | |
| 2025 | 00000000 | Total nonfarm | 158,457,000 | 79,151,000 | | | | |
| 2025 | 05000000 | Total private | 134,948,000 | 65,399,000 | 34.3 | 36.45 | 1248.86 | 387.63 |
| 2025 | 30000000 | Manufacturing | 12,633,000 | 3,630,000 | 40.1 | 35.44 | 1422.51 | 441.54 |

## What was checked on the output

| Check | Result |
|---|---|
| Key unique | Yes on all five shapes (rows = distinct keys) |
| Labels resolve | 0 rows with a null `industry_name`, `industry_level`, `supersector_name` or `naics_code` |
| Values reconcile | `monthly` holds 8,065,688 non-null measure values = the non-null monthly raw rows of the 27 data types. Raw monthly rows of those types: 8,069,588 (the `long` row count); the 3,900 difference is the null October 2025 real earnings |
| Rows left out of `monthly` | 10,280 monthly rows of 25 series: 5,292 in `special` (12 series), 4,988 quarterly averages and data type `26` (13 series) |
| One vintage | One `dd_src_modified_at` and one `dd_extracted_at` across `monthly`; data, series, industry and supersector tables all carry 2026-11-06 13:30 UTC |
| Jobs conversion exact | On all 808,868 employment rows `employment == round(value * 1000)` and `employment / 1000.0 == value`; every value is a multiple of 100 jobs |
| Months contiguous | 0 gaps between consecutive rows of any (industry, adjustment) across 807,176 steps. The two gaps stage 1 found are in the `C2`/`C3` rate series, which are not in `monthly` |
| Supersectors add up | `sum(employment)` over `industry_level = 2` equals total nonfarm in all 1,054 months, for `S` and for `U`, exactly in integer jobs |
| Table B-1 (Oct 2026) | All 7 industries x (`U` Oct 2025, Oct 2026; `S` Oct 2025, Aug-Oct 2026) in notes section 4 reproduce, e.g. total nonfarm `S` 159,293,000 and `U` 160,277,000 |
| Table B-1a | Specialty trade contractors `S` Oct 2026 5,281,000 = 2,332,400 + 2,948,600; logging 39,100; motor vehicles and parts 965,500 |
| Table B-3 | All 8 AHE/AWE pairs reproduce (total private `S` Oct 2026 38.00 / 1,307.20) |
| Benchmark article, March 2025 `U` | Total nonfarm 157,540,000 and the 15 level 0-2 rows match the notes |
| Annual regression values | 1939 30,645,000; 2000 132,011,000; 2019 150,905,000; 2020 142,186,000; 2024 157,693,000; 2025 158,457,000; total private AHE 2025 36.45; women 2025 79,151,000 |
| `preliminary` | 2,042 rows: all 1,692 rows of 2026-09 and all 350 of 2026-10; none earlier |
| Latest month | Every (industry, adjustment) ends 2026-09 (1,342) or 2026-10 (350). October 2026 has employment for 350 rows, hourly earnings for 76, real earnings for 0 |

## What I learned

1. **The transformation is small.** Parse three codes from `series_id`, drop `M13` and 14 data types, pivot, join two
   label tables. No deduplication, no sentinel handling, no cross-year reconciliation. The whole monthly table builds
   in under a second, so there is no performance argument for any shape.
2. **Dropping the special data types makes the monthly grid clean.** With `19`-`26`, `36`, `37`, `C1`-`C3`, `RR` out:
   every row has `employment` (0% null, both adjustments), every (industry, adjustment) is contiguous, and the only
   footnotes left on monthly rows are `P` and `A`. All the lapse oddities (`E`, `F`, `E,F`, `D`, the two absent rows,
   the series ending in August) live in the 12 special series.
3. **One `preliminary` flag per row is exact.** Of 808,868 rows, 2,042 have a `P` observation and in every one of them
   all observations carry `P` (0 mixed rows). Real earnings are absent, not unflagged, when not yet released.
4. **Employment as `Int64` jobs is lossless** and makes the supersector identity exact in integer arithmetic. The
   resolution is 100 jobs (1,000 on the 21 whole-thousand industries); the dictionary must say so, as the zeros look
   like precision.
5. **The row is sparse in a structured way.** Non-null measures per row: 1 on 229,698 rows (employment only), 2 on
   117,122 (plus women), 11-12 on 217,136, 21 on 179,088, 27 on 23,616. Null share by column (`U`; `S` is within 0.3
   points): `employment` 0%, `women_employment` 29.5%, the 10 production-employee columns 50.6-51.2%, the 9
   all-employee hours/earnings/aggregate columns 66.6-66.7%, the 6 overtime columns 94.2-95.7%.
6. **The aggregates and indexes are not recomputable from the other columns.** `aggregate_weekly_hours` differs from
   `employment x avg_weekly_hours` by up to 0.15% for all employees and 0.45% for production employees (inputs are
   rounded to 0.1 hour). Even `avg_weekly_earnings` is not `round(avg_weekly_hours x avg_hourly_earnings, 2)`: off
   by up to half a cent on 3,497 of 271,282 all-employee rows and 5,057 of 400,788 production rows. Dropping the 10
   derived columns loses information a user cannot get back exactly.
7. **`M13` cannot be derived from the monthly table**, which is the case for an `annual` table rather than leaving
   it out. Simple means of the 12 months against `M13` over 33,152 industry-years: employment within 500 jobs
   (rounding), weekly hours up to 2.73 hours off, weekly earnings up to $118.87 off.
8. **The series footnote `I` does not fit one column.** Among the 842 seasonally adjusted industries the flag is on
   all measures for 257, on none for 37 and on some but not others for 548. For employment alone it is clean by
   level: no industry at levels 0-4, 645 of 723 at levels 5-7. A row-level boolean would be wrong; a per-measure one
   is 27 columns.

## Shape options

| Option | Buys | Costs |
|---|---|---|
| **A. `monthly` wide, key (`date`, `industry_code`, `seasonally_adjusted`)** | One row is one BLS table cell group; filter `seasonally_adjusted` once and every column is comparable. Mirrors `oews_*` (pivot, nullable measures, same checks). Employment never null | 38 columns, two thirds null on most; `S`/`U` comparison needs a self-join |
| B. `core`: A without the 10 aggregate/index columns | 28 columns, 13.0 MB instead of 19.6 MB | Loses values that are not recomputable (finding 6). Saves nothing that matters at this size |
| C. `paired`: `U` and `_sa` columns side by side | Half the rows; adjustment comparison without a join | 54 measure columns; `preliminary` and lineage become ambiguous (which twin?); 2,472 rows have no `S` twin (8 residential/nonresidential industries) and 2 rows no `U` (`90919999`, 1975-01 and -02); every query must pick a suffix |
| D. `long`: one row per observation | No nulls except the 3,900 lapse rows; trivially extensible; could hold the special series too | 10x the rows; `value` mixes jobs-in-thousands, hours, dollars, 1982-84 dollars and two index bases in one column, so the units trap moves to every query; a pivot is needed for any ratio. It is the raw table with labels |
| E. `annual` beside A | The published annual averages, which A cannot reproduce (finding 7) | A second table and migration; 2025 real earnings are 11-month averages (footnote `B`, 1,950 values) and need either a flag or a dictionary note |
| F. `special` beside A | Keeps diffusion indexes and collection rates queryable | 12 series that are not measures of an industry, with all the lapse footnotes; long shape, a third table. They are a `series_id` filter away in `bls.raw` |

**Recommendation: A plus E.** `ces_monthly` wide with all 27 measures, `ces_annual` wide with the same measure
columns (so the two share one measure mapping and one pivot). Leave the quarterly averages, data type `26` and the
special series in `bls.raw`. Not C: the twins are not perfectly paired and the flag columns stop being exact. Not D:
it hands the user the units problem the clean layer exists to remove.

## Answers the prototype gives to the open questions in the notes

| # | Question | Prototype evidence |
|---|---|---|
| 1 | One table or several | A + E above |
| 2 | Which measures | All 27. The notes say 28 monthly per-industry types; the count is 27 (`01`-`04`, `06`-`13`, `15`-`17`, `30`-`35`, `56`-`58`, `81`-`83`) |
| 3 | Employment unit | Jobs as `Int64` is exact. The aggregate hours and payrolls stayed in thousands (`*_thousands`), still `Float64` although every value is integral; converting them too is a schema-stage call |
| 4 | Diffusion and rates | Left out; `special` shows what a table would look like |
| 5 | Parent | Not attempted. `industry_level` is carried; the supersector identity is the only roll-up verified on the output |
| 6 | `naics_code` | Carried verbatim: 703 plain codes, 37 `-`, 110 lists or partials (100 with a comma, 10 with `part`). Null instead of `-` would break the "only measures are null" check OEWS uses; undecided |
| 7 | Footnote `I` | Not one boolean (finding 8) |
| 8 | Preliminary flag | One per row, exact (finding 3) |
| 9 | Lapse flags | None needed in `monthly`. `annual` has footnote `B` on 2025 real earnings (4 measures, 1,950 values); the prototype does not carry it |
| 10 | Write strategy | Not exercised. The build is a full rebuild from one vintage in under a second, so full replace is cheap |
| 11 | Month representation | `date` (first of month) worked through `str.to_date` in the DuckDB backend at no measurable cost; `year` + `month` is the alternative |

## Surprises

- The measure count is 27, not 28 as the notes state.
- Among the top aggregates, total private (`05`) publishes production-employee and women columns, hours and
  earnings; total nonfarm (`00`) has employment and women only.
- `avg_weekly_overtime_hours` and its aggregate hold one legitimate zero; no measure is negative and no employment is
  zero.
- `avg_weekly_earnings` is computed by BLS from unrounded hours and earnings, so it is not the product of its
  neighbours (finding 6).
- Series footnote `I` varies by measure within an industry (finding 8).
- `S` has 2,470 fewer rows than `U` (403,199 against 405,669): 8 `U`-only industries, offset by 2 `S`-only months.
- October 2026 is in the table for 175 industries only, and with hourly earnings for 38; a cross-section at
  `max(date)` is a different population from the month before.
- Narwhals over DuckDB handled everything used here (`str.slice`, `concat_str`, `str.to_date`, `when/then` inside
  `agg`, `round`, casts) with no fallback to SQL.

## Open for the schema stage

- Column names (the prototype's are long: `production_aggregate_weekly_overtime_hours_thousands`), and whether the
  index base year belongs in the name.
- Units of the six aggregate columns (thousands as published, or whole hours and dollars).
- Whether `annual` carries a flag for the 2025 11-month real-earnings averages.
- `naics_code` handling and any roll-up flags (`industry_level = 2` is the only additive level).
- The checks to port from `oews_checks`: `unique_key` and `labels_found` transfer as they are; `values_reconcile`
  should count per year (or per month) as OEWS does and add a single-vintage assertion.
- Whether the write is delete-all + insert in one transaction, and what the incubator migration declares NOT NULL
  (everything but the measures held on this build, `employment` included).
