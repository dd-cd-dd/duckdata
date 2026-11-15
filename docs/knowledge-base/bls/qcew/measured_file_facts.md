# QCEW: measured facts about the raw files

What the raw QCEW tables contain, measured: the facts the rules of [clean_tables.md](clean_tables.md) rest on.
What the columns mean is in the [README](README.md) and its details files. Unless a section says otherwise every
figure was measured on 2026-11-15 on a lake holding the files of the 2026-08-28 release, fetched 2026-11-15:

| Table (`lake.raw.bls.qcew.`) | File | BLS `Last-Modified` (`dd_as_at_date`) | Rows |
|---|---|---|---:|
| `qtrly_singlefile` | `qcew.2025_qtrly_singlefile` (Q1-Q4, final) | 2026-08-21 13:22:41 UTC | 14,639,988 (3,659,997 a quarter) |
| `qtrly_singlefile` | `qcew.2026_qtrly_singlefile` (Q1, preliminary) | 2026-08-21 15:36:22 UTC | 3,050,251 |
| `annual_singlefile` | `qcew.2025_annual_singlefile` (final) | 2026-08-21 13:12:50 UTC | 3,089,813 |
| `area_titles` / `industry_titles` / `ownership_titles` / `size_titles` / `agglevel_titles` | | 2026-09-01 (area, industry), 2021-08-13 | 4,649 / 2,678 / 8 / 10 / 56 |

The latest quarter (2026 Q1) and the latest year (2025) are different periods: there is no 2026 annual row.
Section 7 lists what was checked on the older files, 1990-2024, now landed in the same raw tables.

## 1. Shape

- **Key.** No series id. `(year, qtr, area_fips, own_code, industry_code)` is unique (17,690,239 quarterly and
  3,089,813 annual rows, 0 duplicates); each `(area_fips, own_code, industry_code)` has one `agglvl_code`.
  `size_code` is `0` on every row, and the 12 size levels of `agglevel_titles` (`21`-`28`, `61`-`64`) never occur.
- **A quarterly file is a rectangle.** Every 2025 key has exactly 4 rows; a quarter in which the cell does not
  exist is a `disclosure_code = '-'` row, and no key is `-` in all four. The annual keys are the quarterly keys
  minus the 570,184 MSA industry keys (levels `41`-`48`).
- **`agglvl_code` alone states the area type and the level.** First digit 1 national (`US000`), 5 state, 7 county,
  4 MSA; second digit 0 all ownerships and industries, 1 one ownership's total, 2 domain, 3 supersector, 4
  sector, 5-8 NAICS 3-6 digit. Also `30` CSA, `80` MicroSA, `91`/`92`/`93` `USMSA`/`USCMS`/`USNMS`, `94`
  `US000` own 9, `95` `US000` own 8, `96` state own 8. 36 codes in 2026 Q1 and the 2025 annual file, 44 in the
  2025 quarterly file (MSA detail `41`-`48`). Levels `x1`-`x8` carry only own 1, 2, 3, 5 (`42`-`48` own 5 only);
  own 0 only `10`, `30`, `40`, `50`, `70`, `80`, `91`-`93`.
- **Code shape does not give the area type or the level.** `C` codes are the 393 MSAs (`40`-`48`) and the 542
  MicroSAs (`80`), told apart only by level or title suffix. `industry_code` length recurs across levels: the
  sector level holds 21 codes of 2 to 5 characters (`31-33`, `99`), and `10`/`11`, `101`/`111`, `1011`/`1111`
  are a total and a sector, a domain and a NAICS3, a supersector and a NAICS4.
- **Areas, 2026 Q1.** 1 `US000`, 3 `USxxx`, 53 states (`SS000`: 50, DC, PR `72`, VI `78`), 3,224 counties + 51
  `SS999` "Unknown Or Undefined", 393 MSAs, 542 MicroSAs, 184 CSAs: 4,451 areas, every one titled. County rows
  are 2,908,274 of the 3,050,251 (95.3%).
- **Titles.** Every area and industry code of the loaded files has a title (4,451; 2,159 industries). Area titles
  carry their type (`Abilene, TX MSA`, `Aberdeen, SD MicroSA`, `... PR CSA`, `Connecticut -- Statewide`,
  `Unknown Or Undefined, Connecticut`); industry titles their code (`NAICS 445 ...`, `10 Total, all industries`).
  519 titles carry a `NAICS02`/`07`/`12`/`17` prefix and none of their codes occurs in 2025-2026. The data are
  NAICS 2022 (455, 458, 459, 513, 516 occur at `US000`; 448, 452, 453 do not). The title list is not unique by
  name: `Park County, Montana` is `30067` and `30901`.
- **Whole numbers.** Every level measure is a whole number, no level measure is negative (only `oty_*_chg`
  are), and wages exceed Int32 (`US000` 2025 `total_annual_wages` 12,259,226,899,972).

## 2. Disclosure: `N`, `-` and fillers

| File | Rows | Published (null) | `N` | `-` |
|---|---:|---:|---:|---:|
| 2025 quarterly | 14,639,988 | 5,579,903 | 7,743,705 | 1,316,380 (47,061 / 46,370 / 612,719 / 610,230 in Q1-Q4) |
| 2026 quarterly (Q1) | 3,050,251 | 1,316,301 | 1,733,950 | 0 |
| 2025 annual | 3,089,813 | 1,229,454 | 1,860,359 | 0 |

- **`N` rows hold zeros, not nulls.** All 9,477,655 quarterly `N` rows of 2025-2026 have `qtrly_estabs` > 0 and
  every employment, wage, taxable-wage, contribution and weekly-wage value 0. An unfiltered mean of
  `avg_wkly_wage` over 2026 Q1 county NAICS6 rows is $422.9; over published rows $1,350.4.
- **`-` is not a cell.** It fills the rectangle: 0 establishments and every level measure 0; 1,142,095 of the
  2025 `-` rows are MSA detail (570,184 in each of Q3 and Q4). It still carries an establishment OTY change
  (1,211,523 rows non-zero, down to -737,688: 0 minus last year's count).
- **2,060 published all-zero rows** at MSA levels `43`-`48` in 2025 Q1 have every measure 0, establishments
  included: the only published quarterly rows of 2025-2026 with 0 establishments. Fillers without the dash.
- **Real zeros of employment.** Published rows whose three months sum to 0: 10,932 / 8,287 / 8,300 / 8,966 in
  2025 Q1-Q4 (Q1 including the 2,060), 9,322 in 2026 Q1; 496 / 504 / 452 / 807 and 577 still paid wages. Their
  `avg_wkly_wage` is written 0: a division by zero.
- **Annual disclosure is its own and stricter.** Of the 1,860,359 annual `N` cells of 2025, 172,110 have at
  least one published quarter (47 all four); 0 of the 1,229,454 published annual cells has an `N` quarter. At
  county NAICS6, 2025 quarterly wages sum to $9,680,370,604,684 against $9,503,918,614,419 annual.
- **The `lq_` and `oty_` flags do not cover establishments.** Of the 9,477,655 quarterly `N` rows, 9,477,276
  have a non-zero `lq_qtrly_estabs` and 0 a non-zero employment LQ or OTY. Of the 1,316,301 published 2026 Q1
  rows, 10,607 have `lq_disclosure_code` `N` (their `US000` comparator is `N`, 10,595, or absent, 12) and 81,403
  `oty_disclosure_code` `N`.

**Suppression rises with detail** (2025 Q4, share of rows `N`): county 2.5% (`71`), 28.0% (`74`), 54.2% (`76`),
67.5% (`78`); state 2.8% (`51`) to 22.1% (`58`); national 8.5% (`13`) to 13.6% (`18`). Every all-ownership total
(`10`, `30`, `40`, `50`, `70`, `80`, `91`-`93`) and `94`, `95` are published in every period; `96` has 3 of 53 `N`
(`11000`, `46000`, `56000`) in every quarter 2025 Q1-2026 Q1; level `51` has 6 of 211 and `71` 338 of 13,008 `N`
(2026 Q1). Nationally only state (own 2) and local (own 3) government detail is ever suppressed (2026 Q1: own 2
has 4 of 12 supersectors, 6 of 18 sectors, 87 of 237 NAICS6 rows `N`; private and federal none).

## 3. What nests

Measured on 2026 Q1, `month3_emplvl`, own 0 industry 10 unless stated.

| Identity | Result |
|---|---|
| Within one area and ownership, each level `x2`-`x8` partitions the one above | Every one of 3,032,522 rows at `x2`-`x8` finds its parent (code minus its last character; NAICS3 -> its sector; sector -> supersector by BLS's map; supersector -> domain -> `10`). Where parent and children are published they add up exactly (261,276 of 261,276 county NAICS5 parents); establishments add up regardless of suppression |
| Suppressed detail | Sums fall short and are not monotone: `US000` private is 132,003,896 at all eight levels, but state government is 4,933,459 at its total, 4,924,048 supersector, 4,906,590 sector, 4,928,664 NAICS3, 4,803,901 NAICS6. County NAICS6 rows add to 120,684,645 against 155,751,316 (77.5%); their establishments to the same 12,437,573. No published county NAICS5 parent has exactly one `N` child, so nothing is recoverable by subtraction |
| Ownerships | Own 0 = 1 + 2 + 3 + 5 on 3,158 of 3,329 national, state and county totals (the rest have a suppressed ownership; establishments match on all). Own 8 = 1 + 2 + 3 and own 9 = 2 + 3 + 5, both at industry 10 only: in every quarter 2025 Q1-2026 Q1 an own-8/9 row is published exactly when all its leaves are, and then equals their sum on all seven additive measures (VI has no local-government row: its own 8 is 1 + 2). Annual 2025: wages exact, means within 1 establishment, 1 job and $4 of pay |
| `US000` = the 50 states + DC | 154,771,941, exactly. All 53 states = all 3,275 county rows including the 51 `SS999` (5,836,095 jobs) = 155,751,316, exactly per state; PR and VI hold the 979,375 difference |
| `USMSA`, `USCMS`, `USNMS` | `USMSA` 132,600,085 and `USCMS` 122,318,773 are the MSAs and CSAs outside PR (6 PR MSAs, 905,206 jobs; 3 PR CSAs `CS364`, `CS434`, `CS490`, 927,586); `USNMS` 22,171,856 = `US000` - `USMSA`. Exact on every measure in every quarter 2025 Q1-2026 Q1; annual 2025 wages exact, means within 6 establishments and 3 jobs |
| MicroSAs | 542 sum to 10,717,842, of which 22,380 in the 4 PR MicroSAs. CSAs contain MSAs and MicroSAs |
| PR and VI | Identifiable exactly: states and counties by `area_fips` `72`, `78`; CBSAs and CSAs by the state list in the title (every one of 1,119 titles ends `, XX[-YY] MSA|MicroSA|CSA` or ` Combined Statistical` for the truncated `CS122`). No CBSA or CSA lists VI or mixes PR with a state |
| Annual 2025 | Means do not add exactly: the 50 states + DC give 155,732,364 average jobs against `US000` 155,732,363; wages exact ($12,259,226,899,972) |

**Everything overlaps.** `month3_emplvl` over every 2026 Q1 row is 4,808,165,427, 31.1x the nation (2025 Q4:
4,875,271,155 against 156,855,311); national rows alone 9.0x, county rows 8.3x. V9's `quarterly` filtered
`area_type = 'national' and industry_level = 'total'` still gave 484,370,894 (3.1x) through the ownership rollups.

**`SS999` is real but not a place.** 3.75% of county jobs, all 51 non-zero. Of the 400 county rows of the 2025
annual file with 75,000 or more average jobs, 23 are `SS999` and 1 Puerto Rico: 377 and 376 are the release's
"377 largest counties" and "376 U.S. counties" ([release](https://www.bls.gov/news.release/cewqtr.nr0.htm)).

## 4. How BLS computes the derived columns

| Column | Rule that reproduces it | Fit |
|---|---|---|
| `avg_wkly_wage` | `(6 W + 13 S) // (26 S)`, `S = month1 + month2 + month3`: round half up of `W / (S / 3) / 13`. 0 when `S = 0` | All 5,543,418 published 2025 and 1,306,979 2026 Q1 rows with `S > 0` (float `round()` misses 40 and 8 ties) |
| `annual_avg_estabs` | `round_even(sum of the 4 quarterly counts / 4)`, a `-` quarter as 0 | All 3,089,813 rows (half up misses 161,611) |
| `annual_avg_emplvl` | `round_even(12-month sum / 12)` | All 1,229,454 published rows (half up misses 51,034) |
| `total_annual_wages`, `taxable_annual_wages`, `annual_contributions` | Sum of the 4 quarters | Every published row |
| `avg_annual_pay` | Wages / the **unrounded** average employment | Within 0.5 on all 1,222,818 published rows with employment; no integer formula is exact. Differs from `round(total_annual_wages / annual_avg_emplvl)` on 1,071,664 rows; 4,350 published rows have `annual_avg_emplvl` 0 and pay > 0. 6,688 have both 0: 6,636 a 12-month sum of 0, 52 employment and no wages (a real $0) |
| `lq_<m>` | `(cell / area own-0 industry-10 total) / (US000 same own and industry / US000 total)`, 2 decimals | `lq_month3_emplvl` within 0.0051 on 1,305,612 of 1,305,615 published 2026 Q1 rows; `lq_annual_avg_emplvl` on 1,217,559 of 1,217,562 (the misses are `9x` levels) |
| `oty_<m>_chg`, `_pct_chg` | Current minus the same key a year earlier; percent `round_even(100 chg / prior, 1)` | Exact on all 1,231,865 2026 Q1 keys published in both years; a prior of 0 gives `100.0` (1,720) or `0.0` (5,911), a `-` prior counts as 0 (3,033 published rows), a missing (1,359) or suppressed (80,044) prior gives `N`. 2025 annual against the cached 2024 file: exact on all 1,144,147 keys published in both |

**Taxable wages and contributions are UI-law quantities.** On published 2026 Q1 rows both are 0 on all 117,405
federal rows, 94,292 of 101,821 state-government and 71,570 of 141,499 local-government rows; taxable wages are
above 0 on 950,300 of 951,073 private rows. The taxable share falls through the year as wage bases fill (`US000`
private 0.42, 0.18, 0.12, 0.08 in 2025 Q1-Q4). 75 private rows of 2026 Q1 have taxable above total wages.

**Averages of averages mislead.** The unweighted mean of the 51 state `avg_wkly_wage` values of 2026 Q1 is
$1,514 against the nation's $1,654.

## 5. Ownership and industry

- Government ownerships reach NAICS6 (2026 Q1: own 1/2/3 have 26,279 / 36,592 / 53,107 rows at `x8`). At
  `US000`, 611110 elementary and secondary schools is local government 7,861,702, private 1,010,620, state
  65,853, federal 5,599 jobs. Industry `92` exists only under own 1, 2, 3 (1,460,025 + 1,886,128 + 4,316,646):
  public administration, not all of government.
- An all-ownership figure below the area total is never a row: of 64,838 county x sector keys of 2026 Q1, 26,739
  have more than one ownership and 11,100 a suppressed ownership beside a published one.
- QCEW splits NAICS 238 specialty trades into residential and nonresidential 6-digit codes (238111, 238112), and
  `99` / `999999` unclassified is part of every total (`US000` private 2026 Q1: 329,328 jobs).

## 6. Between periods

- **MSA industry detail ended with 2025 Q2.** Levels `41`-`48` are real in 2025 Q1 (162,802 published + 407,382
  `N`) and Q2 (161,744 + 406,713 + 1,727 `-`), all `-` in Q3 and Q4, absent from the 2025 annual file and from
  2026 Q1. The cached 2024 annual file has 573,107 such rows. BLS: "beginning in the 3rd quarter of 2025, QCEW
  limited MSA publication to total covered data only" ([Q&A 22](https://www.bls.gov/cew/questions-and-answers.htm),
  [notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm)).
- **Cells churn.** Of the 3,049,767 non-`-` keys of 2025 Q4, 27,280 have no 2026 Q1 row, and 27,764 of the
  2026 Q1 keys are new; even `US000` gains and loses government detail. An absent row means no cell, not zero.
- **Geography break between the 2023 and 2024 files** (cached annual files): 388 level-40 codes in 2023, 393 from
  2024 (15 only in 2023, 20 only from 2024); Connecticut counties `09001`-`09015` in 2023, the nine planning
  regions `09110`-`09190` from 2024 (`09999` in both).
- **Government disclosure jumped in 2022** (cached annual files): published county-level (`71`-`78`) own-2 rows
  rose from 22,980 of 138,851 (2021) to 96,070 of 139,769 (2022), own-3 from 46,874 of 208,971 to 132,431 of
  209,826. The share of annual rows `N` was 60.3% (2017), 60.3% (2020), 55.6% (2023), 61.4% (2024), 60.2% (2025).
- **Nothing is seasonally adjusted.** The `US000` average weekly wage is $1,592, $1,436, $1,459, $1,569 in 2025
  Q1-Q4 and $1,654 in 2026 Q1; employment falls from 156,855,311 (December 2025) to 154,172,010 (January 2026).
- **Lineage.** `dd_effective_date` is a fixed rule (Q1 August, Q2 December, Q3 March and Q4 June of the next year,
  annual June of the next year), not the actual release (2025 Q1 came out 2025-09-09). `dd_as_at_date` is the
  zip's `Last-Modified`, a week before the 2026-08-28 release; it is 2026-08-21 for both quarterly files, so it
  does not tell a final year from a preliminary one.

## 7. Older files

Read from the cached yearly files (`.cache/raw/bls/qcew/`) and, from 2026-11-15, from `lake.raw.bls.qcew`, where
every yearly file of 1990-2026 is landed (405,363,915 quarterly and 100,008,232 annual rows).

| Claim | Measured |
|---|---|
| CSA and MicroSA totals are never suppressed | No CSA total (`30`) is `N` or has zero employment in any quarterly or annual file of 1990-2026. One MicroSA is: `C4094` Safford, AZ, `N` with every measure 0 in 2001 Q1-Q3, 2002 Q1-Q4, 2003 Q2-Q4 and the 2001-2003 annual files |
| 2001-2003: `N` rows have establishments zero-filled too ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | True, and the boundary is exact: every `N` row of 2001-2003 has a count of 0 (8,873,829 / 8,591,581 / 8,634,448 quarterly, 2,253,919 / 2,182,349 / 2,182,463 annual); every quarterly `N` row of 2004 has one (8,615,036), and 2,140,574 of the 2,179,369 annual ones (the rest round to 0) |
| 1990-2000: `-` can mean suppressed ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | True: the 1990 and 2000 annual files have no `N` row; the 1995 quarterly file has only published and `-` rows, 48,019 of its cells `-` in all four quarters. An absent cell before 2001 is "no cell or suppressed" |
| Key uniqueness, `size_code = '0'`, every code titled | Hold in every file 1990-2026: 0 duplicate keys, no other `size_code`, no area or industry code without a title |
| Levels `30` and `80` have no zero-employment or `N` row in 2017-2024 | True in every cached quarterly and annual file |
| One code set per delineation and level | Annual level `40` / `80` / `30` codes: 369 / 578 / 123 in every year 1990-2012 (Dec 2003 delineation), 388 / 541 / 169 in 2013-2023 (Feb 2013), 393 / 542 / 184 in 2024-2025 (Jul 2023) |
| A code changes meaning only at a delineation break | 1,272 CBSA and CSA codes occur; 1,095 in more than one delineation, 41 as an MSA in one and a MicroSA in another. Codes whose total `annual_avg_emplvl` moves more than 10% from one year to the next: MSAs 24 of 352 at 2012/2013 and 22 of 373 at 2023/2024 (codes in both years), at most 4 of 369 or 388 in other pairs but 2019/2020 (20 of 388, the pandemic); CSAs 32 of 101 and 16 of 151 at the breaks, at most 2 otherwise. `C4154` 50,721 (2012) to 143,489 (2013), 168,243 (2023) to 53,103 (2024) |
| `area_titles` titles every code of every year with its current or last title | Every area and industry code of 1990-2026 is titled; a retired code keeps its last title (`C3110`, in the files 1990-2012: `Los Angeles-Long Beach-Santa Ana, CA MSA`). In 52 code-and-delineation cases the title's suffix names the other type (8 codes at level `40`, 33 at `80`, e.g. `C1906` `Cumberland, MD-WV MicroSA` is an MSA in 1990-2023) |
| The inputs of `qcew_checks` hold in all 70 files of 1990-2024 | Every `agglvl_code` is mapped or left out; `disclosure_code` is null, `N` or `-` only (the annual files have no `-`); `own_code` is 0, 1, 2, 3 or 5 at the kept levels; no quarterly published row has all 8 measures 0 before 2025 |
| In-US MSAs and CSAs reproduce `USMSA` / `USCMS` | In every year 1990-2024: annual `total_annual_wages` exactly in all 35 years (employment within 28 jobs for MSAs, 11 for CSAs, rounded means); quarterly wages and `month3_emplvl` exactly in all 140 quarters. In-US by the title's state list, as the build reads it |
| Before 2001 counties fall short of their state | No `SS999` row in 1990-2000 (52 in 2001, 51 in 2024), and suppressed cells are `-` or absent: level-`70` `total_annual_wages` summed by state is 1.54% short of the level-`50` rows in 1990, 3.20% in 1995 (1.61% without New Jersey), 2.51% in 2000, 0.01% in 2001 |
| Two state-quarters exceed their counties | Own `0`, quarterly `total_qtrly_wages`: NJ `34000` 1995 Q1 83,051,462,787 against its counties' 29,539,296,768 (Q2-Q4 28.3-32.9B; private 77.9B in Q1, about 24B otherwise), MD `24000` 1999 Q1 36.36B against 18.36B. County shortfall by state: NJ 31.73% in 1995, MD 20.53% in 1999. `US000` annual wages equal the sum of the states, so the nation's 1995 and 1999 Q1 and annual wages carry both. Annual `avg_annual_pay`: NJ 33,412 / 49,313 / 35,954 (1994-1996), MD 33,443 / 42,030 / 36,438 (1998-2000) |
