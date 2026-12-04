# QCEW: measured facts about the raw files

Counts measured on `duckdata.raw.bls.qcew` that the rules of [clean_tables.md](clean_tables.md) and the statements of
[methodology_and_comparability.md](methodology_and_comparability.md) rest on. Raw holds every yearly file of
1990-2026 as of the 2026-08-28 release (405,363,915 quarterly and 100,008,232 annual rows); all sections but
the last are measured on the 2025 files (final) and the 2026 file (Q1, preliminary); [All years](#all-years-1990-2026)
is measured on every year.

## Disclosure: `N`, `-` and fillers

| File | Rows | Published (null) | `N` | `-` |
|---|---:|---:|---:|---:|
| 2025 quarterly | 14,639,988 (3,659,997 a quarter) | 5,579,903 | 7,743,705 | 1,316,380 (47,061 / 46,370 / 612,719 / 610,230 in Q1-Q4) |
| 2026 quarterly (Q1) | 3,050,251 | 1,316,301 | 1,733,950 | 0 |
| 2025 annual | 3,089,813 | 1,229,454 | 1,860,359 | 0 |

- **`N` rows hold zeros, not nulls.** All 9,477,655 quarterly `N` rows have `qtrly_estabs` > 0 and every other
  level measure 0. An unfiltered mean of `avg_wkly_wage` over 2026 Q1 county NAICS6 rows is $422.9; over published
  rows $1,350.4.
- **`-` fills the rectangle.** Every 2025 key has 4 rows; a `-` row has 0 establishments and every level measure 0,
  and no key is `-` in all four quarters. 1,142,095 of the 2025 `-` rows are MSA detail (all of levels `41`-`48`
  in Q3 and Q4). A `-` row still carries an establishment OTY change (0 minus last year's count). The annual keys
  are the quarterly keys minus the 570,184 MSA industry keys.
- **2,060 published all-zero rows** at MSA levels `43`-`48` in 2025 Q1 have every measure 0, establishments
  included: fillers without the dash, and the only published quarterly rows of any year with all 8 measures 0.
- **Real zeros of employment.** Published rows whose three months sum to 0: 8,287 to 10,932 a quarter in 2025,
  9,322 in 2026 Q1, of which 577 still paid wages. Their `avg_wkly_wage` is written 0.
- **Annual disclosure is its own and stricter.** Of the 1,860,359 annual `N` cells of 2025, 172,110 have at least
  one published quarter; none of the published annual cells has an `N` quarter.
- **The `lq_` and `oty_` flags do not cover establishments.** Of the quarterly `N` rows, 9,477,276 have a non-zero
  `lq_qtrly_estabs` and none a non-zero employment LQ or OTY. Of the 1,316,301 published 2026 Q1 rows, 10,607
  have `lq_disclosure_code` `N` (their `US000` comparator is `N` or absent) and 81,403 `oty_disclosure_code` `N`.
- **Suppression rises with detail** (2025 Q4, share of rows `N`): county 2.5% (`71`), 28.0% (`74`), 54.2% (`76`),
  67.5% (`78`); state 2.8% (`51`) to 22.1% (`58`); national 8.5% (`13`) to 13.6% (`18`). Every all-ownership total
  (`10`, `30`, `40`, `50`, `70`, `80`, `91`-`93`) and `94`, `95` are published; `96` is `N` for `11000`, `46000`
  and `56000` in every quarter. Nationally only state and local government detail is suppressed.
- **Share of annual rows `N` by year**: 60.3% (2017), 60.3% (2020), 55.6% (2023), 61.4% (2024), 60.2% (2025).

## What nests

Measured on 2026 Q1 `month3_emplvl`. The sums an analyst needs are on the clean tables in
[clean_tables.md](clean_tables.md#using-the-tables).

| Identity | Result |
|---|---|
| Within one area and ownership, each level `x2`-`x8` partitions the one above | Every one of 3,032,522 rows at `x2`-`x8` finds its parent. Where parent and children are published they add up exactly (261,276 of 261,276 county NAICS5 parents); establishments add up regardless of suppression |
| Suppressed detail | Sums fall short and are not monotone: state government is 4,933,459 at its total, 4,906,590 at sector, 4,928,664 at NAICS3, 4,803,901 at NAICS6. No published county NAICS5 parent has exactly one `N` child, so nothing is recoverable by subtraction |
| Ownerships | Own 0 = 1 + 2 + 3 + 5 on 3,158 of 3,329 national, state and county totals (the rest have a suppressed ownership; establishments match on all). An own-8 or own-9 row is published exactly when all its leaves are, and then equals their sum on all seven additive measures (VI has no local government: its own 8 is 1 + 2). Annual 2025: wages exact, means within 1 establishment, 1 job and $4 of pay |
| States and counties | `US000` = the 50 states + DC. Each of the 53 states = its county rows including `SS999` (51 rows, 5,836,095 jobs, 3.75% of county employment) |
| `USMSA`, `USCMS`, `USNMS` | The MSAs and CSAs outside PR (6 PR MSAs, 3 PR CSAs), and `US000` - `USMSA` (22,171,856). Exact on every quarterly measure; annual 2025 wages exact, means within 6 establishments and 3 jobs |
| PR and VI | States and counties by `area_fips` `72`, `78`; CBSAs and CSAs by the state list in the title (every one of 1,119 titles ends `, XX[-YY] MSA\|MicroSA\|CSA`, or ` Combined Statistical` for the truncated `CS122`). No CBSA or CSA lists VI or mixes PR with a state |
| Everything overlaps | `month3_emplvl` over every 2026 Q1 row is 4,808,165,427, 31.1x the nation; national rows alone 9.0x, county rows 8.3x |

## Taxable wages, and cells between quarters

- **Taxable wages and contributions are UI-law quantities.** On published 2026 Q1 rows both are 0 on all 117,405
  federal rows, 94,292 of 101,821 state-government and 71,570 of 141,499 local-government rows. The taxable share
  falls through the year as wage bases fill (`US000` private 0.42, 0.18, 0.12, 0.08 in 2025 Q1-Q4). 75 private
  rows of 2026 Q1 have taxable above total wages.
- **Cells churn.** Of the 3,049,767 non-`-` keys of 2025 Q4, 27,280 have no 2026 Q1 row, and 27,764 of the
  2026 Q1 keys are new. An absent row means no cell, not zero.
- **Annual pay with no rounded employment.** 4,350 published 2025 annual rows have `annual_avg_emplvl` 0 and pay
  above 0. 6,688 have both 0: 6,636 with a 12-month employment sum of 0, 52 with employment and no wages (a real
  $0).

The formulas that reproduce each derived column are in
[methodology](methodology_and_comparability.md#derived-measures).

## All years, 1990-2026

| Claim | Measured |
|---|---|
| Key uniqueness, `size_code = '0'`, every code titled | Hold in every file: 0 duplicates of `(year, qtr, area_fips, own_code, industry_code)`, no other `size_code`, no area or industry code without a title. A retired code keeps its last title (`C3110`, in the files 1990-2012: `Los Angeles-Long Beach-Santa Ana, CA MSA`) |
| The inputs of the build's checks | Every `agglvl_code` is mapped or left out; `disclosure_code` is null, `N` or `-` only (the annual files have no `-`); `own_code` is 0, 1, 2, 3 or 5 at the kept levels |
| CSA and MicroSA totals are never suppressed | No CSA total (`30`) is `N` or has zero employment in any file. One MicroSA is: `C4094` Safford, AZ, `N` with every measure 0 in 2001 Q1-Q3, 2002 Q1-Q4, 2003 Q2-Q4 and the 2001-2003 annual files |
| 2001-2003: `N` rows have establishments zero-filled too ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | True, and the boundary is exact: every `N` row of 2001-2003 has a count of 0; every quarterly `N` row of 2004 has one, and 2,140,574 of the 2,179,369 annual ones (the rest round to 0) |
| 1990-2000: `-` can mean suppressed ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | True: the 1990 and 2000 annual files have no `N` row; the 1995 quarterly file has only published and `-` rows, 48,019 of its cells `-` in all four quarters. An absent cell before 2001 is "no cell or suppressed" |
| One code set per delineation and level | See [metro delineations](methodology_and_comparability.md#metro-delineations). Between 2023 and 2024, 15 MSA codes leave and 20 enter |
| A code changes meaning only at a delineation break | MSA codes whose total `annual_avg_emplvl` moves more than 10% from one year to the next: 24 of 352 at 2012/2013 and 22 of 373 at 2023/2024, at most 4 in other pairs but 2019/2020 (20 of 388, the pandemic); CSAs 32 of 101 and 16 of 151 at the breaks, at most 2 otherwise |
| Title suffix against level | In 52 code-and-delineation cases the title's suffix names the other area type (8 codes at level `40`, 33 at `80`; `C1906` `Cumberland, MD-WV MicroSA` is an MSA in 1990-2023) |
| In-US MSAs and CSAs reproduce `USMSA` / `USCMS` | Annual `total_annual_wages` exactly in all years 1990-2024 (employment within 28 jobs for MSAs, 11 for CSAs: rounded means); quarterly wages and `month3_emplvl` exactly in all 140 quarters |
| Before 2001 counties fall short of their state | No `SS999` row in 1990-2000 (52 in 2001), and suppressed cells are `-` or absent: level-`70` `total_annual_wages` summed by state is 1.54% short of the level-`50` rows in 1990, 3.20% in 1995 (1.61% without New Jersey), 2.51% in 2000, 0.01% in 2001 |
| Two state-quarters exceed their counties | Quarterly `total_qtrly_wages`, own `0`: NJ `34000` 1995 Q1 83,051,462,787 against its counties' 29,539,296,768 (Q2-Q4 28.3-32.9B), MD `24000` 1999 Q1 36.36B against 18.36B. `US000` wages equal the sum of the states, so the nation carries both ([comparability](methodology_and_comparability.md#comparability-over-time)) |
| Government disclosure jumped in 2022 | Published county-level (`71`-`78`) annual own-2 rows rose from 22,980 of 138,851 (2021) to 96,070 of 139,769 (2022), own-3 from 46,874 of 208,971 to 132,431 of 209,826 |
