# QCEW clean schema (`packages/dd_clean`, lake schema `lake.data.bls.qcew`)

The design of the two analysis-ready QCEW tables: the model and the build (`dd_clean/bls/_qcew.py`), the migration
(`incubator/V9__data_bls_qcew.sql`) and the test that keeps the two in step. What the raw files contain is in [qcew-clean-notes.md](qcew-clean-notes.md), and what each column means in the
[data dictionary](../knowledge-base/bls/qcew/qcew_clean_data_dictionary.md).

| Table | Grain | Key (unique, non-null) | Rows, 2024 / 2025 |
|---|---|---|---:|
| `lake.data.bls.qcew.quarterly` | year x quarter x area x ownership x industry | `(year, quarter, area_code, ownership_code, industry_code)` | 14,455,966 / 13,321,548 |
| `lake.data.bls.qcew.annual` | year x area x ownership x industry | `(year, area_code, ownership_code, industry_code)` | 3,664,909 / 3,089,813 |

Everything "measured" was run on 2026-11-10: on the 2024 and 2025 yearly files in the lake, and, for the questions
that depend on history, on older files downloaded to scratch and not landed (annual 1990, 2000-2004, 2010; quarterly
1995, 2002-2004, 2026 Q1). The final schema was built once in SQL from the raw tables and compared with the migration (V9): same columns, order and
types, 0 nulls outside the measures, 0 duplicate keys, 27,777,514 quarterly and 6,754,722 annual rows.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| How many tables | **Two: quarterly and annual** | They are the two things BLS publishes and neither gives the other. The annual table has its own, stricter disclosure (221,645 annual cells of 2024 are suppressed with at least one quarter published) and a pay computed on unrounded employment. It is also a quarter of the rows for any question about a year |
| Split by geography, as OEWS did | **No: every area in both tables, with `area_type`** | The key and the columns are the same for a county and for the nation, and they are compared constantly (shares, location quotients). Five tables would hold the same 22 columns, two of them a few thousand rows |
| Shape | **Wide: one row per cell and period, the three months as columns** | It is the BLS file. One row per month would triple the quarterly table (about 1.2 billion rows for the history) and repeat the quarterly measures; one row per measure mixes jobs and dollars in a column |
| Rows that are not cells | **Drop `disclosure_code = '-'` rows; in quarterly also published rows whose 8 measures are all 0** | A `-` row is a filler: the cell did not exist that quarter. The all-zero rows are the same thing without the dash (exactly the 2,060 MSA rows of 2025 Q1; no published quarterly row of 1995 or 2002 has 0 establishments). Not in annual: 1,779 (2024) and 1,154 (2025) published annual rows are all 0 because a real cell's means round to 0 |
| Suppressed cells | **Keep the row; its measures are null** | The row says the cell exists, and from 2004 it still carries a real establishment count (16.2M of them in 2024-2025), the one measure that adds up through suppression. Dropping the rows would lose both |
| A `suppressed` flag | **None** | It would equal "the employment columns are null" on every row (0 exceptions in 27.8M + 6.75M rows). A row exists only if the cell does, so a null has one cause per column (section 6) |
| Establishments before 2004 | **Null on suppressed rows of years before 2004** | BLS zero-fills them there ("All data items for these cells are unavailable", [Q&A](https://www.bls.gov/cew/questions-and-answers.htm)): every suppressed row of the 2001, 2002 and 2003 annual files (2,253,919, 2,182,349 and 2,182,463 rows) and of the 2002 and 2003 quarterly files has 0 establishments, against 38,795 of 2,179,369 in the 2004 annual file and none in the 2004 quarterly file. A 0 there is not a count. So `establishments` is nullable |
| Divisions by zero | **`avg_weekly_wage` and `avg_annual_pay` are null where there is no employment** | BLS writes 0, which reads as a wage of $0 (39,316 quarterly rows of 2024) |
| `lq_*` and `oty_*` | **Left in `lake.raw.bls.qcew`** | 24 of the 34 raw measure columns, each recomputable from the level columns (formulas in the notes, section 3), nearly 3x the size and 2x the build, and they carry placeholders (`100.0` for "from zero") that would each need a rule |
| Codes | **Verbatim values, renamed `area_code` / `ownership_code`** | Values join back to `lake.raw.bls.qcew` unchanged. `area_fips` is not a FIPS code for `US000`, `C1018` or `CS122`, and every code column in `lake.data.bls` is `<thing>_code` beside `<thing>_name` |
| Levels | **`area_type` and `industry_level` as text, derived from `agglvl_code`, which is kept** | Only `agglvl_code` states either level (section 5). Its two digits are opaque, so each gets a readable column; the code stays because all BLS documentation is written in it |
| A state column | **None** | It would be null on every multi-state area. A state or county row's state is `left(area_code, 2)` |
| Measure dtype | **Int64 for all** | They are whole numbers in the files (jobs, establishments, whole dollars; U.S. annual wages are 12,259,226,899,972). Integers keep the nesting identities exact to the unit, which is what the checks rely on. OEWS wages are Float64 because they have cents |
| Sort order | **`(year, area_code, ownership_code, industry_code, quarter)`** | A cell's quarters sit together: 106 MB for 2025 against 129 MB sorted quarter-first. It is also how queries filter: an area, then an industry, then time |
| Partitioning | **None** | A year is written by its own insert, so into its own files. Replacing a year in a scratch DuckLake dropped whole files with or without `partitioned by (year)` (0 delete files), and partitioning made the insert 3.8x slower (5.4 s against 1.4 s for 14.5M rows) |
| Table ownership | **V9 declares both tables**, NOT NULL on every non-measure column | As V7 for OEWS: DuckLake enforces it, and one parity test guards the python schemas against drift |
| History | **Per-year delete + insert, one yearly file at a time** | As OEWS, and it bounds memory: a year is at most 14.5M rows (3.5 GB staged), whatever the history |

## 2. `qcew.quarterly` (22 columns, in this order)

Only the 8 measures are nullable; every other column is NOT NULL in V9.

| Column | nw dtype [duckdb] | Nullable | Meaning | Source (`qtrly_singlefile`) |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | Calendar year | `year` |
| `quarter` | `Int8` [tinyint] | no | 1-4 | `qtr`, cast |
| `area_type` | `String` [varchar] | no | `national`, `national_subtotal`, `state`, `county`, `msa`, `microsa`, `csa` (section 5) | `agglvl_code` |
| `area_code` | `String` | no | BLS area code, verbatim: `US000`, `56000` state, `56045` county, `56999` unknown county, `C1018` MSA or MicroSA, `CS122` CSA, `USMSA` | `area_fips` |
| `area_name` | `String` | no | The area title without its type suffix: `Wyoming`, `Weston County, Wyoming`, `Abilene, TX` (section 7) | `area_titles.area_title` |
| `ownership_code` | `String` | no | `0` all, `1` federal, `2` state, `3` local, `5` private; `8` all government, on the national and state totals only; `9` all but federal, on the national total only | `own_code` |
| `ownership_name` | `String` | no | `Total Covered`, `Federal Government`, `Private`, ... | `ownership_titles.own_title` |
| `industry_code` | `String` | no | `10` total, `101`/`102` domains, `1011`-`1029` supersectors, NAICS sectors (`31-33`) and 3- to 6-digit NAICS, verbatim | `industry_code` |
| `industry_name` | `String` | no | The industry title without its code prefix: `Total, all industries`, `Construction of buildings` | `industry_titles.industry_title` |
| `industry_level` | `String` | no | `total`, `domain`, `supersector`, `sector`, `naics3`, `naics4`, `naics5`, `naics6` (section 5) | `agglvl_code` |
| `agglvl_code` | `String` | no | BLS aggregation level, verbatim: 44 values | `agglvl_code` |
| `establishments` | `Int64` [bigint] | yes | Establishments in the quarter. Present on suppressed rows from 2004 | `qtrly_estabs` |
| `employment_month1` | `Int64` | yes | Jobs in the pay period including the 12th of the quarter's first month | `month1_emplvl` |
| `employment_month2` | `Int64` | yes | Second month | `month2_emplvl` |
| `employment_month3` | `Int64` | yes | Third month | `month3_emplvl` |
| `total_wages` | `Int64` | yes | USD paid in the quarter | `total_qtrly_wages` |
| `ui_taxable_wages` | `Int64` | yes | USD of wages subject to state unemployment-insurance tax | `taxable_qtrly_wages` |
| `ui_contributions` | `Int64` | yes | USD of employer unemployment-insurance contributions (tax) | `qtrly_contributions` |
| `avg_weekly_wage` | `Int64` | yes | USD: `total_wages / mean(3 months) / 13`, as BLS rounds it | `avg_wkly_wage` |
| `dd_effective_date` | `Date` [date] | no | When BLS meant the quarter to be available: the first day of its scheduled release month. Q1 -> August of `year`, Q2 -> December, Q3 -> March of `year + 1`, Q4 -> June of `year + 1` (2026 Q1: `2026-08-01`). Nominal: a late release or a revision never moves it | same |
| `dd_as_at_date` | `Datetime("us","UTC")` [timestamptz] | no | BLS Last-Modified of the yearly file: the vintage (2026: `2026-08-21 15:36:22+00`). An upper bound on when the row last changed, not a per-row revision date | same |
| `dd_sourced_at` | `Datetime("us","UTC")` | no | Start of the `dd-scrape` run that downloaded the row's yearly file; never the build's own clock | same |

The three lineage columns are the raw data row's, carried through unchanged (the build preserves rows). The joined
title tables contribute none: a title re-upload must not mask the data's vintage.

## 3. `qcew.annual` (20 columns, in this order)

The first column, the nine cell columns and the three lineage columns are as in `qcew.quarterly`; there is no `quarter`.
Only the 7 measures are nullable.

| Column | nw dtype [duckdb] | Nullable | Meaning | Source (`annual_singlefile`) |
|---|---|---|---|---|
| `year`, `area_type` ... `agglvl_code` | as above | no | As in `qcew.quarterly` | as above |
| `avg_establishments` | `Int64` [bigint] | yes | Mean of the 4 quarterly counts, ties to even; rounds to 0 on 66,202 rows of 2024 | `annual_avg_estabs` |
| `avg_employment` | `Int64` | yes | Mean of the 12 monthly levels (divisor always 12), ties to even; can round to 0 | `annual_avg_emplvl` |
| `total_wages` | `Int64` | yes | USD paid in the year | `total_annual_wages` |
| `ui_taxable_wages` | `Int64` | yes | USD | `taxable_annual_wages` |
| `ui_contributions` | `Int64` | yes | USD | `annual_contributions` |
| `avg_weekly_wage` | `Int64` | yes | USD: `avg_annual_pay / 52`, as BLS rounds it | `annual_avg_wkly_wage` |
| `avg_annual_pay` | `Int64` | yes | USD per job: `total_wages / unrounded average employment`. Not `total_wages / avg_employment` (wrong on 87% of rows) | `avg_annual_pay` |
| `dd_effective_date` | `Date` | no | June 1 of `year + 1`: the annual file is scheduled to first appear with the Q4 release (2025: `2026-06-01`) | same |
| `dd_as_at_date`, `dd_sourced_at` | as above | no | Of the yearly annual file (2025: as at `2026-08-21 13:12:50+00`) | same |

Names differ between the tables only where the meaning does: `establishments` is a count, `avg_establishments` a
mean; `employment_month1..3` are levels, `avg_employment` their mean over the year. `total_wages`,
`ui_taxable_wages`, `ui_contributions` and `avg_weekly_wage` are the same concept over the table's own period.

`QCEW_MEASURES` in `_qcew.py` is the one place a measure column is tied to its raw column; `QCEW_RATIOS` names the
wage-per-job measures; `QCEW_TABLES` builds both schemas from them.

## 4. What is left in `lake.raw.bls.qcew`

| Raw column | Why it is not carried |
|---|---|
| `disclosure_code` | `-` rows are dropped and `N` is "the employment columns are null" |
| `size_code` | The constant `0` in the single files |
| `lq_disclosure_code`, `lq_*` (8 quarterly, 7 annual) | Recomputable: `(cell / area total) / (U.S. same ownership and industry / U.S. total)`, within 0.005 on 1,307,459 of 1,307,529 rows |
| `oty_disclosure_code`, `oty_*_chg`, `oty_*_pct_chg` (16, 14) | Recomputable from the same key one year earlier (exact on 5,185,946 of 5,185,946 rows where both are published); they embed the prior year's vintage and a `100.0` placeholder |
| `filename` | A function of `year` and the table |

## 5. `area_type` and `industry_level`

Both come from `agglvl_code` through `QCEW_LEVELS` (`_qcew.py`), a mapping of all 44 codes the single files use
(the same 44 in 1990, 1995, 2002, 2010, 2024 and 2025). A code outside it gets no level, and the build refuses
the year rather than guess (`labels_found`, section 9). Nothing else states a level: `10` (total) and `11` (a sector) are both two characters,
`C1018` is an MSA and `C1010` a MicroSA.

| `agglvl_code` | `area_type` | `industry_level` | Areas, 2025 | Quarterly rows, 2025 |
|---|---|---|---:|---:|
| `10`-`18`, `94`, `95` | `national` | by second digit; `94`, `95` are `total` | 1 (`US000`) | 17,938 |
| `91`, `92`, `93` | `national_subtotal` | `total` | 3 (`USMSA`, `USCMS`, `USNMS`) | 12 |
| `50`-`58`, `96` | `state` | by second digit; `96` is `total` | 53 (50 + DC + PR `72` + VI `78`) | 545,300 |
| `70`-`78` | `county` | by second digit | 3,275 (3,224 counties + 51 `SS999`) | 11,617,241 |
| `40`-`48` | `msa` | by second digit | 393 | 1,138,153 |
| `80` | `microsa` | `total` | 542 | 2,168 |
| `30` | `csa` | `total` | 184 | 736 |

Second digit: `0` and `1` `total` (all ownerships; by ownership), `2` `domain`, `3` `supersector`, `4` `sector`,
`5`-`8` `naics3`-`naics6`.

- **`national` is `US000` alone**, so `area_type = 'national'` never double counts areas. The three rollups by
  metropolitan status get their own type: `USMSA` + `USNMS` = `US000`, and `USCMS` overlaps `USMSA`.
- **`SS999` rows are `county`.** BLS files them at the county levels and a state's counties add up to it only with
  them (5,771,426 jobs nationally in 2025 Q4). They are `area_code like '%999'`; an inner join to a county list
  drops them.
- **Text, not a number.** OEWS's `industry_level` is BLS's own `display_level`, kept verbatim. QCEW's verbatim level
  is `agglvl_code`, which is kept; a second, invented integer would be neither BLS's nor readable.
- **`msa` is OEWS's `metro`.** The same 393 areas: `area_code = 'C' || substr(geo_area, 3, 4)`, and `area_name`
  equals `geo_name` on all 393. States: `area_code = left(geo_area, 2) || '000'` (QCEW has no Guam).
- **MSA industry detail ends in 2025.** Levels `41`-`48` exist through 2025 Q2 and in no annual file from 2025
  (570,184 keys), which is why 2025 has fewer rows than 2024.

## 6. Rows and nulls: the rules a build follows

Per yearly file (the rows of one `year` in `qtrly_singlefile` or `annual_singlefile`):

| Step | Quarterly | Annual |
|---|---|---|
| Drop | `disclosure_code = '-'`; and `disclosure_code` null with all 8 raw measures 0 | `disclosure_code = '-'` (none in the 2024 and 2025 annual files) |
| Establishments | null if `disclosure_code = 'N'` and `year < 2004` (`ESTABLISHMENTS_DISCLOSED_FROM`), else as published | same |
| Employment, wages, taxable wages, contributions | null if `disclosure_code = 'N'`, else as published (a 0 is a real 0) | same |
| Wage per job (`QCEW_RATIOS`) | `avg_weekly_wage`: null if `N` or the three months sum to 0 | `avg_weekly_wage`, `avg_annual_pay`: null if `N` or both `avg_employment` and `avg_annual_pay` are 0 |

How to read a null, with no status column:

| Pattern in a row | Cause | Rows, 2025 |
|---|---|---:|
| All measures but the establishment count null | Suppressed by BLS (`N`), 2004 on | 7,743,705 quarterly; 1,860,359 annual |
| Every measure null | Suppressed, before 2004 | none (2,182,349 in the 2002 annual file) |
| Only the wage per job null | Published, no employment to divide by | 34,425 quarterly; 6,688 annual |

- Nothing is filled, imputed or rebuilt. A published 0 stays 0: federal rows have 0 `ui_taxable_wages` and
  `ui_contributions` on all 948,504 published rows.
- `establishments` is never 0 in the quarterly table of 2024-2025. `avg_establishments` is 0 on 66,202 rows of 2024
  (4,806 of them published): the mean of four quarters rounds to 0.
- The annual rule cannot tell 0 / 0 from a real $0 pay where employment rounds to 0 and no wages were paid: 10
  (2024) and 52 (2025) such rows are null. It never keeps a division by zero. `avg_annual_pay` is kept with
  `avg_employment = 0` on 4,466 rows of 2024, as published: it is computed on the unrounded average.
- The quarterly table is not a rectangle: 103,760 keys of 2024 and 657,320 of 2025 have fewer than four quarters.
- **1990-2000 have no suppressed rows at all.** The 1990 annual file holds only published rows (930,835) and the
  1995 quarterly file only published and `-` rows: there a `-` "does not exist or was suppressed" (BLS Q&A), and
  48,019 cells of 1995 are `-` in all four quarters. An absent row before 2001 is therefore "no cell or suppressed".

## 7. Names

Left-joined from the three title tables after the row rules, so a code without a title keeps its row with a null
name, which NOT NULL and the build's check refuse. Two regular expressions make them readable:

| Column | Rule | Before -> after |
|---|---|---|
| `area_name` | remove ` -- Statewide$`, `, not unknown$`, ` MSA$`, ` MicroSA$`, ` CSA$`, ` Combined Statistical$` | `Wyoming -- Statewide` -> `Wyoming`; `Abilene, TX MSA` -> `Abilene, TX`; `District of Columbia, not unknown` (both `11000` and `11001`) -> `District of Columbia` |
| `industry_name` | remove `^(NAICS\d* )?[0-9-]+ ` | `10 Total, all industries`, `NAICS 31-33 Manufacturing`, `NAICS12 21111 Oil and gas extraction` -> the text after the code |
| `ownership_name` | none | `Total U.I. Covered (Excludes Federal Government)` |

- The suffix is what `area_type` already says. ` Combined Statistical` is BLS's own truncation of one 72-character
  title (`CS122`). Applied to all 4,649 area titles the rule leaves no MSA, MicroSA, CSA or state title untrimmed
  except `57000` (`Federal Bureau of Investigation -- undesignated`, not in the data), and to all 2,678 industry
  titles none with a code.
- Nothing else is rewritten: `U.S. TOTAL` and `Unknown Or Undefined, Wyoming` are BLS's words.
- **Names are NOT NULL.** The knowledge base warns that old codes can lack a title. Measured, they do not: every
  area, ownership and industry code of the 1990, 2002 and 2010 annual files and the 1995 and 2002 quarterly files
  has a title in the current tables (retired industries carry a `NAICS02`/`07`/`12`/`17` prefix, which the rule
  removes). A year that does bring an unknown code fails its build and leaves the table as it was.
- Names are the current vintage of the titles, applied when a year is built. A trimmed name is not unique:
  `Park County, Montana` is `30067` and `30901`. The key is the code.

## 8. Querying it safely

Every level is a row, and levels overlap. Summing 2025 Q4 `employment_month3` over the whole quarterly table gives
4,875,271,155 jobs; the nation has 156,855,311. Fix three things first:

1. **One `area_type`.** With `ownership_code = '0'`: `national` 156,855,311; `state` and `county` 157,865,616 each
   (they include Puerto Rico and the Virgin Islands; `left(area_code, 2) not in ('72', '78')` gives the national
   figure); `msa` 135,487,243 (including 6 Puerto Rico MSAs, names ending `, PR`); `csa` and `microsa` overlap `msa`.
2. **One ownership view.** `ownership_code = '0'` is the total and exists only at `industry_level = 'total'`. The
   leaves `1`, `2`, `3`, `5` add up to it where none of the four is suppressed (one is in 1,187 of 26,200
   county-quarter totals of 2024-2025, 145 of 3,144 MSA and 12 of 424 state; never for `US000`). `8` (= 1 + 2 + 3) is
   a further rollup on the national and state totals, `9` (= 2 + 3 + 5) on the national total only. Industry detail
   exists per leaf ownership; for MSAs only for private (`5`).
3. **One `industry_level`.** Each level partitions the one above. For `US000` private every level sums to
   134,014,555 jobs, because nothing national and private is suppressed.

- **Totals are rows, not sums.** Wherever a child is suppressed it is null, and the children sum short: Weston
  County, Wyoming (`56045`), private, 2025 Q4 has 1,599 jobs; its published sectors sum to 870. The nation is not
  exempt: 607 `US000` rows of 2025 Q4 are suppressed, all state- and local-government detail from the supersector
  down, so national local government is 15,126,088 jobs on its total row and 14,928,163 summed over `naics6`. Read
  the total row. `establishments` still adds up (231 at every level in Weston) because it survives suppression.
- **Nulls are not zeros.** 58% of quarterly rows have null employment. `sum` skips them silently; count them
  (`count(*) - count(employment_month1)`) before trusting a sum of detail rows.
- **Government is an ownership.** All government is `ownership_code = '8'` (or 1 + 2 + 3), not `industry_code = '92'`,
  which is public administration only.
- **Annual questions go to `qcew.annual`.** Summing four quarters mixes published and suppressed quarters, and
  fewer than four may exist. Where the annual cell is published it equals the quarterly reconstruction exactly
  (2,643,726 of 2,643,726 cells).
- **The latest year is preliminary** until the next first-quarter release; only `dd_as_at_date` says which
  vintage a year is. `dd_effective_date` does not: it is the scheduled first release and never moves.
- **Location quotients and over-the-year changes** are computed from these columns; formulas and their fit are in
  [qcew-clean-notes.md](qcew-clean-notes.md), section 3.

## 9. Model, migration and build

`incubator/V9__data_bls_qcew.sql` creates the schema `lake.data.bls.qcew` and declares both tables in it (lowercase SQL, sqlfluff-clean, `not null`
on every non-measure column, no PK, UNIQUE or CHECK, not partitioned). Its columns must equal the `QCEW_TABLES`
schemas; `test_v9_declares_qcew_schemas_not_null_on_all_but_the_measures` checks names, order, dtypes and
nullability on a freshly hatched lake.

`dd_clean/bls/_qcew.py` holds, and `dd_clean.bls` exports:

| Name | What |
|---|---|
| `QcewFile`, `QcewTable`, `AreaType`, `IndustryLevel` | `Literal`s: the five raw tables read; the two tables; the values of the two level columns |
| `QCEW_FILES` | `Mapping[QcewFile, Table]`: each raw table and its exact schema (`dd_scrape`'s plus lineage) |
| `QCEW_TABLES` | `Mapping[QcewTable, Table]`: the two schemas above |
| `QCEW_SOURCES` | `Mapping[QcewTable, QcewFile]`: which raw table each is built from |
| `QCEW_MEASURES`, `QCEW_RATIOS` | measure column -> raw column per table; the wage-per-job subset |
| `QCEW_LEVELS` | `agglvl_code` -> `(AreaType, IndustryLevel)`, 44 entries |
| `ESTABLISHMENTS_DISCLOSED_FROM` | `2004` |
| `QCEW_KEYS` | each table's unique key, in the order a build sorts by |
| `qcew_years(con, table)` | the years `lake.raw.bls.qcew` holds a yearly file of the table for; `ValueError` if none |
| `build_qcew(con, table, year)` | one year of a table as a lazy frame |
| `qcew_checks(con, table, year, built)` | the four asserts below |
| `write_qcew(con, table, year, built)` | stage, check and replace that year, in one transaction |

**One year at a time.** `build_qcew` reads one yearly file (a filter on `year`, which prunes the raw table to that
file's parquet), applies section 6, looks both levels up in `QCEW_LEVELS`, left-joins the three title tables, selects
in schema order and sorts by `QCEW_KEYS`. `write_qcew` stages it in a temp table, runs `qcew_checks` on the stage, then
deletes that `year` and inserts, all in one `duckdata.transaction`. So a build never holds more than a year (at most
14.5M rows), a re-run is idempotent, other years stay, and a year that fails keeps its previous rows. Each table
builds from whatever yearly files `lake.raw.bls.qcew` holds (`qcew_years`): the current year has no annual file and fewer than
four quarters.

| Check | Invariant | What breaks it |
|---|---|---|
| `unique_key` | One row per `QCEW_KEYS` | A code twice in a title table; a cell twice in its yearly file |
| `labels_found` | Only measures are null | An `agglvl_code` outside `QCEW_LEVELS` (both levels null); a code with no title |
| `effective_matches_period` | `dd_effective_date` is the first day of the period's scheduled release month: quarterly, month 8, 12, 15 or 18 counted from January of `year` (August, December, March + 1, June + 1); annual, June of `year + 1` | A raw row stamped by a different rule; lineage taken from anything but the data row |
| `rows_reconcile` | The year holds one row per raw row section 6 keeps, and as many non-null employment values as those rows publish (`disclosure_code` null; three per row in the quarterly table) | A row lost or a disclosed value nulled; a frame that is not this year's build |

The raw side of `rows_reconcile` and the build share one function (`_cells`), so the drop rule is written once. The
null rules themselves are pinned by hand-computed rows in `tests/test_clean_qcew.py`, and the 2024-2025 build equals
the SQL build of the schema stage row for row (27,777,514 and 6,754,722 rows, `except` empty both ways).

**Not asserted, on purpose.** The ownership identity (own 1 + 2 + 3 + 5 = own 0 for `US000`) is exact in 2002, 2010,
2024 and 2025 but not before: in the 1990 annual file the total has 108,603,565 jobs against 108,602,735 for the
four, and every quarter of 1995 differs the same way (cause unverified). Annual means do not add either
(154,990,441 against 154,990,440 in 2024: each is rounded).

**Measured** (2026-11-10, 16 threads, 31 GB RAM, DuckDB 2.0; its default `memory_limit` here is 25 GB, 80% of RAM).

`/usr/bin/time -v uv run dd-clean bls build ...` on the 2024-2025 lake:

| Run | Wall | Peak RSS |
|---|---:|---:|
| `qcew.quarterly qcew.annual` into empty tables (27,777,514 + 6,754,722 rows) | 12.4 s | 7.8 GB |
| the same, replacing both years of both tables | 18.2 s | 7.8 GB |
| `qcew.annual` alone, replacing | 5.1 s | 2.3 GB |
| `oews.national oews.geo`, for comparison | 2.6 s | 0.8 GB |

One year replacing itself, by phase:

| One year, replacing itself | Stage | Checks | Delete | Insert | Total | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| `qcew.quarterly` 2024 (14,455,966 rows) | 2.3 s | 0.5 s | 2.5 s | 1.4 s | 6.9 s | 7.8 GB |
| the same, `memory_limit = '4GB'` | 3.9 s | 0.6 s | 2.5 s | 1.9 s | 9.2 s | 4.4 GB |
| the same, `memory_limit = '2GB'` | 5.1 s | 0.6 s | 2.4 s | 4.7 s | 13.2 s | 2.5 GB |
| the same, `memory_limit = '1GB'` | 10.3 s | 0.8 s | 2.6 s | 6.0 s | 20.3 s | 1.6 GB |
| the same, 1 thread | 16.2 s | 3.7 s | 3.0 s | 7.6 s | 30.9 s | 7.7 GB |
| `qcew.annual` 2024 (3,664,909 rows) | 1.0 s | 0.2 s | 0.8 s | 0.5 s | 2.4 s | 2.3 GB |

- **The plan is one pass.** The stage is one scan of the raw year (filters on `year` and `disclosure_code` pushed
  down, 20 of the raw table's 39 files and 17 columns read), three hash joins to the title tables, and one sort,
  which is most of the CPU. Nothing is materialised in Python, and the checks read the staged table.
- **Time is linear in the years written, memory flat in the history.** With the 2024 quarterly file copied under 18
  more years (293M raw rows, about the size of the real history), a build of all 20 years wrote 287,984,902 rows in
  1 min 55 s at 8.0 GB; replacing one year took 6.9-7.1 s at 2, 10 and 20 years, the delete included. So the full
  1990-2026 history should take 2-3 minutes for the quarterly table and about 1 for the annual one (the annual figure
  is extrapolated from two years; real early years are smaller than the copies).
- **The memory is not required.** 3.4 GB of the 7.8 GB is the staged year held uncompressed in an in-memory temp
  table, the rest the sort. DuckDB takes it because it may: `open_lake` sets no `memory_limit`, the default is 80% of
  the machine's RAM, and past it the stage and the sort spill to `.tmp/` in the working directory (git-ignored,
  removed on close). `dd-clean` has no option for the limit, as it has none for OEWS.
- **Replacing a year drops its files whole**: 0 delete files after any number of rebuilds, no file spans two years.
  But DuckLake keeps the replaced files for time travel, so on disk each rebuild adds a full copy (303 MB quarterly
  and 87 MB annual for the two years; 10.1 GB on disk for 3.1 GB live after the 20-year test). Expiring snapshots
  gives it back: in a throwaway lake, `call ducklake_expire_snapshots('lake', older_than => now())` then
  `call ducklake_cleanup_old_files('lake', cleanup_all => true)` removed the four dead copies of a year (187 MB, 12
  files) and left every row. Nothing in the repo runs them: they act on the whole lake and end time travel for every
  table, which is a policy to decide, not a step of this build.
- **In the lake** the two years are 303 MB (quarterly, 15 files of about 22 MB, the lake's `target_file_size`) and
  87 MB (annual, 5 files), snappy-compressed as the lake writes everything (zstd would be 114 MB against 158 MB for
  the 2024 quarterly year). The insert writes a year through several threads, so a scan returns runs of the sorted
  stage: the key order steps back at 88 places in the 27.8M quarterly rows. The files still hold near-disjoint
  `area_code` ranges, so one county in one year reads in 0.15 s on the 288M-row table.
- **Old files**, built by the same code in a throwaway lake with the current titles: annual 1990 (930,835 rows), 2002
  (3,580,607) and 2010 (3,600,171), quarterly 1995 (3,600,767) and 2002 (14,078,288) pass every check. In the 2002
  quarterly build only the 5,486,707 published rows have an establishment count; in 2010 all 2,185,334 suppressed
  annual rows have one.

## 10. Deliberately not done

- **A `suppressed` boolean, or the disclosure code as text**: the null pattern says it (section 6).
- **`state_fips`, a state name, a CBSA code, a `preliminary` flag**: the first three are derivable from `area_code`
  for the rows where they exist and null elsewhere; the last would come from a release calendar, not the data.
- **`geo_type` / `geo_area` / `geo_name` as in `oews.geo`**: `geo_area` would hold a different code system under the
  same name (`0010180` there, `C1018` here), and BLS's QCEW word is "area".
- **An integer `industry_level`, relabelled ownerships, a rewritten `U.S. TOTAL`**: invented values that are
  neither BLS's nor needed.
- **Long by month or by measure, published rows only, `-` rows kept as null rows, tables per geography**: built
  or sized in a prototype and rejected. Sizes are the 2025 quarterly year as one zstd parquet file:

  | Shape | Rows | Size | Buys | Costs |
  |---|---:|---:|---|---|
  | **Wide, one row per cell and quarter (chosen)** | 13.3M | 106 MB | Mirrors the BLS file; one row answers "this county, this industry, this quarter" | Three month columns instead of a date |
  | Long by month | 40.0M | 212 MB | A monthly employment series | 3x rows; the quarterly measures repeat three times or need a second table |
  | Long by measure, nulls dropped | 52.3M | 124 MB | No nulls | A suppressed cell becomes "only an establishments row"; every use needs a pivot; jobs and dollars in one column |
  | Published rows only | 5.58M | 91 MB | No nulls except the wage per job | Loses 7.7M real establishment counts and the fact that a suppressed cell exists |
  | With the `lq_*` and `oty_*` columns | 13.3M | 369 MB | BLS's own derived figures | 2.9x the size, 2x the build time and memory, 24 nullable columns with placeholders, all recomputable |
  | `-` rows kept as all-null rows | 14.6M | not built | The rectangle survives | 1.3M rows of 2025 that say nothing and look like suppression |
  | Split by geography | 11.6M county, 1.1M msa, 0.5M state, 18K national, 2.9K other | not built | Smaller tables per use | The same key and columns five times; areas are compared constantly |
- **Rebuilt aggregates, filled suppressions, deflated wages, crosswalked areas or industries**: analysis, not
  cleaning.
- **Narrower integers** (Int32 holds every count and wage per job): one integer type, no cast from the raw Int64,
  and no migration the day a value outgrows it.
- **Partitioning by year, and dimension tables in `lake.data.bls.qcew`**: section 1; names are inlined as in OEWS.

## 11. Verified since the design, and not verified

| Claim | Status |
|---|---|
| `ESTABLISHMENTS_DISCLOSED_FROM = 2004` | Measured, and exact in both file kinds. Annual: every suppressed row of 2001, 2002 and 2003 has 0 establishments, and 2,140,574 of the 2,179,369 of 2004 have more. Quarterly: every suppressed row of 2003 has 0, every one of 2004 more than 0. 2000 has no suppressed row |
| The built tables are right | An independent SQL rebuild from `lake.raw.bls.qcew` equals both tables row for row (27,777,514 and 6,754,722 rows). 26,099 rows of ten slices of BLS's [open data API](https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm) and all 2,160 final figures of the [revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) for 2024-2025 equal the tables, apart from the designed differences (dropped fillers, null wage per job where BLS writes 0) |
| Names resolve in every year | Every code has a title in every file opened (annual 1990, 2000-2004, 2010; quarterly 1995, 2002-2004, 2026 Q1). Other years not opened |
| The 44 `agglvl_code`s, unique keys | The same on every file opened |
| No published quarterly row has every measure 0 except the 2,060 of 2025 Q1 | Measured on 1995, 2002, 2003, 2004, 2024 and 2026 Q1 |
| 2026 (one quarter, no annual file) | The 2026 Q1 file meets every assumption of the build (3,050,251 rows, 36 `agglvl_code`s, no `-` rows, every code titled), checked in SQL. Not landed or built; a year without an annual file is covered by a test |
| Old files through `build_qcew` itself | Annual 1990, 2002, 2010 and quarterly 1995, 2002 only (section 9). 2000, 2001, 2003, 2004 and 2026 were checked in SQL for what the rules assume, not built |
| A full-history build | Not run: only 2024-2025 are in the lake. Section 9 gives a 20-year quarterly build on copies of the 2024 file; real early years are smaller |
| Annual equals its quarterly reconstruction | 2024-2025 only. It cannot hold before 2004, where suppressed quarters have no establishment count |
