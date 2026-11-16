# SAE clean tables: how they are derived

Why `lake.data.bls.sae` is nine tables, and the rules that turn the observations of `sm.data.1.AllData` into them.
Column by column they are in the [clean data dictionary](sae_clean_data_dictionary.md); the codes in
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md), what the measures mean and how BLS revises them in
[methodology_and_comparability.md](methodology_and_comparability.md). The build is `dd_clean/bls/_sae.py`, the DDL
`incubator/V13__data_bls_sae_by_question.sql`; the patterns shared with every other clean table are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md).

The lens is OEWS's: one table per question an analyst asks, so that a query with no `where` on a "type" column
cannot double count across geographies. Every figure below was measured on 2026-11-15 on tables built from one raw
vintage, the files stamped 2026-10-20 14:00 UTC (data through September 2026, 2025 benchmark; 9,943,746
observations of 22,927 series). Tables are written `sae.<table>` for short (`sae.state_monthly` is
`lake.data.bls.sae.state_monthly`); a raw table is written in full (`lake.raw.bls.sae.data_1_alldata`).

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, all history | Rows, latest |
|---|---|---|---|---:|---:|
| `state_monthly` | Jobs, hours and earnings of an industry in a state (50 states, DC, PR `72`, VI `78`), month by month | `(date, state_fips, industry_code)` | `area_code` `00000`, `state_code` not `00`/`99`, `M01`-`M12` | 1,829,094 | 4,162 (2026-09) |
| `state_annual` | The same, BLS's annual averages | `(year, state_fips, industry_code)` | the same series, `M13` | 149,303 | 4,162 (2025) |
| `metro_monthly` | An industry in one of the 393 metropolitan statistical areas (387 U.S. + 6 PR) | `(date, metro_code, industry_code)` | `area_code` ending `0`, not `00000` | 4,353,969 | 9,977 |
| `metro_annual` | The same, annual averages | `(year, metro_code, industry_code)` | the same series, `M13` | 355,348 | 9,977 |
| `metro_division_monthly` | An industry in one of the 37 metropolitan divisions of 13 large MSAs | `(date, division_code, industry_code)` | `area_code` ending `4` | 867,258 | 1,986 |
| `metro_division_annual` | The same, annual averages | `(year, division_code, industry_code)` | the same series, `M13` | 70,782 | 1,986 |
| `new_york_city_monthly` | An industry in New York City, BLS's one nonstandard area | `(date, industry_code)` | `area_code` `93561` | 45,801 | 105 |
| `new_york_city_annual` | The same, annual averages | `(year, industry_code)` | the same series, `M13` | 3,738 | 105 |
| `diffusion_index` | How widespread job growth is across the 50 states + DC, or the 387 U.S. MSAs | `(date, universe, span_months)` | `state_code` `00` and `99` (types `21`-`24`) | 3,432 | 8 |

History and breadth (monthly rows; the annual tables follow with one row per area-industry-year):

| Table | First month | Areas | Industries | Rows in 1980 / 1990 / 2025 |
|---|---|---:|---:|---|
| `state_monthly` | 1939-01 (46 states; all 53 units from 1980) | 53 | 308 | 636 / 46,836 / 49,944 |
| `metro_monthly` | 1949-01 (complete from 2000, when Walla Walla begins) | 393 | 166 | 624 / 114,492 / 119,724 |
| `metro_division_monthly` | 1949-01 | 37 | 186 | 96 / 22,872 / 23,832 |
| `new_york_city_monthly` | 1950-01 | 1 | 105 | 12 / 1,188 / 1,260 |
| `diffusion_index` | 1991-01 | 2 universes x 4 spans | | 96 a year |

Only total nonfarm exists before 1990; detailed industries begin in 1990, AE hours and earnings in 2007 (2011 for 68
metros new under the 2023 delineations), PE series in 2001 ([methodology](methodology_and_comparability.md#coverage-over-time)).

## The latest data

Every series ends in the same month (2026-09 in this vintage) and footnote `P` is on exactly that month's
observations, so `preliminary` is the latest month on every monthly table:

```sql
from lake.data.bls.sae.state_monthly where preliminary;                        -- 4,162 rows, 2026-09, 53 units
from lake.data.bls.sae.state_annual where year = 2025;                         -- 4,162: the latest annual averages
from lake.data.bls.sae.metro_monthly where preliminary;                        -- 9,977 rows, 393 MSAs
from lake.data.bls.sae.metro_annual where year = 2025;                         -- 9,977
from lake.data.bls.sae.metro_division_monthly where preliminary;               -- 1,986 rows, 37 divisions
from lake.data.bls.sae.metro_division_annual where year = 2025;                -- 1,986
from lake.data.bls.sae.new_york_city_monthly where preliminary;                -- 105 rows
from lake.data.bls.sae.new_york_city_annual where year = 2025;                 -- 105
from lake.data.bls.sae.diffusion_index where preliminary;                      -- 8 rows
```

Add `and industry_level = 'total'` for total nonfarm per area (53, 393, 37 and 1 rows). A monthly row holds every
measure BLS publishes for its cell: employment unadjusted and seasonally adjusted, production employment, and
all-employee and production-employee hours and earnings. The latest annual year is the last complete calendar
year: there is no 2026 `M13`. History rides along: each release restates every series, so each table is replaced
whole from one raw vintage and the latest month will be revised once, in the next release
([revisions](methodology_and_comparability.md#revisions)).

## 1. Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| Shape | **One table per geography and grain**: state, metro, metro division and New York City, each monthly and annual, plus `diffusion_index` | The geographies overlap: U total nonfarm over all 484 areas in 2026-09 is 354,766,700 jobs, 2.2x the 160,096,000 of the 53 statewide units. Divisions sum exactly to their MSA, metros filed under a state exceed it (DC 4.58x) and NYC (4,801,900) lies inside division 35614 (6,390,300). Kept in the division table, NYC inflated an unfiltered 2026-09 division total by 9.8% (53,624,700 against 48,822,800), so it has its own pair and no table nests geographies |
| Two grains | **Monthly and annual tables**, as `ces.monthly` / `ces.annual` | `M13` is BLS's annual average and not derivable: hours and earnings are weighted (up to $123.27 a week off the 12-month mean), and a float `avg()` of employment disagrees with BLS's rounding on about 10,690 series-years ([methodology](methodology_and_comparability.md#annual-averages-m13)). `M13` exists only on U series, so the annual tables have no adjusted column |
| Partial-year averages | **Null**: an annual measure is null when its series has fewer than 12 monthly values that year | BLS publishes 40 `M13` values averaging 9 or 11 months (section 2). A `months_in_average` column would be wrong on the row: on all 40, the same row's employment covers 12 months. Nulling keeps every row (none of the 40 is employment) and makes every annual value a 12-month average |
| Seasonal adjustment | **Two columns, `employment_not_seasonally_adjusted` and `employment_seasonally_adjusted`**, not a key column | Only employment is adjusted, so the pair is one extra column; every adjusted month has its unadjusted twin (0 exceptions); `P` and the lineage are per period, so `preliminary` is the same for both. A key column would add 956,628 rows (766,236 state, 173,193 metro, 16,317 division, 441 NYC) whose seven other measures are null by construction, and make every unfiltered sum count the month twice. Neither column is called `employment`: in `ces.monthly` that name is adjusted or not according to `seasonally_adjusted`, and the state release headlines adjusted change (New Jersey 2026-09: +14,900 adjusted, +27,900 unadjusted) |
| Which measures | **Eight published level types: `01` U and S, `06`, `02`, `03`, `11`, `07`, `08`, `30`**. Type `26` stays in raw | `26` recomputes exactly from `employment_seasonally_adjusted` (235,086 of 235,086, section 8). Weekly earnings are kept: hours x hourly earnings misses on 3,239 monthly AE and 151 PE rows |
| Diffusion indexes | **Kept, in their own table** | They rebuild exactly from the adjusted total nonfarm the state and metro tables hold (3,432 of 3,432), but only over a universe BLS does not document: the 387 U.S. MSAs (386 before 2000), no PR, no divisions, no NYC, averaging the units with both months; over all 431 metro areas 15 of 429 one-month values match. They are another grain (universe, span, month), so they get a table, not columns |
| Units | **Jobs as whole jobs, `bigint`**: `round(value * 1000)` | Every jobs value is a multiple of 0.1 thousand, so the conversion is exact; a bare cast is a job short on 29,875 area values. Hours and dollars stay `double` as published |
| Codes | **Verbatim, under OEWS's column names**: `state_fips`, `metro_code` (5-digit CBSA), `division_code`, `industry_code` (8 digits), each beside its `_name` | They join `oews.state`, `oews.metro` and `oews.metro_division` with `using (...)`. QCEW takes them through an expression (section 5) |
| Industry level | **`industry_level`, a `Literal`**, hand-kept for 27 codes, by shape for the rest (section 3) | `lake.raw.bls.sae.industry` states no level. It says which rows add up (section 5): in 2026-09 the ten `supersector` rows sum to total nonfarm in all 53 statewide units, while an unfiltered sum is 6.6x. The name and the values `sector`, `naics3`, `naics4` are OEWS's (`oews.national_industry.industry_level`, text); `naics5_6` and the levels above `sector` are SAE's own. `ces.*.industry_level` is BLS's numeric display level, a different column under the same name |
| Supersector | **`supersector_code`: the one of the ten summing supersectors a row falls under** | The raw `supersector_code` is the first two digits, which puts 2,073 detail rows of 2026-09 under `10`, `20`, `31`, `32`, `41`, `42` or `43`, codes of no `supersector` row, so `where supersector_code = '30'` missed the manufacturing detail. Totals and aggregates keep their own code (`00`, `05`-`08`) |
| A metro's state | **Not carried** | A metro's `state_code` is a filing key: 47 metros are multi-state, and divisions are filed under other states than their MSA ([identifiers](identifiers_and_crosswalks.md#areas)) |
| A division's MSA | **Not carried** | No BLS file gives it. The 37-row OMB map is in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa), checked against the exact sums |
| `preliminary` | **One boolean per monthly and diffusion row**; none on annual rows | `P` is on whole rows only (`footnote_whole_row`); no `M13` carries it |
| Footnote `C` | **Dropped** | 41 values of 2024, mixed within a cell-month, so a row flag would not be exact ([methodology](methodology_and_comparability.md#corrections)) |
| Null observations | **The 65 null observations are dropped as fillers**, so `employment_not_seasonally_adjusted` is NOT NULL | One series' 1982-1986 run (Tacoma-Lakewood total nonfarm) with no other measure in those months: a row of nulls would read as a published cell. Every other row has its U employment (0 exceptions) |
| Build grain | **Whole table, one transaction** | Every release restates history and the lake holds one vintage; rows kept from an earlier build would mix vintages |
| `year` dtype | **`smallint`**, as `oews.*` and `ces.*` | The raw `year` is `SMALLINT`, and the tables join on the same type |

## 2. Which raw row lands in which table

The route is a pure function of `series_id` (`SM` + seasonal + state + area + industry + data type), so the build
reads `lake.raw.bls.sae.data_1_alldata` alone. The last digit of the area code says the kind: 393 MSAs end in `0`,
the 37 divisions in `4`, NYC `93561` in `1`, the pseudo-area `99999` in `9`.

| Raw rows | Table | Column |
|---|---|---|
| `state_code` `00` or `99` (types `21`-`24`) | `diffusion_index` | `universe` `states` (`00`) / `msas` (`99`); `span_months` 1, 3, 6, 12 from `21`-`24` |
| `area_code` `00000`, other `state_code`, `M01`-`M12` | `state_monthly` | `01` U -> `employment_not_seasonally_adjusted`; `01` S -> `employment_seasonally_adjusted`; `06`, `02`, `03`, `11`, `07`, `08`, `30` (all U) -> their columns |
| the same, `M13` | `state_annual` | the same U columns; null where the series has fewer than 12 monthly values that year |
| `area_code` ending `0`, not `00000` | `metro_monthly` / `metro_annual` | as above |
| `area_code` ending `4` | `metro_division_monthly` / `metro_division_annual` | as above |
| `area_code` `93561` | `new_york_city_monthly` / `new_york_city_annual` | as above |
| type `26` (537 series) | none | recomputes exactly (section 8) |
| `value` null (65 rows) | none | fillers |

A series on no route, or on two, fails the build (`routed`, section 6); 0 series of either raw file do. Raw to
tables, accounted for: the four monthly area tables hold 7,096,122 rows. The eight area tables hold 9,705,123
non-null measure values and `diffusion_index` 3,432, together 9,708,555 = 9,943,746 observations - 65 nulls -
235,086 type-26 values - 40 partial-year averages.

**What a clean table does not reach** (everything else in raw is a value in exactly one table):

| Raw content | Size | Why it is left out |
|---|---|---|
| Type `26`, 3-month average change | 537 series, 235,086 values | Recomputes exactly (section 8) |
| The null observations of `SMU53451040000000001` | 65 rows | Fillers with no number |
| Partial-year `M13` values | 40 values (7 state, 24 metro, 9 division) | 21 Puerto Rico total-private AE hours and earnings years from `M04` of 2013 or 2015 (9 months), 19 PE years of 2005 from `M02` (11 months), unmarked in raw beside 12-month averages |
| Footnote `C` | 41 values | Mixed within rows; the values themselves are in the tables |
| `lake.raw.bls.sae.series.state_code` of metro, division and NYC series | 14,531 series | A filing key that reads as containment |
| `benchmark_year`, `begin_*`, `end_*`, `series.footnote_codes` | 22,927 series | Constant (2025, 2026 `M09`, null) or what the rows already show |
| `series_id` | | `'SM' \|\| seasonal \|\| state_code \|\| area_code \|\| industry_code \|\| data_type_code`; the `state_code` of a metro, division or NYC series is in `lake.raw.bls.sae.series` |

## 3. Decode rules

Each rule leaves a code it does not know null, and `labels_found` then refuses the table instead of the build
guessing.

| Output | Rule |
|---|---|
| `date` | `year` + `period` `M01`-`M12` parsed `%YM%m`: the first of the month. Any other period fails the parse and the build |
| `employment_not_seasonally_adjusted`, `employment_seasonally_adjusted`, `production_employment` | `round(value * 1000)` as `bigint` |
| `industry_level` | In this order: `00000000` `total`; `05`, `06`, `07`, `08` (as `xx000000`) `aggregate`; `15`, `30`, `40`, `50`, `55`, `60`, `65`, `70`, `80`, `90` `supersector`; `10`, `20`, `31`, `32`, `41`, `42`, `43` `supersector_part`; `90910000`, `90920000`, `90930000`, `90940000` `government_ownership`; any other `90` code `government_detail`; any other `xx000000` code null (a new supersector fails the build); `43400089` (NAICS 48-49) or a code ending `0000` (a NAICS 2-digit sector such as `65620000` Health Care and Social Assistance) `sector`; ending `000` `naics3`; ending `00` `naics4`; else `naics5_6` |
| `supersector_code` | The first two digits, then `10`, `20` -> `15`; `31`, `32` -> `30`; `41`, `42`, `43` -> `40`. Fifteen values: `00`, `05`-`08` and the ten supersectors |
| `universe`, `span_months` | `00` -> `states`, `99` -> `msas`; `21` -> 1, `22` -> 3, `23` -> 6, `24` -> 12 |
| `preliminary` | Footnote `P` on the row's observations |
| Annual measures | The `M13` value, null when the same series has fewer than 12 non-null monthly values that year |
| Names | `state_name` from `lake.raw.bls.sae.state`, `metro_name` / `division_name` from `area.area_name`, `industry_name` from `industry`, `supersector_name` from `supersector` by the mapped `supersector_code`; left-joined after the pivot |

The 310 codes by level: `total` 1, `aggregate` 4, `supersector` 10, `supersector_part` 7, `government_ownership` 4,
`government_detail` 19, `sector` 12, `naics3` 72, `naics4` 163, `naics5_6` 18. The eleven `xxNN0000` codes outside
`90` are NAICS 2-digit sectors whose 3-digit children are `xxNNN000` codes; levelled by shape alone they sat beside
their own children (California's `naics3` rows summed to 22,523,300 against 18,113,700 total nonfarm). `naics5_6` is
one level because shape cannot tell five digits from six: six of the codes ending in one `0` are five-digit NAICS
industries that are also their own only six-digit industry, and `70722590` (Limited-Service Restaurants and Other
Eating Places) is a CES combination of six-digit industries ([NAICS 2022](https://www.census.gov/naics/)). No two
codes of one of `sector`, `naics3`, `naics4`, `naics5_6` nest (`levels_disjoint`).

## 4. Metadata flow and null policy

| Metadata | Where it goes |
|---|---|
| Names | `state_name`, `metro_name`, `division_name`, `industry_name`, `supersector_name` from the label tables of the same vintage. `lake.raw.bls.sae.industry` names `15000000` "Mining, Logging and Construction" and `43000000` "Transportation, Warehousing, and Utilities"; `supersector_name` takes `supersector`'s spelling ("Mining, Logging, and Construction", "Transportation and Utilities") |
| Hierarchy | `industry_level` and `supersector_code` (section 3). No other parent: a NAICS code's parent is not always published |
| `P` | `preliminary` |
| `C` | Not carried (section 1) |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at`: the `max` over the observations a row merges. Within a row they agree: `dd_effective_date` is the first of the month after `date` (January 1 of `year + 1` on annual rows) and the lake holds one upload. `dd_sourced_at` is never the build's clock |

- **Nullable: the measures only, never `employment_not_seasonally_adjusted`.** A null means "BLS publishes no such
  series for this area and industry, or not in this month", and on an annual row also "the year is partial".
  Nothing is filled: a published 0 stays 0 (737 monthly and 53 annual employment values of 10 series, fewer than 50 jobs), and
  there is no adjusted value where BLS publishes none.
- **Why the rest are null**: adjusted employment exists for 34 statewide industries and for metro, division and NYC
  total nonfarm only, from 1990; there are no government hours or earnings; metro all-employee hours and earnings
  exist for total private only, production-employee ones for 17 industries; AE hours from 2007, PE from 2001; PE
  employment for 137 series only, and the PE triple is incomplete on 429 rows of 2001-2004, so each column is null on
  its own. Counts per column are in the [clean data dictionary](sae_clean_data_dictionary.md#non-null-values).

## 5. Using the tables

**What adds up.** Within each table the areas do not overlap and adjusted employment is a column, so the one
nesting left is the industry hierarchy, behind `industry_level`. Employment summed for 2026-09:

| Table | Unfiltered | `industry_level = 'total'` | `industry_level = 'supersector'` | Against |
|---|---:|---:|---:|---|
| `state_monthly` | 1,056,555,400 (4,162 rows, 6.6x) | 160,096,000 (53) | 160,096,000 (530) | Exact: all 53 units publish all ten supersectors |
| `state_monthly`, adjusted column | 881,118,600 | 160,024,100 | 160,019,400 | 52 of 53 units publish all ten adjusted supersectors, and those 52 sum exactly |
| `metro_monthly` | 791,528,000 (9,977) | 141,046,000 (393) | 138,995,900 (3,479) | The 319 MSAs that publish all ten sum exactly; the other 74 fall short, never over |
| `metro_division_monthly` | 306,852,500 (1,986) | 48,822,800 (37) | 48,624,300 (366) | The 33 divisions that publish all ten sum exactly |
| `new_york_city_monthly` | 32,507,000 (105) | 4,801,900 (1) | 4,801,900 (10) | Exact |
| `state_annual`, 2025 | 1,050,068,600 (4,162) | 159,211,400 (53) | 159,213,300 (530) | Each annual average is rounded on its own: identities hold within 100 jobs, not exactly |

Which levels add up within one area and month, measured over every monthly row of the four area tables, 1939-2026
(area-months whose sum of the level exceeds total nonfarm by more than 50 jobs):

| `industry_level` | Sum it within itself? | Measured |
|---|---|---|
| `total` | one row | |
| `supersector` | **Yes, exhaustive**: equals total nonfarm where all ten are published | 0 of 213,324 |
| `government_ownership` | **Yes, where all its parts are published**: federal + state + local, or federal + `90940000` (total state and local, which replaces the split in 12 areas: 6 Alabama and 5 Arizona MSAs, DC statewide) equals `90000000` | 0 of 199,557 over total nonfarm. Against `90000000`: exact in the 194,100 area-months that publish federal and either state and local or `90940000`; of the other 5,457, 5,002 differ, 7 of them over (metro months without federal where BLS's state + local exceeds its government total by up to 1,000 jobs: Ponce 2006-07, 2009-07, 2010-10; Mayaguez 2009-07; Muncie 2023-08, 2024-06, 2024-07) |
| `supersector_part`, `sector`, `naics3`, `naics4`, `naics5_6` | **Yes, but partial**: the codes of one level never nest, but detail is not exhaustive, so the sum falls short of the parent | 0 of 195,486 / 119,361 / 107,619 / 60,237 / 26,478 |
| `aggregate` | **No**: `05`, `06`, `07`, `08` nest (05 = 06 + 08, 07 = 08 + 90) | exceeds total nonfarm in all 213,324 |
| `government_detail` | **No**: overlapping constructs, not a partition. `90922000` State excl. Education holds `90922622` State Hospitals; `90931611` Local Education holds `90936111` Elementary and Secondary; `90912991` Federal excl. DoD and `90912993` excl. Postal Service overlap | read row by row |

- Never sum two levels with each other, and read a total as its own row: California's 2026-09 `naics3` rows sum to
  13,252,600 and its `sector` rows to 10,035,900 against 18,113,700 total nonfarm.
- On adjusted employment the same holds, except that Puerto Rico's adjusted supersectors exceed its total in 13
  months of 2001-2002 (by up to 2,500 jobs) and California's `15` differs from `10` + `20` by 100 jobs in 131 unadjusted months of
  1990-2024 ([methodology](methodology_and_comparability.md#how-the-estimates-are-made)).
- Divisions add exactly to their MSA on unadjusted employment: all 212,703 monthly (MSA, industry, month) cells
  whose divisions are all published, 0 differences (New York 35620: 10,019,900 = 6,390,300 + 1,388,500 + 1,051,000
  + 1,190,100 in 2026-09). Adjusted total nonfarm does not (5,497 of 5,733 months differ, up to 23,400 jobs: BLS
  adjusts MSAs and divisions directly), nor do annual averages (5,225 of 17,357 cells, up to 200 jobs). The map is
  in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa).
- Metros never add to states, and states are not the nation: the 50 states + DC (`state_fips not in ('72', '78')`)
  sum to 159,034,300 adjusted in 2026-09 against national CES's 159,128 thousand (section 7, figure 16).
- Hours and earnings are averages: read the aggregate industry's own row; an average across areas cannot be
  weighted from SAE (no aggregate hours or payrolls are published).
- `diffusion_index` has no additive measure: filter `universe` and `span_months` before reading it. 100 means
  every unit's adjusted total nonfarm rose over the span, 50 as many rose as fell.

**Joins to the other `lake.data.bls` datasets.** Match counts measured on the main lake on 2026-11-16 (OEWS May
2011-2025, QCEW 1990 Q1-2026 Q1, CES 1939-01 to 2026-10, SAE to 2026-09). Area codes match one for one only from
2024; a code that matches earlier can cover other counties.

| From | To | On | Where it does not line up |
|---|---|---|---|
| `state_monthly` / `state_annual` | `oews.state` | `using (state_fips)`; OEWS's `year` is May of that year, so `date = make_date(year, 5, 1)` or the annual row | All 53 SAE `state_fips` (PR and VI included) match in every May 2011-2025, names identical; OEWS's Guam `66` (3,692 of 559,114 rows) has none. OEWS pools three years of sample and is not a time series ([OEWS](../oews/clean_tables.md)) |
| `metro_*` | `oews.metro` | `using (metro_code)` | Same delineations only from OEWS May 2024: 393 of 393 codes match in May 2024-2025, 335 a year in 2011-2014 (OEWS 380) and 358-360 in 2015-2023 (OEWS 394-396). Before 2024 OEWS has 21 New England NECTAs (`7xxxx`) and codes renumbered in 2023 (17460 against SAE's 17410), and matched codes can cover other counties (OEWS's Chicago 16980 includes Kenosha). SAE holds all history on the 2023 codes ([OEWS identifiers](../oews/identifiers_and_crosswalks.md)) |
| `metro_division_*` | `oews.metro_division` | `using (division_code)` | OEWS divisions are 2011-2017 only, on older delineations: 17 of its 34 codes a year are SAE codes in 2011-2014, 23 of 38 in 2015-2017. The rest are 10 NECTA divisions and retired codes (Chicago 16974, Washington 47894); four that match are smaller areas in SAE (Seattle 42644, Lake County 29404, Newark 35084, New York 35614: OEWS May 2017 employment 12-19% above SAE's) |
| `new_york_city_*`, `diffusion_index` | OEWS, QCEW | none | No counterpart area |
| `state_*` | `qcew.state_quarterly` / `qcew.state_annual` | `using (state_fips)` | All 53 match in every year 1990-2025 (1,908 state-years) and in 2026 Q1; SAE's 1939-1989 and 2026-04 on have no QCEW row. Scope differs (QCEW is UI-covered jobs, SAE adds noncovered employment), so compare unadjusted levels only: SAE total nonfarm runs about 1.8% above QCEW's `ownership_code = '0'`, `industry_code = '10'` for the 50 states and DC (157,504,700 against 154,686,369 in 2025-03; by state from -1.7% in the Virgin Islands to +5.4% in Oklahoma) |
| `metro_*` | `qcew.msa_quarterly` / `qcew.msa_annual` | `using (metro_code)` | QCEW uses the delineation of its data year, the 2023 one from 2024: 393 of 393 match in 2024-2026 Q1, 373 a year in 2013-2023 (QCEW 388) and 344 in 1990-2012 (QCEW 369; SAE has 392 metros before 2000). Unmatched codes are renumbered CBSAs (QCEW 31100 against SAE 31080) or MicroSAs in QCEW's year, and about 40 matched codes change counties at 2012/2013 and 2023/2024 (Salisbury 41540: 168,243 QCEW jobs in 2023, 53,103 in 2024). It has no division or NYC, and no MSA industry detail from Q3 2025 ([QCEW](../qcew/identifiers_and_crosswalks.md)) |
| `state_monthly` | `ces.monthly` | `(date, industry_code)` and **`ces.monthly.seasonally_adjusted`**: compare `employment_seasonally_adjusted` with its `true` rows, `employment_not_seasonally_adjusted` with `false` | One join on `(date, industry_code)` returns two CES rows per SAE row. Codes that do not mean the same industry: `15000000` (no CES code), `41000000` (CES wholesale is `41420000`), `43000000` (SAE includes utilities, CES does not), `43220000` (CES utilities is `44220000`), `43400089` (CES transportation and warehousing is `43000000`) ([CES](../ces/identifiers_and_crosswalks.md)). Also `55522000`/`55522100` (SAE includes the central bank) and `65611300` (SAE excludes junior colleges). SAE's `supersector_code` (2-digit, `30`) differs from CES's `supersector_industry_code` (an 8-character `industry_code`, `30000000`). States do not sum to the nation. Measured: 280 of SAE's 308 state codes are CES codes; 1,720,794 of 1,829,094 rows match unadjusted and 720,207 of 766,236 adjusted, and every miss is one of the 28 codes CES lacks (`15000000`, `41000000`, `43220000`, `43400089`, state detail such as `70722590`, government detail such as `90919119`), none a date |
| `state_annual` | `ces.annual` | `(year, industry_code)`, the same code caveats | `ces.annual` is unadjusted with one row per `(year, industry_code)`. 140,467 of 149,303 rows (280 of 308 codes) match over 1939-2025; the 8,836 misses are the same 28 codes |

## 6. Build and what it guarantees

- **Module** `dd_clean/bls/_sae.py`, lazy polars through `dd_clean._polars` (`read`, `replace`), like `_oews.py`.
  `SaeTable` is a `Literal` of the nine `sae.<table>` names; `SAE_TABLES` gives each its `lake.data.bls.sae` name,
  `pl.Schema` and key, which the migration must match column for column.
- **Read**: `data_1_alldata`'s `series_id, year, period, value, footnote_codes` and the lineage, with the table's
  route as the `where` DuckDB runs in the scan (types `26` and null values left out on area tables), plus the four
  label tables. `lake.raw.bls.sae.series` is read by the `routed` check only.
- **Pivot**: decode seasonal, state, area, industry and data type from `series_id`; group by the key and take each
  measure from the one observation of its seasonal code and data type, `preliminary` and the lineage `max`; then the
  unit conversion, `industry_level`, `supersector_code` and the label joins; sort by the key. An annual table counts
  each series' monthly values per year beside its `M13` rows.
- **Grain**: the route is read once; the lazy pivot is collected a slice of years at a time (`sae_bands`: about
  150,000 observations of the table's grain each, together covering every year), polars pushing each slice's `year`
  filter down to the rows read. The checks run a slice at a time; the table is then written whole, in one
  transaction, so it holds one vintage and a failure keeps the previous rows.
- **Memory and time, measured** (2026-11-15, `/usr/bin/time -v` of `dd-clean bls build`, checks and lake insert
  included): `metro_monthly` 3.13 GB peak RSS in 7.2 s; 1.9 GB or less for every other table; all nine in one run
  about 3.3 GB in 19 s. Pivoting whole tables, as the first build did, peaked at 4.19 GB on `metro_monthly`: a pivot
  peaks at about 1 KB per row it builds. What bounds a build is the route's raw rows (`metro_monthly`: 4,861,317 x 8
  columns, 0.65 GB), the table's rows (4,353,969 x 22, 0.83 GB, twice while copied into one chunk) and the insert.
- **Migration**: `incubator/V13__data_bls_sae_by_question.sql`: the schema and nine tables, NOT NULL on every column
  but the nullable measures, a comment per table naming its key, one header comment on which `industry_level`
  values add up, and the data type code beside each measure.

**Checks**, each a query of offending rows, before the write. First those read straight from raw (`routed`,
`annual_unadjusted`, and the `industry` half of `levels_disjoint`), then the others a slice of years at a time,
`one_vintage` last over every slice:

| Check | Invariant | Catches |
|---|---|---|
| `routed` | Every series of `lake.raw.bls.sae.series` and of `data_1_alldata` falls in exactly one route of section 2 | A new area-code kind or pseudo-state whose rows would land in no table |
| `annual_unadjusted` | No S series of the table's route has an `M13` | An adjusted annual average the annual tables would mislabel and a monthly build would drop unseen |
| `unique_key` | One row per key | A label table with a duplicate code fanning rows out. DuckLake cannot enforce UNIQUE |
| `labels_found` | Only the nullable measures are null | An unknown `xx000000` code, state, area, industry, span or universe; a cell with a measure but no unadjusted employment |
| `effective_matches_period` | `dd_effective_date` is the first of the month after `date` (January 1 of `year + 1` on annual rows) | A rule changed in `dd_scrape` only |
| `values_reconcile` | Per year and measure, the table holds as many non-null values as raw publishes on its route (type `26` aside) and they sum to raw's (jobs as `round(value * 1000)` exactly; hours and dollars within 1e-9). On annual tables raw's side counts only the `M13` values of series with all of `M01`-`M12` that year, from its own read | Two observations on one key and measure; a data type the pivot drops; a lost rounding; a changed partial-year rule |
| `levels_disjoint` | No two codes of one of `sector`, `naics3`, `naics4`, `naics5_6` nest; no area and period publishes `90940000` beside `90920000` or `90930000` | A new code that would make a level sum count a job twice |
| `counts_whole` | Every type `01`/`06` value x 1000 is within 1e-3 of an integer | A fraction the `bigint` would lose |
| `footnote_whole_row` | No row mixes `P` and non-`P` observations | `preliminary` becoming ambiguous |
| `one_vintage` | One `dd_as_at_date` over every observation read | A partial re-fetch mixing releases |

`values_reconcile` proves counts and sums, not each cell. Cell by cell the tables were proven once, when first
built, by an independent SQL rebuild from raw, and against BLS's published figures (section 7). Accounting
identities are reference figures, not asserts: some break on monthly rows of California and Puerto Rico, and every
annual identity is off by rounding. Tests pin each measure to its type code on hand-made seed rows (an S-only month,
a `P` row, a Tacoma null, a type-26 row, an 11-month `M13`, a value a bare cast truncates).

## 7. Figures a correct build reproduces

BLS's published figures (thousands in the source are whole jobs in the tables), measured on the tables 2026-11-15:

| # | BLS figure (source) | Query | Result |
|---:|---|---|---|
| 1 | New Jersey +14,900 over the month, adjusted ([state release](https://www.bls.gov/news.release/laus.nr0.htm)) | `select date, employment_seasonally_adjusted from lake.data.bls.sae.state_monthly where state_fips = '34' and industry_code = '00000000' and date in ('2026-08-01', '2026-09-01')` | 4,362,500 -> 4,377,400 (unadjusted 4,357,000 -> 4,384,900, +27,900) |
| 2 | South Carolina +12,500 (same) | as 1, `'45'` | 2,428,800 -> 2,441,300 |
| 3 | Wisconsin -13,700 (same) | as 1, `'55'` | 3,057,000 -> 3,043,300 |
| 4 | Texas +154,300 over the year, adjusted (same) | as 1, `'48'`, dates `2025-09-01`, `2026-09-01` | 14,307,000 -> 14,461,300 |
| 5 | California +129,300 (same) | as 4, `'06'` | 18,022,300 -> 18,151,600 |
| 6 | North Carolina +67,000 (same) | as 4, `'37'` | 5,061,000 -> 5,128,000 |
| 7 | District of Columbia -25,800 (same) | as 4, `'11'` | 745,700 -> 719,900 |
| 8 | Dallas-Fort Worth-Arlington +43,900 over the year, unadjusted ([metro release](https://www.bls.gov/news.release/metro.nr0.htm)) | `select date, employment_not_seasonally_adjusted from lake.data.bls.sae.metro_monthly where metro_code = '19100' and industry_code = '00000000' and date in ('2025-09-01', '2026-09-01')` | 4,308,200 -> 4,352,100 |
| 9 | Charlotte +25,400 (same) | as 8, `'16740'` | 1,381,600 -> 1,407,000 |
| 10 | Salt Lake City-Murray +22,400 (same) | as 8, `'41620'` | 841,000 -> 863,400 |
| 11 | Washington-Arlington-Alexandria -61,000, -1.8% (same) | as 8, `'47900'` | 3,353,000 -> 3,292,000 |
| 12 | Bloomington IN -3,800, -4.7%; Flagstaff -2,800, -3.9% (same) | as 8, `'14020'`, `'22380'` | 80,600 -> 76,800; 72,500 -> 69,700 |
| 13 | California total private average hourly earnings 41.78 (2025-09), 42.74 (2026-08), 42.58 P (2026-09) ([API, SMU06000000500000003](https://api.bls.gov/publicAPI/v2/timeseries/data/SMU06000000500000003)) | `select date, avg_hourly_earnings, preliminary from lake.data.bls.sae.state_monthly where state_fips = '06' and industry_code = '05000000' and date >= '2025-09-01'` | 41.78; 42.74; 42.58, `preliminary` |
| 14 | The same, 2025 annual average 41.32 | `select avg_hourly_earnings from lake.data.bls.sae.state_annual where state_fips = '06' and industry_code = '05000000' and year = 2025` | 41.32 |
| 15 | Diffusion 2026-09: states 49.0 (1 month), 79.4 (12); MSAs 41.9, 62.1 (series `SMS00000000000000021`/`24`, `SMS99999990000000021`/`24`) | `select universe, span_months, diffusion_index from lake.data.bls.sae.diffusion_index where preliminary` | states 49.0, 58.8, 74.5, 79.4; msas 41.9, 52.1, 64.1, 62.1 |
| 16 | National CES total nonfarm, adjusted, 159,128 P ([API, CES0000000001](https://api.bls.gov/publicAPI/v2/timeseries/data/CES0000000001)): not the sum of states | `select sum(employment_seasonally_adjusted) from lake.data.bls.sae.state_monthly where industry_code = '00000000' and date = '2026-09-01' and state_fips not in ('72', '78')` | 159,034,300 (93,700 short; 160,024,100 with PR and VI) |

Internal figures: the counts and sums of sections 2, 4 and 5; 0 rows with `employment_not_seasonally_adjusted`
null; Dallas 2023-07 total nonfarm 4,191,900 (a bare cast gives 4,191,899); Puerto Rico total private 2013 annual
hours and earnings null (an 11-month `M13` in raw), 2014 35.3 hours and $13.42.

## 8. Rejected, left out, and how to recompute it

- **One table per grain with an `area_type` column** (V9's QCEW shape, replaced by V14): every query would need a filter to avoid
  counting MSAs, their divisions and NYC together.
- **Seasonal adjustment as a key column** (`ces.monthly`'s shape): section 1. Recorded in
  [clean-table-patterns.md](../../../dev/clean-table-patterns.md).
- **A `months_in_average` column** for partial years: wrong on the row (section 1). The 40 published values stay in
  raw: `select series_id, year, value from lake.raw.bls.sae.data_1_alldata where period = 'M13' and (series_id,
  year) in (select series_id, year from lake.raw.bls.sae.data_1_alldata where period <> 'M13' and value is not null
  group by all having count(*) < 12)`.
- **Type `26`**, the 3-month average change. It recomputes exactly from the table, 235,086 of 235,086 values:
  `round((employment_seasonally_adjusted - lag(employment_seasonally_adjusted, 3) over (partition by state_fips,
  industry_code order by date)) / 3000, 1)` thousand, on statewide `00000000` and `05000000` and on metro, division
  and NYC total nonfarm.
- **Diffusion indexes as derivable** (as type `26`): they rebuild exactly, 3,432 of 3,432, but only as follows,
  which BLS does not document. For a span s, score each unit 100 if its adjusted total nonfarm rose since s months
  earlier, 50 if unchanged, 0 if it fell, and average over the units with both months: `states` over `state_monthly`
  without `72` and `78`; `msas` over `metro_monthly` without the six `%, PR` metros; round to one decimal.
- **Footnote `C`** as a `corrected` flag: not exact on a row. The 41 values are listed in
  [methodology](methodology_and_comparability.md#corrections).
- **A state column on metro tables, and a division's MSA**: section 1.
- **Separate `naics5` and `naics6`**: shape cannot tell them apart (section 3).
- **Accounting identities as asserts**: they fail on some months BLS published (section 5).
- **Year chunks with DuckDB `threads = 4`** (the first memory design, 3.33-3.50 GB): replaced by the `sae_bands`
  slices of the pivot. `threads = 4` would still cut the insert by about 0.7 GB, but it is a setting on the
  connection every dataset shares. A DuckLake read per year (13-22 s, no lower peak), polars' streaming engine and a
  lazy concat of the slices (3.4 GB) were measured and dropped.
- **Not in the files at all**: standard errors and the significance tests the releases headline by; first-published
  values (BLS keeps none, so the lake's history is the latest vintage); series BLS discontinued (deleted with their
  history, about 900 with January 2026 data); SIC-based history before 1990
  ([methodology](methodology_and_comparability.md#revisions)).
