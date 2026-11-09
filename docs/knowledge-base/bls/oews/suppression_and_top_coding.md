# OEWS suppression, footnotes and top-coding

How missing and qualified values are marked in the raw tables, how to read the null patterns in the clean tables (which carry no footnote columns), and what the top-code means. Counts are for release `2025A01` (May 2025).

## Footnote codes

Verbatim texts are in [`oe.footnote`](https://download.bls.gov/pub/time.series/oe/oe.footnote) (table `oe_footnote`). Two disjoint sets use the same code space:

| Code | Where | Attached to | Meaning | Count |
|---|---|---|---|---:|
| 1 | `oe_series.footnote_codes` | Every employment series (`01`) | Detailed occupations do not sum to the totals, because totals include occupations not shown separately; self-employed excluded | 370,172 series |
| 2 | `oe_series.footnote_codes` | Every annual-wage series (`04`, `11`-`15`) | Annual = hourly x 2,080; where hourly is not published, annual is taken from reported data | 2,221,032 series |
| 3 | `oe_series.footnote_codes` | Every RSE series (`02`, `05`) | Explains the relative standard error | 740,344 series |
| 4 | `oe_data_*.footnote_codes` | A wage observation | "Wages for some occupations that do not generally work year-round, full time, are reported either as hourly wages or annual salaries depending on how they are typically paid." The value in this unit does not exist | 98,946 observations |
| 5 | `oe_data_*.footnote_codes` | A wage observation | "This wage is equal to or greater than $115.00 per hour or $239,200 per year." | 4,338 observations |
| 8 | `oe_data_*.footnote_codes` | Any observation | "Estimate not released." | 88,052 observations |

- Codes 6 and 7 do not exist.
- Series-level footnotes are constant per datatype and carry no information about an individual estimate. Series with datatypes `03`, `06`-`10`, `16`, `17` have none.
- In the observation file, `value` is null if and only if `footnote_codes` is non-null (191,336 rows = 98,946 + 4,338 + 88,052), and a row has at most one code.

## What BLS suppresses

From the [FAQ](https://www.bls.gov/oes/oes_ques.htm):

- Estimates "may be withheld from publication for a number of reasons, including failure to meet BLS quality standards or the need to protect the confidentiality of our survey respondents". BLS does not say which reason applies to a cell and does not release unpublished estimates. The screening criteria are not public.
- "If either an employment or a wage estimate (but not both) is available for an occupation, the occupation will appear in the data with the unpublished estimate footnoted 'Estimate not released.' If neither an employment nor a wage estimate could be published, the occupation will not be shown in the data."
- Unreleased occupations "are included in the estimates for the appropriate major group category and in the 'all occupations' totals".

Consequences for the lake:

- A fully suppressed cell is an absent row, not a null. Absence cannot be told apart from a combination that does not occur (e.g. an occupation that no establishment of an industry employs).
- Suppression is not zero. Never fill nulls with 0.
- Sums of published rows are lower bounds of the published totals. The gap is the unreleased employment and cannot be allocated.

## Reading nulls in the clean tables

`oews_national` and `oews_geo` drop the footnote codes and keep two flags, `hourly_wages_top_coded` and `annual_wages_top_coded`. The null pattern of a row identifies the cause (verified for every key of May 2025; counts are distinct area x industry x occupation keys of the raw data, so the 1,104 national cross-industry keys, which appear in both clean tables, are counted once):

| Pattern in a row | Cause | Keys |
|---|---|---:|
| `employment`, `employment_rse_pct` null (and `employment_per_1000_jobs`, `location_quotient` in `oews_geo`) | Footnote 8: employment not released; wages are present | 13,419 |
| All 13 wage columns null including `mean_wage_rse_pct`; both flags false | Footnote 8: wages not released; employment is present | 3,938 |
| All six `hourly_*` null, annual present | Footnote 4: annual-only occupation | 15,873 |
| All six `annual_*` null, hourly present | Footnote 4: hourly-only occupation | 618 |
| All 12 wage columns null, `mean_wage_rse_pct` present, both flags true | Footnote 5: the whole distribution is top-coded | 359 |
| Some `hourly_*` / `annual_*` null with that unit's flag true | Footnote 5: upper percentiles top-coded | 15 |
| `employment_per_1000_jobs`, `location_quotient` null on `geo_type = 'national'` | Not produced for the nation | 1,104 |

Footnote 8 never covers both the employment and the wages of one row (such a cell is omitted): every row with null `employment` has a `mean_wage_rse_pct`. The patterns can combine otherwise, e.g. 105 rows have employment not released and a top-coded mean wage. An annual-only occupation can be top-coded in annual cells only, which is why there are two flags: May 2025 has 374 keys with the annual flag (24 in `oews_national`, 350 in `oews_geo`) and 370 with the hourly flag.

## Top-coding

- **Origin.** OEWS historically collected private and local-government wages in 12 intervals, the top one open-ended. The top interval for the November 2022 to May 2025 panels is "$115.00 and over" hourly, i.e. $239,200 and over annually at 2,080 hours ([concepts, table 1](https://www.bls.gov/opub/hom/oews/concepts.htm)). "Because the top wage interval was open-ended, OEWS was not able to produce specific estimates for medians and other percentiles that fell into that interval", and published only the footnote ([FAQ](https://www.bls.gov/oes/oes_ques.htm)).
- **The threshold moves.** The interval bounds "are updated periodically based on the wages in the labor market" ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)), so the dollar figure in footnote 5 belongs to a release. The workbooks of earlier years state their own value in the `#` note (earlier thresholds were not looked up; unverified).
- **May 2022 change.** Reported wage rates replaced intervals for most records from the May 2020 panel on ([FAQ](https://www.bls.gov/oes/oes_ques.htm)).
- **May 2025 change.** "Beginning with the May 2025 estimates, OEWS began publishing specific wage estimates for many percentiles that previously would have been published only with the ... footnote" ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). The share of top-coded cells therefore drops sharply between May 2024 and May 2025 for reasons unrelated to pay.
- **Not a cap.** In May 2025 unflagged published wages reach $467.53 per hour, and 16 published values sit exactly at 115.00 or 239,200. A flagged cell means "at least the threshold, value unknown"; an unflagged cell is the estimate itself. Which percentiles remain flagged after the May 2025 change is not documented by BLS.
- **Means.** Footnote 5 also occurs on mean wages (359 keys have the whole wage distribution including the mean top-coded) while `mean_wage_rse_pct` is still published.

Handling in analysis: treat a flagged null as left-censored at the release's threshold (for 2025: 115.00 hourly, 239,200 annual). Dropping flagged rows biases upper-tail statistics downward; substituting the threshold gives a lower bound.

## Non-additivity summary

| Operation | Valid? | Why |
|---|---|---|
| Sum detailed occupations to a major group or to All Occupations | No | Totals include unreleased occupations ([footnote 1](https://download.bls.gov/pub/time.series/oe/oe.footnote)) |
| Sum rows across `occupation_level` or `industry_level` | No | Levels nest and overlap; see [identifiers_and_classifications.md](identifiers_and_classifications.md) |
| Sum metro and nonmetro rows to a state, or states to the nation | No | Independent rounding and suppression; multi-state metros; national estimates can be produced on different inputs than late state estimates ([Colorado notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)) |
| Average wages across rows weighting by `employment` | Approximate | Rounded weights, missing rows, and percentiles do not average |

## Withdrawn estimates

BLS can remove published values after release. The May 2024 wage estimates for mechanical engineers in the Columbus, GA-AL metro were removed on 2026-03-02 for reporting errors; the employment estimate was kept and the notice announces no replacement ([notice](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm)). Corrections are listed on the [BLS errata page](https://www.bls.gov/errata/) and in the [OEWS notices](https://www.bls.gov/oes/notices/). A withdrawal in the current release reaches the lake on the next fetch; a withdrawal in an earlier year does not (see the [sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md)).
