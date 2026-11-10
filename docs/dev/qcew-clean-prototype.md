# QCEW clean prototype (stage 2 of the `lake.bls.data` QCEW build)

What a first, deliberately unpolished transformation of the raw QCEW tables looks like, what it costs, and what it
taught us. Input to the schema decision (stage 3). The measurements behind the transformation rules are in
[qcew-clean-notes.md](qcew-clean-notes.md); semantics are in the
[knowledge base](../knowledge-base/bls/qcew/README.md).

The code is [`prototypes/qcew_clean_prototype.py`](../../prototypes/qcew_clean_prototype.py): throwaway, not linted
or type-checked, to be deleted once `dd_clean.bls._qcew` exists. Everything below was measured on 2026-11-10 on the
2024 and 2025 yearly files (both final vintages; 29.3M quarterly and 6.75M annual raw rows), 16 threads, 31 GB RAM.
Nothing was measured on 1990-2023 or 2026.

## 1. What the prototype does

`build` runs once per yearly file (`filename = 'qcew.<year>_{qtrly,annual}_singlefile'`, one partition of the raw
table), as one lazy narwhals pipeline over DuckDB relations (`dd_clean._lake.scan`), and never touches
`lake.bls.data`:

1. **Drop cells that do not exist.** Rows with `disclosure_code = '-'`. In the quarterly table also rows that are
   disclosed with no establishments and every measure 0 (the 2,060 rows of 2025 Q1 at MSA levels 43-48, trap 6 of
   the notes). Not in the annual table: see surprise 1.
2. **Null what BLS did not publish.** Every level measure except establishments becomes null unless
   `disclosure_code` is null. Establishments are kept on every row.
3. **Null the divisions by zero.** `avg_wkly_wage` is null when the three months sum to 0. In the annual table
   `annual_avg_wkly_wage` and `avg_annual_pay` are null when both `annual_avg_emplvl` and `avg_annual_pay` are 0
   (the annual file has no 12-month sum to test; see surprise 3).
4. **Derive two level columns from `agglvl_code`**: `area_type` (`national`, `state`, `county`, `msa`, `microsa`,
   `csa`, and `national_msa` / `national_csa` / `national_nonmsa` for `USMSA` / `USCMS` / `USNMS`) and
   `industry_level` (`total`, `domain`, `supersector`, `sector`, `naics3` .. `naics6`).
5. **Left-join three title tables** and trim them: ` -- Statewide`, ` MSA`, ` MicroSA`, ` CSA` off the area title;
   the code prefix (`10 `, `NAICS 445 `, `NAICS12 21111 `) off the industry title.
6. **`state_fips`**: the first two characters of `area_fips` on state and county rows, null elsewhere.
7. A redundant `suppressed` boolean (`disclosure_code = 'N'`), to test whether it carries information (it does
   not: section 4).
8. Rename the measures, keep the yearly file's `dd_extracted_at` / `dd_src_modified_at`, sort by the key.
9. With `--ratios`: also the 8 `lq_*` and 16 `oty_*` columns (7 and 14 annual), each block nulled by its own flag,
   the establishment columns exempt.

Each year is staged in a DuckDB temp table, counted against the raw table, and copied to
`<out>/<table>/<year>.parquet` (zstd). `explore` runs SQL over those files; the queries and their outputs are the
scratch files `e1`-`e3` of the stage.

Columns of the base output (23 quarterly, 21 annual):

| Quarterly `qcew_quarterly` | Annual `qcew_annual` | Type | Null |
|---|---|---|---|
| `year` | `year` | Int16 | never |
| `quarter` | | Int8 | never |
| `area_fips`, `area_name`, `area_type` | same | String | never |
| `state_fips` | same | String | unless state or county |
| `own_code`, `ownership_name` | same | String | never |
| `industry_code`, `industry_name`, `industry_level` | same | String | never |
| `agglvl_code` | same | String | never |
| `suppressed` | same | Boolean | never |
| `establishments` | `avg_establishments` | Int64 | never |
| `employment_month1`, `employment_month2`, `employment_month3` | `avg_employment` | Int64 | when suppressed |
| `total_wages`, `taxable_wages`, `contributions` | same | Int64 | when suppressed |
| `avg_weekly_wage` | `avg_weekly_wage`, `avg_annual_pay` | Int64 | when suppressed or no employment |
| `dd_extracted_at`, `dd_src_modified_at` | same | Datetime(us, UTC) | never |

## 2. Sample output

Quarterly, 2025 Q4 (names shortened; `est` = `establishments`, `m1`-`m3` = `employment_month1..3`):

| `area_fips` | `area_name` | `area_type` | `state_fips` | `own_code` | `industry_code` | `industry_name` | `industry_level` | `agglvl_code` | `suppressed` | est | m1 | m2 | m3 | `total_wages` | `taxable_wages` | `contributions` | `avg_weekly_wage` |
|---|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `US000` | U.S. TOTAL | national | | 0 | 10 | Total, all industries | total | 10 | false | 12,289,703 | 156,979,833 | 157,114,057 | 156,855,311 | 3,202,364,987,825 | 241,497,153,206 | 3,876,714,388 | 1,569 |
| `US000` | U.S. TOTAL | national | | 2 | 236 | Construction of buildings | naics3 | 15 | true | 11 | | | | | | | |
| `56000` | Wyoming | state | 56 | 0 | 10 | Total, all industries | total | 50 | false | 31,406 | 283,684 | 278,104 | 279,106 | 4,726,709,337 | 773,305,321 | 14,331,060 | 1,297 |
| `56000` | Wyoming | state | 56 | 1 | 10 | Total, all industries | total | 51 | false | 403 | 7,504 | 7,546 | 7,355 | 167,355,911 | 0 | 0 | 1,724 |
| `56000` | Wyoming | state | 56 | 3 | 10 | Total, all industries | total | 51 | true | 640 | | | | | | | |
| `56045` | Weston County, Wyoming | county | 56 | 5 | 236 | Construction of buildings | naics3 | 75 | false | 7 | 39 | 34 | 37 | 467,122 | 169,554 | 1,337 | 980 |
| `56999` | Unknown Or Undefined, Wyoming | county | 56 | 5 | 10 | Total, all industries | total | 71 | true | 453 | | | | | | | |
| `C1018` | Abilene, TX | msa | | 0 | 10 | Total, all industries | total | 40 | false | 4,535 | 75,891 | 76,143 | 76,094 | 1,149,280,661 | 72,632,865 | 1,087,648 | 1,163 |

Annual, 2025:

| `area_fips` | `area_name` | `own_code` | `ownership_name` | `industry_code` | `suppressed` | `avg_establishments` | `avg_employment` | `total_wages` | `avg_weekly_wage` | `avg_annual_pay` |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|
| `US000` | U.S. TOTAL | 0 | Total Covered | 10 | false | 12,112,924 | 155,732,363 | 12,259,226,899,972 | 1,514 | 78,720 |
| `US000` | U.S. TOTAL | 5 | Private | 10 | false | 11,806,967 | 133,160,274 | 10,532,191,402,092 | 1,521 | 79,094 |
| `56000` | Wyoming | 0 | Total Covered | 10 | false | 30,752 | 282,252 | 17,932,783,246 | 1,222 | 63,535 |
| `56000` | Wyoming | 2 | State Government | 10 | true | 480 | | | | |
| `56045` | Weston County, Wyoming | 5 | Private | 236 | false | 6 | 40 | 1,856,092 | 894 | 46,499 |

## 3. Cost

`/usr/bin/time -v` of the whole `build` (both tables, both years: 27.8M quarterly and 6.75M annual rows out),
including Python start-up:

| Variant | Wall | Peak RSS | Quarterly parquet | Annual parquet |
|---|---:|---:|---:|---:|
| base (sorted by key, DuckDB default memory limit of 25 GiB) | 15.8 s | 10.9 GB | 269 MB | 64 MB |
| `--no-sort` (rows in raw file order) | 17.8 s | 9.1 GB | 224 MB | 65 MB |
| `--memory-limit 4GB` | 24.2 s | 4.4 GB | same as base | same |
| `--memory-limit 2GB` | 40.3 s | 2.4 GB | same | same |
| `--ratios` (47 quarterly, 42 annual columns) | 28.9 s | 18.9 GB | 768 MB | 173 MB |
| `--ratios --memory-limit 4GB` | 61.0 s | 4.5 GB | same | same |

Per yearly file, base: quarterly stage 2.8-3.3 s (1.6 s unsorted) holding 3.3-3.5 GB of DuckDB memory, the nine
check queries 0.5-0.7 s together, parquet write 1.9-2.2 s; annual 0.7 s + 0.25 s + 0.5 s and 0.7-0.85 GB.

What that says about the full history (about 408M quarterly and 101M annual raw rows in 37 yearly files):

- Work and memory are per yearly file, so the peak does not grow with history. A year is at most about 14.5M
  output rows; DuckDB spills the sort and the stage to disk under a limit (2 GB works, at 2.5x the time).
- About 0.5 s per million output rows end to end, so roughly 4-5 minutes for the whole history at default
  settings, before the lake write (not measured here; the parquet write stands in for it).
- Output is about 10 MB per million quarterly rows: about 4 GB of parquet for the history. With the LQ and OTY
  columns it is 2.9x that, and twice the time and memory.

## 4. What the output looks like (measured on the base build)

Rows and null rates:

| | 2024 | 2025 |
|---|---:|---:|
| Quarterly rows | 14,455,966 | 13,321,548 |
| ... with employment and wages (published) | 6,041,759 (41.8%) | 5,577,843 (41.9%) |
| ... published but no `avg_weekly_wage` (zero employment) | 39,316 | 34,425 |
| ... with establishments = 0 | 0 | 0 |
| Annual rows | 3,664,909 | 3,089,813 |
| ... published | 1,414,272 (38.6%) | 1,229,454 (39.8%) |
| ... published but no `avg_annual_pay` | 8,243 | 6,688 |
| ... `avg_establishments` = 0 | 66,202 | 56,547 |

Quarterly rows by `area_type` (2024 / 2025): county 11,616,091 / 11,617,241 (3,275 codes: 3,224 counties + 51
`SS999`); msa 2,273,835 / 1,138,153 (393); state 545,157 / 545,300 (53); national 17,967 / 17,938; microsa 2,168;
csa 736; the three `national_*` combined rows 4 each. Published share falls with industry detail: total 98%,
supersector 82-87%, sector 72-76%, naics3 61%, naics4 46%, naics5 37%, naics6 33%.

Checks, all on the built files:

| Check | Result |
|---|---|
| Duplicate keys (`year`, `quarter`, `area_fips`, `own_code`, `industry_code`) | 0 in all four files |
| Null in any non-measure column other than `state_fips` | 0: every area, ownership and industry code resolves |
| Rows = raw rows not `-` (minus the 2,060 in 2025 quarterly) | exact per file |
| Non-null employment cells = raw rows with null `disclosure_code` (minus the 2,060) | exact per file |
| `suppressed` is exactly "employment is null" | 0 exceptions either way, both tables |
| Title leftovers: area names ending `MSA` / `MicroSA` / `CSA` / `Statewide`, industry names starting `NAICS` or a digit | 0 |
| Two area codes with one name within an `area_type`; an `industry_code` at two levels | 0; 0 |
| BLS revisions CSV pins: U.S. and Wyoming, 2024 Q4 and 2025 Q4 (notes section 6) | all five measures exact |
| Annual `US000` pins, all seven ownerships, 2024 and 2025 | exact (155,732,363 jobs, $78,720 pay in 2025) |
| 50 states + DC (`state_fips not in ('72', '78')`) = `US000`, 8 quarters | exact on jobs, establishments, wages |
| Counties (with `SS999`) = their state, 53 x 8 | 424 of 424 exact |
| `USMSA` + `USNMS` = `US000`, 8 quarters | exact |
| `US000` private total = sum of sectors = sum of NAICS 6-digit, 8 quarters | exact |
| Ownerships 1+2+3+5 = total, industry total, every area | establishments 28,990 of 28,990; jobs and wages exact on all 27,646 cells where the four are published |
| `avg_weekly_wage` = `round(total_wages * 3 / (m1+m2+m3) / 13)` | 11,545,861 of 11,545,861 non-null cells |
| Annual from quarterly: establishments `round_even(sum / 4)` | 6,754,722 of 6,754,722 |
| Annual from quarterly: employment, wages, taxable, contributions where the annual cell is published | 2,643,726 of 2,643,726; every such cell has all its quarters published |
| `avg_annual_pay` within 1 of `total_wages / (12-month sum / 12)` | all 2,628,795 non-null cells |

## 5. Surprises

1. **A published all-zero annual row is real; a published all-zero quarterly row is not.** The first run dropped
   "disclosed, no establishments, nothing else" in both tables and lost 1,779 (2024) and 1,166 (2025) annual rows.
   Those cells have quarterly rows with real establishments (2,653 establishment-quarters in 2024) and no jobs:
   the 4-quarter mean rounds to 0. 4,806 (3,979) published annual rows have `avg_establishments = 0`. So the rule
   is quarterly-only, and "establishments is never 0" holds for quarterly rows only.
2. **The cleaned quarterly table is no longer a rectangle.** After the `-` rows go, 103,760 keys of 2024 have fewer
   than four quarters (31,480 have one) and 657,320 of 2025 (570,184 of them the MSA detail that stops after Q2).
   Anything that sums four quarters must count them.
3. **The annual pay rule cannot be exact from the annual file alone.** BLS writes pay 0 both for 0 / 0 and for a
   real $0 (jobs but no wages). Nulling "pay 0 and average employment 0" nulls 10 (2024) and 52 (2025) real zeros
   where employment rounds to 0 and wages are 0. It never keeps a division by zero. The exact rule needs the
   12-month sum from the quarterly table. 4,466 (4,350) rows keep a pay with `avg_employment = 0`, as published.
4. **Sorting by the key costs space.** Sorted by (`year`, `quarter`, area, ownership, industry) the 2025 file is
   129 MB; in raw order or sorted area-first (`area_fips`, `own_code`, `industry_code`, `quarter`) it is 106-108 MB,
   because a cell's four quarters sit together. Queries usually fix an area or an industry before a quarter, so
   area-first is also the better order for pruning.
5. **Labels are cheap.** Dropping the seven derived text and boolean columns saves 11% (129 to 115 MB for 2025):
   parquet dictionaries absorb them.
6. **Title oddities** in `qcew_area_titles`: `11000` and `11001` are both titled
   `District of Columbia, not unknown` (no ` -- Statewide`); `CS122` is truncated to
   `Atlanta--Athens-Clarke County--Sandy Springs, GA-AL Combined Statistical` (no ` CSA`); `US000` is
   `U.S. TOTAL`; `SS999` is `Unknown Or Undefined, <State>` (`Unknown Or Undef., District of Columbia`). The trimmed
   names are still unique within an `area_type`. Connecticut's old counties (`09001`-`09015`) have titles but no
   rows in 2024-2025.
7. **States are suppressed too.** Wyoming's state and local government totals (`56000`, own 2 and 3, industry 10)
   are `N` in 2025 Q4 and in the 2025 annual file, and so is its total-government row (own 8). "Totals are always
   published" is true only for `own_code = '0'` (17,804 of 17,804 in 2025).
8. **Over-the-year columns hide a third case.** With `--ratios`, 361,325 quarterly rows of 2025 have no row for
   the same key and quarter in the cleaned 2024 table (it was `-` or absent). BLS still fills
   `oty_qtrly_estabs_chg` with the whole level and the percent with `100.0`. For employment the same placeholder
   sits on 11,975 published 2025 rows. Published rows without an employment LQ: 43,947 (2025); without an
   employment OTY: 384,975. The employment LQ ranges up to 127,592.67 on county rows.
9. **`taxable_wages` and `contributions` are structurally 0 for federal rows** (948,504 published rows, none
   positive) and positive on only 6% of state-government rows. They are published zeros, left as zeros.
10. **`agglvl_code` 94-96 need care.** They are `US000` / state rows with `own_code` 8 or 9 and industry total;
    the prototype maps them to `national` / `state` and `total`, which keeps the key unique because `own_code` is
    in the key.
11. **narwhals over DuckDB covered everything**: `when` chains, `str.replace_all` with a regex, `str.slice`,
    `is_in`, `sum_horizontal`, string comparison, cast of `qtr` to Int8, left joins. No raw SQL was needed in the
    build. A filter on `filename` prunes to one yearly file.

## 6. Shape options

Sizes are the 2025 quarterly file (13.3M rows in the base shape), zstd parquet.

| Option | Rows | Size | Buys | Costs |
|---|---:|---:|---|---|
| **A. Wide, one row per cell and quarter (base)** | 13.3M | 129 MB (106 MB area-first) | Mirrors the BLS file; one row answers "this county, this industry, this quarter"; ratios such as the weekly wage recompute row-wise | Three month columns instead of a date |
| B. Long by month | 40.0M | 212 MB | A real monthly employment series | 3x rows; quarterly measures repeat three times or need a second table; 1.2 billion rows for the history |
| C. Long by measure (nulls dropped) | 52.3M | 124 MB | No nulls at all | A suppressed cell becomes "only an establishments row"; every use needs a pivot; mixed units in one column |
| D. Published rows only | 5.58M | 91 MB | No nulls except the wage ratios | Loses 7.7M real establishment counts and the fact that a suppressed cell exists; establishments no longer sum to their parents |
| E. Base + LQ and OTY columns | 13.3M | 369 MB | BLS's own derived figures, including the unrounded-base ones | 2.9x size, 2x time and memory, 24 more nullable columns with sentinels (surprise 8), all recomputable |
| F. Keep `-` rows as all-null rows | 14.6M | not built | The rectangle survives | 1.3M rows of 2025 that say nothing and look like suppression |
| G. Split by geography (as OEWS did) | 11.6M county + 1.1M msa + 0.5M state + 18K national + 2.9K other | not built | Smaller tables per use | The key and columns are identical across area types; national, state and county rows are compared constantly (LQ, shares); five tables, two of them tiny |

One annual table versus none: the annual table is 3.1-3.7M rows and 29-35 MB a year, and it is not derivable from
the quarterly one. Its disclosure is stricter (221,645 annual cells of 2024 are suppressed with at least one
quarter published) and its pay uses BLS's unrounded employment. Where it is published it reconstructs exactly from
quarterly rows, which makes a strong cross-table check.

## 7. Recommendation

1. **Two tables, shape A**: `qcew_quarterly` (key `year`, `quarter`, `area_fips`, `own_code`, `industry_code`) and
   `qcew_annual` (the same without `quarter`), all areas in each with `area_type`.
2. **Drop `-` rows; in quarterly also the published all-zero rows; never in annual** (surprise 1).
3. **Null by flag, establishments exempt; null the weekly wage and annual pay on zero employment.** For the annual
   pay accept the 62-row ambiguity of surprise 3 or take the 12-month sum from the quarterly rows of the same
   year. The second couples the annual build to the quarterly file and breaks for a year with no quarterly rows;
   the prototype's rule is the simpler one.
4. **Drop `suppressed`**: it equals "employment is null" on every row of the sample. This stops being true for
   2001-2003 if those years zero-fill establishments on `N` rows (notes section 7, unverified), so decide after
   stage 5 looks at an old file, or keep the boolean as the one honest statement of BLS's flag.
5. **Drop the LQ and OTY columns** and document the formulas: option E's cost is out of proportion to columns that
   are recomputable and carry placeholders.
6. **Keep `agglvl_code`** beside `area_type` and `industry_level`: it costs nothing and is the handle into BLS
   documentation.
7. **Sort area-first** (`area_fips`, `own_code`, `industry_code`, `year`, `quarter`): smaller files and better
   pruning. The unique key stays as stated in 1.
8. **Stage, check and write one yearly file at a time**, the checks of section 4 as the invariants: unique key,
   only measures (and `state_fips`) null, row and cell counts against the raw file, and where both tables hold the
   year the annual-from-quarterly identity.

## 8. Open for stage 3

- Names: `avg_weekly_wage` means the quarter's weekly wage in one table and the annual one in the other;
  `establishments` versus `avg_establishments`; `own_code` / `ownership_name` versus an `ownership` label column;
  `U.S. TOTAL` as a name.
- `industry_level` as text or a number; `area_type` values for the three combined national rows; whether `SS999`
  rows are `county` or their own type (they must stay in county sums: 5.8M jobs).
- Whether `state_fips` should also be set on nothing else (MSAs cross states) and whether a state name belongs
  beside it.
- Titles for codes the current title tables lack (old years): not exercised, every 2024-2025 code resolves.
- Lineage when the title tables are newer than a yearly file: the prototype takes the yearly file's stamps only.
- A year with no annual file (2026) or with fewer than four quarters must build: the prototype builds whatever
  yearly files exist, each table on its own.
