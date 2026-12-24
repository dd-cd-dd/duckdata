# QCEW clean tables: how they are derived

`duckdata.data.bls.qcew` is twelve tables: one per geography BLS publishes and per grain, so that within a table
areas are disjoint and the only thing that nests is `aggregation_level`. Columns are in the
[clean data dictionary](qcew_clean_data_dictionary.md); the build is `dd_clean/bls/_qcew.py`, the DDL
`incubator/V14__data_bls_qcew_by_geography.sql`. Tables are written `qcew.<table>` for `duckdata.data.bls.qcew.<table>`.

Every period of 1990 Q1-2026 Q1 (quarterly) and 1990-2025 (annual) is built. Figures are of the 2026-08-28 release:
2025 final, 2026 Q1 preliminary.

| Table | Analyst question | Key (unique, non-null) | Raw `agglvl_code` | Rows, latest period (2026-08-28 release) |
|---|---|---|---|---:|
| `national_quarterly` | The nation by ownership and industry, a quarter | `(year, quarter, ownership_code, industry_code)` | `10`-`18` | 4,483 |
| `state_quarterly` | A state (or DC, PR, VI) by ownership and industry | `(year, quarter, area_code, ownership_code, industry_code)` | `50`-`58` | 136,317 |
| `county_quarterly` | A county (or a state's unknown-county remainder) by ownership and industry | same | `70`-`78` | 2,908,274 |
| `msa_quarterly` | A metropolitan area's total; by ownership and industry through 2025 Q2 | same | `40`-`48` | 393 |
| `microsa_quarterly` | A micropolitan area's total | `(year, quarter, area_code)` | `80` | 542 |
| `csa_quarterly` | A combined statistical area's total | `(year, quarter, area_code)` | `30` | 184 |
| `national_annual` | The nation's annual averages by ownership and industry | `(year, ownership_code, industry_code)` | `10`-`18` | 4,492 |
| `state_annual` | A state's annual averages | `(year, area_code, ownership_code, industry_code)` | `50`-`58` | 136,719 |
| `county_annual` | A county's annual averages | same | `70`-`78` | 2,947,425 |
| `msa_annual` | A metropolitan area's annual averages (industry detail through 2024) | same | `40`-`48` | 393 |
| `microsa_annual` | A micropolitan area's annual averages | `(year, area_code)` | `80` | 542 |
| `csa_annual` | A CSA's annual averages | `(year, area_code)` | `30` | 184 |

`county_quarterly` holds 315 million rows over all periods and `county_annual` 80 million: filter on the period.
The latest quarter (2026 Q1) and the latest year of annual averages (2025) are different periods, and there is no
latest view:

```sql
from qcew.state_quarterly where date = (select max(date) from qcew.state_quarterly) and aggregation_level = 'total';
from qcew.state_annual    where year = (select max(year) from qcew.state_annual)    and aggregation_level = 'total';
```

`aggregation_level = 'total'` gives each area's total; MicroSA and CSA tables hold totals only and have no such
column.

## Decisions

| Question | Decision | Why |
|---|---|---|
| Shape | One table per geography (national, state, county, MSA, MicroSA, CSA) and grain (quarterly, annual) | Every area type overlaps another (states = counties; MSAs inside CSAs; PR in states but not the nation); within one type areas are disjoint. Annual cells have their own disclosure and are not four quarters |
| What nests | `aggregation_level` and nothing else | Within a geography the levels form one chain: `total` (all ownerships) > `ownership_total` > `domain` > `supersector` > `sector` > `naics3`-`naics6`. Each level partitions the one above; the ownerships 1, 2, 3, 5 are disjoint |
| Rollups | Ownerships 8 and 9 and the areas `USMSA`, `USCMS`, `USNMS` are left in raw | Each is a sum of rows the tables hold ([what is not carried](#what-is-not-carried-and-how-to-recompute-it)); kept, they would be a second chain beside `aggregation_level` |
| Suppression | The row is kept; every measure but the establishment count is null | BLS writes 0 on `N` rows; the count is real from 2004 and adds up through suppression. "Suppressed" is "employment is null" |
| PR and VI | `in_us_total` on every sub-national table | With it each area type adds up to the national row |
| `preliminary` | True on every row of the latest year the quarterly file holds, quarterly and annual | A year is final once a later year's quarterly file exists ([revisions](methodology_and_comparability.md#revisions)); derived from the files raw holds, not a calendar |
| Metro and CSA rows | As published, on their year's delineation | The delineation is a function of `year` ([comparability](methodology_and_comparability.md#metro-delineations)) |
| Nullable columns | The measures only, and none in `csa_*` | No CSA total is suppressed in 1990-2026; one MicroSA total is ([facts](measured_file_facts.md#all-years-1990-2026)) |

Patterns shared with the other clean tables, and the shapes rejected for this one, are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md).

## Which raw row lands in which table

The table is a function of `agglvl_code` alone; the build refuses a period holding a code not listed here.

| `agglvl_code` | Table | `aggregation_level` | `ownership_code` |
|---|---|---|---|
| `10` / `11`-`18` | `national` | `total` / `ownership_total`, `domain`, `supersector`, `sector`, `naics3`-`naics6` | `0` / `1`, `2`, `3`, `5` |
| `50` / `51`-`58` | `state` | same | same |
| `70` / `71`-`78` | `county` | same | same |
| `40` / `41` / `42`-`48` | `msa` | same; `41`-`48` end with 2025 Q2 | `0` / `1`, `2`, `3`, `5` / `5` only |
| `80` | `microsa` | (no column) | (no column) |
| `30` | `csa` | (no column) | (no column) |
| `91`, `92`, `93` | none: `USMSA`, `USCMS`, `USNMS` | | |
| `94`, `95`, `96` | none: own 9 at `US000`, own 8 at `US000` and by state | | |

The codes themselves are in [identifiers](identifiers_and_crosswalks.md#aggregation-level-agglvl_code).

## Decode rules

Applied per period of a yearly file: a `(year, qtr)` of `qtrly_singlefile`, a `year` of `annual_singlefile`.

| Output | Rule |
|---|---|
| Rows | The table's `agglvl_code`s, without `disclosure_code = '-'` rows (no cell) and, quarterly, without published rows whose 8 measures are all 0 (fillers without the dash: 2,060 MSA rows of 2025 Q1). Annual all-zero rows are real (means round to 0) |
| Establishments | As published; null on `N` rows before 2004, where BLS zero-fills it |
| Employment, wages, UI taxable wages, contributions | Null on `N` rows, else as published (a 0 is a real 0) |
| `avg_weekly_wage`, `avg_annual_pay` | Also null where BLS writes 0 for a division by zero: quarterly when the three months sum to 0; annual when `avg_employment` and `avg_annual_pay` are both 0 |
| `ownership` | `0` `all`, `1` `federal`, `2` `state`, `3` `local`, `5` `private` |
| `aggregation_level` | Looked up from the full `agglvl_code` (`x0` `total`, `x1` `ownership_total`, `x2` `domain`, `x3` `supersector`, `x4` `sector`, `x5`-`x8` `naics3`-`naics6`), never from the industry code's length |
| `in_us_total` | States and counties: `left(area_code, 2) not in ('72', '78')`. CBSAs and CSAs: the state list of the title (`, TX MSA`, `, GA-AL CSA`) holds neither `PR` nor `VI` |
| `metro_code` | `substr(area_code, 2) \|\| '0'` |
| `area_name` | `area_title` without its type suffix; current-vintage, see the [dictionary](qcew_clean_data_dictionary.md#columns) |
| `industry_name` | `industry_title` without its code prefix (`NAICS12 21111 Oil and gas extraction` -> `Oil and gas extraction`) |
| `preliminary` | `year >= max(year)` of the quarterly single file |
| Lineage | The raw data row's three `dd_*` values, unchanged; the title tables contribute none |

A code no rule knows (an untitled area, an `own_code` outside the five, a CBSA title whose state list does not
parse) fails the build's `labels_found` check: nothing is guessed.

## What is not carried, and how to recompute it

| Raw rows or columns | Why left out | How to get it |
|---|---|---|
| Own 8 (government) and own 9 (`agglvl_code` `94`-`96`) | A sum of `ownership_total` rows: exact quarterly; annual within 1 job, 1 establishment and $4 of pay | Recipe below |
| `USMSA`, `USCMS`, `USNMS` (`91`-`93`) | The in-US MSA and CSA totals and their complement: exact quarterly; annual within rounding of the means | Recipe below; `USNMS` = nation - `USMSA` |
| `lq_*` | Recomputable from the kept rows | `(cell / area total) / (national same ownership and industry / national total)`, joining `national_*` on `(ownership_code, industry_code)` |
| `oty_*` | Differences against the same key a year earlier. BLS's placeholder values (`100.0` from a 0 prior, a `-` prior as 0) are not reproduced: recomputed they are null | A self-join on the key with `year - 1` |
| Establishment size classes | A separate BLS product (Q1, private only, levels `21`-`28`, `61`-`64`), not in the single files or the lake | `https://data.bls.gov/cew/data/api/<year>/1/size/<size_code>.csv` |
| `disclosure_code`, `size_code`, `filename`, `agglevel_titles`, `size_titles` | Said by the null pattern, constant, or a function of year and grain | `duckdata.raw.bls.qcew` |

```sql
-- Government (own 8) by state: null unless every leaf ownership is published.
select year, quarter, area_code,
       case when count(*) = count(employment_month3) then sum(employment_month3) end as government_employment
from qcew.state_quarterly
where date = '2026-01-01' and aggregation_level = 'ownership_total' and ownership in ('federal', 'state', 'local')
group by all;

-- USMSA: all in-US metropolitan areas (csa_quarterly with in_us_total gives USCMS).
select date, sum(employment_month3)
from qcew.msa_quarterly
where aggregation_level = 'total' and in_us_total
group by 1;
```

Own 9 is the same with `('state', 'local', 'private')`; the national rows come from `national_quarterly`. A bare
`sum()` skips suppressed leaves: it reports DC's federal jobs alone as its government.

Also deliberately absent: a latest view (one `max(date)` filter); parent columns such as `sector_code` (null above
the sector, and only measures are nullable; the parent rule is in
[identifiers](identifiers_and_crosswalks.md#industry-industry_code)); `metro_code` on MicroSA tables (`C257A` and
`C368A` carry no CBSA code); filled suppressions, deflated wages and crosswalked areas or industries, which are
analysis. MSA-by-industry figures after 2025 Q2 are in CES State and Metro Area, or a sum of the MSA's counties
when every one is published.

## Null policy

- **Only measures are nullable**, in every table but `csa_*`; keys, codes, names, labels, flags and lineage are
  NOT NULL in the DDL. Nothing is filled, imputed or rebuilt.
- **Every measure null but establishments**: a suppressed cell (before 2004 its establishments are null too).
  1,733,947 of the 3,050,193 rows of 2026 Q1 (57%, 2026-08-28 release), 1,708,712 of them county rows.
- **Only the wage per job null**: published, with no employment to divide by (9,322 rows of 2026 Q1).
- The annual rule cannot tell 0 / 0 from a real $0 of pay: of the 6,688 such rows of 2025, 52 have employment in
  some month and no wages. They stay null.
- MSA, MicroSA and CSA tables have no null in 2025-2026.

## What a build guarantees

`just build bls qcew.<geography>_<grain>` builds each period of the files' current landings (or of the `--year`s
named), one transaction per period. A period that fails a check keeps its previous rows and the run exits 1. After a table's
periods, those that no current landing holds are deleted and `preliminary` is reset on all twelve tables, so building one
year or one table still turns the previous year final everywhere. Annual tables therefore need the quarterly file
in raw. The build does not compact: the ten tables laid out as merged files are merged out of band ([layout](#layout)).

| Check | Invariant |
|---|---|
| `unique_key` | One row per key |
| `labels_found` | Only measures are null (nothing in `csa_*`) |
| `effective_matches_period` | `dd_effective_date` follows the period ([rule](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md#lineage-columns)) |
| `rows_reconcile` | The period's keys are exactly raw's for the table's levels minus the fillers, with as many employment values as raw publishes |
| `levels_known` | Every `agglvl_code` of the period is mapped or left out |
| `disclosure_domain` | `disclosure_code` is null, `N` or `-` |
| `suppressed_zero` | An `N` row holds 0 in every measure the build nulls |

Accounting identities (own 8 = 1 + 2 + 3, in-US states = `US000`) are reference figures, not checks: they do not
hold in every vintage.

## Using the tables

**What adds up** (2026 Q1 `employment_month3`, 2026-08-28 release). Never add rows of two tables.

| Sum | Result |
|---|---:|
| `national_quarterly`, `aggregation_level = 'total'` | 154,771,941 |
| `national_quarterly` unfiltered (9 levels) | 1,392,168,672 |
| `state_quarterly` or `county_quarterly`, `aggregation_level = 'total' and in_us_total` | 154,771,941 |
| the same without `in_us_total` (PR and VI add 979,375) | 155,751,316 |
| `msa_quarterly`, `aggregation_level = 'total' and in_us_total` / `csa_quarterly`, `in_us_total` | 132,600,085 / 122,318,773 (BLS's `USMSA` / `USCMS`) |

- **A total is a row, not a sum.** Below `ownership_total`, suppressed children are null and sums of detail fall
  short (county `naics6` employment: 77.5% of the total). Establishments add up at every level.
- **An all-ownership figure for one industry is never a row.** Sum the leaf ownerships with
  `case when count(*) = count(x) then sum(x) end`, never a bare `sum(x)`.
- **`industry_code = '10'` is at two levels** (`total` and `ownership_total`): filter on `aggregation_level` or
  `ownership = 'all'`, never on the code alone.
- **`SS999` rows** ("Unknown Or Undefined", one per state) are county rows: counties add up to their state only
  with them. Filter `area_code not like '__999'` before ranking counties.
- **Government is an ownership** (`federal`, `state`, `local`), not `industry_code = '92'`.
- **Annual questions go to the annual tables**: four summed quarters mix published and suppressed cells. Annual
  means are rounded per row, so annual employment adds up across areas only to within a few jobs.
- **Compare a quarter with the same quarter a year earlier**: nothing is seasonally adjusted.
- **Re-aggregate a wage** as `sum(total_wages) / sum(employment)`, never `avg(avg_weekly_wage)`.
- **Metro codes are not stable across 2012/2013 and 2023/2024**, and other breaks (NAICS versions, Connecticut,
  MSA industry detail, pre-2001 suppression) are in
  [comparability](methodology_and_comparability.md#comparability-over-time).

### Layout

`incubator/V24` lays the tables out so that a query fixing `aggregation_level` reads few files and row groups: zstd,
files of about 20 MB, each insert sorted. Rewritten on 2026-12-11: 1,336 files and 6.65 GB became 403 files and
5.37 GB, the largest 20.9 MiB.

| Tables | Layout | What it prunes |
|---|---|---|
| `county_*` | A period's files sorted by `aggregation_level, area_code, ownership_code, industry_code`, row groups of 61,440 rows | One level, or one county within a level, is a few row groups of each period |
| `state_*`, `msa_*` | Partitioned by `aggregation_level`, sorted by `industry_code, area_code, ownership_code, year[, quarter]`, merged across periods | One level is its own files, a few for all of history; an industry or an area series is a few row groups of them |
| `national_*` | One file sorted by `aggregation_level, industry_code, ownership_code, year[, quarter]`, row groups of 20,000 | An industry or a level is one or two row groups |
| `csa_*`, `microsa_*` | One file sorted by `year[, quarter], area_code`, row groups of 20,000 | The latest period is one row group |

The merged layouts of every table but `county_*` hold only after an out-of-band compaction, which no build runs.
Until then a rebuilt period is its own files: on `state_*` and `msa_*` nine per period, one per level, each
holding one interleaved sorted run per writer thread. After any QCEW build, run for each of the ten tables (the
rewrite first, since `settle_qcew`'s `preliminary` reset can leave deleted rows in a merged file, which the merge
skips):

```sql
call ducklake_rewrite_data_files('lake', 'state_quarterly', schema => 'data.bls.qcew', delete_threshold => 0);
call ducklake_merge_adjacent_files('lake', 'state_quarterly', schema => 'data.bls.qcew'); -- again until it returns no rows
```

So **fix `aggregation_level`** (and `ownership_code` for an industry). A query without it reads every level: one
metro with no level filter reads all nine levels' files of `msa_*`.

**Joins** to the other `duckdata.data.bls` datasets:

| From | To | On | Caveat |
|---|---|---|---|
| `msa_*` | OEWS `metro` | `using (metro_code)`, never `area_code` | 393 of 393 metros match for May 2024 and 2025. Earlier years are on other delineations: fewer match and a matched code can cover other counties ([OEWS](../oews/clean_tables.md)) |
| `msa_*` | SAE `metro_*` | `using (metro_code)` | 393 of 393 from 2024; SAE history is on the July 2023 delineation throughout ([SAE](../sae/clean_tables.md)) |
| `state_*` | OEWS `state`, SAE `state_*` | `using (state_fips)` with `aggregation_level = 'total'` | QCEW has no Guam (`66`): 53 of OEWS's 54 |
| `national_*` sectors | OEWS `national_industry.naics_code` | Equal as written (`31-33`), excluding `99` | 19 of QCEW's 21 sector codes join: `92` has no OEWS code, and `99` is unclassified in QCEW but government in OEWS |
| `national_*` NAICS3-6 | OEWS `naics_code` | `rpad(industry_code, 6, '0') = naics_code` | OEWS publishes most detail only coarser: of the 2026 Q1 codes, 85 of 97 NAICS3, 224 of 309 NAICS4, 52 of 688 NAICS5 and 10 of 1,029 NAICS6 are in the May 2025 list |
| `national_quarterly` | CES `monthly` | `ces.date = qcew.date + interval (k - 1) month` for `employment_month<k>`, `not seasonally_adjusted`; CES `00000000` with `ownership = 'all'`, `05000000` with `'private'` | CES includes non-covered jobs and excludes agriculture and private households: March 2025 total nonfarm 157,540,000 against 154,686,369. Detailed industries: CES `naics_text` = private `industry_code`, all 706 CES industries with a `naics_code` from 2022 Q1 ([CES](../ces/clean_tables.md#joins)) |
| `county_*` | `state_*` | `(year[, quarter], state_fips, ownership_code, industry_code)` | Counties add up to the state only with `SS999` and where nothing is suppressed; before 2001 they fall short at `total` too ([facts](measured_file_facts.md#all-years-1990-2026)) |

HMDA and the raw `area_fips` forms are in
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#relationships-to-other-datasets).

## Reference figures a correct build reproduces

Each is tied to a number BLS publishes elsewhere; values are from the 2026-08-28 release.

| # | BLS source | Query | Value |
|---|---|---|---|
| 1 | [Q1 2026 County Employment and Wages](https://www.bls.gov/news.release/cewqtr.nr0.htm): 154.8 million, $1,654 | `select employment_month3, avg_weekly_wage from qcew.national_quarterly where date = '2026-01-01' and aggregation_level = 'total'` | 154,771,941; 1,654 |
| 2 | [Revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv), 2026 Q1 initial | same row: `establishments, employment_month1, employment_month2, total_wages` | 12,381,750; 154,172,010; 154,387,351; 3,320,292,610,180 |
| 3 | Revisions CSV, 2025 Q4 final | same, `date = '2025-10-01'`: `establishments, employment_month3, total_wages` | 12,289,703; 156,855,311; 3,202,364,987,825 |
| 4 | Revisions CSV, 2025 Q1-Q3 final | same, `date` `2025-01-01` / `04-01` / `07-01`: `establishments` | 11,963,690 / 12,038,828 / 12,159,477 |
| 5 | Revisions CSV, 2025 Q1 final | same, `date = '2025-01-01'`: `employment_month3, total_wages` | 154,686,369; 3,191,034,562,757 |
| 6 | [Annual averages 2025](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/2025/chart-data.htm), total | `select avg_employment, total_wages from qcew.national_annual where year = 2025 and aggregation_level = 'total'` | 155,732,363; 12,259,226,899,972 |
| 7 | Same, by ownership | `select ownership, avg_establishments, avg_employment from qcew.national_annual where year = 2025 and aggregation_level = 'ownership_total'` | private 11,806,967 / 133,160,274; federal 60,834 / 2,913,515; state 72,430 / 4,894,763; local 172,694 / 14,763,811 |
| 8 | [ENU0600010010](https://api.bls.gov/publicAPI/v1/timeseries/data/ENU0600010010) (California) | `employment_month1..3` of `state_quarterly`, `area_code = '06000'`, 2026 Q1, `total`; `avg_employment` of `state_annual` 2025 | 18,095,223 / 18,186,278 / 18,211,770; 18,210,243 |
| 9 | [ENU0607540010](https://api.bls.gov/publicAPI/v1/timeseries/data/ENU0607540010) (San Francisco weekly wage) | `avg_weekly_wage` of `county_quarterly`, `area_code = '06075'`, `total`, by `date`; `county_annual` 2025 | 4,472 / 3,395 / 3,461 / 3,773 (2025 Q1-Q4), 4,049 (2026 Q1); 3,776 |
| 10 | Q1 2026 release: "376 U.S. counties with annual average employment levels of 75,000 or more in 2025", Table 1 "377 largest counties" | `count(*)` of `county_annual` 2025, `total`, `avg_employment >= 75000`, `area_code not like '__999'`, with and without `in_us_total` | 376; 377 |
| 11 | The file's unadjusted over-the-year change for Licking County, OH (the release's adjusted figure is +3.6%) | `round_even(100.0 * (c.employment_month3 - p.employment_month3) / p.employment_month3, 1)`, `county_quarterly` `39089`, `total`, 2026 Q1 against 2025 Q1 | 5.5 (77,041 against 72,991) |
| 12 | Revisions CSV status | `year, preliminary, count(*)` over the six quarterly tables | 2026 true 3,050,193; every earlier year false |
