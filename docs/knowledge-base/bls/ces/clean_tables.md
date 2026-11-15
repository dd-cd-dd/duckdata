# CES clean tables: how they are derived and how to query them

Why `lake.data.bls.ces.monthly`, `.annual`, `.diffusion` and `.collection_rates` have the shape they have, the rules of
the pivot that builds them, and how to read the result without double counting. Column by column they are in the
[clean data dictionary](ces_clean_data_dictionary.md); what the raw files hold is in the [README](README.md) and the
files it lists. The build is `dd_clean/bls/_ces.py`; the patterns it shares with every other clean table are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md).

Figures are from the files stamped 2026-11-06 13:30 GMT (first release of October 2026 data; 8,403,729 raw
observations) unless stated otherwise. The 2026-11-10 Real Earnings upload (8,404,025 observations) differs only by the
296 October 2026 real-earnings values; the V12 design and its measurements are in
[wip/target_schema.md](wip/target_schema.md), whose counts and reference figures the built tables reproduce.

| Table | Grain | Key (unique, non-null) | Rows | Columns |
|---|---|---|---:|---:|
| `lake.data.bls.ces.monthly` | month x industry x seasonal adjustment | `(date, industry_code, seasonally_adjusted)` | **808,868** | 41 |
| `lake.data.bls.ces.annual` | year x industry: BLS's annual averages, not seasonally adjusted | `(year, industry_code)` | **33,152** | 40 |
| `lake.data.bls.ces.diffusion` | month x index (total private, manufacturing) | `(date, industry_code)` | **860** | 12 |
| `lake.data.bls.ces.collection_rates` | month | `(date)` | **550** | 9 |

Derivation: the raw data table holds 8,079,868 monthly rows and 323,861 annual-average (`M13`) rows. The 27 measure
data types account for 8,069,588 of the monthly rows (the other 10,280 belong to 25 special series, section 7) and
pivot to 808,868 rows: 405,669 not seasonally adjusted and 403,199 adjusted, over 850 industries and 1,054 months
(1939-01 to 2026-10). The `M13` rows of the same 27 types pivot to 33,152 industry-years, 1939 to 2025.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| How many tables | **Four: `ces.monthly`, `ces.annual`, `ces.diffusion`, `ces.collection_rates`** | Monthly is the product. The annual averages are a second grain that monthly cannot reproduce: annual hours are employment-weighted and annual earnings hours-weighted, so a simple mean of twelve months is off by up to 2.73 hours and $118.87 a week. Putting `M13` in the monthly table would make a thirteenth month. The diffusion indexes and the collection rates answer questions the release answers and no table can recompute (section 2), but describe a set of industries or the survey, not one industry, so as `ces.monthly` columns they would be null on 848 of 850 industries |
| Shape | **Wide: one column per measure, one row per industry x period (x adjustment)** | A row is one line of a BLS table. Filter `seasonally_adjusted` once and every column is comparable. A long table puts jobs, hours, dollars, 1982-84 dollars and two index bases in one `value` column |
| Seasonal adjustment | **A key column, `seasonally_adjusted` boolean**, not paired `_sa` columns | The two are separate estimates of the same thing. Paired columns double the width to 54 measures, leave 2,472 rows without an adjusted twin and 2 without an unadjusted one, and make `preliminary` and the lineage ambiguous |
| Which measures | **All 27 monthly per-industry data types** | The aggregates and indexes look derivable but are not: BLS computes them from unrounded estimates, so `aggregate_weekly_hours` differs from `employment x avg_weekly_hours` by up to 0.15% (0.45% for production employees). Monthly `avg_weekly_earnings` is the one exception (exactly hours x hourly earnings rounded to the cent, in decimal), kept because it is the figure people quote and because the annual one is not. Dropping them saves 6 MB and loses values a user cannot get back |
| Units | **Whole units, `Int64`, for everything BLS publishes in thousands**: the three employment columns in jobs, the four aggregate-hours columns in hours, the two payroll columns in dollars | "In thousands" is the trap every CES user falls into once (`159293.0` read as jobs). `oews.*` stores jobs, so the tables now agree. With whole units the identities need no factor: `aggregate_weekly_hours / employment` is about `avg_weekly_hours`. The conversion is exact: no employment value has more than one decimal and every aggregate is a whole number of thousands (0 exceptions over every monthly and annual value of the nine data types). The largest value, 179,389,054,000 dollars a week, needs `Int64` |
| Month | **`date`, the first day of the month, plus `year`** | A `Date` sorts, plots, and takes `date_trunc`/interval arithmetic with no assembly. `year` is redundant with it, and kept: it is the column every `lake.data.bls.*` table shares, it is the join to `ces.annual` and `oews.*`, and it is what the reconcile check groups by. No `month` column: `month(date)` |
| Index base in the name | **Yes: `..._index_2007`, `..._index_2002`** | The all-employee indexes are 2007 = 100 and the production-employee ones 2002 = 100. Two columns in one row with different bases need telling apart without the dictionary. A rebase by BLS changes every value, and should be a rename (a new migration), not a silent reinterpretation |
| Employee group in the name | **No prefix = all employees; `production_` = production and nonsupervisory employees; `women_employment`** | All employees is the headline group, so it takes the short names (`employment`, `avg_hourly_earnings`), which also matches `oews.*.employment`. The twelve `production_` columns are the twelve all-employee hours and earnings columns, same order |
| Industry labels | **`industry_name`, `display_level`, `supersector_code`, `supersector_name`, `naics_code`, `naics_text`** inlined | As `oews.national_industry`: every code has its name beside it. `display_level` is BLS's name, unchanged: V8 called it `industry_level`, which in `oews` and `qcew` is text on another scale (`sector`, `naics3`), so a cross-dataset filter on it would silently match nothing. CES `industry_code` is CES's 8-digit code, not QCEW's `industry_code` (`31-33`, `1012`) |
| `naics_text` | **Verbatim BLS text, null where BLS prints `-`** | V8's `naics_code`, renamed. Free text: 703 plain codes, 110 lists or partials (`3361,2,3`, `part 238`), 37 `-`. `-` is a sentinel for "this industry has no NAICS code" (the aggregates above NAICS sectors and the 21 government-by-ownership rows), which is what null means |
| `naics_code` | **The OEWS / QCEW form, only where unambiguous** | A plain 3-6 digit code right-padded with `0` to 6 characters (`3364` -> `336400`), a 2-digit code as written (`23`), and `30000000` / `42000000` / `43000000` as `31-33` / `44-45` / `48-49`: 706 of 850 industries, one industry per code (the `naics_code_unique` check). Null for lists, `part` codes and `-`. It joins `oews.national_industry.naics_code`, but only like for like by ownership: Every CES industry with a `naics_code` is private (outside `90xxxxxx`, all under total private), while `oews.national_industry`'s 611xxx and 622xxx rows are all-owner (`own_code` 235: state and local schools and hospitals included): match those to `oews.national_ownership` with `ownership = 'private'`, and QCEW to its private ownership rows. The coverage of the join is not measured yet |
| Parent / roll-up column | **`supersector_code`: the level-2 parent, an 8-character `industry_code`**, with its `supersector_name`; null on the 5 industries at levels 0-1 | V8's 2-character prefix was not a roll-up: manufacturing and trade, transportation and utilities split into prefixes 31, 32 and 41-44, so `group by supersector_name` gave 'Manufacturing' one row beside 'Durable Goods'. The last `display_level = 2` row at or before an industry in `sort_sequence` maps all 845 industries at levels 2-7 to one of the 11 supersectors, agreeing with the code prefixes (30 takes 30-32, 40 takes 40-44) on every one; `supersector_parent` holds the build to both. Only the supersector is derived: the nearest-preceding-lower-level rule for the immediate parent is wrong for at least 30 rows |
| `preliminary` | **One boolean per `ces.monthly` row** | Footnote `P` is on every observation of a row or on none (0 mixed rows of 808,868), so one flag is exact. It is true on 2,042 rows: all of 2026-09 and 2026-10 |
| Flags in `ces.annual` | **`real_earnings_omit_october`**, plus a constant `seasonally_adjusted` (false) | Footnote `B` marks the 2025 real-earnings averages (types 12, 13, 31, 32) as 11-month averages, on all 1,950 of them, all or none per row (550 rows): without a column a 2024-to-2025 comparison silently mixes definitions. `seasonally_adjusted` makes `join ces.monthly using (industry_code, year, seasonally_adjusted)` take the 12 unadjusted months instead of fanning out over both adjustments |
| Series footnote `I` (adjusted independently) | **Dropped** | It varies by measure within 548 of the 842 adjusted industries, so it is neither a row property nor one column. It stays in `lake.raw.bls.ces.series.footnote_codes` |
| History | **None: a build replaces the whole table** | Unlike OEWS. Every CES upload restates every series (monthly revisions, concurrent seasonal adjustment, the February benchmark), so rows kept from an earlier build would mix vintages inside one series. Each table holds exactly one raw vintage, named by `dd_as_at_date` |

## 2. `ces.annual` against `ces.monthly`

`ces.monthly` without `date` and `preliminary`: `year`, the seven industry columns, `seasonally_adjusted` (always
false), the same 27 measures in the same order, units and dtypes, `real_earnings_omit_october`, then the three lineage
columns (`dd_effective_date` is January 1 of
`year` + 1: the annual average first exists with December's release). The values are BLS's own annual averages (raw
period `M13`), which exist only for the unadjusted series and only for a series-year with all twelve months, so there is
no row for 2026 and no adjusted variant. Every measure column of `ces.monthly` has annual values (none is empty here).

Two things differ in meaning from a month:

- An annual employment figure is the mean of twelve months, published to the same 100 jobs.
- The 2025 values of the four real-earnings columns are averages of eleven months (no October 2025 CPI; BLS footnote
  `B` on all 1,950 of them): `real_earnings_omit_october` is true on those 550 rows.

### `ces.diffusion` and `ces.collection_rates`

`ces.diffusion` is wide by span: `diffusion_index_1_month`, `_3_month`, `_6_month` (data types 21-23, published only
seasonally adjusted) and `_12_month` (24, only unadjusted), so the S/U code is not a key. Two rows a month, total
private (`05000000`) and manufacturing (`30000000`), whose industries are also in total private's index: never
average across rows. BLS computes the indexes over its own list of 4-digit industries, not in the lake, so they cannot
be rebuilt from `ces.monthly`. All four spans exist on all 860 rows, so they are `not null`; `preliminary` is footnote
`P`, on all four or none.

`ces.collection_rates` is one row per month (1981-01 to 2026-10) with the first-, second- and third-closing collection
rates (`CEU00000000C1`-`C3`) and the total-private third-closing response rate (`CEU05000000RR`, from 2009-04), in
percent. The series are filed under `00000000` and `05000000` but describe the survey, so there is no industry column.
A null is a closing not yet reached (C2 for 2026-10, C3 and RR for 2026-09 and 2026-10), a rate not yet collected (C2
before 1981-03, RR before 2009-04), a month BLS skipped (C2 1982-05, C3 1981-02) or a lapse null (C1 2025-10, C2
2025-09). Their annual averages (`M13`, 148 values) stay in raw.

## 3. Null policy

- **Nullable: `supersector_code` / `supersector_name` (levels 0-1 only), `naics_code`, `naics_text` and the 26
  measures other than `employment`** (`CES_NULLABLE`); in `ces.collection_rates` the four rates; nothing in
  `ces.diffusion`. A null measure always
  means "BLS published no number for this industry, period and measure". Nothing is filled or imputed.
- **Everything else is NOT NULL**, declared in the migration: the period, the industry code and labels, `seasonally_adjusted`,
  `employment`, `preliminary`, the lineage.
- **`employment` is NOT NULL.** A row exists when at least one of the 27 measures has an observation, and in every
  one of the 808,868 monthly and 33,152 annual rows since 1939 employment is among them, the October 2025 lapse month
  included. A nullable column that is never null makes every reader handle a case that does not occur. If BLS ever
  publishes an industry and period without its employment, `labels_found` fails the write and names the rows, the
  previous table stays, and making the column nullable is a deliberate later migration, not a silent null.

How to read a null in `ces.monthly`, by cause. Non-null counts are over all 808,868 rows:

| Columns | Non-null rows | Why the rest are null |
|---|---:|---|
| `employment` | 808,868 | Never: NOT NULL |
| `women_employment` | 572,180 | Published for 608 of 850 industries, from 1959 at the earliest |
| `production_employment` and the nine `production_` hours, earnings, aggregate and index columns | 400,788 | Published for 426 industries; none for government, total nonfarm or service-providing |
| The two `production_real_*` columns | 396,240 | As above, from 1964; never for October 2025; not yet for the latest month until the Real Earnings release |
| The nine all-employee hours, earnings, aggregate and index columns | 271,282 | Published for 549 private industries, from March 2006 |
| The two `real_*` columns | 270,108 | As above; never for October 2025; not yet for the latest month |
| The three all-employee overtime columns (`avg_weekly_overtime_hours`, `avg_hourly_earnings_excl_overtime`, `aggregate_weekly_overtime_hours`) | 35,080 | Manufacturing only (71 industries), from March 2006 |
| The three `production_` overtime columns | 47,142 | Manufacturing only (48 industries), from 1956 |
| `naics_text` | 743,788 | 37 industries have no NAICS code |
| `naics_code` | 656,630 | 144 industries have a list, a `part` code or no code |
| `supersector_code`, `supersector_name` | 798,328 | The 5 industries at levels 0-1 contain several supersectors |

The October 2025 real-earnings nulls (3,900 raw observations with footnote `A`, after the 2025 lapse in
appropriations) are permanent. They are why the reconcile check must count non-null values, not rows.

## 4. Metadata flow

| Metadata | Where it goes |
|---|---|
| Industry names, level, NAICS text and code | Left-joined from `ces.industry` after the pivot, on at most 809k rows. A code missing from the mapping gives a null name, for the `labels_found` check to refuse |
| Supersector | `supersector_code` = the last `display_level = 2` industry at or before the industry in `ces.industry.sort_sequence`, name its `industry_name`; null on levels 0-1. `ces.supersector` (the 2-character prefixes) is not used |
| Data types | Pivoted to columns through `CES_MEASURES`, `CES_DIFFUSION` (data type and seasonal code) and `CES_RATES` (series) |
| Seasonal code `S`/`U` | `seasonally_adjusted` |
| Period `M01`-`M12` | `date`. `M13` rows go to `ces.annual`. CES has no other period; one that is not a month (`S01`, `Q01`) fails the date parse and with it the build |
| Obs footnote `P` | `preliminary` in `ces.monthly` and `ces.diffusion`: membership in the comma list |
| Obs footnote `A` | Dropped: it is exactly the null October 2025 real earnings |
| Obs footnote `B` | `ces.annual.real_earnings_omit_october` (section 2) |
| Obs footnotes `D`, `E`, `F` | Only on the survey-rate series: notes on named cells, in the data dictionary |
| Series footnote `I` | Dropped (section 1) |
| `publishing_status`, `sort_sequence` (used only to derive `supersector_code`), `selectable`, `series_title`, `begin_*`/`end_*` | Stay in `lake.raw.bls.ces`. The null pattern shows what is published; `industry_code` order is close to BLS's print order |
| `series_id` | Not stored: `'CE' || (case when seasonally_adjusted then 'S' else 'U' end) || industry_code || <data type code>` |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` (the last three columns, in this order) from the data table, `max` per key. The observations of one key share a period and so one `dd_effective_date`; the `one_vintage` check holds the raw observations to one upload, so the other two `max` pick among equals. Label tables contribute none: they can carry another stamp, and a label re-upload must not mask the values' vintage |

## 5. Querying the tables safely

Figures are from the 2026-11-06 vintage.

- **Always filter `seasonally_adjusted` in `ces.monthly`.** Adjusted and unadjusted are two estimates of the same
  jobs: summing or averaging across them double-counts. Use `true` for month-to-month change, `false` for levels
  compared with `ces.annual`, QCEW or OEWS. Eight residential/nonresidential specialty-trade industries exist only
  unadjusted.
- **Totals are rows, not sums.** `industry_code = '00000000'` is total nonfarm, `'05000000'` total private. Read them.
- **Only `display_level = 2` adds up.** The 11 supersector totals sum to total nonfarm exactly, in jobs, in every
  month since 1939 and for both adjustments. Levels 3 to 7 are partial and contain overlapping alternative
  aggregates: for March 2025, unadjusted, they sum to 140.6, 162.4, 141.5, 71.7 and 40.9 million against 157.5
  million. Level 1 is four overlapping aggregates (403.5 million, 2.56 x total nonfarm). Never `sum(employment)` without a
  `display_level` filter, and never `group by supersector_code` and sum without one: a supersector's group holds its
  own total row and every level below it.
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the aggregate
  industry's own row, or weight by the aggregate columns (`sum(aggregate_weekly_payrolls) /
  sum(aggregate_weekly_hours)`), which reproduces BLS only to rounding.
- **The latest month is not complete.** October 2026 has 350 rows (175 industries) against 1,692 for September, with
  hourly earnings on 76 and real earnings on none. `where date = (select max(date) ...)` silently keeps a fifth of the
  industries. Take the latest month per industry, or the latest month where `not preliminary`.
- **`preliminary` rows will be revised**, twice, in the next two monthly releases. Everything is revised each
  February at the benchmark. The table is one vintage (`dd_as_at_date`), replaced whole by each build, so a
  number read today can differ after the next build. It is not a history of what BLS said when.
- **Months are contiguous** within an (industry, adjustment): no gaps, so
  `lag(employment) over (partition by industry_code, seasonally_adjusted order by date)` is the previous month.
  Industries start at different dates (740 of the 850 in 1990, 32 in 1972, 26 in 1939, none after 2001) and the
  all-employee hours and earnings columns only in March 2006, so an early month has fewer industries and more nulls,
  not zero employment.
- **Annual figures come from `ces.annual`**, never from averaging `ces.monthly`: right for employment, wrong for
  hours and earnings. `ces.annual` joins to `ces.monthly` `using (year, industry_code, seasonally_adjusted)`, which
  takes the unadjusted months.
- **Units.** Employment in jobs, published to the nearest 100 (1,000 for 21 top-level industries), so the trailing
  zeros are not precision. Aggregate hours and payrolls are weekly, published to the nearest 1,000. Earnings are
  current dollars; `real_*` are 1982-84 dollars, with CPI-U behind the all-employee columns and CPI-W behind the
  `production_` ones, so do not compare the two groups' real earnings. Index columns name their base year; the two
  groups' indexes are not comparable in level either.
- **`naics_code` joins OEWS, `naics_text` is BLS's text.** `naics_code` holds the 706 industries with one NAICS code
  in the 6-character OEWS form (`336400`, `23`, `31-33`); the rest are lists (`3361,2,3`), partials (`part 238`) or
  null in `naics_text`. Government is defined by ownership and has no NAICS code. CES `industry_code` is not QCEW's
  `industry_code`.
- **Every CES `naics_code` is private-only; OEWS's 611 and 622 are not.** The 706 industries with a `naics_code` are
  all outside government (`90xxxxxx`) and under total private (the ten private supersectors sum to `05000000` exactly).
  `oews.national_industry` holds 611xxx and 622xxx all-owner (`own_code` 235, state and local schools and hospitals
  included), so a join there on `611100` or `622000` sets private jobs beside all-owner ones. For those, join
  `oews.national_ownership` with `ownership = 'private'`; for QCEW, its private ownership rows. CES's own state and
  local schools and hospitals (`90921611`, `90931611`, `90922622`, `90932622`) have no `naics_code`.
- **Derived columns mostly do not recompute.** The aggregates are within 0.5% of employment x hours, not equal: BLS
  works from unrounded estimates. Monthly `avg_weekly_earnings` is the exception: exactly hours x hourly earnings
  rounded to the cent on all 271,282 all-employee and 400,788 production values, provided the comparison is in
  decimal (`round(avg_weekly_hours * avg_hourly_earnings, 2)` on the doubles misses on 8,554 rows, a binary
  floating-point artefact). In `ces.annual` it is not the product (10,387 of 10,431 and 16,261 of 16,377 differ). Use
  the published column.
- **No row order is promised.** The build sorts by the key, so the parquet row groups are clustered by `date` and a
  date filter prunes well (a 2026 filter reads 324 kB), but DuckLake's parallel insert writes the row groups of a
  large file in any order: `order by` when order matters.

## 6. What a build guarantees

A build replaces the whole table in one transaction (section 1, History); an empty build is refused, so an
aborted fetch cannot empty the table. `write_ces` collects the lazy build once and, before the write, `ces_checks`
asserts on the collected frame and, where named, on the table's raw observations. Every read of one build, its
checks' included, is of the lake snapshot the build started on (`CesBuild.version`), so a fetch another process
commits meanwhile cannot mix two uploads into a table:

| Check | Tables | What it guards |
|---|---|---|
| `unique_key` | all | a join fanning out (a duplicate code in `ce.industry`) |
| `fixed_adjustment` (raw) | diffusion, collection_rates | 21-23 only S, 24 only U; C1-C3 only on `CEU00000000`, RR only on `CEU05000000`: these tables have no adjustment or industry column for a stray series to land in |
| `known_data_types` (raw) | all | every data type in raw is one a table takes or one of the six `CES_RAW_ONLY` (19, 20, 25, 26, 36, 37): a type BLS adds would otherwise reach no table and no error |
| `labels_found` | all | only the `CES_NULLABLE` columns are null: an unknown industry or seasonal code, a row without `employment` or a diffusion span |
| `supersector_parent` | monthly, annual | `supersector_code` is one of the 11 `CES_SUPERSECTORS` on every row at levels 2-7, the one the code prefix names (30 for 30-32, 40 for 40-44, else its own), and null with its name on levels 0-1: a new level-2 row or a re-sorted `ce.industry` fails it |
| `naics_code_unique` | monthly, annual | at most one `industry_code` per non-null `naics_code`, so a join to OEWS cannot fan out |
| `effective_matches_period` | all | `dd_effective_date` is the first of the month after `date`; January 1 of `year` + 1 in `ces.annual` |
| `values_reconcile` (raw) | all | per `year`, non-null cells = non-null raw values of the table's data types and periods (8,065,984 monthly, 323,713 annual, 3,440 diffusion, 1,850 rates on the 2026-11-10 vintage): two observations of one cell, or one under a series the table does not take. Raw is counted in one read, not the build's year bands, so a year no band reads fails |
| `counts_whole` (raw) | monthly, annual | no raw value of the nine thousands data types has a fraction left after `x 1,000` (tolerance 0.001) |
| `one_vintage` (raw) | all | one `dd_as_at_date` and `dd_sourced_at` across the table's raw observations and the built rows |
| `annual_unadjusted` (raw) | annual | no annual average of a series that is not `U`, so the constant `seasonally_adjusted = false` is true |
| `footnote_b_scoped` (raw) | annual | `B` only on `M13` of types 12, 13, 31, 32, on all or none of a row's such observations |
| `preliminary_whole_row` (raw) | monthly, diffusion | `P` on all or none of a row's observations |

Correctness of the written tables, 2026-11-06 vintage: unpivoted back to observations they match raw value for value,
both ways (8,065,688 monthly and 323,713 annual cells, none missing, none extra), and match BLS's own flat file as
downloaded on 2026-11-10 digit for digit. The 8,403,729 raw rows are 8,065,688 + 323,713 cells, 3,900 null October
2025 real earnings and 10,428 rows of the 14 data types left in `lake.raw.bls.ces`. Section 8 lists figures to re-check
after a change.

The V12 build, 2026-11-10 vintage: an independent rebuild in plain DuckDB SQL over `lake.raw.bls.ces` (its own pivot,
its own parent and NAICS rules) matched all four tables row for row and cell for cell (808,868 x 41, 33,152 x 40,
860 x 12 and 550 x 9 cells, none missing, none extra). Against V8's build of the same vintage, every measure,
`preliminary` and lineage cell is unchanged; `industry_level` and V8's `naics_code` reappear unchanged as
`display_level` and `naics_text`; only `supersector_code` (every row: 2 characters to the parent's 8) and
`supersector_name` (375,954 monthly rows: the prefixes 31, 32 and 41-44 now name their supersector, levels 0-1 null)
changed, as designed.

## 7. Deliberately not done

- **A long table**, **paired `_sa` columns**, **a core table without aggregates**: section 1.
- **Quarterly averages and the 3-month average change.** Data types `19`, `20`, `25`, `36`, `37` and `26`: every one
  of their 4,988 values recomputes exactly from the adjusted monthly columns, so they stay in `lake.raw.bls.ces`.
- **The annual averages of the collection rates** (`C1`-`RR`, `M13`, 148 values): outside every table's grain.
- **A `latest` table or view**: `where preliminary` is the latest release, two months side by side as BLS prints them.
- **`employment` nullable**: section 3.
- **Identity checks in `ces_checks`** (supersectors sum to total nonfarm): section 8.
- **Skipping a build whose vintage is already written**: it would save the rewrite, and stop a rebuild after a code
  or label change from taking effect.
- **A `month` column, `period`, `series_id`, `publishing_status`, `sort_sequence`**: derivable or unused (section 4).
- **Parsing `naics_code`** into a list or a plain-code column: the lists use three notations (`3361,2,3`,
  `332200;991,9`, `334512,4,6-9`) and a parser would be guessing. The regex in section 5 is the honest subset.
- **An immediate-parent industry column or roll-up flags**: section 1. `display_level = 2` is the one safe filter.
- **Per-measure preliminary or footnote columns**: one flag is exact (section 1).
- **Keeping vintages** (a table keyed by `dd_as_at_date`): a different, much larger product. DuckLake snapshots
  hold earlier builds for as long as they are not expired.
- **Thousands as published** (`employment_thousands`, `Float64`): matches BLS's printed tables and nothing else in
  the lake.
- **`Int32` employment**: it fits (160 million), but `oews.*.employment` is `bigint` and the payroll columns need it.

## 8. Reference figures a correct build reproduces

All equal in the tables built from the 2026-11-06 vintage, and re-checked against the BLS pages and the BLS public API
on 2026-11-10. They are vintage-bound: the next release can change September and October 2026 and every adjusted
value, and the February 2027 benchmark everything from April 2025 (unadjusted) and 2022 (adjusted). The March 2025
benchmark levels are the most durable.

`employment`, [Employment Situation Table B-1](https://www.bls.gov/news.release/empsit.t17.htm), in jobs:

| Industry (`industry_code`) | Unadjusted 2025-10 | Unadjusted 2026-10 | Adjusted 2025-10 | Adjusted 2026-08 | Adjusted 2026-09 | Adjusted 2026-10 |
|---|---:|---:|---:|---:|---:|---:|
| Total nonfarm (`00000000`) | 159,355,000 | 160,277,000 | 158,408,000 | 159,068,000 | 159,128,000 | 159,293,000 |
| Total private (`05000000`) | 135,666,000 | 136,624,000 | 135,018,000 | 135,724,000 | 135,802,000 | 135,961,000 |
| Manufacturing (`30000000`) | 12,606,000 | 12,693,000 | 12,603,000 | 12,649,000 | 12,662,000 | 12,681,000 |
| Retail trade (`42000000`) | 15,444,500 | 15,516,600 | 15,438,000 | 15,482,600 | 15,495,300 | 15,501,300 |
| Health care and social assistance (`65620000`) | 23,547,200 | 24,052,500 | 23,485,800 | 23,929,700 | 23,949,500 | 24,004,600 |
| Leisure and hospitality (`70000000`) | 16,916,000 | 16,956,000 | 16,948,000 | 16,964,000 | 16,977,000 | 16,964,000 |
| Federal (`90910000`) | 2,747,000 | 2,684,000 | 2,748,000 | 2,681,000 | 2,678,000 | 2,677,000 |

`avg_hourly_earnings` / `avg_weekly_earnings`, adjusted, [Table B-3](https://www.bls.gov/news.release/empsit.t19.htm):

| Industry | 2025-10 | 2026-10 |
|---|---:|---:|
| Total private (`05000000`) | 36.85 / 1,260.27 | 38.00 / 1,307.20 |
| Manufacturing (`30000000`) | 35.87 / 1,434.80 | 37.24 / 1,508.22 |
| Retail trade (`42000000`) | 25.72 / 769.03 | 26.55 / 801.81 |
| Leisure and hospitality (`70000000`) | 23.01 / 589.06 | 23.90 / 609.45 |

- [March 2025 benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), unadjusted `employment` for 2025-03:
  total nonfarm 157,540,000 (adjusted 158,377,000), total private 133,646,000, manufacturing 12,620,000, government
  23,894,000. The 11 supersectors sum to 157,540,000.
- Total private, adjusted, 2026-10: `aggregate_weekly_payrolls` 177,728,204,000,
  `aggregate_weekly_hours_index_2007` 117.4.
- `ces.annual`, from the lake only (no BLS page): total nonfarm `employment` 1939 30,645,000; 2000 132,011,000; 2020
  142,186,000; 2025 158,457,000. Total private 2025: `employment` 134,948,000, `avg_weekly_hours` 34.3,
  `avg_hourly_earnings` 36.45, `avg_weekly_earnings` 1,248.86, `real_avg_weekly_earnings` 387.63,
  `aggregate_weekly_payrolls` 168,530,592,000.
- Identities, exact in `employment` in all 2,108 (month, adjustment) groups: the sum of `display_level = 2` is total
  nonfarm; `00` = `05` + `90`; `05` = `06` + `08`; `07` = `08` + `90`; `30` = `31` + `32` (by the first two digits of
  the total rows' `industry_code`).
- 2026-11-10 vintage: `ces.diffusion` total private 1-month 59.4 / 54.2 (P) / 57.6 (P) for 2026-08 to 2026-10,
  manufacturing 68.8 / 51.4 / 62.5, total private 12-month 2026-10 51.8; `ces.collection_rates` 2026-08 C1 64.7, C2
  90.6, C3 91.1, RR 42.8; `ces.annual` `real_earnings_omit_october` true on 550 rows, all 2025. The full list, with
  the query for each, is section 7 of [wip/target_schema.md](wip/target_schema.md). They are facts about BLS's data on this vintage, good for validating a build by hand, and
  deliberately not `ces_checks`: a month BLS published out of balance would otherwise block the whole table.
