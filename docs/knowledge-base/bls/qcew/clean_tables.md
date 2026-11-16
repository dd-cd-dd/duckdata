# QCEW clean tables: how they are derived

Why `lake.data.bls.qcew` is twelve tables, the rules that turn a raw row into a clean one, and how to read the
result without double counting. Column by column they are in the [clean data dictionary](qcew_clean_data_dictionary.md);
the raw files in [qcew_data_dictionary.md](qcew_data_dictionary.md), and the measurements these rules rest on in
[measured_file_facts.md](measured_file_facts.md) (cited "facts" below). The build is `dd_clean/bls/_qcew.py`, the
DDL `incubator/V14__data_bls_qcew_by_geography.sql` (which drops V9's `quarterly` and `annual`); the patterns shared
with every other clean table are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md).

The lens is one table per geography BLS publishes and per grain, so that within a table areas are disjoint and
the only thing that nests is `aggregation_level`. Counts were measured on 2026-11-15 on a lake holding the 2025
quarterly file (Q1-Q4, final), the 2026 quarterly file (Q1, preliminary) and the 2025 annual file, all of the
2026-08-28 release. Raw now holds every yearly file of 1990-2026 (the earlier files fetched 2026-11-15): "Rows,
1990-2026" counts the raw rows the row rules of section 3 keep, measured on raw, which is what a build of every
period lands (`rows_reconcile` holds each period to exactly those rows). Tables are written `qcew.<table>` for
`lake.data.bls.qcew.<table>`.

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it (`agglvl_code`) | Rows, 2025-2026 | Rows, latest period | Rows, 1990-2026 |
|---|---|---|---|---:|---:|---:|
| `national_quarterly` | The nation by ownership and industry, a quarter | `(year, quarter, ownership_code, industry_code)` | quarterly `10`-`18` | 22,413 | 4,483 (2026 Q1) | 624,228 |
| `state_quarterly` | A state (or DC, PR, VI) by ownership and industry | `(year, quarter, area_code, ownership_code, industry_code)` | `50`-`58` | 681,405 | 136,317 | 17,958,893 |
| `county_quarterly` | A county (or a state's unknown-county remainder) by ownership and industry | same | `70`-`78` | 14,525,515 | 2,908,274 | 315,429,385 |
| `msa_quarterly` | A metropolitan area's total; by ownership and industry through 2025 Q2 | same | `40`-`48` | 1,138,546 | 393 | 61,776,425 |
| `microsa_quarterly` | A micropolitan area's total | `(year, quarter, area_code)` | `80` | 2,710 | 542 | 81,858 |
| `csa_quarterly` | A combined statistical area's total | `(year, quarter, area_code)` | `30` | 920 | 184 | 20,408 |
| `national_annual` | The nation's annual averages by ownership and industry | `(year, ownership_code, industry_code)` | annual `10`-`18` | 4,492 | 4,492 (2025) | 156,097 |
| `state_annual` | A state's annual averages | `(year, area_code, ownership_code, industry_code)` | `50`-`58` | 136,719 | 136,719 | 4,493,144 |
| `county_annual` | A county's annual averages | same | `70`-`78` | 2,947,425 | 2,947,425 | 79,921,674 |
| `msa_annual` | A metropolitan area's annual averages (industry detail through 2024) | same | `40`-`48` | 393 | 393 | 15,409,844 |
| `microsa_annual` | A micropolitan area's annual averages | `(year, area_code)` | `80` | 542 | 542 | 20,329 |
| `csa_annual` | A CSA's annual averages | `(year, area_code)` | `30` | 184 | 184 | 5,056 |

Rows per quarter:

| Table | 2025 Q1 | 2025 Q2 | 2025 Q3 | 2025 Q4 | 2026 Q1 |
|---|---:|---:|---:|---:|---:|
| `national_quarterly` | 4,486 | 4,485 | 4,483 | 4,476 | 4,483 |
| `state_quarterly` | 136,278 | 136,258 | 136,262 | 136,290 | 136,317 |
| `county_quarterly` | 2,900,811 | 2,903,250 | 2,905,356 | 2,907,824 | 2,908,274 |
| `msa_quarterly` | 568,517 | 568,850 | 393 | 393 | 393 |
| `microsa_quarterly` | 542 | 542 | 542 | 542 | 542 |
| `csa_quarterly` | 184 | 184 | 184 | 184 | 184 |

The six quarterly tables hold 16,371,509 rows = 17,690,239 raw rows - 1,316,380 `-` fillers - 2,060 published
all-zero MSA rows - 290 rollup rows (58 a quarter). The six annual tables hold 3,089,755 = 3,089,813 - 58.
Areas, 2026 Q1: 53 states, 3,275 county rows (3,224 counties and 51 `SS999`), 393 MSAs, 542 MicroSAs, 184 CSAs.

**The latest data**, one query per table. The latest quarter (2026 Q1) and the latest year of annual averages
(2025) are different periods; there is no latest view:

```sql
from qcew.national_quarterly where date = (select max(date) from qcew.national_quarterly);  -- 4,483 rows
from qcew.state_quarterly    where date = (select max(date) from qcew.state_quarterly);     -- 136,317
from qcew.county_quarterly   where date = (select max(date) from qcew.county_quarterly);    -- 2,908,274
from qcew.msa_quarterly      where date = (select max(date) from qcew.msa_quarterly);       -- 393
from qcew.microsa_quarterly  where date = (select max(date) from qcew.microsa_quarterly);   -- 542
from qcew.csa_quarterly      where date = (select max(date) from qcew.csa_quarterly);       -- 184
from qcew.national_annual    where year = (select max(year) from qcew.national_annual);     -- 4,492
from qcew.state_annual       where year = (select max(year) from qcew.state_annual);        -- 136,719
from qcew.county_annual      where year = (select max(year) from qcew.county_annual);       -- 2,947,425
from qcew.msa_annual         where year = (select max(year) from qcew.msa_annual);          -- 393
from qcew.microsa_annual     where year = (select max(year) from qcew.microsa_annual);      -- 542
from qcew.csa_annual         where year = (select max(year) from qcew.csa_annual);          -- 184
```

Add `aggregation_level = 'total'` for an area's (or the nation's) total; MicroSA and CSA rows are all totals.
`preliminary` says which rows BLS will still revise: true on all 3,050,193 rows of 2026 Q1, false on every 2025
row, quarterly and annual.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Shape | **One table per geography (national, state, county, MSA, MicroSA, CSA) and grain (quarterly, annual)** | V9's one table per grain double counted on any unfiltered sum: 2026 Q1 `month3_emplvl` over every raw row is 31.1x the nation, and V9's own national-total filter still 3.1x through the ownership rollups. Every area type overlaps another (states = counties; MSAs inside CSAs; PR in states but not the nation); within one type areas are disjoint ([facts](measured_file_facts.md#3-what-nests)) |
| What nests | **`aggregation_level` and nothing else** | Within a geography BLS's levels form one chain: all ownerships (`total`) > each leaf ownership (`ownership_total`) > domain > supersector > sector > NAICS3-6. Each level partitions the one above, and the leaf ownerships 1, 2, 3, 5 are disjoint. The all-ownership total is labelled `total` so the obvious filter gives it: it is never suppressed, while `ownership_total` sums short (2026 Q1 states 155,583,221 against 155,751,316, 6 of 211 rows suppressed) |
| Geography rather than an area table plus industry tables | **Split by geography; MicroSA and CSA tables are totals only** | A table mixing area types needs `area_type` beside `aggregation_level`. BLS defines no detail level for CSAs or MicroSAs (`30`, `80` only) |
| Grains | **Quarterly and annual apart** | Annual disclosure is its own and stricter (172,110 annual `N` cells of 2025 have a published quarter; no published annual cell has an `N` quarter), and annual pay uses unrounded means |
| MSA detail | **Kept through 2025 Q2** | BLS stopped levels `41`-`48` from 2025 Q3 ([facts](measured_file_facts.md#6-between-periods)); earlier years hold them |
| Rollups | **Ownerships 8 and 9 and `USMSA`, `USCMS`, `USNMS` left in raw** | Each is a sum of rows the tables hold, exactly in every quarter (section 4 reproduces all 55 + 3 rows a quarter); kept, they would be a second chain beside `aggregation_level` |
| Fillers | **Drop `-` rows and, quarterly, published rows whose 8 measures are all 0** | Neither is a cell: `-` fills each year's rectangle, the 2,060 all-zero MSA rows of 2025 Q1 are fillers without the dash. Kept as nulls they would read as suppression. Annual all-zero rows are real (means round to 0) |
| Suppression | **Keep the row; null every measure but the establishment count** | `N` rows hold 0 in every other measure; the count is real from 2004 and adds up through suppression. No `suppressed` flag: it equals "employment is null" |
| Codes and labels | **Codes verbatim (`area_code`, `ownership_code`, `industry_code`, `agglvl_code`); `ownership` and `aggregation_level` as `Literal` labels** | Codes join back to raw unchanged; the labels replace V9's `ownership_name`, `industry_level` and `area_type` |
| PR and VI | **`in_us_total` on every sub-national table** | With it each area type adds up to the national row: states and counties 154,771,941 = `US000`, MSAs 132,600,085 = `USMSA`, CSAs 122,318,773 = `USCMS` (2026 Q1) |
| `state_fips`, `metro_code`, `date` | **On the tables where they are exact** | `state_fips` on state and county tables (`SS999` included); `metro_code`, the 5-digit CBSA code under OEWS's name, on MSA tables (not MicroSA: `C257A`, `C368A` carry no CBSA code); `date` on quarterly tables |
| Parent columns | **None** | A `sector_code` would be null on the `total` to `supersector` rows, and only measures are nullable. The parent rule is in [identifiers](identifiers_and_crosswalks.md#industry-industry_code) |
| `preliminary` | **On every table: `year >= max(year)` of the quarterly single file** | A year is final once a later year's quarterly file exists ([methodology](methodology_and_comparability.md#revisions)); derived from which files raw holds, not a calendar. Kept current on every table by every build (section 6) |
| Nullable measures | **Every table but `csa_*`** | No CSA total is suppressed in any file of 1990-2026; one MicroSA total is, in 2001-2003 ([facts](measured_file_facts.md#7-older-files)) |
| Metro and CSA rows before 2024 | **Kept as published, on their year's delineation; no `delineation` column** | It is a function of `year`: one code set per delineation and level in every file of 1990-2026 (section 7); a column would repeat `year` and change V14 |
| Grain of a build | **A quarterly table one `(year, quarter)` per transaction, an annual one a `year`** | A whole county year read and sorted at once peaked at 8 GB; a quarter is a quarter of that. A yearly file restates all its quarters, so a year is built as its quarters in order |

## 2. Which raw row lands in which table

The table is a function of `agglvl_code` alone (`QCEW_LEVELS`, 38 codes); the rollups `91`-`96` (`QCEW_LEFT_OUT`)
land in none, and the build refuses a period holding any other code.

| `agglvl_code` | Table | `aggregation_level` | `ownership_code` | 2026 Q1 rows | 2026 Q1 `employment_month3`, summed |
|---|---|---|---|---:|---:|
| `10` | `national` | `total` | `0` | 1 | 154,771,941 |
| `11`-`18` | `national` | `ownership_total`, `domain`, `supersector`, `sector`, `naics3`-`naics6` | `1`, `2`, `3`, `5` | 4,482 | 154,771,941 at `ownership_total` and `domain`; 154,447,233 at `naics6` |
| `50` / `51`-`58` | `state` | `total` / as above | `0` / `1`, `2`, `3`, `5` | 53 / 136,264 | 155,751,316 (in US 154,771,941) |
| `70` / `71`-`78` | `county` | same | same | 3,275 / 2,904,999 | 155,751,316; 120,684,645 at `naics6` |
| `40` / `41` / `42`-`48` | `msa` | same | same / `5` only | 393 / none from 2025 Q3 | 133,505,291 (in US 132,600,085) |
| `80` | `microsa` | (no column) | (no column) | 542 | 10,717,842 (in US 10,695,462) |
| `30` | `csa` | (no column) | (no column) | 184 | 123,246,359 (in US 122,318,773) |
| `91`, `92`, `93` | left out: `USMSA`, `USCMS`, `USNMS` | | `0` | 3 | 132,600,085; 122,318,773; 22,171,856 |
| `94`, `95`, `96` | left out: own 9 at `US000`, own 8 at `US000` and by state | | `9`, `8` | 55 | |

Establishment size classes (`21`-`28`, `61`-`64`) are not in the single files: a separate first-quarter product
(section 4).

## 3. Decode rules

Per period of a yearly file (a `(year, qtr)` of `qtrly_singlefile`, a `year` of `annual_singlefile`):

| Output | Quarterly | Annual |
|---|---|---|
| Rows | The table's `agglvl_code`s, without `disclosure_code = '-'` and without published rows whose 8 measures are all 0 | The table's `agglvl_code`s, without `-` |
| Establishments | As published; null on `N` rows before 2004 (`ESTABLISHMENTS_DISCLOSED_FROM`), where BLS zero-fills it | Same |
| Employment, wages, UI taxable wages, contributions | Null on `N` rows, else as published (a 0 is a real 0) | Same |
| Wage per job | `avg_weekly_wage` also null when the three months sum to 0 (BLS writes 0) | `avg_weekly_wage`, `avg_annual_pay` also null when `avg_employment` and `avg_annual_pay` are both 0 |
| `ownership` | `0` `all`, `1` `federal`, `2` `state`, `3` `local`, `5` `private` | Same |
| `aggregation_level` | The full `agglvl_code` looked up (`x0` `total`, `x1` `ownership_total`, `x2` `domain`, `x3` `supersector`, `x4` `sector`, `x5`-`x8` `naics3`-`naics6`), never its digits alone or the code length | Same |
| `in_us_total` | States and counties: `left(area_code, 2) not in ('72', '78')`; CBSAs and CSAs: the state list of the title (`, TX MSA`, `, GA-AL CSA`) holds neither `PR` nor `VI` | Same |
| `metro_code` | `substr(area_code, 2) \|\| '0'` for `C` + 4 digits | Same |
| `area_name` | `area_title` without ` -- Statewide`, `, not unknown`, ` MSA`, ` MicroSA`, ` CSA`, ` Combined Statistical`: the code's current or last BLS title for every year, place and state list included, so for a code on an earlier delineation the name can be wrong (`C4154` `Salisbury, MD` covers Sussex County, DE in 2013-2023). In 52 code-and-delineation cases the raw suffix names the other area type (1990-2023 MSA `C1906` is titled `Cumberland, MD-WV MicroSA`); the table says the type. Identify a metro by `(area_code, delineation)`, not by name | Same |
| `industry_name` | `industry_title` without `^(NAICS\d* )?[0-9-]+ ` (`NAICS12 21111 Oil and gas extraction` -> `Oil and gas extraction`) | Same |
| `preliminary` | `year >= max(year)` of the quarterly single file | Same |
| Lineage | The raw data row's `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at`, unchanged; the titles contribute none | Same |

A code no rule knows (an untitled area, an `own_code` outside the five, a CBSA title whose state list does not
parse) keeps its row with a null, which `labels_found` refuses: nothing is guessed. Names are the current vintage
of the title tables, applied when a period is built; the title list is not unique by name (`Park County, Montana`
is `30067` and `30901`), so the code is the key.

## 4. What is not carried, and how to recompute it

| Raw rows or columns | Why | How to get it |
|---|---|---|
| `agglvl_code` `94`-`96` (own 8, 9) | A sum of `ownership_total` rows: exact quarterly, published exactly when every leaf is (VI has no local government: its own 8 is federal + state); annual within 1 job, 1 establishment and $4 of pay | `select year, quarter, area_code, case when count(*) = count(employment_month3) then sum(employment_month3) end from qcew.state_quarterly where aggregation_level = 'ownership_total' and ownership in ('federal', 'state', 'local') group by all` (own 8; national the same on `national_quarterly`; own 9 with `('state', 'local', 'private')`). It equals raw on all 265 level-`96` rows of 2025 Q1-2026 Q1, nulls included (`11000`, `46000`, `56000`). A bare `sum()` skips the null leaves and reports DC's federal jobs alone as its government |
| `agglvl_code` `91`-`93` | The in-US MSA and CSA totals, and `US000` - `USMSA`: exact quarterly; annual within 6 establishments and 3 jobs | `select date, sum(employment_month3) from qcew.msa_quarterly where aggregation_level = 'total' and in_us_total group by 1` (`USMSA`); `csa_quarterly` with `in_us_total` (`USCMS`); `USNMS` = nation - `USMSA` |
| `disclosure_code` | `-` rows dropped; `N` is "employment is null" | The null pattern |
| `lq_*` (8 quarterly, 7 annual) | Recompute from the kept levels within 0.0051 on all but 3 rows of 2026 Q1 (the misses are rollup levels) | `(cell / area total) / (national same ownership and industry / national total)`, joining `national_*` on `(ownership_code, industry_code)` |
| `oty_*` (16 quarterly, 14 annual) | Exact differences against the same key a year earlier. BLS's `-` prior as 0 and `100.0` from a 0 prior do not survive: recomputed they are null | A self-join on the key with `year - 1`; the 2025 change needs the 2024 file built |
| `size_code`, `filename` | `0` on every row; a function of year and grain | |
| `agglevel_titles`, `size_titles` | `aggregation_level` is the lookup; size is constant | `lake.raw.bls.qcew` |
| Establishment size classes | A separate BLS product: Q1 of each year, private only, at levels `21`-`28` and `61`-`64`; 2026 Q1 is published. Not in the single files or the lake | `https://data.bls.gov/cew/data/api/<year>/1/size/<size_code>.csv`; a size table would be its own fetch and build |

Nothing of the MSA detail is lost: from 2025 Q3 it exists only as `-` rows. MSA-by-industry figures after 2025 Q2
are in CES State and Metro Area, or a sum of the MSA's counties when every one is published.

## 5. Null policy and metadata

- **Nullable: the measures only**, in every table but `csa_*`. A null is "BLS published no number": a suppressed
  cell (every measure but its establishment count; that too before 2004), or a wage per job with no employment to
  divide by. Nothing is filled, imputed or rebuilt.
- **Everything else is NOT NULL**, enforced by V14's DDL: keys, codes, names, labels, flags and lineage.
- Nulls in the latest data:

| Pattern | Meaning | 2026 Q1 rows | 2025 annual rows |
|---|---|---:|---:|
| Every measure null but establishments | Suppressed (`N`) | 1,733,947 (county 1,708,712, state 24,612, national 623) | 1,860,356 (county 1,831,559, state 28,130, national 667) |
| Only the wage per job null | Published, no employment to divide by | 9,322 (county 8,667, state 629, national 26) | 6,688 (county 6,294, state 382, national 12) |

  MSA, MicroSA and CSA tables have no null in these periods. The annual rule cannot tell 0 / 0 from a real $0: 52
  of the 6,688 have employment in some month and no wages. The 12-month sum is in the quarterly file only, and
  reading it would couple the two builds, so they stay null.
- **Lineage**: `dd_effective_date` is the first of the period's scheduled release month (2025 Q1 `2025-08-01`, Q2
  `2025-12-01`, Q3 `2026-03-01`, Q4 and annual `2026-06-01`, 2026 Q1 `2026-08-01`); `dd_as_at_date` the file's
  `Last-Modified` (2026-08-21 for all three); `dd_sourced_at` the fetch, never the build's clock.

## 6. What a build guarantees

`dd-clean bls build qcew.<geography>_<grain>` builds each period raw holds (or each period of the `--year`s
named), one transaction per period: `build_qcew` reads only the table's levels of the period, `write_qcew`
collects the frame once, runs `qcew_checks` on it and replaces the period. A period that fails keeps its previous
rows; the others still land and the run exits 1. A period with no row for the table fails too (`nothing to
write`): no period of 1990-2026 does, as every level of every table has rows in every year.

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | One row per key | A title fanning a join out; a cell twice in raw |
| `labels_found` | Only measures are null (nothing in `csa_*`) | An unknown `own_code`, an untitled code, a CBSA title that does not parse, an MSA code that is not `C` + 4 digits, a suppressed CSA total |
| `effective_matches_period` | `dd_effective_date` is the first of August, December, March + 1 or June + 1 for Q1-Q4, June + 1 for annual | A file stamped by another rule |
| `rows_reconcile` | The period's keys are exactly raw's for the table's levels minus the fillers (told apart in SQL, not by the build's polars), with as many employment values as raw publishes | A row lost or extra; a published value nulled |
| `levels_known` | Every `agglvl_code` of the period is mapped or left out | A new BLS level no table would take |
| `disclosure_domain` | `disclosure_code` is null, `N` or `-` | A new marker read as published |
| `suppressed_zero` | An `N` row holds 0 in every measure the build nulls (its establishments too before 2004) | A suppressed row carrying values the null rule would discard |

**Then the table is settled** (`settle_qcew`, one transaction, after the table's periods, whatever failed): a
period raw no longer holds is deleted from it, and `preliminary` is reset on every row of all twelve tables where
it is stale. So `--year 2027` or a run naming one table still turns 2026 final everywhere, each change printing
its rows (`lake.data.bls.qcew.county_annual preliminary reset 2,947,425 rows`). Annual tables therefore need the
quarterly file in raw: without it their build fails, saying so.

Accounting identities (own 8 = 1 + 2 + 3, in-US states = `US000`) are reference figures, not asserts: they do not
hold in every vintage. Memory is bounded by a county quarter (2.9M rows): one build of `qcew.county_quarterly`
over its 5 quarters peaks at 4.1 GB RSS in 23 s, all twelve tables in one run at 4.1 GB in 68 s (measured
2026-11-15).

## 7. Using the tables

**What adds up** (2026 Q1 `employment_month3`, 2025 `avg_employment`; never add rows of two tables):

| Sum | Result | BLS's figure |
|---|---:|---|
| `national_quarterly`, `aggregation_level = 'total'` | 154,771,941 | 154.8 million (release) |
| the same unfiltered (9 levels) | 1,392,168,672 | |
| `national_quarterly`, `industry_code = '10'` | 309,543,882: code 10 is at `total` (ownership 0) and `ownership_total` (1, 2, 3, 5). Filter `ownership = 'all'` or `aggregation_level = 'total'`, never `industry_code = '10'` alone (2025 national annual: 311,464,726) | |
| `state_quarterly` or `county_quarterly`, `aggregation_level = 'total' and in_us_total` | 154,771,941 | `US000` |
| the same without `in_us_total` | 155,751,316 (PR and VI add 979,375) | |
| `county_quarterly` unfiltered | 1,288,154,114 | |
| `msa_quarterly`, `aggregation_level = 'total' and in_us_total` | 132,600,085 | `USMSA`; in 2025 Q2 all levels sum to 781,965,755 and the total in US to 134,171,554 = `USMSA`: the level filter matters whenever MSA detail exists |
| `csa_quarterly`, `in_us_total` | 122,318,773 | `USCMS` |
| `national_quarterly`, `ownership = 'private'`, by `aggregation_level` | 132,003,896 at all eight levels (no national private cell is suppressed) | |
| `national_annual`, `aggregation_level = 'total'` | 155,732,363 | 155.7 million |
| `state_annual`, `total and in_us_total` / `county_annual` the same | 155,732,364 / 155,732,376: annual means are rounded per row | |
| `msa_annual` / `csa_annual`, `in_us_total` | 133,540,133 / 123,221,118 | `USMSA` 133,540,136 / `USCMS` 123,221,115 |

- **A total is a row, not a sum.** Below `ownership_total`, suppressed children are null and sums of detail fall
  short (county `naics6`: 77.5% of the total; establishments still add to 12,437,573 at every level). An
  all-ownership figure for one industry is never a row; a sum of the leaf ownerships stands for it only when none
  is null: `case when count(*) = count(x) then sum(x) end`, never a bare `sum(x)` (11,100 of 64,838 county x
  sector keys of 2026 Q1 have a suppressed ownership beside a published one).
- **`SS999` rows** ("Unknown Or Undefined", 51 areas, 5,836,095 jobs) are county rows: counties add up to their
  state only with them. Filter `area_code not like '__999'` before ranking counties: the 377 counties of 2025 with
  75,000 or more jobs are 376 with `in_us_total`.
- **Government is an ownership**, not `industry_code = '92'`: in 2026 Q1 federal + state + local
  `ownership_total` is 22,768,045 jobs (BLS's own-8 row), public administration 7,662,799 of them.
- **Annual questions go to the annual tables**: four summed quarters mix published and suppressed cells.
- **Compare a quarter with the same quarter a year earlier**: nothing is seasonally adjusted, and the national
  average weekly wage runs $1,592, $1,436, $1,459, $1,569 through 2025.
- **Averages of averages mislead**: re-aggregate a wage as `sum(total_wages) / sum(...)`, never `avg(avg_weekly_wage)`.
- **`preliminary`** marks the latest quarterly year and, until the next Q1 file, its annual averages.
- **History**: MSA industry detail exists only before 2025 Q3; Connecticut is planning regions from 2024; NAICS
  versions change in 2007, 2011, 2017 and 2022; government detail opens up from 2022; before 2001 a missing cell is
  "no cell or suppressed" ([comparability](methodology_and_comparability.md#comparability-over-time)).
- **Metros are on their year's delineation.** MSA, MicroSA and CSA rows are as BLS published them for the data
  year, and a `C` or `CS` code means different counties on each side of 2012/2013 and 2023/2024:

  | Years | Delineation | MSAs | MicroSAs | CSAs |
  |---|---|---:|---:|---:|
  | 1990-2012 | Dec 2003 | 369 | 578 | 123 |
  | 2013-2023 | Feb 2013 | 388 | 541 | 169 |
  | 2024 on | Jul 2023 | 393 | 542 | 184 |

  Name it with `case when year < 2013 then '2003-12' when year < 2024 then '2013-02' else '2023-07' end as
  delineation`, join year over year on `(area_code, delineation)`, and join SAE metros only within a matching
  delineation. OEWS has its own vintages, so do not label OEWS years with this expression: May 2011-2014 are on
  the earlier OMB delineation with 21 New England NECTAs (350 of 380 metros in QCEW's Dec 2003 set, 343 in Feb
  2013), May 2015-2023 on Feb 2013 except the same 21 NECTAs (373 of 394-396), May 2024-2025 on Jul 2023 (393 of
  393). Exact metro joins to OEWS hold only from 2024 on (the joins table below). `C4154` (Salisbury) averages 50,721 jobs in 2012 and 143,489 in 2013, 168,243 in 2023 and
  53,103 in 2024: the same code, other counties. A consistent metro series across delineations must be rebuilt
  from counties with one vintage of BLS's crosswalk: analysis, not cleaning.
- **Two state-quarters carry wages their counties do not.** New Jersey (`34000`) 1995 Q1 and Maryland (`24000`)
  1999 Q1 total wages are about $54B and $18B above their counties' sum: NJ $83.1B against $29.5B in its
  counties and $28-33B in its other 1995 quarters, MD $36.4B against $18.4B. As BLS published them, they inflate
  those states' and the nation's (`US000` wages are the sum of the states) 1995 and 1999 Q1 and annual wages and
  pay: NJ `avg_annual_pay` 33,412 / 49,313 / 35,954 in 1994-1996, MD 33,443 / 42,030 / 36,438 in 1998-2000.

**Joins** to the other `lake.data.bls` datasets (measured on the clean `oews.*` and `ces.*` tables on 2026-11-16;
OEWS May 2011-2025, CES 1939-01 to 2026-10):

| From | To | On | Where it does not line up |
|---|---|---|---|
| `msa_*` | OEWS `metro` | `using (metro_code)`, never `area_code` | 393 of 393 May 2024 and 2025 metros match (0 on `area_code`). QCEW year Y against OEWS May Y matches 350 of OEWS's 380 in 2011-2012, 343 of 380 in 2013-2014 and 373 of 394-396 in 2015-2023: OEWS's 21 New England NECTAs never match, and the rest are codes OMB changed between OEWS's vintage and QCEW's delineation. A code matched before 2024 can cover other counties (Salisbury 41540: OEWS 0.35 of QCEW in May 2013-2014) |
| `state_*` | OEWS `state` | `using (state_fips)` with `aggregation_level = 'total'` | 53 of OEWS's 54 in every year 2011-2025: QCEW has no Guam (`66`) |
| `national_*` sectors | OEWS `national_industry.naics_code` | Equal as written (`31-33`) | 20 of 21 2026 Q1 codes are equal, but QCEW `99` is Unclassified and OEWS `99` government (OEWS designation): 19 match. QCEW `92` has no OEWS code |
| `national_*` NAICS3-6 | OEWS `naics_code` | `rpad(industry_code, 6, '0') = naics_code` | Distinct 2026 Q1 national codes found in the OEWS May 2025 industry list: NAICS3 85 of 97 (`999` falsely, as `99`), NAICS4 224 of 309, NAICS5 52 of 688, NAICS6 10 of 1,029 (40 under `rpad`, but 30 of those are OEWS NAICS5 codes: `237130` is `23713`); the rest OEWS publishes only coarser |
| `national_quarterly` | CES `monthly` | `ces.date = qcew.date + interval (k - 1) month` for `employment_month<k>`, `not seasonally_adjusted`; CES `00000000` total nonfarm with `ownership = 'all'`, `05000000` total private with `'private'` | CES includes non-covered jobs and excludes agriculture and private households: March 2025 CES total nonfarm 157,540,000 against 154,686,369, private 133,646,000 against 131,752,512, government 23,894,000 against federal + state + local 22,933,857. All 435 QCEW months of 1990-01 to 2026-03 have their CES month. Detailed industries join CES `naics_text` (`naics_code` for the three hyphenated sectors) to private (`ownership_code = '5'`) `industry_code`: all 706 CES industries with a `naics_code` match every month from 2022 Q1 (706 of the 2,069 private sector-to-NAICS6 codes of 2026 Q1), 619-628 a quarter in 1990-2021, when QCEW was on older NAICS editions ([CES](../ces/clean_tables.md#joins)). CES's other 144 industries (lists, partials, aggregates) need a map |
| `county_*` | `state_*` | `(year[, quarter], state_fips, ownership_code, industry_code)` | Counties add up to the state only with `SS999` and where nothing is suppressed. Before 2001 counties fall short of their state at `total` (no `SS999` rows, suppressed cells absent): 1.54% of annual wages in 1990, 1.61% in 1995 without New Jersey (3.20% with it, history above), 2.51% in 2000; 0.01% in 2001 |

More crosswalks (SAE, HMDA, the raw `area_fips` of other programs) are in
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#relationships-to-other-datasets).

## 8. Rejected and deliberately not done

- **One table per grain with `area_type`** (V9): double counts unless two type columns are fixed.
- **The rollups `91`-`96` as rows, or as `rollup_*` tables**: a second chain; recipes instead (section 4).
- **A latest view or table**: one `max(date)` filter; a view would have to be kept in step with every build.
- **Parent columns** (`sector_code`): null on the levels above the sector, and only measures are nullable.
- **`lq_*`, `oty_*`, a `suppressed` flag, the disclosure code**: recomputable or said by the null pattern.
- **Long by month or measure, published rows only, `-` rows as null rows**: 3x rows, or real establishment
  counts lost, or fillers that read as suppression.
- **A `metro_code` on MicroSA tables**: two MicroSA codes carry no CBSA code, and OEWS has no MicroSA table.
- **Reading the quarterly 12-month sum into the annual build** to tell the 52 real $0 annual pays: it would
  couple the two builds for 52 rows.
- **Filled suppressions, deflated wages, crosswalked areas or industries**: analysis, not cleaning.

## 9. Verified and not verified

| Claim | Status |
|---|---|
| The 2025-2026 row counts and the reference figures not marked "on raw" | Re-measured on the built tables on 2026-11-15 |
| The rules a history build relies on | Seeded and unit-tested in `test_clean_qcew.py`: MSA detail before 2025 Q3, establishments nulled before 2004 and checked, a suppressed 2001-2003 MicroSA, VI areas, NAICS12 titles, one code built as an MSA in 1990-2023 and a MicroSA from 2024 under its one current title |
| Earlier years | Every yearly file of 1990-2024 is landed in raw and was measured there ([facts](measured_file_facts.md#7-older-files)). Built into the lake on 2026-11-15 for 1990, 2001, 2012, 2013, 2023 and 2024, all twelve tables: 180 periods, each passed `qcew_checks`, no null outside the measures (34 min, 4.0 GB peak RSS). The other years build by the same rules; their row counts in the first table are measured on raw. In 1990-2000 a `-` row also stands for a suppressed cell, which the build drops as a non-cell: a cell absent from those years is "no cell or suppressed", and the 1990 tables hold no null measure at all |
| `preliminary` across a year roll | Tested on seeded rows; on a copy of this lake re-flagging every 2025 row of the twelve tables took 8.4 s at 2.6 GB |
| The OEWS and CES joins | Re-measured on 2026-11-16 against the clean OEWS (May 2011-2025) and CES (to 2026-10) tables of the main lake: the earlier figures from the cached `oe.area`/`oe.industry` and CES files reproduce; NAICS6 is 10 of 1,029 once the 30 hits on OEWS NAICS5 codes are dropped |

## 10. Reference figures a correct build reproduces

| # | BLS source | Query | Value |
|---|---|---|---|
| 1 | [Q1 2026 County Employment and Wages](https://www.bls.gov/news.release/cewqtr.nr0.htm): 154.8 million, $1,654 | `select employment_month3, avg_weekly_wage from qcew.national_quarterly where date = '2026-01-01' and aggregation_level = 'total'` | 154,771,941; 1,654 |
| 2 | [Revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv), 2026 Q1 initial | same row: `establishments, employment_month1, employment_month2, total_wages` | 12,381,750; 154,172,010; 154,387,351; 3,320,292,610,180 |
| 3 | Revisions CSV, 2025 Q4 final | same, `date = '2025-10-01'`: `establishments, employment_month3, total_wages` | 12,289,703; 156,855,311; 3,202,364,987,825 |
| 4 | Revisions CSV, 2025 Q1-Q3 final | same, `date` `2025-01-01` / `04-01` / `07-01`: `establishments` | 11,963,690 / 12,038,828 / 12,159,477 |
| 5 | Revisions CSV, 2025 Q1 final | same, `date = '2025-01-01'`: `employment_month3, total_wages` | 154,686,369; 3,191,034,562,757 |
| 6 | [Annual averages 2025](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/2025/chart-data.htm), total | `select avg_employment, total_wages from qcew.national_annual where year = 2025 and aggregation_level = 'total'` | 155,732,363; 12,259,226,899,972 |
| 7 | Same, by ownership | `select ownership, avg_establishments, avg_employment from qcew.national_annual where year = 2025 and aggregation_level = 'ownership_total'` | private 11,806,967 / 133,160,274; federal 60,834 / 2,913,515; state 72,430 / 4,894,763; local 172,694 / 14,763,811 (establishments sum to the chart's 12,112,925; the total row says 12,112,924) |
| 8 | [ENU0600010010](https://api.bls.gov/publicAPI/v1/timeseries/data/ENU0600010010) (California) | `employment_month1..3` of `state_quarterly`, `area_code = '06000'`, 2026 Q1, `total`; `avg_employment` of `state_annual` 2025 | 18,095,223 / 18,186,278 / 18,211,770; 18,210,243 |
| 9 | [ENU0607540010](https://api.bls.gov/publicAPI/v1/timeseries/data/ENU0607540010) (San Francisco weekly wage) | `avg_weekly_wage` of `county_quarterly`, `area_code = '06075'`, `total`, by `date`; `county_annual` 2025 | 4,472 / 3,395 / 3,461 / 3,773 (2025 Q1-Q4), 4,049 (2026 Q1); 3,776 |
| 10 | Q1 2026 release: "376 U.S. counties with annual average employment levels of 75,000 or more in 2025", Table 1 "377 largest counties" | `count(*)` of `county_annual` 2025, `total`, `avg_employment >= 75000`, `area_code not like '__999'`, with and without `in_us_total` | 376 (377) |
| 11 | BLS's `USMSA` and `USCMS` rows (raw `91`, `92`) | section 4 recipes | Equal in all five quarters; 2026 Q1 132,600,085 and 122,318,773, 2025 Q2 134,171,554 and 123,853,054 |
| 12 | The file's unadjusted OTY for Licking County, OH (the release's adjusted figure is +3.6%) | `round_even(100.0 * (c.employment_month3 - p.employment_month3) / p.employment_month3, 1)`, `county_quarterly` `39089`, `total`, 2026 Q1 against 2025 Q1 | 5.5 (77,041 against 72,991) |
| 13 | National private partitions at every level | `select aggregation_level, sum(employment_month3) from qcew.national_quarterly where date = '2026-01-01' and ownership = 'private' group by 1` | 132,003,896 at all eight levels |
| 14 | BLS's own-8 rows (raw `96`) | section 4 recipe on `state_quarterly` | 265 of 265 equal in 2025 Q1-2026 Q1; null for `11000`, `46000`, `56000`; `78000` 10,476 in 2026 Q1 |
| 15 | OEWS May 2025 metro list | distinct `metro_code` of `msa_quarterly` 2026 Q1 against OEWS metros | 393; 393 match |
| 16 | Revisions CSV status | `year, preliminary, count(*)` over the six quarterly tables | 2026 true 3,050,193; 2025 false 13,321,316; every earlier year false (2024: 14,455,734); every annual row false |
| 17 | The delineations (section 7) | `select year, count(distinct area_code) from qcew.msa_annual where aggregation_level = 'total' group by year` | 369 (1990-2012), 388 (2013-2023), 393 (2024-2025); `microsa_annual` 578 / 541 / 542, `csa_annual` 123 / 169 / 184 |
| 18 | BLS's `USMSA` and `USCMS` rows (raw `91`, `92`), every year | section 4 recipes on `msa_annual` / `csa_annual` with `in_us_total` | `total_wages` equal in every year 1990-2024, employment within 28 jobs (rounded means), on raw; on the six built years equal wages, employment within 25; quarterly wages and `employment_month3` equal in all 140 quarters (measured on raw) |
