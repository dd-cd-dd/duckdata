# QCEW clean tables: how they are derived

Why `lake.data.bls.qcew` is twelve tables, the rules that turn a raw row into a clean one, and how to read the
result without double counting. Column by column they are in the
[clean data dictionary](qcew_clean_data_dictionary.md); the raw files are described in
[qcew_data_dictionary.md](qcew_data_dictionary.md) and measured in [measured_file_facts.md](measured_file_facts.md).
The build is `dd_clean/bls/_qcew.py`, the DDL `incubator/V14__data_bls_qcew_by_geography.sql` (which drops V9's
`quarterly` and `annual`); the patterns shared with every other clean table are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md). The design, its measurements and its reviews are in
[wip/target_schema.md](wip/target_schema.md), resting on the claims of
[wip/verified_claims.jsonl](wip/verified_claims.jsonl) (cited `[NNN]`).

The lens is one table per geography BLS publishes and per grain, so that within a table areas are disjoint and
the only thing that nests is `aggregation_level`. Counts were measured on 2026-11-15 on a lake holding the 2025
quarterly file (Q1-Q4, final), the 2026 quarterly file (Q1, preliminary) and the 2025 annual file, all of the
2026-08-28 release. Tables are written `qcew.<table>` for `lake.data.bls.qcew.<table>`.

| Table | Analyst question | Key (unique, non-null) | Raw `agglvl_code` | Rows, all loaded | Rows, latest period |
|---|---|---|---|---:|---:|
| `national_quarterly` | The nation by ownership and industry, a quarter | `(year, quarter, ownership_code, industry_code)` | quarterly `10`-`18` | 22,413 | 4,483 (2026 Q1) |
| `state_quarterly` | A state (or PR, VI) by ownership and industry | `(year, quarter, area_code, ownership_code, industry_code)` | `50`-`58` | 681,405 | 136,317 |
| `county_quarterly` | A county (or a state's unknown-county remainder) by ownership and industry | same | `70`-`78` | 14,525,515 | 2,908,274 |
| `msa_quarterly` | A metropolitan area's total; by ownership and industry through 2025 Q2 | same | `40`-`48` | 1,138,546 | 393 |
| `microsa_quarterly` | A micropolitan area's total | `(year, quarter, area_code)` | `80` | 2,710 | 542 |
| `csa_quarterly` | A combined statistical area's total | `(year, quarter, area_code)` | `30` | 920 | 184 |
| `national_annual` | The nation's annual averages by ownership and industry | `(year, ownership_code, industry_code)` | annual `10`-`18` | 4,492 | 4,492 (2025) |
| `state_annual` | A state's annual averages | `(year, area_code, ownership_code, industry_code)` | `50`-`58` | 136,719 | 136,719 |
| `county_annual` | A county's annual averages | same | `70`-`78` | 2,947,425 | 2,947,425 |
| `msa_annual` | A metropolitan area's annual averages (industry detail before 2025) | same | `40`-`48` | 393 | 393 |
| `microsa_annual` | A micropolitan area's annual averages | `(year, area_code)` | `80` | 542 | 542 |
| `csa_annual` | A CSA's annual averages | `(year, area_code)` | `30` | 184 | 184 |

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

**The latest data.** `where date = (select max(date) from qcew.county_quarterly)` is the latest quarter (2026 Q1),
`where year = (select max(year) from qcew.county_annual)` the latest annual averages (2025); there is no latest
view. Every table's `preliminary` says which rows BLS will still revise.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Shape | **One table per geography (national, state, county, MSA, MicroSA, CSA) and grain (quarterly, annual)** | V9's one table per grain double counted on any unfiltered sum: 2026 Q1 `month3_emplvl` over every row is 31.1x the nation [045]. Every area type overlaps another (states = counties; MSAs inside CSAs) [018]; within one type areas are disjoint |
| What nests | **`aggregation_level` and nothing else** | Within a geography BLS's levels form one chain: all ownerships (`total`) > each leaf ownership (`ownership_total`) > domain > supersector > sector > NAICS3-6. Each level partitions the one above and the leaf ownerships 1, 2, 3, 5 are disjoint [014, 015] |
| Grains | **Quarterly and annual apart** | Annual disclosure is its own and stricter, and annual pay uses unrounded means [034, 035] |
| MicroSA and CSA | **Totals only, no ownership or industry columns** | BLS defines no detail level for them (`30`, `80` only) |
| MSA detail | **Kept through 2025 Q2** | BLS stopped levels `41`-`48` from 2025 Q3 [037]; earlier years hold them |
| Rollups | **Ownerships 8 and 9 and USMSA, USCMS, USNMS left in raw** | Each is a sum of rows the tables hold, exact quarterly [016, 017]; kept, they would be a second chain beside `aggregation_level`. Recipes in section 7 |
| Fillers | **Drop `-` rows and, quarterly, published rows whose 8 measures are all 0** | Neither is a cell [031, 032]; annual all-zero rows are real (means round to 0) [034] |
| Suppression | **Keep the row; null every measure but the establishment count** | N rows hold 0 in every other measure [029]; the count is real from 2004 and adds up through suppression. No `suppressed` flag: it equals "employment is null" |
| Codes and labels | **Codes verbatim (`area_code`, `ownership_code`, `industry_code`, `agglvl_code`); `ownership` and `aggregation_level` as `Literal` labels** | Codes join back to raw unchanged; the labels are readable and replace V9's `ownership_name`, `industry_level` and `area_type` |
| PR and VI | **`in_us_total` on every sub-national table** | Their areas are in every sub-national type but not in US000; with the flag each type adds up to the national row [018, 019] |
| `state_fips`, `metro_code`, `date` | **On the tables where they are exact** | `state_fips` on state and county tables; `metro_code` (the 5-digit CBSA code, OEWS's name) on MSA tables; `date` on quarterly tables |
| `preliminary` | **On every table: `year >= max(year)` of the quarterly single file** | A year is final once a later year's quarterly file exists [002]; derived from which files raw holds, not a calendar. Kept current on every table by every build (section 6) |
| Nullable measures | **Every table but `csa_*`** | CSA totals are never suppressed (1990-2026); one MicroSA total is, in 2001-2003 [050] |
| Grain of a build | **A quarterly table one `(year, quarter)` per transaction, an annual one a `year`** | A whole county year at once peaked at 8 GB; a quarter at 3 GB |

## 2. Which raw row lands in which table

The table is a function of `agglvl_code` alone (`QCEW_LEVELS`, 38 codes) [012]; the rollups `91`-`96`
(`QCEW_LEFT_OUT`) land in none, and the build refuses a period holding any other code.

| `agglvl_code` | Table | `aggregation_level` | `ownership_code` | 2026 Q1 rows |
|---|---|---|---|---:|
| `10` | `national` | `total` | `0` | 1 |
| `11`-`18` | `national` | `ownership_total`, `domain`, `supersector`, `sector`, `naics3`-`naics6` | `1`, `2`, `3`, `5` | 4,482 |
| `50` / `51`-`58` | `state` | `total` / as above | `0` / `1`, `2`, `3`, `5` | 53 / 136,264 |
| `70` / `71`-`78` | `county` | same | same | 3,275 / 2,904,999 |
| `40` / `41`-`48` | `msa` | same | same (`42`-`48` private only) | 393 / none from 2025 Q3 |
| `80` | `microsa` | (no column) | (no column) | 542 |
| `30` | `csa` | (no column) | (no column) | 184 |
| `91`, `92`, `93` | left out: USMSA, USCMS, USNMS | | `0` | 3 |
| `94`, `95`, `96` | left out: own 9 at US000, own 8 at US000 and by state | | `9`, `8` | 55 |

Establishment size classes (`21`-`28`, `61`-`64`) are not in the single files: BLS publishes them separately,
for first quarters only (section 4) [051].

## 3. Decode rules

Per period of a yearly file (a `(year, qtr)` of `qtrly_singlefile`, a `year` of `annual_singlefile`):

| Step | Quarterly | Annual |
|---|---|---|
| Rows | the table's `agglvl_code`s, without `disclosure_code = '-'` and without published rows whose 8 measures are all 0 | the table's `agglvl_code`s, without `-` |
| Establishments | as published; null on N rows before 2004 (`ESTABLISHMENTS_DISCLOSED_FROM`), where BLS zero-fills it [050] | same |
| Employment, wages, UI taxable wages, contributions | null on N rows, else as published (a 0 is a real 0) | same |
| Wage per job | `avg_weekly_wage` also null when the three months sum to 0 (BLS writes 0) | `avg_weekly_wage`, `avg_annual_pay` also null when `avg_employment` and `avg_annual_pay` are both 0 |
| `ownership` | `0` `all`, `1` `federal`, `2` `state`, `3` `local`, `5` `private` | same |
| `aggregation_level` | the full `agglvl_code` looked up, never its digits or its length (`10` is a total, `11` a sector code) | same |
| `in_us_total` | states and counties: `left(area_code, 2) not in ('72', '78')`; CBSAs and CSAs: the title's state list (`, TX MSA`, `, GA-AL CSA`) holds neither `PR` nor `VI` | same |
| `metro_code` | `substr(area_code, 2) \|\| '0'` for `C` + 4 digits | same |
| `area_name` | `area_title` without ` -- Statewide`, `, not unknown`, ` MSA`, ` MicroSA`, ` CSA`, ` Combined Statistical` | same |
| `industry_name` | `industry_title` without `^(NAICS\d* )?[0-9-]+ ` (`NAICS12 21111 Oil and gas extraction` -> `Oil and gas extraction`) | same |
| `preliminary` | `year >= max(year)` of the quarterly single file | same |

A code no rule knows (an untitled area, an `own_code` outside the five, a CBSA title whose state list does not
parse) keeps its row with a null, which `labels_found` refuses: nothing is guessed. Names are the current
vintage of the title tables, applied when a period is built; a trimmed name is not unique (`Park County,
Montana` is `30067` and `30901`), the code is the key.

## 4. What is not carried

| Raw rows or columns | Why | How to get it |
|---|---|---|
| `agglvl_code` `94`-`96` (own 8, 9) | A sum of `ownership_total` rows, exact quarterly; annual within 1 job and $4 of pay [016] | `case when count(*) = count(employment_month3) then sum(employment_month3) end` over `ownership in ('federal', 'state', 'local')` (8) or `('state', 'local', 'private')` (9) at `aggregation_level = 'ownership_total'`, grouped by area and period |
| `agglvl_code` `91`-`93` (USMSA, USCMS, USNMS) | The in-US MSA / CSA totals and US000 - USMSA [017] | `sum(employment_month3)` of `msa_quarterly` with `aggregation_level = 'total' and in_us_total`; `csa_quarterly` with `in_us_total` |
| `disclosure_code` | `-` rows dropped; `N` is "employment is null" | the null pattern |
| `lq_*`, `oty_*` | Recomputable from the kept levels [039, 041] | location quotient against `national_*` on `(ownership_code, industry_code)`; over the year by a self-join on the key, `year - 1` |
| `size_code`, `filename` | Constant `0`; a function of year and grain | |
| Establishment size classes | A separate BLS product: Q1 of each year, private only, 2026 Q1 published; not in the single files or the lake [051] | `https://data.bls.gov/cew/data/api/<year>/1/size/<size_code>.csv`; a size table would be its own fetch and build |

## 5. Null policy and metadata

- **Nullable: the measures only**, in every table but `csa_*`. A null is "BLS published no number": a suppressed
  cell (every measure but its establishment count; that too before 2004), or a wage per job with no employment
  to divide by. Nothing is filled, imputed or rebuilt.
- **Everything else is NOT NULL**, enforced by V14's DDL: keys, codes, names, labels, flags and lineage.
- Nulls in the latest data: 1,733,947 suppressed rows in 2026 Q1 (county 1,708,712, state 24,612, national
  623), 1,860,356 in the 2025 annual tables; 9,322 and 6,688 published rows with only the wage per job null.
- The annual rule cannot tell 0 / 0 from a real $0: 52 published 2025 rows with employment and no wages are
  null [034].
- **Lineage**: `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` of the raw data row, unchanged; the title
  tables contribute none, and `dd_sourced_at` is never the build's clock.

## 6. What a build guarantees

`dd-clean bls build qcew.<geography>_<grain>` builds each period raw holds (or each period of the `--year`s
named), one transaction per period: `build_qcew` reads only the table's levels of the period, `write_qcew`
collects the frame once, runs `qcew_checks` on it and replaces the period. A period that fails keeps its
previous rows; the others still land and the run exits 1.

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | one row per key | a title fanning a join out; a cell twice in raw |
| `labels_found` | only measures are null (nothing in `csa_*`) | an unknown `own_code`, an untitled code, a CBSA title that does not parse, an MSA code that is not `C` + 4 digits, a suppressed CSA total |
| `effective_matches_period` | `dd_effective_date` is the first of August, December, March + 1 or June + 1 for Q1-Q4, June + 1 for annual | a file stamped by another rule |
| `rows_reconcile` | the period's keys are exactly raw's for the table's levels minus the fillers (told apart in SQL, not by the build), with as many employment values as raw publishes | a row lost or extra; a published value nulled |
| `levels_known` | every `agglvl_code` of the period is mapped or left out | a new BLS level no table would take |
| `disclosure_domain` | `disclosure_code` is null, `N` or `-` | a new marker read as published |
| `suppressed_zero` | an N row holds 0 in every measure the build nulls (and its establishments before 2004) | a suppressed row carrying values the null rule would discard |

**Then the table is settled** (`settle_qcew`, one transaction, after the table's periods, whatever failed): a
period raw no longer holds is deleted from it, and `preliminary` is reset on every row of all twelve tables
where it is stale. So `--year 2027` or a run naming one table still turns 2026 final everywhere, and each
change prints its rows (`lake.data.bls.qcew.county_annual preliminary reset 2,947,425 rows`). Annual tables
therefore need the quarterly file in raw: without it their build fails, saying so.

Accounting identities (own 8 = 1 + 2 + 3, in-US states = US000) are reference figures, not asserts: they do not
hold in every vintage. Memory is bounded by a county quarter: 4.1 GB peak RSS for all twelve tables over the
loaded periods.

## 7. Using the tables

**What adds up** (2026 Q1 `employment_month3`; never add rows of two tables):

| Sum | Result |
|---|---|
| `national_quarterly`, `aggregation_level = 'total'` | 154,771,941 = BLS's 154.8 million |
| the same unfiltered | 1,392,168,672 (9 levels) |
| `national_quarterly`, `industry_code = '10'` | 309,543,882: code 10 is at two levels, `total` (ownership 0) and `ownership_total` (1, 2, 3, 5). Filter `ownership = 'all'` or `aggregation_level = 'total'`, never `industry_code = '10'` alone [052] |
| `state_quarterly` or `county_quarterly`, `aggregation_level = 'total' and in_us_total` | 154,771,941 = US000 |
| `msa_quarterly`, `aggregation_level = 'total' and in_us_total` | 132,600,085 = USMSA; in 2025 Q1-Q2 the level filter matters (all levels of Q2: 781,965,755) |
| `csa_quarterly`, `in_us_total` | 122,318,773 = USCMS |
| `national_quarterly`, `ownership = 'private'`, by `aggregation_level` | 132,003,896 at all eight levels |

- **A total is a row, not a sum.** Below `ownership_total`, suppressed children are null and sums of detail fall
  short (county `naics6`: 77.5% of the total). An all-ownership figure for one industry is never a row; a sum
  of the leaf ownerships stands for it only when none is null:
  `case when count(*) = count(x) then sum(x) end`, never a bare `sum(x)` [027].
- **`SS999` rows** ("Unknown Or Undefined") are county rows: counties add up to their state only with them.
  Filter `area_code not like '__999'` before ranking counties.
- **Government is an ownership**, not `industry_code = '92'` (public administration only).
- **Annual questions go to the annual tables**: four quarters mix published and suppressed cells.
- **`preliminary`** marks the latest quarterly year and, until the next Q1 file, its annual averages.

**Joins** (OEWS side: [oews/clean_tables.md](../oews/clean_tables.md) section 8):

| From | To | On |
|---|---|---|
| `msa_*` | OEWS `metro` | `using (metro_code)`, never `area_code` (393 of 393) |
| `state_*` | OEWS `state` | `using (state_fips)` with `aggregation_level = 'total'`; QCEW has no Guam |
| `county_*` | `state_*` | `(year[, quarter], state_fips, ownership_code, industry_code)` |
| `industry_code` (sector) | OEWS `naics_code` | equal as written (`31-33`) |
| `industry_code` (NAICS3-6) | OEWS `naics_code` | `rpad(industry_code, 6, '0')` |

## 8. Rejected and deliberately not done

- **One table per grain with `area_type`** (V9): double counts unless two type columns are fixed.
- **The rollups `91`-`96` as rows, or as `rollup_*` tables**: a second chain; recipes instead (section 4).
- **A latest view or table**: one `max(date)` filter; a view would have to be kept in step with every build.
- **Parent columns** (`sector_code`): null on the levels above the sector, and only measures are nullable.
- **`lq_*`, `oty_*`, a `suppressed` flag, the disclosure code**: recomputable or said by the null pattern.
- **Long by month or measure, published rows only, `-` rows as null rows**: sized in V9's prototype and
  rejected (3x rows, or real establishment counts lost, or fillers that read as suppression).
- **Filled suppressions, deflated wages, crosswalked areas or industries**: analysis, not cleaning.

## 9. Verified and not verified

| Claim | Status |
|---|---|
| Row counts and the 16 reference figures of [target_schema.md](wip/target_schema.md) section 7 | Re-run after every build on 2026-11-15 (figure 15 against the cached OEWS area file: `lake.data.bls.oews.metro` is empty in this lake) |
| The rules a history build relies on | Seeded and unit-tested: MSA detail before 2025 Q3, establishments nulled before 2004 and checked, a suppressed 2001-2003 MicroSA, VI areas, NAICS12 / NAICS17 titles |
| Earlier years | Not landed. Every cached file of 1990-2016 was read for MicroSA and CSA suppression and pre-2004 establishments [050]. In 1990-2000 a `-` row also stands for a suppressed cell (BLS Q&A; 48,019 cells of 1995 are `-` in all four quarters), so a cell absent from those years is "no cell or suppressed" |
| `preliminary` across a year roll | Tested on seeded rows; on a copy of this lake re-flagging every 2025 row of the twelve tables took 8.4 s at 2.6 GB |

## 10. Reference figures a correct build reproduces

The full list, with the BLS source of each, is [target_schema.md](wip/target_schema.md) section 7; the ones an
analyst checks first:

| BLS source | Query | Value |
|---|---|---|
| Q1 2026 County Employment and Wages release: 154.8 million, $1,654 | `select employment_month3, avg_weekly_wage from qcew.national_quarterly where date = '2026-01-01' and aggregation_level = 'total'` | 154,771,941; 1,654 |
| Revisions CSV, 2025 Q4 final | same, `date = '2025-10-01'`: `establishments, employment_month3, total_wages` | 12,289,703; 156,855,311; 3,202,364,987,825 |
| Annual averages 2025 | `select avg_employment, total_wages from qcew.national_annual where year = 2025 and aggregation_level = 'total'` | 155,732,363; 12,259,226,899,972 |
| ENU0600010010 (California) | `employment_month1..3` of `state_quarterly`, `area_code = '06000'`, 2026 Q1, `total`; `avg_employment` of `state_annual` 2025 | 18,095,223 / 18,186,278 / 18,211,770; 18,210,243 |
| Release: 376 U.S. counties with 75,000 or more jobs in 2025 | `count(*)` of `county_annual` 2025, `total`, `avg_employment >= 75000`, `area_code not like '__999'`, `in_us_total` | 376 |
| BLS's USMSA and USCMS rows | section 7, in every quarter 2025 Q1-2026 Q1 | 2026 Q1 132,600,085 and 122,318,773 |
| Revisions CSV status | `year, preliminary, count(*)` over the six quarterly tables | 2026 true 3,050,193; 2025 false 13,321,316; every annual row false |
