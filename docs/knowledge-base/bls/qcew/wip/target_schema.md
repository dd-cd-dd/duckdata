# QCEW target schema: one table per geography and grain

The design of `lake.data.bls.qcew` after the by-question redesign, at the level of the OEWS
[clean_tables.md](../../oews/clean_tables.md) sections 1 and 2, plus every column. The facts it rests on are
the 52 checked claims in [verified_claims.jsonl](verified_claims.jsonl) (cited as `[NNN]`). Every number
below was measured on this worktree's lake on 2026-11-15, which holds the 2025 quarterly file (Q1-Q4,
final), the 2026 quarterly file (Q1, preliminary) and the 2025 annual file, all of the 2026-08-28 release
[001, 002]. Tables are written `qcew.<table>` for `lake.data.bls.qcew.<table>`; raw tables `raw.qtrly` for
`lake.raw.bls.qcew.qtrly_singlefile` and `raw.annual` for `lake.raw.bls.qcew.annual_singlefile`.

## 0. Summary

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it (`agglvl_code`) | Rows, all loaded | Rows, latest period |
|---|---|---|---|---:|---:|
| `national_quarterly` | The nation by ownership and industry, a quarter | `(year, quarter, ownership_code, industry_code)` | `raw.qtrly` `10`-`18` | 22,413 | 4,483 (2026 Q1) |
| `state_quarterly` | A state (or PR, VI) by ownership and industry | `(year, quarter, area_code, ownership_code, industry_code)` | `50`-`58` | 681,405 | 136,317 |
| `county_quarterly` | A county (or a state's unknown-county remainder) by ownership and industry | same | `70`-`78` | 14,525,515 | 2,908,274 |
| `msa_quarterly` | A metropolitan area's total; by ownership and industry through 2025 Q2 | same | `40`-`48` | 1,138,546 | 393 (2026 Q1); 568,850 (2025 Q2, last with detail) |
| `microsa_quarterly` | A micropolitan area's total | `(year, quarter, area_code)` | `80` | 2,710 | 542 |
| `csa_quarterly` | A combined statistical area's total | `(year, quarter, area_code)` | `30` | 920 | 184 |
| `national_annual` | The nation's annual averages by ownership and industry | `(year, ownership_code, industry_code)` | `raw.annual` `10`-`18` | 4,492 | 4,492 (2025) |
| `state_annual` | A state's annual averages | `(year, area_code, ownership_code, industry_code)` | `50`-`58` | 136,719 | 136,719 |
| `county_annual` | A county's annual averages | same | `70`-`78` | 2,947,425 | 2,947,425 |
| `msa_annual` | A metropolitan area's annual averages (detail through 2024) | same | `40`-`48` | 393 | 393 |
| `microsa_annual` | A micropolitan area's annual averages | `(year, area_code)` | `80` | 542 | 542 |
| `csa_annual` | A CSA's annual averages | `(year, area_code)` | `30` | 184 | 184 |

Not carried: `agglvl_code` `91`-`96` (58 rows a period: USMSA, USCMS, USNMS and the ownership rollups 8 and 9),
`disclosure_code = '-'` fillers and the 2,060 published all-zero MSA rows of 2025 Q1, and the `lq_*` / `oty_*`
columns (section 5). Rows per quarter (after those drops):

| Table | 2025 Q1 | 2025 Q2 | 2025 Q3 | 2025 Q4 | 2026 Q1 |
|---|---:|---:|---:|---:|---:|
| `national_quarterly` | 4,486 | 4,485 | 4,483 | 4,476 | 4,483 |
| `state_quarterly` | 136,278 | 136,258 | 136,262 | 136,290 | 136,317 |
| `county_quarterly` | 2,900,811 | 2,903,250 | 2,905,356 | 2,907,824 | 2,908,274 |
| `msa_quarterly` | 568,517 | 568,850 | 393 | 393 | 393 |
| `microsa_quarterly` | 542 | 542 | 542 | 542 | 542 |
| `csa_quarterly` | 184 | 184 | 184 | 184 | 184 |

The six quarterly tables hold 16,371,509 rows = 17,690,239 raw rows - 1,316,380 `-` - 2,060 all-zero - 290
rollup rows (58 x 5 quarters). The six annual tables hold 3,089,755 = 3,089,813 - 58.

**The latest data, trivially.** Every quarterly table has `date` (first day of the quarter), every table `year`:

```sql
from lake.data.bls.qcew.county_quarterly
where date = (select max(date) from lake.data.bls.qcew.county_quarterly);   -- 2026 Q1: 2,908,274 rows

from lake.data.bls.qcew.county_annual
where year = (select max(year) from lake.data.bls.qcew.county_annual);      -- 2025: 2,947,425 rows
```

The latest quarter and the latest year are different periods (2026 Q1 and 2025; there is no 2026 annual row)
[001]. 2026 Q1 is the preliminary initial release and 2025 final [002]; every table's `preliminary` column says
so (true on all 3,050,193 rows of 2026 Q1, false on every 2025 row, quarterly and annual). For an area's total
add `aggregation_level = 'total'` (national, state, county and MSA tables; MicroSA and CSA rows are all totals).

## 1. Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| Shape | **One table per geography the file publishes (national, state, county, MSA, MicroSA, CSA) and per grain (quarterly, annual): 12 tables, replacing `qcew.quarterly` and `qcew.annual`** | The current one-table design double counts on any unfiltered sum: 2026 Q1 `month3_emplvl` over every row is 4,808,165,427, 31.1x the nation's 154,771,941 [045]; even the current table's `area_type = 'national' and industry_level = 'total'` gives 484,370,894 (3.1x) through the ownership rollups. Every area type overlaps another (states = counties; MSAs inside CSAs; PR in states but not in US000) [018]; within one type areas are disjoint. Reopens [clean-table-patterns.md](../../../../dev/clean-table-patterns.md) line 18 [049] |
| What still nests | **One level column per table, `aggregation_level`, and nothing else** | Inside a geography table BLS's levels form one chain: all ownerships (`x0`, `total`) > each leaf ownership (`x1`, `ownership_total`) > domain > supersector > sector > NAICS3-6 (`x2`-`x8`). Each level partitions the one above [014, 015], and the four leaf ownerships 1, 2, 3, 5 are disjoint. So fixing `aggregation_level` (and nothing else) never double counts. The all-ownership total is a level of the chain, not a separate table, because it is the one row a reader needs most and it is never suppressed [028]. It is labelled `total` so that the obvious filter gives it: the leaf-ownership level `ownership_total` is suppressed in places and sums short (2026 Q1 `month3_emplvl`: states 155,583,221 against 155,751,316, 6 of 211 rows N; counties 154,451,633 against 155,751,316, 338 of 13,008 N) |
| Grains | **Quarterly and annual stay separate tables** | Annual disclosure is its own and stricter (172,110 annual N cells with a published quarter, 0 published annual cells with an N quarter) and annual pay uses unrounded means [035, 034]. Unchanged from the current design |
| Geography split rather than an `area` totals table plus industry tables | **Split by geography; MicroSA and CSA tables are totals only** | A table mixing area types needs `area_type` beside `aggregation_level` (two filters). By geography, a county's total and its industries are one table, and columns exact for one type only (`state_fips`) need no nulls elsewhere. BLS defines no detail level for CSAs or MicroSAs (`agglevel_titles` has only `30` 'CMSA or CSA, Total Covered' and `80` 'MicroSA, Total Covered'), so those tables have no ownership or industry columns |
| MSA detail | **`msa_*` keeps the detail levels `41`-`48`** | They are in the latest year's file (2025 Q1: 162,802 published + 407,382 N; Q2 161,744 + 406,713) and BLS stopped them from 2025 Q3 [037]. The tables hold them as history; from 2025 Q3 only `total` rows exist. `msa_annual` has detail only for years before 2025 |
| Rows that are not cells | **Drop `-` rows and published rows whose 8 quarterly measures are all 0** | Unchanged rule. `-` is "the cell does not exist" (1,316,380 rows in 2025, 1,142,095 of them dead MSA detail), and kept as nulls it would read as suppression [031]; the 2,060 all-zero MSA rows of 2025 Q1 are fillers without the dash [032]. Annual all-zero rows stay: a real cell's means can round to 0 [034] |
| Ownership rollups `8`, `9` and national subtotals `91`-`93` | **Left in raw** | In every quarter 2025 Q1-2026 Q1 each is exactly the sum of rows the tables hold: own 8 = 1 + 2 + 3, own 9 = 2 + 3 + 5, published exactly when every leaf the area has is (VI has no local-government row: its own 8 = 1 + 2), equal on all 7 additive measures (51 of 51 published own-8 rows, 1 of 1 own-9), establishments on all 54 [016]; USMSA, USCMS = the in-US MSAs, CSAs; USNMS = US000 - USMSA, exact on all measures [017]. Kept, they would be a second ownership or area chain in a table and break the single-level rule. **Deviation** from patterns line 23 for the annual file, where they do not recompute exactly: own 8/9 differ from the leaf sums by at most 1 establishment, 1 job and $4 of `avg_annual_pay`, the subtotals by up to 6 establishments and 3 jobs [016, 017]. Open question 1 |
| Suppression | **Keep the row; null its measures except the establishment count** | Unchanged. N rows hold 0 in every measure but establishments (all 9,477,655 quarterly N rows have `qtrly_estabs` > 0) [029]; establishments add up through suppression [015]. No `suppressed` flag: it equals "employment is null" |
| Codes and labels | **`ownership_code`, `industry_code`, `area_code`, `agglvl_code` verbatim; `ownership` and `aggregation_level` as `Literal` labels** | Patterns lines 33, 44. `ownership` (`all`, `federal`, `state`, `local`, `private`) replaces the BLS title column `ownership_name`, as in OEWS; `aggregation_level` replaces `industry_level` and `area_type` (the table now says the area type) |
| PR and VI | **`in_us_total boolean not null` on every sub-national table** | Rows of PR and VI are in states, counties, MSAs, MicroSAs and CSAs but not in US000 [018]. With the flag the in-US areas of each type add up to the national row exactly in 2026 Q1: states and counties 154,771,941 = US000, MSAs 132,600,085 = USMSA, CSAs 122,318,773 = USCMS [019]. Rule: states and counties, `left(area_code, 2) not in ('72', '78')`; CBSAs and CSAs, the title's state list holds neither `PR` nor `VI` (every one of 1,119 titles parses) [019]. Patterns line 57 (a row-level fact) |
| A state column | **`state_fips` on `state_*` and `county_*`** | Exact on every row of both: the first two characters of `area_code` (SS999 included). Joins a county to its state and to OEWS `state.state_fips`. None on MSAs (multi-state, patterns line 46) |
| A date | **`date` (first day of the quarter) on quarterly tables** | Patterns line 40, and it makes the latest-period query one `max(date)` |
| SS999 | **Kept as county rows, no flag** | Needed for counties to add to their state (5,836,095 jobs in 2026 Q1); `area_code like '__999'` says it exactly. Documented as the first filter of any county ranking: unfiltered, the top 2026 Q1 job gains among large counties are three SS999 rows [020] |
| Parent columns | **None** | Patterns line 22 allows only exact ones. The parent is an exact function of the code [014], but `sector_code` would be null on the `total`, `ownership_total`, `domain` and `supersector` rows, and only measures are nullable. The rule is in the knowledge base |
| A `preliminary` flag | **`preliminary boolean not null` on all 12 tables: `year >= (select max(year) from raw.qtrly)`** | A row-level fact (patterns line 57), derived from which files raw holds, not from a release calendar (line 59): a year's quarters and its annual average are final once a quarterly file of a later year is published [002], and any loaded quarterly file of year Z exists only after Z Q1 was. Today true on every 2026 Q1 row (3,050,193) and false on every 2025 row, quarterly and annual; an annual year is preliminary only between its release and the next year's Q1 file. Nothing else separates them: there is no status field, and `dd_as_at_date` is 2026-08-21 for both quarterly files. A build stamps the periods it writes, then resets the flag on every row of all twelve tables where it is stale (`settle_qcew`, after each QCEW table, whatever `--year` and the tables named), so the previous year's rows flip to false in the first run after a new year's file lands, the annual tables too (all 2025 rows of the twelve tables re-flagged on a copy of this lake: 8.4 s, 2.6 GB peak). Annual tables therefore need the quarterly file: without it their build fails, saying so. CES (`ces.monthly.preliminary`) has the same column |
| A CBSA code on MSA rows | **`metro_code varchar not null` on `msa_*`: `substr(area_code, 2) \|\| '0'`** | QCEW writes an MSA as `C` + the first 4 digits of its 5-digit CBSA code; OEWS `metro.metro_code` is the 5-digit code. `area_code = metro_code` joins 0 of 393 MSAs of 2026 Q1 to the OEWS May 2025 area file; `metro_code` joins 393 of 393. Every MSA `area_fips` of 2017-2026 is `C` + 4 digits. Same name as OEWS so `join using (metro_code)` works. Not on `microsa_*`: 2 of 542 MicroSA codes (`C257A` Henderson, KY; `C368A` Ottawa, IL) do not carry their CBSA code, and OEWS has no MicroSA table |
| Not-null measures on totals-only tables | **`csa_*` measures (and their average wages) `not null`; `microsa_*` measures nullable** | Patterns line 58. Level `30` has 0 N rows and 0 rows with zero employment in every quarterly and annual file of 1990-2026; level `80` has none in 2004-2026 but one suppressed MicroSA, `C4094` Safford, AZ, in 14 quarters and 3 annual files of 2001-2003 [050], so a history build needs `microsa_*` measures nullable (revised after the build review, section 10). The day BLS suppresses a CSA the build fails and the change is a migration. The other tables' measures stay nullable: they hold N rows |
| Build | **Lazy polars through `dd_clean._polars` (`read`, `replace`); quarterly tables one `(year, quarter)` per transaction, annual one `year`** | **Deviation** from patterns line 71 (per year): a whole year of county rows is 11,617,241 rows x 18 columns, a 1,167 MB frame, and peaked at 8.01 GB RSS read and sorted; one quarter (2025 Q4, 2,907,824 rows) is 292 MB and peaks at 2.47 GB (2.35 GB with DuckDB `memory_limit = '1GB'`); the annual county year (2,947,425 x 16) is 270 MB and peaks at 2.09 GB. A year's file restates all its quarters, so a year is built as its quarters in order |

## 2. Which raw row lands in which table

Every raw row lands in exactly one table or is listed as left out; `rows_reconcile` fails a period that holds
an `agglvl_code` in neither set. The table is a function of `agglvl_code` alone [012]:

| `agglvl_code` | Table | `aggregation_level` | `ownership_code` | 2026 Q1 rows | 2026 Q1 published `month3_emplvl`, summed |
|---|---|---|---|---:|---:|
| `10` | `national` | `total` | `0` | 1 | 154,771,941 |
| `11` / `12` / `13` / `14` | `national` | `ownership_total` / `domain` / `supersector` / `sector` | `1`, `2`, `3`, `5` | 4 / 8 / 47 / 76 | 154,771,941 / 154,771,941 / 154,762,530 / 154,745,072 |
| `15` / `16` / `17` / `18` | `national` | `naics3` / `naics4` / `naics5` / `naics6` | `1`, `2`, `3`, `5` | 291 / 754 / 1,408 / 1,894 | 154,765,383 / 154,669,768 / 154,462,863 / 154,447,233 |
| `50` | `state` | `total` | `0` | 53 | 155,751,316 (in US: 154,771,941) |
| `51`-`58` | `state` | `ownership_total` ... `naics6` | `1`, `2`, `3`, `5` | 211 / 387 / 1,943 / 3,014 / 8,933 / 21,930 / 42,407 / 57,439 | 155,583,221 at `ownership_total` ... 150,936,757 at `naics6` |
| `70` | `county` | `total` | `0` | 3,275 | 155,751,316 (in US: 154,771,941) |
| `71`-`78` | `county` | `ownership_total` ... `naics6` | `1`, `2`, `3`, `5` | 13,008 / 19,168 / 69,642 / 102,260 / 269,124 / 548,825 / 862,127 / 1,020,845 | 154,451,633 at `ownership_total` ... 120,684,645 at `naics6` |
| `40` | `msa` | `total` | `0` | 393 | 133,505,291 (in US: 132,600,085) |
| `41` / `42`-`48` | `msa` | `ownership_total` / `domain` ... `naics6` | `1`, `2`, `3`, `5` / `5` only | none from 2025 Q3 | (2025 Q2: 131,928,882 at `ownership_total`, 113,624,289 at `domain`, 42,061,343 at `naics6`) |
| `80` | `microsa` | (no column) | (no column) | 542 | 10,717,842 (in US: 10,695,462) |
| `30` | `csa` | (no column) | (no column) | 184 | 123,246,359 (in US: 122,318,773) |
| `91`, `92`, `93` | left out | | `0` | 3 | USMSA 132,600,085, USCMS 122,318,773, USNMS 22,171,856 |
| `94`, `95`, `96` | left out | | `9`, `8`, `8` | 1, 1, 53 | 152,058,967; 22,768,045; 22,617,483 |
| `21`-`28`, `61`-`64` (size classes) | not in the single files [011]; a separate BLS product (section 4) [051] | | | 0 | |

**The double-count property, measured** (2026 Q1, published `month3_emplvl`; annual 2025 `annual_avg_emplvl`):

| Table | Unfiltered sum | With `aggregation_level = 'total'` | BLS's figure | What nests |
|---|---:|---:|---:|---|
| `national_quarterly` | 1,392,168,672 (9.0x) | 154,771,941 | 154,771,941 (release: 154.8 million) | the 9 levels; `ownership_total` and `domain` also give exactly 154,771,941 (nothing national is suppressed above the supersector), lower levels fall short by suppressed state and local government detail [026]. `establishments` is 12,381,750 at every level |
| `state_quarterly` | 1,385,837,940 | 155,751,316; `and in_us_total` 154,771,941 | US000 154,771,941 | the 9 levels; establishments 12,437,573 at every level |
| `county_quarterly` | 1,288,154,114 | 155,751,316; `and in_us_total` 154,771,941 | US000 154,771,941 | the 9 levels; at `naics6` 120,684,645 (77.5%): suppressed cells are null [015] |
| `msa_quarterly` | 133,505,291 (one level from 2025 Q3) | the same; `and in_us_total` 132,600,085 | USMSA row 132,600,085 | in 2025 Q1-Q2 the 9 levels (private only below `ownership_total`); 2025 Q2 unfiltered 781,965,755, `total` 135,082,731, `total` and `in_us_total` = USMSA 134,171,554 |
| `microsa_quarterly` | 10,717,842 | (no level) | no BLS national row; 22,380 jobs in 4 PR MicroSAs | nothing |
| `csa_quarterly` | 123,246,359; `where in_us_total` 122,318,773 | (no level) | USCMS 122,318,773 | nothing; CSAs contain MSAs and MicroSAs, which are other tables |
| `national_annual` | 1,400,736,500 | 155,732,363 | 155,732,363 (chart data) [036] | the 9 levels |
| `state_annual` | 1,388,660,374 | 156,714,187; `and in_us_total` 155,732,364 | 155,732,363 | the 9 levels; annual means are rounded per row [036] |
| `county_annual` | 1,284,822,225 | 156,714,196; `and in_us_total` 155,732,376 | 155,732,363 | the 9 levels; rounding |
| `msa_annual` | 134,449,424 (one level in 2025) | the same; `and in_us_total` 133,540,133 | USMSA 133,540,136 | 2025: one level; earlier years the 9 (the 2024 file has 573,107 rows at levels `41`-`48`), so the level filter is always written |
| `microsa_annual` | 10,843,969; `where in_us_total` 10,821,736 | | | nothing |
| `csa_annual` | 124,152,642; `where in_us_total` 123,221,118 | | USCMS 123,221,115 | nothing |

So within a table the only filter a sum needs is `aggregation_level` (plus `in_us_total` to reconcile to the
national row). `industry_code = '10'` is not such a filter: code 10 is at two levels, `total` (ownership 0) and
`ownership_total` (ownerships 1, 2, 3, 5), so it counts every job twice (2026 Q1 national 309,543,882 = 2 x
154,771,941); write `ownership = 'all'` or `aggregation_level = 'total'` [052]. A total is a row: below the `total` and `ownership_total` levels, sums of detail fall short
wherever a cell is suppressed, and an all-ownership figure for one industry is never a published row (it is a
sum of up to four leaf ownerships, one of which is null for 11,100 of 64,838 county x sector keys) [027]. A sum
of leaves stands for the whole only when no leaf is null: write it as
`case when count(*) = count(x) then sum(x) end`, never a bare `sum(x)`, which skips the nulls (section 4).

## 3. Columns

DuckDB type / polars dtype: `smallint` `Int16`, `tinyint` `Int8`, `date` `Date`, `varchar` `String`, `boolean`
`Boolean`, `bigint` `Int64`, `timestamptz` `Datetime("us", "UTC")`. "N" means `disclosure_code = 'N'`. Only
measures are nullable, in every table but `csa_*`, where every column is `not null` (section 1).

### 3.1 Quarterly tables

Columns in schema order. `national_quarterly` has no area columns; `metro_code` is on `msa_quarterly` only and
`state_fips` on `state_quarterly` and `county_quarterly` only; `microsa_quarterly` and `csa_quarterly` have only
the period, area, measure and lineage columns.

| Column | DuckDB | polars | Null | Raw column | Rule | In |
|---|---|---|---|---|---|---|
| `year` | smallint | Int16 | no | `year` | as published | all |
| `quarter` | tinyint | Int8 | no | `qtr` | cast `'1'`-`'4'` | all |
| `date` | date | Date | no | `year`, `qtr` | first day of the quarter: `make_date(year, 3 * quarter - 2, 1)` | all |
| `preliminary` | boolean | Boolean | no | `year` | `year >= (select max(year) from raw.qtrly)`, one literal per build period, reset on every table after each build (section 1) | all |
| `area_code` | varchar | String | no | `area_fips` | verbatim (`06000`, `06075`, `06999`, `C1018`, `CS122`) | all but national |
| `metro_code` | varchar | String | no | `area_fips` | the 5-digit CBSA code: `substr(area_fips, 2) \|\| '0'` when `area_fips` is `C` + 4 digits, else null (refused by `labels_found`) | msa |
| `area_name` | varchar | String | no | `area_titles.area_title` | left-joined on `area_fips`; remove ` -- Statewide$`, `, not unknown$`, ` MSA$`, ` MicroSA$`, ` CSA$`, ` Combined Statistical$` (current rule) | all but national |
| `state_fips` | varchar | String | no | `area_fips` | `left(area_fips, 2)` | state, county |
| `in_us_total` | boolean | Boolean | no | `area_fips`; `area_title` | states, counties: `left(area_fips, 2) not in ('72', '78')`; MSA, MicroSA, CSA: the postal codes after the last `, ` of the title, before the type suffix, split on `-`, include neither `PR` nor `VI`; a title that does not parse gives null, which `labels_found` refuses | all but national |
| `ownership_code` | varchar | String | no | `own_code` | verbatim: `0`, `1`, `2`, `3`, `5` | national, state, county, msa |
| `ownership` | varchar | String | no | `own_code` | `Literal`: `0` `all`, `1` `federal`, `2` `state`, `3` `local`, `5` `private`; another code null | national, state, county, msa |
| `industry_code` | varchar | String | no | `industry_code` | verbatim (`10`, `101`, `1011`, `31-33`, `5417`, `238111`) | national, state, county, msa |
| `industry_name` | varchar | String | no | `industry_titles.industry_title` | left-joined; remove `^(NAICS\d* )?[0-9-]+ ` (current rule) [022] | national, state, county, msa |
| `aggregation_level` | varchar | String | no | `agglvl_code` | `Literal` by lookup of the full code (never its digits alone, never the code length [014]): `x0` `total`, `x1` `ownership_total`, `x2` `domain`, `x3` `supersector`, `x4` `sector`, `x5`-`x8` `naics3`-`naics6`, where `x` is the table's first digit; another code null | national, state, county, msa |
| `agglvl_code` | varchar | String | no | `agglvl_code` | verbatim | national, state, county, msa |
| `establishments` | bigint | Int64 | yes | `qtrly_estabs` | as published, N rows included; null on N rows of years before 2004 (`ESTABLISHMENTS_DISCLOSED_FROM`) | all |
| `employment_month1` | bigint | Int64 | yes | `month1_emplvl` | null if N, else as published (a 0 is a real 0) | all |
| `employment_month2` | bigint | Int64 | yes | `month2_emplvl` | same | all |
| `employment_month3` | bigint | Int64 | yes | `month3_emplvl` | same | all |
| `total_wages` | bigint | Int64 | yes | `total_qtrly_wages` | same; whole USD paid in the quarter | all |
| `ui_taxable_wages` | bigint | Int64 | yes | `taxable_qtrly_wages` | same; 0 is real for federal (all 117,405 published rows of 2026 Q1) [042] | all |
| `ui_contributions` | bigint | Int64 | yes | `qtrly_contributions` | same | all |
| `avg_weekly_wage` | bigint | Int64 | yes | `avg_wkly_wage` | null if N or `month1 + month2 + month3 = 0` (BLS writes 0 for the division by zero: 9,322 published rows of 2026 Q1, 577 of them with wages) [033] | all |
| `dd_effective_date` | date | Date | no | same | carried from the data row | all |
| `dd_as_at_date` | timestamptz | Datetime(us, UTC) | no | same | carried | all |
| `dd_sourced_at` | timestamptz | Datetime(us, UTC) | no | same | carried | all |

Widths: `national_quarterly` 21 columns, `state_quarterly`, `county_quarterly` and `msa_quarterly` 25,
`microsa_quarterly` and `csa_quarterly` 18.

### 3.2 Annual tables

The same columns without `quarter` and `date` (`preliminary` and, on `msa_annual`, `metro_code` stay), and these measures in place of the quarterly ones:

| Column | DuckDB | polars | Null | Raw column | Rule |
|---|---|---|---|---|---|
| `avg_establishments` | bigint | Int64 | yes | `annual_avg_estabs` | as published (the round_even mean of 4 quarters, can be 0) [034]; null on N rows before 2004 |
| `avg_employment` | bigint | Int64 | yes | `annual_avg_emplvl` | null if N |
| `total_wages` | bigint | Int64 | yes | `total_annual_wages` | null if N |
| `ui_taxable_wages` | bigint | Int64 | yes | `taxable_annual_wages` | null if N |
| `ui_contributions` | bigint | Int64 | yes | `annual_contributions` | null if N |
| `avg_weekly_wage` | bigint | Int64 | yes | `annual_avg_wkly_wage` | null if N or both `annual_avg_emplvl` and `avg_annual_pay` are 0 |
| `avg_annual_pay` | bigint | Int64 | yes | `avg_annual_pay` | same rule; kept as published, never recomputed (4,350 published rows have `annual_avg_emplvl` 0 and pay > 0) [034] |

Widths: `national_annual` 18, `state_annual`, `county_annual` and `msa_annual` 22, `microsa_annual` and
`csa_annual` 15.

**Deviation, measured.** The annual null rule cannot tell 0 / 0 from a real $0: of the 6,688 published 2025
rows it nulls, 6,636 have a 12-month employment sum of 0 and 52 have employment but no wages (a real $0) [034].
The 12-month sum is in the quarterly file only; reading it would couple the two builds, so the 52 stay null.

### 3.3 Nulls in the latest data

| Pattern | Meaning | 2026 Q1 rows | 2025 annual rows |
|---|---|---:|---:|
| Every measure null but `establishments` | Suppressed (N) | 1,733,947 (county 1,708,712, state 24,612, national 623; MSA, MicroSA, CSA 0) | 1,860,356 (county 1,831,559, state 28,130, national 667) |
| Only `avg_weekly_wage` (and `avg_annual_pay`) null | Published, no employment to divide by | 9,322 (county 8,667, state 629, national 26) | 6,688 (county 6,294, state 382, national 12) |

The 3 N rows of 2026 Q1 not in this count are level-96 rows, left out.

### 3.4 Joins to OEWS

Measured against the OEWS May 2025 files (`oe.area`, `oe.industry`, release of 2026-05-15); the OEWS side is
[oews/clean_tables.md](../../oews/clean_tables.md) section 8 ("Joins"), which gives the same rules from its end.

| QCEW | OEWS | Join | Measured |
|---|---|---|---|
| `msa_*.metro_code` | `metro.metro_code` | `using (metro_code)`; never `area_code = metro_code` | 393 of 393 2026 Q1 MSAs (0 of 393 on `area_code`) |
| `state_*.state_fips` | `state.state_fips` | `using (state_fips)` with `aggregation_level = 'total'`; QCEW has no Guam (`66`) | per OEWS clean_tables.md section 8 |
| `industry_code`, sectors (`aggregation_level = 'sector'`: `31-33`, `44-45`, `48-49`) | `naics_code` | equal as written | per OEWS clean_tables.md section 8 (the OEWS clean tables are empty in this lake; the raw `oe.industry` file writes sectors differently, `31--34`) |
| `industry_code`, NAICS3-6 | `naics_code` (6 characters, zero-padded: `541100`, `611000`) | `rpad(industry_code, 6, '0') = naics_code`; plain equality matches only at NAICS6 | distinct 2026 Q1 national codes matched with `rpad`: NAICS3 85 of 97, NAICS4 224 of 309, NAICS5 52 of 688, NAICS6 40 of 1,029 (plain equality: 0, 0, 0, 40); the rest are codes OEWS publishes only in a coarser aggregate |

## 4. What the latest release holds, and what is not reachable

The latest release (2026-08-28) is the 2026 quarterly file (Q1), the restated 2025 quarterly file (Q1-Q4)
and the 2025 annual file [001, 004]. The tables hold every cell of all three except the following, each
reachable another way or holding nothing; the last row is a BLS product outside the single files:

| Raw rows or columns | Rows / values | Why not carried | How to get it |
|---|---|---|---|
| `agglvl_code` `94`, `95`, `96` (own 9 at US000; own 8 at US000 and each state) | 55 a period, 3 of them N (11000, 46000, 56000 at `96`, each quarter 2025 Q1-2026 Q1) | Quarterly: the sum of the area's own `1`, `2`, `3` (8) or `2`, `3`, `5` (9) rows at `aggregation_level = 'ownership_total'`, null when any of those rows is null [016]. VI has no local-government row: its own 8 is 1 + 2. The recipe opposite reproduces all 55 rows of every quarter exactly, its 3 nulls being BLS's 3 N rows. A bare `sum()` does not: it skips the null leaves and reports DC's, South Dakota's and Wyoming's federal jobs alone as total government (2026 Q1: 166,764; 10,705; 7,145, where BLS publishes N). Annual: the same nulls (55 of 55), values within 1 job, 1 establishment and $4 of pay | `select year, quarter, area_code, case when count(*) = count(employment_month3) then sum(employment_month3) end from qcew.state_quarterly where aggregation_level = 'ownership_total' and ownership in ('federal', 'state', 'local') group by all`; national own 8 the same on `national_quarterly`, own 9 with `('state', 'local', 'private')` |
| `agglvl_code` `91`, `92`, `93` (USMSA, USCMS, USNMS) | 3 a period | Quarterly: exactly the in-US MSA / CSA sums and US000 - USMSA [017]. Annual: within 6 establishments, 3 jobs; their `avg_annual_pay` (USMSA 79,801, USCMS 80,145, USNMS 72,212) is not reproduced exactly | `select date, sum(employment_month3) from qcew.msa_quarterly where aggregation_level = 'total' and in_us_total group by 1` (USMSA; `csa_quarterly` without the level filter for USCMS; USNMS = US000 - USMSA). The level filter matters in 2025 Q1-Q2 and every earlier year, when MSA detail exists: 2025 Q2 all levels sum to 781,965,755, the `total` level in US to 134,171,554 = USMSA |
| `disclosure_code = '-'` rows | 1,316,380 (2025) | Fillers: no cell existed; every level measure 0 [031] | none needed |
| Published all-zero MSA rows, 2025 Q1 | 2,060 | Fillers without the dash [032] | none needed |
| `lq_disclosure_code`, `lq_*` (8 quarterly, 7 annual) | | Recompute from the kept levels within 0.0051: 1,305,612 of 1,305,615 (2026 Q1), 1,217,559 of 1,217,562 (2025 annual); the 3 + 3 misses are rollup levels [041] | `(cell / area total) / (US same ownership and industry / US total)`, joining `national_*` on `(ownership_code, industry_code)`; null when the national cell is null or missing (10,607 published 2026 Q1 rows) |
| `oty_disclosure_code`, `oty_*_chg`, `oty_*_pct_chg` (16 quarterly, 14 annual) | | Exact differences against the same key a year earlier (1,231,865 of 1,231,865 2026 Q1 keys; 1,144,147 of 1,144,147 2025 annual keys against the 2024 file) [039]. Two BLS conventions do not survive: a `-` prior is 0 (3,033 published 2026 Q1 rows, `100.0` on 2,588) and a 0 prior gives `100.0` (1,720); recomputed they are null. The 2025 OTY needs the 2024 file built. The release's own OTY figures are adjusted and differ from both [040] | self-join on the key, `year - 1` |
| `disclosure_code` | | `-` rows are dropped and `N` is "employment is null" | the null pattern (3.3) |
| `size_code` | `0` on every row [010] | constant | |
| `filename` | | a function of `year` and the grain | |
| `avg_wkly_wage` / `annual_avg_wkly_wage` / `avg_annual_pay` written 0 | 9,322 quarterly (2026 Q1), 6,688 annual | A division by zero, nulled; 52 annual rows of them are a real $0 (3.2) | |
| `agglevel_titles`, `size_titles` | | levels are the `aggregation_level` lookup; size is constant | `lake.raw.bls.qcew` |
| Establishment size classes (`agglvl_code` `21`-`28` national, `61`-`64` state; `size_code` `1`-`9`) | Q1 of each year, private only; 2026 Q1 published | Not in the single files or the lake: a separate BLS product, out of scope for these tables [051] | the size files, `https://data.bls.gov/cew/data/api/<year>/1/size/<size_code>.csv`; a `size_*` table would be a separate fetch and build |

Nothing of the MSA detail is lost: from 2025 Q3 it exists only as `-` rows [037].

## 5. The existing tables

| Table | Fate | Reason |
|---|---|---|
| `qcew.quarterly` | **Replaced** by the six `*_quarterly` tables, dropped in V14 | Its rows and measure rules are kept, but one table with `area_type`, `industry_level` and the ownership rollups double counts 31.1x unfiltered and 3.1x with its own `national` / `total` filter [045]. The rows it held that the new tables do not: levels `91`-`96` (section 4) |
| `qcew.annual` | **Replaced** by the six `*_annual` tables, dropped in V14 | The same |

What is kept from the current design unchanged: the wide shape, the drop rules, the null rules, the
establishment rule before 2004, the name trimming, `Int64` whole-dollar measures and their names, the lineage
rule and `effective_matches_period`. Both tables are empty in this lake and are rebuilt from raw.

## 6. The build

- **Code.** `dd_clean/bls/_qcew.py` rewritten in lazy polars: `dd_clean._polars.read` with the projection
  of section 3's raw columns and `where` = `year = Y and qtr = 'Q' and agglvl_code in (<the table's codes>)
  and disclosure_code is distinct from '-'` (annual: `year = Y`), the three title tables read whole and
  left-joined after the row rules; `dd_clean._polars.replace` with `where = 'year = ? and quarter = ?'`
  (annual `'year = ?'`). Schemas, `Literal` types (`Ownership`, `AggregationLevel`) and the
  `agglvl_code` -> `(table, aggregation_level)` map as module constants, as in `_oews.py`. `preliminary` is
  the literal `year >= max_year`, where `max_year = select max(year) from raw.qtrly`. A run may build some
  years (`--year`) or some tables, so after each QCEW table's periods `settle_qcew` resets `preliminary` on
  every row of all twelve tables where it is stale and deletes the table's periods raw no longer holds, in one
  transaction.
- **Grain and memory.** One `(table, year, quarter)` per transaction for quarterly, `(table, year)` for annual.
  The largest read is one county quarter: 2,908,274 rows (2026 Q1; 2,907,824 for 2025 Q4) x 18 columns, a
  292 MB frame, 2.47 GB peak RSS read and sorted; the annual county year is 2,947,425 x 16, 270 MB, 2.09 GB.
  A whole county year at once was 8.01 GB. A failed quarter keeps its previous rows; the rest still build and
  the run exits 1. Sort by the key, area then ownership then industry.
- **History.** The same build over any yearly file: the latest year (2025 annual, 2025 Q1-Q4, 2026 Q1) is what
  must be right now; 2017-2024 follow by landing their files and running it. Breaks a history reader must
  know: the geography change between 2023 and 2024 (MSA delineation, Connecticut planning regions) [021],
  the 2022 jump in government disclosure [046], MSA detail ending at 2025 Q2 [037], NAICS vintages [010, 022].
- **Checks** (each a query of offending rows, first five printed, on the collected frame before `replace`):

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | one row per key | a title fanning a join out; a cell twice in raw |
| `labels_found` | only measures are null (nothing in `csa_*`) | an `own_code` outside `Literal`, an untitled code, a CBSA title whose state list does not parse (`in_us_total` null), an MSA code that is not `C` + 4 digits (`metro_code` null), a suppressed or zero-employment CSA total |
| `effective_matches_period` | `dd_effective_date` is the first of August, December, March + 1, June + 1 for Q1-Q4, June + 1 for annual [005] | a file stamped by another rule |
| `rows_reconcile` | per `(table, period)`: the frame's keys are exactly the raw keys of that table's `agglvl_code`s in the period, minus the `-` rows and (quarterly) the published rows whose measures are all 0, with as many non-null employment values as raw publishes there | a lost or extra row, a nulled published value |
| `levels_known` (assumption, on raw, once per period before its tables) | `select distinct agglvl_code from raw where year = ? [and qtr = ?] and agglvl_code not in (<the mapped codes>, '91'-'96')` is empty | a new BLS level, which the per-table read (`agglvl_code in (<the table's codes>)`) would otherwise leave out of every table silently; today the only unmapped codes are `91`-`96` (5 rows each period at `91`-`95`, 53 at `96`) |
| `disclosure_domain` (assumption) | raw `disclosure_code` is null, `N` or `-` [031] | a new marker the null rule would treat as published |
| `suppressed_zero` (assumption) | every N row has every non-establishment measure 0 [029], and its establishments too before 2004 [050] | a suppressed row carrying values the null rule would discard |

  Accounting identities (own 8 = 1 + 2 + 3, in-US states = US000) stay reference figures, not asserts
  (patterns line 94: they do not hold in every vintage).
- **Migration.** `incubator/V14__data_bls_qcew_by_geography.sql`: `drop table lake.data.bls.qcew.quarterly`,
  `drop table lake.data.bls.qcew.annual`, then the twelve `create table`s of section 3 with `not null` on
  every non-measure column and on every column of `csa_*`, each with its key and its overlap
  in a comment above it, as V10 does.

### 6.1 As built (2026-11-15)

The build (`dd_clean/bls/_qcew.py`, V14) follows sections 1-6 except as listed; each was measured on this lake.

- **Two title tables, not three.** `ownership` is the `Literal` lookup of section 3, so `ownership_titles` is not read
  by the build (it stays in `QCEW_FILES` for `dd-clean bls describe`).
- **`preliminary`'s max year** is read by each `build_qcew` call (one `select distinct year, qtr` over the quarterly
  single file), not once per run: the same value within a run, one cheap query per period.
- **Assumption checks per table.** `levels_known`, `disclosure_domain` and `suppressed_zero` run in `qcew_checks` of
  every `(table, period)`, on that table's levels where they are per level, rather than once per period before its
  tables: the same invariants, run up to twelve times.
- **Memory.** One county quarter built, collected and checked (the checks re-read the period's raw keys) peaks at
  3.75 GB RSS in 5.5 s (2026 Q1, 2,908,274 rows); the annual county year 3.71 GB in 5.0 s; all twelve tables over
  every loaded period 4.63 GB in 46 s, one process. The 2.47 GB of section 6 was a read-and-sort probe without checks.
  Refined (2026-11-15): the rows are sorted before the title joins and each title decoded once, and `rows_reconcile`
  reads 4 key columns with the fillers dropped in the scan. One county quarter now collects at 2.9 GB and is checked
  at 3.2 GB; `dd-clean bls build qcew.county_quarterly` over its 5 quarters peaks at 4.07 GB in 23 s (4.76 GB
  before), `qcew.county_annual` at 3.37 GB in 5 s (3.78 GB), of which DuckDB's parquet write of a period is
  1.9 GB. Every table's rows and cells are unchanged (row count, row hash and null counts per column).
- **A period with no rows fails.** `write_qcew` refuses an empty frame (as `dd_clean._polars.replace` does), so a
  geography absent from a yearly file (none in 2025-2026) would fail that period. A history build must check this
  for the years before MicroSAs and CSAs were delineated.
- **Figure 15** cannot run as written here: `lake.data.bls.oews.metro` is empty in this lake (section 3.4). Run
  against the cached OEWS `oe.area` file (`right(area_code, 5)` of `areatype_code = 'M'`), it gives 393 of 393.

## 7. Reference figures a correct build reproduces

Measured on raw today; the query is against the target table.

| # | BLS source | Query on the target table | Value |
|---|---|---|---|
| 1 | Q1 2026 County Employment and Wages release: 154.8 million, $1,654 [047] | `select employment_month3, avg_weekly_wage from qcew.national_quarterly where date = '2026-01-01' and aggregation_level = 'total'` | 154,771,941; 1,654 |
| 2 | Revisions CSV, 2026 Q1 initial [002] | same row: `establishments, employment_month1, employment_month2, total_wages` | 12,381,750; 154,172,010; 154,387,351; 3,320,292,610,180 |
| 3 | Revisions CSV, 2025 Q4 final [002] | same, `date = '2025-10-01'`: `establishments, employment_month3, total_wages` | 12,289,703; 156,855,311; 3,202,364,987,825 |
| 4 | Revisions CSV, 2025 Q1-Q3 final [003] | same, `date` `2025-01-01` / `04-01` / `07-01`: `establishments` | 11,963,690 / 12,038,828 / 12,159,477 |
| 5 | Revisions CSV, 2025 Q1 final [002] | same, `date = '2025-01-01'`: `employment_month3, total_wages` | 154,686,369; 3,191,034,562,757 |
| 6 | Annual averages 2025 chart data, total [036] | `select avg_employment, total_wages from qcew.national_annual where year = 2025 and aggregation_level = 'total'` | 155,732,363; 12,259,226,899,972 |
| 7 | Same, by ownership [036] | `select ownership, avg_establishments, avg_employment from qcew.national_annual where year = 2025 and aggregation_level = 'ownership_total'` | private 11,806,967 / 133,160,274; federal 60,834 / 2,913,515; state 72,430 / 4,894,763; local 172,694 / 14,763,811; establishments sum 12,112,925 = the chart's total |
| 8 | ENU0600010010 (California employment) [048] | `select employment_month1, employment_month2, employment_month3 from qcew.state_quarterly where area_code = '06000' and date = '2026-01-01' and aggregation_level = 'total'`; `avg_employment` of `state_annual` 2025 | 18,095,223 / 18,186,278 / 18,211,770; 18,210,243 |
| 9 | ENU0607540010 (San Francisco weekly wage) [048] | `select date, avg_weekly_wage from qcew.county_quarterly where area_code = '06075' and aggregation_level = 'total' order by date`; `county_annual` 2025 | 4,472 / 3,395 / 3,461 / 3,773 (2025 Q1-Q4), 4,049 (2026 Q1); 3,776 |
| 10 | Release: '376 U.S. counties with annual average employment levels of 75,000 or more in 2025', Table 1 '377 largest counties' [020] | `select count(*) from qcew.county_annual where year = 2025 and aggregation_level = 'total' and avg_employment >= 75000 and area_code not like '__999' and in_us_total` (and without `in_us_total`) | 376 (377) |
| 11 | BLS's USMSA and USCMS rows (raw `91`, `92`) [017, 019] | `select date, sum(employment_month3) from qcew.msa_quarterly where aggregation_level = 'total' and in_us_total group by 1` (and `csa_quarterly` without the level filter) | 2026 Q1 132,600,085 (122,318,773); 2025 Q2, with MSA detail present, 134,171,554 (123,853,054); equal to USMSA (USCMS) in all five quarters |
| 12 | The file's unadjusted OTY for Licking County, OH (the release's adjusted figure is +3.6%) [040] | `round_even(100.0 * (c.employment_month3 - p.employment_month3) / p.employment_month3, 1)` over `county_quarterly` `39089`, `total`, 2026 Q1 against 2025 Q1 | 5.5 (77,041 against 72,991) |
| 13 | National private partitions at every level [015] | `select aggregation_level, sum(employment_month3) from qcew.national_quarterly where date = '2026-01-01' and ownership = 'private' group by 1` | 132,003,896 at all eight levels |
| 14 | BLS's own-8 rows (raw `96`), 2026 Q1 [016] | the section 4 recipe on `state_quarterly` | 53 rows; null for `11000`, `46000`, `56000` (BLS: N); `78000` 10,476 (federal + state); equal to raw on all 53, and on all 55 rows of `94`-`96` in each of 2025 Q1-2026 Q1 |
| 15 | OEWS May 2025 metro list | `select count(distinct metro_code) from qcew.msa_quarterly where date = '2026-01-01'`, joined to `lake.data.bls.oews.metro` `using (metro_code)` | 393; 393 match |
| 16 | Revisions CSV status [002] | `select year, preliminary, count(*)` over the six quarterly tables | 2026: true, 3,050,193; 2025: false, 13,321,316; every annual row false |

## 8. Open questions for the owner

1. **The 58 rollup rows a period** (own 8 and 9; USMSA, USCMS, USNMS). Quarterly the section 4 recipes
   reproduce them exactly, nulls included; annual they differ by at most 1 job (own 8/9) or 3 jobs (subtotals) and a few dollars of pay,
   because BLS rounds each mean separately. Leave them in raw (this design), or add one small `rollup_*` table
   per grain whose ownership/area values overlap by design (as OEWS's `national_ownership` does)?
2. **A latest view.** `where date = (select max(date) ...)` is the latest-period query. Should V14 also declare
   views (`county_latest`, ...) or a `latest` table per grain, which DuckLake would have to keep in step with
   every build?
3. **History.** The cached 2017-2024 files are not landed in this lake. Land and build them now with the
   same code, or keep the clean tables to the latest release until asked?

## 9. Review

Two critics (analyst, fidelity) reviewed this design; each finding was reproduced on the lake before acting.

1. Analyst, `total` is not the area total: **accepted**. Reproduced 2026 Q1 levels 51 / 71 summing 155,583,221 / 154,451,633 against 155,751,316 (6 / 338 N rows). Relabelled `x0` `total` and `x1` `ownership_total` in the `Literal`, sections 1-4 and figures 1, 6-10, 12.
2. Analyst, own-8 recipe with a bare `sum()`: **accepted, with fidelity's form**. Reproduced 11000 / 46000 / 56000 giving 166,764 / 10,705 / 7,145 where BLS has N. Not `count(...) = 3`: VI has only own 1, 2, 5 at level 51, so that test would null its published own 8 (10,476). `count(*) = count(x)` reproduces all 55 rollup rows of each quarter and the annual null pattern on 55 of 55 (figure 14). Rollups stay in raw: with the corrected recipe nothing quarterly is lost.
3. Analyst, MSA codes do not join OEWS: **accepted**. 0 of 393 on `area_code`, 393 of 393 on `substr(area_code, 2) || '0'`. Added `metro_code` (OEWS's name) to `msa_*` only; MicroSA codes `C257A` and `C368A` carry no CBSA code, and OEWS has no MicroSA table.
4. Analyst, NAICS codes do not join OEWS below the sector: **accepted as documentation**, no column. Match rates reproduced exactly; join stated in 3.4. OEWS clean_tables.md section 8 already says "right-stripped of zeros", so the OEWS doc's line 58 "match" is qualified there; it lives outside this dataset's files and is left to the OEWS owner.
5. Analyst, `preliminary` is derivable from the data: **accepted**. The rule `year >= max(year) of raw.qtrly` follows from [002] and which files exist, not a calendar; `dd_as_at_date` is 2026-08-21 for both files. Added `preliminary` to all 12 tables (annual years are preliminary in the window before the next Q1 file), corrected claim [002], closed the former open question 3.
6. Fidelity, own-8 recipe: **accepted** (same as 2). Its count of N level-96 rows "6 / 3 / 3 / 3" for 2025 Q1-Q4 did not reproduce: it is 3 in every quarter 2025 Q1-2026 Q1.
7. Fidelity, USMSA recipe and figure 11 lack the level filter: **accepted**. Reproduced 2025 Q2 levels 40-48 summing 781,965,755 against USMSA 134,171,554 (= level 40 in US) and 573,107 MSA detail rows in the 2024 annual file. Filter added to section 4, figure 11 (now checked on all five quarters) and the `msa_annual` double-count row.
8. Fidelity, `rows_reconcile` cannot be run per transaction and cannot see a new level: **accepted**. Reproduced: the unmapped codes are exactly `91`-`96`. Split into a per-(table, period) `rows_reconcile` and a raw `levels_known` assumption per period; the new-level catch removed from `labels_found`.
9. Fidelity, MicroSA and CSA measures nullable though never null: **accepted**. Levels 30 and 80 have 0 N and 0 zero-employment rows in every quarterly and annual file of 2017-2026 (cached files read for 2017-2024). Declared `not null` per patterns line 58.

No row count moved: the edits change labels, add two derived columns (`preliminary`, `metro_code`) and change recipes, checks and nullability. The re-run figures are 11 (all five quarters), 14, 15 (the OEWS area file) and 16 (from the per-quarter counts of section 0).

## 10. Build review (2026-11-15)

Four reviewers (code, an independent SQL rebuild, the published source, conventions) reviewed the build; each
finding was reproduced before acting, and every row count and figure of sections 0 and 7 re-run after it.

1. `preliminary` stale after `--year` or a partial run (three reviewers): **accepted**. Reproduced on the seeded
   lake: `--year 2026` after a build without the 2026 file left 2025 true in `county_quarterly` and the unnamed
   `county_annual`. `settle_qcew` now resets the flag on all twelve tables after each QCEW table (section 6).
2. `suppressed_zero` could not see the establishments nulled before 2004: **accepted**. The check now includes
   them before 2004; every N row of the 2001-2003 files has a count of 0, so it holds on history [050].
3. Annual tables need the quarterly file: **accepted as documentation**; the error now says so (section 1).
4. A period dropped from raw kept its clean rows: **accepted**. `settle_qcew` deletes it and prints its rows.
5. `industry_code = '10'` counts twice: **accepted as documentation** (section 2, V14 header) [052].
6. Size classes not listed as unreachable: **accepted** (section 4) [051].
7. MicroSA measures `not null` break 2001-2003 history: **accepted**; `microsa_*` measures nullable [050].
8. Rules no seed row could tell from a wrong one: **accepted**; seeds for VI states and counties, a VI-titled
   CBSA, a quarter with jobs in month 1 only, an annual cell with a job and no pay, a NAICS12 title and a
   suppressed 2002 MicroSA; each of the five reported mutants now fails the tests.
9. The design docs described V9's two tables: **accepted**; `clean_tables.md` and
   `qcew_clean_data_dictionary.md` rewritten for the twelve tables.
10. The patterns index named no build pattern for QCEW: **accepted**.

No row count or reference figure moved: the twelve tables rebuilt to the counts of section 0 and figures 1-14
and 16 reproduce as stated (15 as in 6.1).
