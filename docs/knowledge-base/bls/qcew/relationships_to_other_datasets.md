# QCEW and other datasets: benchmarks, crosswalks and concept gaps

How QCEW relates to the other datasets in the lake and to the best-known external ones, which joins are sound, and why numbers that look comparable differ. Identifier rules are in [identifiers_and_classifications.md](identifiers_and_classifications.md). External facts were checked against the linked pages on 2026-11-09 unless marked otherwise.

## Role of QCEW

QCEW is the near-universe count from which other BLS and federal statistics are built ([overview](https://www.bls.gov/cew/overview.htm), [concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)):

| Program | Use of QCEW |
|---|---|
| CES national (`ce`) | Sampling frame; annual benchmark of March employment |
| CES state and area (`sm`, SAE) | Sampling frame; annual benchmark of all months through the latest available quarter |
| OEWS (`oe`) | Sampling frame; employment totals benchmarked to QCEW |
| Business Employment Dynamics (BED) | Longitudinally linked QCEW establishment records (gross job gains and losses, firm size) |
| LAUS | QCEW employment is an input to local-area employment estimates |
| BEA personal income | Wage and salary component is based mainly on QCEW wages |

QCEW itself has no benchmark and no entity-level identifiers in its published form: no employer names, EINs or LEIs.

## CES national

Lake tables `lake.raw.bls.ces.*`, `lake.data.bls.ces.monthly`, `lake.data.bls.ces.annual`; see the [CES knowledge base](../ces/README.md).

- Benchmark: once a year CES replaces its sample-based March level (not seasonally adjusted) with a universe count. UI records via QCEW supply about 97% of CES-scope employment; the remaining 3% (railroads, religious organizations, students and other non-covered groups) comes from other sources such as County Business Patterns and the Railroad Retirement Board. The difference is wedged back over the preceding eleven months, and the result is published with January data each February ([CES benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [CES calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)).
- The QCEW counterpart of the benchmark month is `qtr` = `1`, `month3_emplvl` (the mapping follows from the definitions; BLS describes it as first-quarter QCEW data).
- Recent benchmark revisions to March total nonfarm: -598,000 (-0.4%) for 2024, -862,000 (-0.5%) for 2025 ([CES benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)). A preliminary estimate for March 2026 of -79,000 (-0.1%), published 2026-08-28, is recorded from an earlier project read and could not be re-confirmed on a BLS page (unverified).

| Aspect | CES | QCEW |
|---|---|---|
| Source | Monthly sample survey | Quarterly census of UI records |
| Employment concept | Jobs, pay period including the 12th, place of work | Same |
| Scope | Nonfarm; excludes agriculture and private households; includes workers not covered by UI | UI- and UCFE-covered, including covered agriculture and private households |
| Units | Thousands | Jobs |
| Seasonal adjustment | Adjusted and unadjusted | Unadjusted only |
| Earnings | Average hourly and weekly earnings; regular pay, excludes irregular bonuses | Total wages paid, including bonuses and stock options |
| Lag | About 3 weeks | About 5-6 months |
| Industry codes | CES 8-digit industry codes (own structure, NAICS-based) | NAICS plus BLS rollups |
| Government | A supersector, defined by ownership | `own_code` 1, 2, 3; public administration is only NAICS 92 |

Both programs ask for the same reference period, yet establishment-level and aggregate figures differ, including in seasonal pattern; BLS research attributes much of this to respondents applying the reference period and the employment definition differently in the two reports ([Fairman et al., 2009](https://www.bls.gov/osmr/research-papers/2009/st090240.htm)).

Comparison rules: use CES not-seasonally-adjusted series, multiply by 1,000, compare total private with QCEW `own_code` 5 and CES government with `own_code` 8 (or 1 + 2 + 3), and expect a level gap of a few percent from scope. QCEW supersector codes `1011`-`1029` resemble but do not equal CES supersectors (CES has mining and logging, and government as a supersector); BLS publishes no QCEW-to-CES industry crosswalk on the pages read (unverified).

## CES state and area (SAE)

Lake tables `lake.raw.bls.sae.*`; see the [SAE knowledge base](../sae/README.md), whose relationships file has the concept table from the SAE side.

- Benchmark: annual, to census counts "derived primarily" from the UI tax reports that QCEW tabulates. The 2025 benchmark replaced estimates for April 2024 to September 2025 with QCEW-based levels and was published with January 2026 data ([SAE benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). Not seasonally adjusted SAE employment for benchmarked months is therefore QCEW plus non-covered employment, not an independent measurement.
- BLS may exclude a QCEW movement it judges non-economic: a 2025 Q1 jump in New York taxi and limousine service (NAICS 485300) was left out of the 2025 benchmark (same article, as read by the project).

| SAE | QCEW `area_fips` |
|---|---|
| `state_code` `SS`, `area_code` `00000` | `SS000` |
| MSA `area_code` ending in `0` | `'C' \|\| substr(area_code, 1, 4)` |
| Metropolitan division (`area_code` ending in `4`) | None |
| `93561` New York City, `99999` all metropolitan areas | None (`USMSA` is the U.S. all-MSA total, not a state one) |

SAE history is on the July 2023 delineations throughout, while QCEW uses the delineation of the data year, so MSA-to-MSA comparison is clean only for 2024 on, and only for totals (QCEW has no MSA industry detail from 2025 Q3). See [comparability_over_time.md](comparability_over_time.md#geography).

## OEWS

Lake tables `lake.raw.bls.oews.*` and `lake.data.bls.oews.*` (`national_occupation`, `national_industry`, `national_ownership`, `state`, `metro`, `metro_division`, `nonmetro`, `series`); see the [OEWS knowledge base](../oews/README.md).

- OEWS employment is benchmarked to QCEW: the reference employment is the average of May of the reference year and the preceding November ([OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm)). In QCEW terms that is `month2_emplvl` of `qtr` 2 in year Y and of `qtr` 4 in year Y-1 (mapping inferred from the definitions).
- QCEW has no occupation dimension; OEWS has no county level and no area-by-industry detail in the lake. The only shared grain is total employment by state or metro area, and nationally by industry.
- OEWS scope is narrower: it excludes most of agriculture, private households and parts of the federal government, and OEWS rounds and pools three years of panels. Totals agree only approximately.
- Industry codes differ: OEWS zero-pads NAICS to six characters (`national_industry.naics_code` `541500`; sectors are written as in QCEW, `31-33`, except `series.industry_code`, which keeps BLS's ranges such as `31--34`), and puts government under ownership-based `999xxx` codes with public schools and hospitals inside their NAICS industries.

| OEWS table and column | QCEW `area_fips` |
|---|---|
| `national_occupation` (the nation) | `US000` (QCEW excludes PR and VI; so does the OEWS national total, unverified) |
| `state.state_fips` | `state_fips \|\| '000'`; Guam (`66`) has no QCEW counterpart |
| `metro.metro_code` (CBSA) | `'C' \|\| left(metro_code, 4)`; OEWS uses the July 2023 delineations from May 2024, matching QCEW from 2024 |
| `nonmetro.nonmetro_code` | None; these are OEWS-defined county groups |

## HMDA

Lake tables `lake.raw.ffiec.hmda.lar` and `lake.raw.ffiec.hmda.ts`; see the [HMDA knowledge base](../../ffiec/hmda/README.md).

There is no program relationship. A link is purely geographic context, for example county employment or wages next to county lending volumes.

| HMDA field | QCEW counterpart | Caveats |
|---|---|---|
| `county_code` (5-character state + county FIPS; can be `NA`) | `area_fips` at `agglvl_code` 70-78 | Best key. Connecticut: both datasets switch from `090xx` counties to `091xx` planning regions with 2024 data (HMDA side observed in the lake per its data dictionary). Exclude QCEW `SS999` and the recoded counties listed in [comparability_over_time.md](comparability_over_time.md#counties) |
| `state_code` | State rows (`agglvl_code` 50-58) | HMDA `state_code` is a two-letter postal abbreviation, not FIPS; join through the first two digits of `county_code` or a lookup. Guam and the smaller territories have no QCEW rows |
| `derived_msa_md` (5-digit MSA or Metropolitan Division code; `99999` or `0` when none) | `'C' \|\| substr(derived_msa_md, 1, 4)` for MSA codes only | Division codes have no QCEW row. Delineation vintages align only where both use the July 2023 definitions (2024 on); HMDA's earlier vintages were not verified |
| `census_tract` | None | QCEW has nothing below county |
| `lei` | None | QCEW publishes no employer identifiers. Lender-level employment cannot be derived; the nearest aggregate is an industry cell such as NAICS 522 in a county, usually suppressed in small counties |

HMDA is annual by action date; pair it with `annual_singlefile`.

## External datasets often compared with QCEW

Not in the lake. From the [Handbook of Methods comparison](https://www.bls.gov/opub/hom/cew/concepts.htm) and the linked pages:

| Dataset | Key difference |
|---|---|
| CPS / LAUS | Count employed persons by place of residence, including the self-employed; QCEW counts jobs by place of work |
| County Business Patterns (Census) | Employment for the week of March 12 only; excludes most government, agricultural production and rail; noise infusion instead of suppression; lags NAICS versions (NAICS 2017 for 2017-2023 data) ([CBP methodology](https://www.census.gov/programs-surveys/cbp/technical-documentation/methodology.html), as read by the project) |
| Quarterly Workforce Indicators (Census LEHD) | Built from person-level UI wage records linked to QCEW establishment data; different employment concepts (beginning-of-quarter, full-quarter) |
| BEA wages and salaries | QCEW wages plus adjustments for non-covered workers and misreporting |
| BED | Same microdata, private sector only, longitudinal |

## Join safety

Sound:

1. Data tables to the five title tables on the code column (left join; titles are current vintage).
2. County rows to other county-FIPS data on `area_fips`, with a fixed `agglvl_code`, minding Connecticut 2024 and recoded counties.
3. State rows on the two-digit state FIPS.
4. MSA totals (`agglvl_code` 40) to CBSA-coded data for 2024 on, non-division codes only.
5. National and state totals against CES in benchmark months as a sanity check, allowing for the scope gap.

Unsound:

1. Joining on `area_fips` alone: each area has rows for many ownership and industry levels (fan-out). Fix `agglvl_code`, `own_code` and `industry_code`.
2. Summing across `own_code` (0, 8, 9 are rollups) or across aggregation levels.
3. Summing rows without `disclosure_code is null`, or treating a sum of disclosed children as the parent total. See [disclosure_and_suppression.md](disclosure_and_suppression.md).
4. Treating a `Cxxxx` code as the same area across 2012/2013 or 2023/2024.
5. Joining `industry_code` to another program's industry code without a mapping (hyphenated sectors, BLS rollups, 238 splits, NAICS vintage, CES and OEWS code structures).
6. Equating CES government, QCEW `own_code` 8 and QCEW `industry_code` 1028.
7. Comparing QCEW employment with person counts (CPS, LAUS, census) without allowing for multiple jobholding, commuting and non-covered work.

## References

| Document | What it covers |
|---|---|
| [Handbook of Methods: QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm) | Comparison of QCEW with CES, CPS, LAUS, BED, BEA, QWI, CBP |
| [QCEW overview](https://www.bls.gov/cew/overview.htm) | Uses of QCEW by other programs |
| [CES benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm) | National benchmark method and revisions |
| [Handbook of Methods: CES calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Benchmark sources, non-covered employment |
| [SAE benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm) | State and area benchmark to QCEW |
| [OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm) | OEWS benchmarking to QCEW, scope |
| [Reasons for employment differences between QCEW and CES](https://www.bls.gov/osmr/research-papers/2009/st090240.htm) | BLS research on establishment-level disagreement |
| [BLS MSA redelineation announcement](https://www.bls.gov/bls/msa-redelineation-announcement.htm) | Common adoption of the 2023 delineations by CES, LAUS, OEWS and QCEW |
| [County-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm) | County membership of metro areas per vintage |
| [HMDA LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields) | HMDA geography and identifier fields |
| [County Business Patterns methodology](https://www.census.gov/programs-surveys/cbp/technical-documentation/methodology.html) | CBP reference period, scope, disclosure |
| [Business Employment Dynamics](https://www.bls.gov/bdm/) | BED program (derived from QCEW) |
