# SAE: CES State and Metro Area Employment, Hours and Earnings (BLS `sm`)

Semantics of the raw tables `lake.raw.bls.sae.*` and of the analysis-ready tables `lake.data.bls.sae.*` built from them. In the raw sections `sae.<table>` is short for `lake.raw.bls.sae.<table>` (`sae.series`); an `sm.` name (`sm.series`) is BLS's file. How the files are fetched and landed is in the [sourcing file](../../../sourcing/bls/SAE_state_and_metro_area_employment_hours_and_earnings.md); field-by-field definitions are in the [raw](sae_data_dictionary.md) and [clean](sae_clean_data_dictionary.md) data dictionaries. Counts quoted here are from the vintage stamped 2026-10-20 (data through September 2026) unless stated otherwise.

## What the dataset is

SAE is the state and metropolitan-area half of the Current Employment Statistics (CES) program, the monthly BLS payroll (establishment) survey ([program home](https://www.bls.gov/sae/), [Handbook of Methods](https://www.bls.gov/opub/hom/sae/)).

| Aspect | Value |
|---|---|
| Unit of observation | One estimate per series per month: `sae.data_1_alldata` (`series_id`, `year`, `period`). A series is one (seasonal adjustment, state, area, industry, measure) combination, catalogued in `sae.series` |
| Measures | Jobs, average weekly hours, average hourly and weekly earnings, for all employees (AE) and production/nonsupervisory employees (PE); plus two derived seasonally adjusted measures (3-month average change, diffusion indexes) |
| Universe | Nonfarm payroll jobs. Excludes sole proprietors, the unincorporated self-employed, unpaid family and volunteer workers, farm workers, private-household workers and the military ([HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)) |
| Source | Sample survey of about 119,000 businesses and government agencies (about 622,000 worksites), benchmarked yearly to QCEW ([program home](https://www.bls.gov/sae/)). BLS pages quote the sample size inconsistently (121,000 and 131,000 also appear in the Handbook) |
| Reference period | The pay period that includes the 12th of the month |
| Geography | 50 states, DC, Puerto Rico, Virgin Islands (statewide), and 430 metropolitan areas and divisions plus New York City. No counties, no micropolitan areas, no nonmetropolitan balance, no national total |
| Industry | 310 CES industry codes built on NAICS 2022, grouped in 22 supersectors. No occupation dimension |
| Time span | Monthly, 1939 to present for 46 statewide total nonfarm series; 1990 for most employment series; 2001 or later for PE series; 2007 or later for AE hours and earnings |
| Size | 22,927 series (8,396 statewide, 14,531 metro; 20,207 not seasonally adjusted, 2,720 seasonally adjusted); 9,943,746 observations |
| Frequency | Monthly release about 5 weeks after the reference week; every release replaces the full history ([SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm)) |

## The clean tables

`dd-clean bls build` turns `sae.data_1_alldata` into nine tables, one per geography and grain so that no table holds two geographies that overlap: `state_monthly` / `state_annual` (53 statewide units), `metro_monthly` / `metro_annual` (393 MSAs), `metro_division_monthly` / `metro_division_annual` (37 divisions), `new_york_city_monthly` / `new_york_city_annual`, and `diffusion_index`. A row is one (period, area, industry) cell with every measure BLS publishes for it as a column: `employment_not_seasonally_adjusted`, `employment_seasonally_adjusted` (monthly only), `production_employment` (jobs, stored whole) and six hours and earnings. The latest month is one filter, `where preliminary` (4,162 state rows and 9,977 metro rows for 2026-09); the latest annual averages are `where year = 2025`. Filter `industry_level` before summing. Why, how, the joins and the figures a correct build reproduces: [clean_tables.md](clean_tables.md).

## Key semantics

### Identifiers

`series_id` is positional: `SM` + `seasonal` (1) + `state_code` (2) + `area_code` (5) + `industry_code` (8) + `data_type_code` (2). `sae.series` already carries every component as a column, so the id never needs parsing. Details, code anatomy and the availability matrix are in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md). The essentials:

- `state_code` is the FIPS state code. `00` (All States) and `99` (All Metropolitan Statistical Areas) are pseudo-states that carry only the 8 diffusion-index series. There is no U.S. total and BLS publishes no sum-of-states series.
- `area_code` is an OMB CBSA code (MSA or metropolitan division), not a FIPS code; its last digit gives the kind (`0` MSA, `4` division). `00000` is statewide, `99999` all MSAs, `93561` New York City (the one non-OMB area, inside division `35614`). All history is on the July 2023 delineations (OMB Bulletin 23-01). No file links a division to its MSA: the map is in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa).
- Each area is filed under exactly one `state_code`, including multi-state areas (`47900` Washington-Arlington-Alexandria is under `11`). A metro row is the whole area, not the in-state part.
- `industry_code` is a 2-digit CES supersector followed by a 6-digit NAICS-based code. `supersector_code` is redundant (always the first two digits). Several codes are CES constructs with no NAICS equivalent, and the same code can mean something else in the national `ce` database (`15000000`, `41000000`, `43000000`, `43220000`, `43400089`).
- `seasonal` `S` exists only for AE employment (`01`) and the two derived measures (`21`-`24`, `26`). All hours and earnings are `U` only. Metro areas have `S` series for total nonfarm only.

### Measures and derived values

Definitions, estimators, seasonal adjustment and revisions are in [methodology_and_comparability.md](methodology_and_comparability.md). In short:

| `data_type_code` | Meaning | Definition |
|---|---|---|
| `01`, `06` | AE / PE jobs, thousands | Jobs, not people: anyone paid for any part of the pay period including the 12th, counted once per employer |
| `02`, `07` | AE / PE average weekly hours | Hours paid (including paid leave and overtime), not hours worked |
| `03`, `08` | AE / PE average hourly earnings, dollars | Weekly-equivalent gross payroll / aggregate weekly hours. Includes overtime premiums; excludes benefits, irregular bonuses, employer payroll taxes |
| `11`, `30` | AE / PE average weekly earnings, dollars | Average weekly hours x average hourly earnings, computed by BLS on unrounded values (the published figures differ by $0.02 or more on 3,239 AE rows) |
| `26` | AE 3-month average change, thousands, SA | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the SA `01` series, exactly; can be negative |
| `21`-`24` | Diffusion index over 1, 3, 6, 12 months, SA | Mean over areas of 100 (employment up), 50 (unchanged), 0 (down). The unit is the 50 states + DC, or the 387 U.S. MSAs (measured; BLS does not say), not industries as in the national index |
| `period` `M13` | Annual average | Employment: the exact mean of the 12 months, rounded. Hours and earnings: weighted annual averages, not simple means. Only on `U` series; also published for 40 partial first years (9 or 11 months), which the clean annual tables null |

### Coverage of the catalogue

- Which series exist for an area is decided by publication rules, not by the classification: statewide and MSAs above 100,000 jobs get a guaranteed set of supersector series; smaller MSAs get only aggregates and total government; anything else must pass a sample-adequacy test ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)). A missing (area, industry) pair means "not published", not zero.
- Hours and earnings are sparse: AE types exist for total private in 431 metro areas and for supersectors at state level; PE types exist for a few hundred mostly manufacturing series. There are no government hours or earnings (CES does not collect them).
- `sae.series` lists only live series. Discontinued series are deleted with their whole history, not end-dated (about 900 removed with January 2026 data).

### Quirks that are not apparent from the data

- **Every pull is a vintage.** Values are revised in place: the latest month is preliminary (`footnote_codes` `P`), revised once a month later, then at each annual benchmark (about 21 months of `U` data, 5 years of `S` data). BLS keeps no database of first-published values. See [methodology_and_comparability.md](methodology_and_comparability.md#revisions).
- **Geographies overlap and do not add up.** An MSA and its metropolitan divisions are separate series; New York City sits inside both; multi-state areas are filed under one state; nonmetropolitan territory has no series. Metro rows cannot be summed to a state, and states do not sum to national CES, which is estimated independently ([state release technical note](https://www.bls.gov/news.release/laus.tn.htm)).
- **Estimates are partly modelled.** About 46% of state and area series come from a small-area model rather than the direct sample estimator ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)). Nothing in the data marks which.
- **No suppression flags.** The only footnotes are `P` (preliminary) and `C` (correction). The single run of missing values (65 null `value` rows, Tacoma-Lakewood total nonfarm, 1982-1986) is unfootnoted and undocumented by BLS.
- **Sentinel collisions.** `99999` is "All Metropolitan Statistical Areas" here and "not in an MSA" in HMDA. `43000000` includes utilities here and excludes them in `ce`.
- **`benchmark_year`, `end_year` and `end_period` are constant** across the catalogue in any one vintage. They describe the vintage, not the series.
- **Employment is in thousands with one decimal**, so the resolution is 100 jobs. Small series move in visible steps and percentage changes on them are noisy.
- **The README shipped with the files (`sm.txt`, 2015) is stale**; the discrepancies are tabulated in the sourcing file.

## Files in this directory

| File | Content |
|---|---|
| [sae_data_dictionary.md](sae_data_dictionary.md) | Field-level dictionary for every `lake.raw.bls.sae.*` table |
| [sae_clean_data_dictionary.md](sae_clean_data_dictionary.md) | Field-level dictionary for every `lake.data.bls.sae.*` table |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, how to query and join them, what is left out, the figures a build reproduces |
| [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) | `series_id` anatomy; state, area (with the division-to-MSA map) and industry codes; which measures exist where; joins to CES national, QCEW, OEWS and HMDA |
| [methodology_and_comparability.md](methodology_and_comparability.md) | Concepts, the arithmetic of the measures and annual averages, estimation, seasonal adjustment, revisions and corrections, coverage over time, classification and delineation vintages |

## Relationship to other datasets

Full rules and caveats are in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#other-datasets); the clean tables' joins in [clean_tables.md](clean_tables.md#5-using-the-tables).

| Dataset | Relationship | Join key |
|---|---|---|
| [CES National (`ce`)](../ces/README.md) | Same survey and sample, estimated independently. States are not forced to sum to the national total. Industry codes overlap only partly | `industry_code`, except `15000000`, `41000000`, `43000000`, `43220000`, `43400089` |
| [QCEW](../qcew/README.md) | The sampling frame and the annual benchmark source for SAE employment. A census of UI-covered jobs, quarterly, with a 5 to 6 month lag | `state_fips \|\| '000'`; `'C' \|\| left(metro_code, 4)`, within the same delineation vintage |
| [OEWS](../oews/README.md) | Occupational employment and wages, annual, same CBSA areas but with nonmetropolitan areas, and metropolitan divisions only for 2011-2017. Not a time series | `state_fips`, `metro_code`, `division_code` verbatim in the clean tables of both (`'00' + area_code` in `oews.series`) |
| [HMDA](../../ffiec/hmda/README.md) | Unrelated program; links only through metro geography | `derived_msa_md` = `area_code`, reliable only for HMDA 2024 onward |

## References

| Document | What it covers |
|---|---|
| [SAE program home](https://www.bls.gov/sae/) | Overview, release dates, navigation to data, methods, notices |
| [Handbook of Methods: CES State and Area](https://www.bls.gov/opub/hom/sae/) | Authoritative methodology; chapters on [concepts](https://www.bls.gov/opub/hom/sae/concepts.htm), [data sources](https://www.bls.gov/opub/hom/sae/data.htm), [design](https://www.bls.gov/opub/hom/sae/design.htm), [calculation](https://www.bls.gov/opub/hom/sae/calculation.htm), [presentation](https://www.bls.gov/opub/hom/sae/presentation.htm), [history](https://www.bls.gov/opub/hom/sae/history.htm) |
| [SAE questions and answers](https://www.bls.gov/sae/questions-and-answers.htm) | Revision policy, benchmarking, hours and earnings caveats, comparison with QCEW and national CES |
| [BLS series ID formats](https://www.bls.gov/help/hlpforma.htm) | Official position table for the `SM` series id |
| [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt) | README shipped with the flat files; field definitions (stale in places, dated 2015) |
| [Series code structure under NAICS](https://www.bls.gov/sae/additional-resources/state-and-area-ces-series-code-structure-under-naics.htm) | The 8-digit CES industry code and its special codes |
| [Metropolitan statistical area definitions](https://www.bls.gov/sae/additional-resources/metropolitan-statistical-area-definitions.htm) | Which OMB bulletin applies, New York City as the nonstandard area |
| [Guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm) | Which series are published for which area size; sample-adequacy test; share of model-based series |
| [Seasonal adjustment](https://www.bls.gov/sae/seasonal-adjustment/) | Two-step method, concurrent adjustment, which aggregates are summed |
| [Reliability of state and area estimates](https://www.bls.gov/sae/additional-resources/reliability-of-state-and-area-estimates.htm) | Standard errors, benchmark revisions as an accuracy measure |
| [Annual benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm) | Current benchmark: months revised, revision sizes, series changes ([archive](https://www.bls.gov/sae/publications/benchmark-article/)) |
| [Revisions overview](https://www.bls.gov/sae/tables/revisions/home.htm) | Preliminary, final and benchmark revisions; downloadable revision tables |
| [Data corrections](https://www.bls.gov/bls/errata/sae_errata.htm) | Errata: corrected and removed values |
| [SAE notices](https://www.bls.gov/sae/notices/) | Dated notices on series changes, delineations, model changes |
| [State](https://www.bls.gov/news.release/laus.tn.htm) and [metro](https://www.bls.gov/news.release/metro.tn.htm) release technical notes | Statement that states do not sum to national; metro coverage; place of work versus residence |
| [BLS NAICS implementation schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm) | When each BLS program adopted each NAICS vintage |
| [Data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm) | Industry code structure, SIC versus NAICS caveat |
