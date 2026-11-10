# QCEW cleaning notes (input to the `lake.bls.data` QCEW build)

What the raw QCEW tables really contain and what that means for a friendly table. Stage 1 of the clean build: no
pipeline code, no schema decision. Semantics live in the [knowledge base](../knowledge-base/bls/qcew/README.md); this
file holds the measurements, the traps, the candidate shape, the figures a correct build must reproduce and the open
questions.

Everything marked "measured" was run on 2026-11-10 against a lake holding the 2024 and 2025 yearly files and the five
title tables:

| Table (`lake.bls.raw.`) | File | BLS `Last-Modified` | Rows |
|---|---|---|---:|
| `qcew_qtrly_singlefile` | `qcew.2024_qtrly_singlefile` | 2025-09-02 | 14,659,636 |
| `qcew_qtrly_singlefile` | `qcew.2025_qtrly_singlefile` | 2026-08-21 | 14,639,988 |
| `qcew_annual_singlefile` | `qcew.2024_annual_singlefile` | 2025-09-02 | 3,664,909 |
| `qcew_annual_singlefile` | `qcew.2025_annual_singlefile` | 2026-08-21 | 3,089,813 |
| `qcew_area_titles` / `industry` / `ownership` / `size` / `agglevel` | | 2026-09-01 (area, industry), 2021-08-13 | 4,649 / 2,678 / 8 / 10 / 56 |

Both years are final vintages (2024 final since the 2025 Q1 release, 2025 final since the 2026 Q1 release). Nothing
here was measured on 1990-2023 or on 2026 Q1: claims about those years come from BLS pages and are flagged where they
matter (section 7).

## 1. The raw shape in one page (all measured)

- **Grain.** One row per `(year, qtr, area_fips, own_code, industry_code)`. That five-column key is unique in both
  tables (0 duplicates in 29.3M quarterly and 6.75M annual rows). `agglvl_code` is a function of the other three
  dimension columns (0 keys with two levels) and `size_code` is the constant `0`. `qtr` is `1`-`4` quarterly, `A` annual.
- **A quarterly file is a rectangle.** Every key of a year has exactly four rows: 3,664,909 keys x 4 in 2024,
  3,659,997 x 4 in 2025. A quarter in which the cell does not exist is a `disclosure_code = '-'` row. No key is `-`
  in all four quarters (outside the 2025 MSA case below).
- **Annual keys = quarterly keys.** 2024: identical sets (3,664,909). 2025: the annual file is the quarterly key set
  minus the 570,184 MSA industry keys (`agglvl_code` 41-48), which the annual file drops entirely: 3,089,813.
- **Three flags, values `NULL` / `N` / `-`.** `disclosure_code` is `NULL`, `N` or `-`; `lq_disclosure_code` and
  `oty_disclosure_code` are `NULL` or `N` only. The annual table has no `-` at all.

| Quarterly rows | 2024 | 2025 |
|---|---:|---:|
| disclosed (`NULL`) | 6,041,759 (41.2%) | 5,579,903 (38.1%) |
| `N` suppressed | 8,414,207 (57.4%) | 7,743,705 (52.9%) |
| `-` cell does not exist | 203,670 (1.4%) | 1,316,380 (9.0%; 1,140,368 of them MSA detail in Q3-Q4) |

| Annual rows | 2024 | 2025 |
|---|---:|---:|
| disclosed | 1,414,272 (38.6%) | 1,229,454 (39.8%) |
| `N` | 2,250,637 | 1,860,359 |

- **What the flag does to the numbers** (0 exceptions in either year):

| `disclosure_code` | `qtrly_estabs` / `annual_avg_estabs` | every other level measure |
|---|---|---|
| `NULL` | real (2,060 zero rows, see trap 6) | real; a 0 is a real 0 |
| `N` | real and never 0 in quarterly rows; 0 on 61,396 (2024) / 52,568 (2025) annual rows where the 4-quarter mean rounds to 0 | all exactly 0 |
| `-` | 0 | all exactly 0 |

- **`lq_disclosure_code = 'N'` and `oty_disclosure_code = 'N'` do not cover the establishment columns.** On `N`-flagged
  rows every employment, wage, contribution and weekly-wage LQ / OTY value is 0, but `lq_qtrly_estabs` is non-zero on
  16,157,417 of 16,157,912 suppressed rows and `oty_qtrly_estabs_chg` on 5,069,817 of them; both reproduce exactly
  from the establishment counts (section 3). BLS says so: "Establishment count LQs and OTYCHs will still be available
  on these files" ([Q&A, "Why are some data unavailable"](https://www.bls.gov/cew/questions-and-answers.htm)). On
  `-` rows the establishment LQ is 0 and the establishment OTY is `0 - prior`.
- **Flag combinations** (quarterly, both years): `NULL/NULL/NULL` 10,623,258; `NULL/NULL/N` 907,220 (in 2025: the
  prior-year cell is `N` on 369,936 rows and has no row on 17,065); `NULL/N/NULL` 89,020 (in 2025 Q4: the `US000`
  cell of that ownership and industry is `N`, `-` or absent);
  `NULL/N/N` 2,164; `N/N/N` 16,157,912; `-/N/N` 1,520,050. A suppressed or non-existent row always has both other
  flags `N`.
- **Codes resolve.** Every `area_fips`, `industry_code`, `own_code` and `agglvl_code` of 2024-2025 has exactly one
  row in its title table (0 missing, 0 duplicate keys). Older years will not all resolve (current-vintage titles).
- **Titles need trimming to be friendly.** `industry_title` repeats the code (`10 Total, all industries`,
  `NAICS 445 Food and beverage retailers`, `NAICS12 21111 ...` for retired codes; none of the retired ones occur in
  2024-2025). `area_title` carries its own suffixes: `California -- Statewide`, `Abilene, TX MSA`,
  `Aberdeen, SD MicroSA`, `Abilene-Sweetwater, TX CSA`, `U.S. TOTAL`, `Unknown Or Undefined, Alabama`.
- **Areas, 2024 = 2025:** 1 `US000`, 3 `USxxx` combined totals, 53 states (`SS000`: 50 + DC + PR `72` + VI `78`),
  3,224 counties, 51 `SS999`, 393 MSAs, 542 MicroSAs, 184 CSAs. Connecticut is planning regions `09110`-`09190` in both
  years.
- **Ownership by level:** `own_code` 0 only on total rows (`x0` levels, 91-93); 1, 2, 3, 5 on the by-ownership levels;
  8 on 95 and 96; 9 on 94; MSA levels 42-48 are private (5) only. `own_code` 4 never occurs.
- **Federal rows carry no UI tax.** `taxable_qtrly_wages` and `qtrly_contributions` are 0 on all 948,504 disclosed
  `own_code = '1'` rows; state and local government are mostly 0 too (non-zero on 6% and 48% of disclosed rows).

## 2. What nests, exactly (measured, 2025 Q4, employment / establishments / wages)

These hold to the unit and are the cheapest correctness checks a build can run.

| Identity | Result |
|---|---|
| `US000`: own 1 + 2 + 3 + 5 = own 0; 1 + 2 + 3 = own 8 (level 95); 2 + 3 + 5 = own 9 (level 94) | exact (156,855,311; 22,840,756; 154,074,786 December jobs) |
| 50 states + DC (level 50, without `72000`, `78000`) = `US000` | exact. With PR and VI the sum is 157,865,616: 1,010,305 too many |
| Counties including `SS999` (level 70) = their state (level 50), all 53 | exact on all three measures; `SS999` holds 5,771,426 jobs nationally |
| `USMSA` (91) + `USNMS` (93) = `US000` | exact (134,550,923 + 22,304,388) |
| National private (`US000`, own 5): total = sum of domains = supersectors = sectors = NAICS 3 = 4 = 5 = 6 digit | exact at all eight levels (134,014,555 jobs, 11,983,802 establishments, $2,761,088,961,487), because no national private cell is suppressed |

And these do **not**:

| Looks like it should sum | Why it does not |
|---|---|
| The 393 MSA rows (level 40) vs `USMSA` | Sum is 135,487,243; `USMSA` is 134,550,923. The 6 Puerto Rico MSAs (936,320 jobs) have rows but national aggregates exclude PR |
| Industry children vs parent below the national private level | Suppressed children are 0. Example, Weston County, Wyoming (`56045`), private, 2025 Q4: total 1,599 jobs; the supersector rows sum to 1,166, sectors 870, NAICS 6-digit 384. Establishments still sum (231 at every level) because they survive suppression |
| Summing a level without fixing `own_code` | `x1`-`x8` levels hold four ownerships; totals double count against own 0 |
| MSAs + MicroSAs + CSAs | CSAs contain MSAs and MicroSAs |

## 3. Derived columns: how BLS computes them (measured)

| Column | Rule that reproduces it | Fit |
|---|---|---|
| `avg_wkly_wage` | `round(total_qtrly_wages / ((m1 + m2 + m3) / 3) / 13)`, half away from zero; **0 when the three months sum to 0** | exact on all 11,545,861 disclosed rows with employment |
| `annual_avg_emplvl` | `round_even(sum of the 12 months / 12)`: divisor is always 12, a `-` quarter counts as zeros; ties go to even | exact on all 2,643,726 disclosed annual rows (half-away rounding misses 4%) |
| `annual_avg_estabs` | `round_even(sum of 4 quarterly counts / 4)`, also on `N` rows | exact on all 6,754,722 annual rows |
| `total_annual_wages`, `taxable_annual_wages`, `annual_contributions` | sum of the four quarters | exact on every disclosed annual row |
| `avg_annual_pay` | `total_annual_wages / (12-month sum / 12)` on the **unrounded** average, rounded | 1,406,016 of 1,406,039 rows (2024); never off by more than 1. Dividing by the published rounded `annual_avg_emplvl` is wrong on 87% of rows |
| `annual_avg_wkly_wage` | the same quotient / 52, rounded | 1,400,715 of 1,401,011 rows (2024, cells with four disclosed quarters) |
| `lq_<m>` for levels (employment, wages, taxable, contributions, establishments) | `(cell / area's own-0 industry-10 row) / (US000 same own and industry / US000 own-0 industry-10)`, 2 decimals | 1,307,459 of 1,307,529 rows within 0.005 (employment, 2025 Q4; wages and establishments the same or better) |
| `lq_avg_wkly_wage` (BLS does not document it) | the same ratio of ratios applied to the weekly wage: `(aww / area total aww) / (US industry aww / US total aww)` | same fit. It is **not** `aww / US aww` (under 2% fit) |
| `oty_<m>_chg` | current minus the same key one year earlier, same quarter, from published values | exact on all 5,185,946 rows where both years are disclosed (2025 vs 2024) |
| `oty_<m>_pct_chg` | `round(100 * chg / prior, 1)`; **`100.0` when prior is 0 and current > 0, `0.0` when both are 0** | 11,975 rows carry the `100.0` placeholder for month-3 employment; 108,435 for establishments |

Consequences: every `lq_*` and `oty_*` column is recomputable from the level columns of the same table (the OTY ones
only when both years are loaded), and the quarterly table recomputes the annual one wherever the annual cell is
disclosed. The reverse is not true (section 4, trap 9).

## 4. Traps a naive transformation falls into

1. **Zeros that are not zeros.** 58.8% (2024) and 61.9% (2025) of quarterly rows have every employment and wage
   measure written as 0 with a flag. Any average, share or minimum taken without the flag is dragged toward 0. The
   friendly table must turn them into nulls or drop the rows.
2. **`-` is not suppression.** It is a rectangle filler: the cell did not exist that quarter. It has no establishment
   count, no information, and should not survive as a row of nulls that looks like a suppressed cell.
3. **Establishments survive `N`.** Nulling the whole row on `N` throws away 16.2M real establishment counts (and the
   only measure that still sums through suppression). Nulling by flag column alone also throws away the
   establishment LQ and OTY, which stay valid under `lq_disclosure_code = 'N'` / `oty_disclosure_code = 'N'`.
4. **A real zero exists.** Disclosed rows with zero employment in all three months: 39,316 (2024) and 36,485 (2025);
   1,745 and 2,259 of them still paid wages. `avg_wkly_wage` is then 0 by BLS convention, which is a division by zero,
   not a wage of $0.
5. **Annual employment of 0 with pay.** 4,466 disclosed 2024 annual rows have `annual_avg_emplvl = 0` and a non-zero
   `avg_annual_pay` (for example `20023` own 2 industry `5417`: 3 job-months in the year, wages $14,817, average
   employment rounds to 0, annual pay $59,268). The pay is computed on the unrounded average. Recomputing pay from the
   published columns divides by zero.
6. **2025 Q1 MSA rows that are disclosed, all zero, zero establishments.** 2,060 rows at levels 43-48 in 2025 Q1 have
   `disclosure_code` NULL and every measure 0 including establishments; the same keys are `N` or disclosed in Q2 and
   `-` in Q3-Q4. In 2024 such cells were `-`. They are non-existent cells that lost their dash (2025 Q1 has 0 `-` rows
   at MSA levels against 5,938 in 2024 Q1). The only disclosed rows in either year with `qtrly_estabs = 0`.
7. **MSA industry detail stops inside 2025.** Levels 41-48: real in 2025 Q1-Q2, all `-` in Q3-Q4, absent from the 2025
   annual file and (per the knowledge base) from 2026. A per-year row count check must expect it.
8. **Percent-change placeholders.** `oty_*_pct_chg = 100.0` also means "from zero". Maxima in the sample are
   10,997,400% for wages and 48,300% for employment: tiny denominators, not errors.
9. **Annual is stricter than quarterly.** If the annual cell is disclosed, no quarter of it is `N` (0 exceptions).
   But 221,645 annual `N` cells in 2024 (172,110 in 2025) have at least one disclosed quarter, and 92 (47) have all
   four quarters disclosed. So the annual table cannot be rebuilt from quarterly rows as "disclosed if all quarters
   are", and a quarterly sum over a year silently mixes disclosed and zero-filled quarters.
10. **`US000` is 50 states + DC.** Summing state rows, county rows or MSA rows includes Puerto Rico and the Virgin
    Islands (and their 6 MSAs). A friendly geography column must let a user exclude them in one predicate.
11. **`SS999` is a county-level row that is not a county** (51 of them, 5.8M jobs). Joining counties to an external
    FIPS list drops them silently and the state no longer reconciles.
12. **Government is an ownership.** `industry_code` `1028` / `92` is public administration only; total government
    is `own_code` 8 (levels 95, 96 only: national and state, industry total only) or 1 + 2 + 3.
13. **`industry_code` is not NAICS.** `10`, `101`, `102`, `1011`-`1029` are BLS rollups, sectors are hyphenated
    (`31-33`, `44-45`, `48-49`), and code length does not give the level: `10` (total) and `11` (sector) are both two
    characters, `101` (domain) and `111` (NAICS 3-digit) both three, `1011` (supersector) and `1111` (NAICS 4) both
    four. Only `agglvl_code` (its last digit) states the level.
14. **Preliminary data have no marker.** First-published values differ from final ones: for 2024-2025 U.S. totals,
    employment -0.02% to -0.19%, wages -0.05% to -0.27%, establishments +0.6% to +2.4%; single states up to 15.3%
    (establishments), 4.1% (employment) and 7.4% (wages: Wyoming 2024 Q4, $4.886bn first published, $4.549bn final).
    The most recent year in the lake is preliminary until the next Q1 release; only `dd_src_modified_at` tells.
15. **News-release figures are not in the files.** The County Employment and Wages release prints first-published
    levels and adjusted over-the-year changes (2025 Q4: U.S. December employment 156,700.2 thousand, +0.2%; the file
    now says 156,855,311 and `oty` +0.3%). Do not use release tables as exact references (section 6).
16. **Rounding.** BLS rounds ties to even in the annual averages. A check that recomputes with `round()` fails on 4%
    of rows; use `round_even`, or compare within 1.
17. **Units.** Wages, taxable wages and contributions are whole dollars (U.S. total annual wages 2025:
    12,259,226,899,972, far beyond Int32). The LABSTAT `EN` series and some BLS tables use thousands; the files do not.
18. **Lineage differs by year.** Each yearly file has its own `dd_extracted_at` / `dd_src_modified_at`; `oty_*`
    values were computed by BLS against the prior year's vintage of that upload (consistent in the sample; not
    guaranteed if one year is refetched and its neighbour is not).

## 5. Candidate shape for the friendly tables (for stage 2 and 3 to challenge)

Two tables mirroring the two raw ones, because they answer different questions and have different disclosure:

| Candidate | Grain | Raw source |
|---|---|---|
| `lake.bls.data.qcew_quarterly` | year x quarter x area x ownership x industry | `qcew_qtrly_singlefile` |
| `lake.bls.data.qcew_annual` | year x area x ownership x industry | `qcew_annual_singlefile` |

Should contain:

- The key, codes verbatim so rows join back to `bls.raw`: `year`, `quarter` (Int8 1-4), `area_fips`, `own_code`,
  `industry_code`.
- Names next to every code, from the title tables by left join after the heavy step (a missing title must fail a
  check, not drop the row): area name, ownership name, industry name with the code prefix stripped.
- Readable level columns derived from `agglvl_code`, the only reliable source of level: an area type (`national`,
  `state`, `county`, `msa`, `microsa`, `csa`, plus something for `USMSA` / `USCMS` / `USNMS`) and an industry level
  (`total`, `domain`, `supersector`, `sector`, `naics3` ... `naics6`). Keeping `agglvl_code` itself as well is cheap
  and keeps BLS documentation usable.
- A state FIPS column where one exists (`SS000`, `SSCCC`, `SS999`), null for multi-state areas, so PR and VI can be
  excluded and counties rolled to states. Possibly a flag for `SS999`.
- Level measures as nullable columns: null when BLS published nothing. Establishments stay on suppressed rows.
  Self-describing names as in OEWS (`establishments`, `employment_month1..3`, `total_wages`, `taxable_wages`,
  `contributions`, `avg_weekly_wage`; annual: `avg_establishments`, `avg_employment`, `total_wages`, ...,
  `avg_annual_pay`).
- `avg_weekly_wage` / `avg_annual_pay` null where employment is 0 (trap 4, 5) rather than BLS's 0.
- Lineage: `dd_extracted_at`, `dd_src_modified_at`, per row from the yearly file.

Should not contain:

- `-` rows (and the 2,060 all-zero 2025 Q1 MSA rows, if stage 3 agrees they are the same thing).
- `size_code` (constant), `filename` (a function of `year`), raw zero-filled placeholders.
- The three flag columns as text. After dropping `-` rows, "employment is null and establishments is not" is exactly
  `N`; a boolean is an alternative if stage 3 prefers explicit over inferred.
- Probably the 16 + 14 `oty_*` columns: exactly recomputable from the levels, break at every classification change,
  carry the `100.0` placeholder, and embed a vintage. If kept, they must be nulled by their own flag with the
  establishment pair exempt.
- Probably the `lq_*` columns for the same reason (recomputable to 0.005), or keep only employment and wages. If
  kept: null by flag, establishment LQ exempt, and note that `lq` on `US000` rows is the constant 1.
- Rebuilt aggregates, filled suppressions, deflated wages, crosswalked geographies or industries: none of that is
  cleaning.

Scale, measured on this machine (16 threads, DuckDB memory limit 25 GiB):

- Raw parquet in the lake: quarterly 872 MB in 39 files for 29.3M rows (about 30 MB per million rows), annual 233 MB
  for 6.75M rows. The full 1990-2026 history is about 408M quarterly and 101M annual rows (sourcing file), so roughly
  12 GB and 3.5 GB of raw parquet.
- A full scan with a group-by over the 29.3M quarterly rows takes 0.2-1.1 s; the quarterly-to-annual reconciliation
  join 0.4 s after a 0.9 s aggregate.
- Materialising a 13-column null-cleaned copy of both years without the `-` rows (27.8M rows) into a DuckDB temp
  table took 2.05 s and held 3.0 GB in memory. So staging the whole history in one temp table (the OEWS pattern) is
  about 40 GB: it must be staged **per yearly file** (at most 14.8M quarterly rows, about 1.6 GB), which also matches
  the raw table's `filename` partitioning and the delete-and-insert-per-year write OEWS uses.
- Unpivoting months to rows (one row per month) would triple the quarterly table to about 1.2 billion rows for the
  full history and duplicate the quarterly measures; keep the three months as columns.

## 6. Reference figures a correct pipeline must reproduce

Exact, machine-readable: the BLS [revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) (described on
the [revisions page](https://www.bls.gov/cew/revisions/)) gives, for the U.S. and each of the 53 states and
territories, every quarter from 2017: establishments, each month's employment and total wages, at each publication and
final. **All 2,160 "Final Value" figures for 2024 and 2025 equal the lake's `own_code = '0'`, `industry_code = '10'`
rows at `agglvl_code` 10 and 50 exactly** (measured). A few of them:

| Area, period | Establishments | Month 1 | Month 2 | Month 3 | Total wages ($) |
|---|---:|---:|---:|---:|---:|
| United States, 2024 Q4 | 12,197,706 | 156,237,285 | 156,767,859 | 156,401,043 | 3,064,290,969,811 |
| United States, 2025 Q4 | 12,289,703 | 156,979,833 | 157,114,057 | 156,855,311 | 3,202,364,987,825 |
| Wyoming, 2024 Q4 | 30,884 | 284,829 | 279,761 | 280,543 | 4,549,170,267 |
| Wyoming, 2025 Q4 | 31,406 | 283,684 | 278,104 | 279,106 | 4,726,709,337 |

Annual, rounded, from [Employment and Wages, Annual Averages 2024](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/2024/home.htm)
and [2025](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/current/); the lake's
`qcew_annual_singlefile` `US000` rows agree with every one:

| | BLS 2024 | Lake 2024 | BLS 2025 | Lake 2025 |
|---|---|---:|---|---:|
| Employment, all ownerships | 155.0 million | 154,990,441 | 155.7 million | 155,732,363 |
| Establishments | 12.1 million | 12,057,370 | 12.1 million | 12,112,924 |
| Total wages | $11.7 trillion | 11,714,940,541,109 | $12.3 trillion | 12,259,226,899,972 |
| Private employment (own 5) | 132.6 million | 132,569,771 | 133.2 million | 133,160,274 |
| Federal (own 1) | 3.0 million | 3,001,207 | 2.9 million | 2,913,515 |
| State (own 2) | 4.8 million | 4,819,889 | 4.9 million | 4,894,763 |
| Local (own 3) | 14.6 million | 14,599,573 | 14.8 million | 14,763,811 |
| Private establishments | about 11.8 million | 11,750,888 | about 11.8 million | 11,806,967 |

Further lake values for the same rows, usable as regression pins (BLS publishes them in its
[data viewer](https://data.bls.gov/cew/apps/data_views/data_views.htm), not on a static page): average annual pay
$75,585 (2024) and $78,720 (2025); annual average weekly wage $1,454 and $1,514.

Approximate only: the County Employment and Wages news releases print first-published values that are never revised.
The fourth-quarter releases ([2024 Q4](https://www.bls.gov/news.release/archives/cewqtr_06042025.htm),
[2025 Q4](https://www.bls.gov/news.release/archives/cewqtr_06022026.htm)) against the final files:

| Row | Release: establishments (thousands), December employment (thousands), average weekly wage | Lake (final) |
|---|---|---|
| Los Angeles, CA, 2025 Q4 | 619.5; 4,598.2; $1,804 | 597,813; 4,601,907; $1,803 |
| New York, NY, 2025 Q4 | 130.3; 2,520.3; $3,422 | 128,453; 2,521,835; $3,422 |
| California, 2025 Q4 | 2,013.7; 18,351.7; $1,954 | 1,945,861; 18,355,840; $1,954 |
| Wyoming, 2025 Q4 | 31.7; 278.4; $1,297 | 31,406; 279,106; $1,297 |
| Wyoming, 2024 Q4 | 31.1; 279.4; $1,340 | 30,884; 280,543; $1,242 |
| Los Angeles, CA, 2024 Q4 | 588.4; 4,566.5; $1,744 | 592,093; 4,570,651; $1,741 |

Employment agrees within 0.5%, the weekly wage usually within $3, establishments within 4%; Wyoming 2024 Q4 shows a
revision can be 8%. The releases' percent changes are adjusted and are not the files' `oty_*`.

Internal identities (section 2) and the quarterly-to-annual reconstruction (section 3) are exact and should be
asserted on the built tables for every year.

## 7. Not verified on the sample (history)

The sample is 2024-2025. Before trusting the build on the full history, stage 5 should confirm on at least one file
each of 1990, 1995, 2001, 2003 and 2010 (about 0.07-0.3 GB zipped each):

| Claim (source) | Why it matters |
|---|---|
| 1990-2000: `-` can mean suppressed, "most suppressed cells were not included", and a key with four `-` quarters exists only in the annual file ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm)) | Dropping `-` rows then drops suppression information; annual keys may not be a subset of quarterly keys |
| 2001-2003: `N` rows have establishments zero-filled too (same Q&A) | "establishments is never null" fails; an `N` row there is all null, so "null employment with establishments present" no longer identifies `N` |
| 1990 and 2001 files carry no LQ / OTY (same Q&A; the knowledge base found the 1990 annual file does carry LQs) | All-`N` flag columns for a whole year |
| The rectangle (4 rows per key per year), key uniqueness, `size_code = '0'`, `own_code` never 4 | Assumed by any per-year row-count check |
| Codes of old years missing from the current title tables (pre-2024 Connecticut counties, pre-2013 and 2013-2023 MSA codes, retired NAICS codes; 519 industry titles carry a `NAICS02`/`07`/`12`/`17` prefix, so many retired industries do resolve) | A "names never null" check would refuse old years; names may have to be nullable or sourced from BLS's old-title pages |
| Half-to-even rounding and the 12-month divisor before 2024 | Exact reconciliation checks |
| 2026 Q1 (current year, one quarter, preliminary, no annual file) | The build must not require four quarters or an annual counterpart |

## 8. Open questions for stage 2 and 3

1. One table per raw table (quarterly + annual), or quarterly only with annual left to the user? The annual file has
   its own, stricter disclosure and BLS's unrounded pay; this note recommends both.
2. Keep `lq_*` / `oty_*` at all? They are 24 of 34 quarterly measure columns, recomputable, and the main source of
   sentinel traps. If dropped, say so in the data dictionary with the formulas of section 3.
3. Drop `-` rows (recommended for 2001 on) versus keep them as explicit "cell does not exist" rows; and what to do in
   1990-2000 where `-` is ambiguous.
4. Are the 2,060 disclosed all-zero 2025 Q1 MSA rows dropped as non-existent, or kept as published?
5. All areas in one table with an area-type column (recommended: the key is already unique and levels never need to
   be combined), or split by geography as OEWS did (`national` / `geo`)? The MSA industry rows are 15.6% of quarterly
   rows through 2025 Q2 and then vanish.
6. Names for old codes: nullable names, or refuse years whose codes do not resolve until old title lists are sourced?
7. Whether to expose a `preliminary` marker. Nothing in the file says so; it would have to be derived from the release
   calendar (year >= the year of the latest Q1 release), which is fragile.
8. Types: `year` Int16, `quarter` Int8, counts and dollars Int64 (max 12.26 trillion), weekly wage and annual pay
   Int64 as published, LQ and percent Float64.
9. The check set. Candidates that are exact on the sample: unique key; only measures null; per year, non-null
   employment cells = raw rows with `disclosure_code` NULL and non-null establishment cells = raw rows not `-`; the
   nesting identities of section 2; annual = reconstruction from quarterly where the annual cell is disclosed.
