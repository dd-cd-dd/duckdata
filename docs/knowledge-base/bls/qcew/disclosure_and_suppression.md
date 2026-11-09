# QCEW disclosure codes and suppression

How withheld and non-existent cells appear in `qcew_qtrly_singlefile` and `qcew_annual_singlefile`, and what that does to sums. Counts marked "profiled" come from project profiling of the BLS files on 2026-11-07 and 2026-11-09; they were not recomputed from the lake. BLS statements were checked on 2026-11-09.

## The rule in one paragraph

QCEW never writes a blank or null measure. A cell that BLS withholds, or that does not exist for the period, is still a row, with every withheld measure written as `0` and a one-character flag saying why. In the lake the flag columns are the only nullable columns: NULL means "disclosed, the numbers are real". Any analysis that does not filter on the flags reads placeholders as zeros.

## The three flag columns

| Column | Governs | Values |
|---|---|---|
| `disclosure_code` | The level measures (`qtrly_estabs` ... `avg_wkly_wage`, or the annual equivalents) | NULL, `N`, `-` |
| `lq_disclosure_code` | All `lq_*` columns | NULL, `N` |
| `oty_disclosure_code` | All `oty_*` columns | NULL, `N` |

The BLS file writes disclosed as an empty string; the loader turns that into NULL and keeps `N` and `-` as text. The three flags are independent: a disclosed row can have `N` location quotients or over-the-year changes.

## `disclosure_code` values

| Value | Meaning | Measures on the row |
|---|---|---|
| NULL | Disclosed | Real values. A real `0` is possible (for example no employment in a month) |
| `N` | Not disclosed: withheld to protect the identity or data of employers | From 2004: `qtrly_estabs` / `annual_avg_estabs` is still published, all employment, wage and contribution measures are `0`. 2001-2003: every item including establishments is `0` ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) |
| `-` | The cell does not exist for that quarter and year; in 1990-2000 files it can also stand for a suppressed cell ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | All measures `0`, including establishments (profiled) |

Usage patterns:

```sql
-- disclosed values only
where disclosure_code is null
-- establishment counts, which survive suppression from 2004
where disclosure_code is distinct from '-'
```

## How much is flagged

| File | Rows | NULL | `N` | `-` |
|---|---:|---:|---:|---:|
| 2026 quarterly (Q1 only) | 3,050,251 | 1,316,301 | 1,733,950 (57%) | 0 |
| 2025 quarterly | 14,639,988 | 5,579,903 | 7,743,705 (53%) | 1,316,380 (9%) |
| 2025 annual | 3,089,813 | not recorded | not recorded | 0 |
| 1990 annual | 930,835 | 930,835 | 0 | 0 |

All profiled. Other years were not profiled (unverified). BLS states that "approximately 60 percent of the most detailed level data are suppressed for confidentiality reasons" ([Q&A 6](https://www.bls.gov/cew/questions-and-answers.htm)); suppression is concentrated at county by six-digit NAICS (`agglvl_code` 78) and thins out toward state and national totals.

In the 2026 Q1 file every `N` row has a nonzero establishment count and zero employment (profiled).

## Where `-` rows come from

- **Constant row set per year.** The 2025 quarterly file has exactly 3,659,997 rows in each of its four quarters: a key that exists in any quarter is written for all four, and the quarters in which it does not exist are `-` rows. A cell that appears mid-year (new establishment, reclassification) or disappears therefore has `-` quarters. The 2026 file, with one quarter, has none. Whether older files follow the same rule was not profiled (unverified).
- **MSA industry detail from 2025 Q3.** Every row at `agglvl_code` 41-48 is `-` for 2025 Q3 and Q4. In Q1 there were none at these levels and in Q2 only a few (560 at level 47, 908 at level 48). See [comparability_over_time.md](comparability_over_time.md#geography).
- **Other levels.** `-` also occurs at state (5x) and county (7x) detail and on a few national rows (15-18) in 2025 (profiled).

The annual file for 2025 has no `-` rows: a cell that existed in any quarter has an annual value.

## Differences by era

| Data years | What BLS documents ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)) | Observed |
|---|---|---|
| 2004 on | `N` in the disclosure field; establishment count kept, other items zero-filled. LQ or OTY set to 0 with its own `N` when any component is unavailable | Confirmed on 2025 and 2026 files. `-` also occurs in quarterly files (above) |
| 2001-2003 | `N` cells have all items zero-filled; `-` marks a cell that does not exist for that quarter | 166 `-` in the first 14,256 rows of the 2001 quarterly file (profiled sample) |
| 1990-2000 | "Most suppressed cells were not included in these files"; `-` marks a cell that does not exist or was suppressed | 1990 annual has no `N` and no `-`; 1,109 `-` in the first 13,476 rows of the 1990 quarterly file (profiled sample) |

Consequences for 1990-2000: the absence of a row does not mean the cell had no activity, row counts are far lower than later years (about 0.9 million annual rows in 1990 versus about 3.1 million in 2025), and the share of flagged rows says nothing about how much was withheld. The reason for the further growth in file size between 2001 and 2002 is unverified.

## LQ and OTY flags

- `lq_disclosure_code` / `oty_disclosure_code` are `N`, with all governed values `0`, whenever any input is unavailable: the row itself is suppressed, the U.S. reference cell or the year-earlier cell is suppressed or missing, or a denominator is zero ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm); the zero-base case is from project observation).
- 2025 quarterly: `lq_disclosure_code` is `N` on 9,104,032 rows and `oty_disclosure_code` on 9,447,086 rows, both more than the 9,060,085 rows with a non-NULL `disclosure_code` (profiled).
- 1990 annual: `lq_*` values are populated on 930,783 of 930,835 rows; `oty_disclosure_code` is `N` on 916,446 rows, presumably because the only NAICS-basis data before 1990 are all-industry totals, leaving no year-earlier value for industry cells (inference, unverified). The BLS Q&A says the 1990 files carry no LQs or OTYs at all, which overstates it (profiled). It says the same of the 2001 files (the first NAICS-coded year of record); those were not profiled (unverified).
- `oty_*` is `N` in the first year of any new code: a new county or MSA code, a new NAICS code after a revision.

## Why BLS suppresses

- BLS withholds any cell that could reveal an individual employer's data, following federal statistical disclosure-limitation practice (Statistical Policy Working Paper 22); the specific rules are not published, so that suppression cannot be reverse-engineered ([overview](https://www.bls.gov/cew/overview.htm), [calculation](https://www.bls.gov/opub/hom/cew/calculation.htm)).
- Suppression includes secondary (complementary) suppression: cells that are safe on their own are withheld so that a primary-suppressed sibling cannot be obtained by subtraction from the parent ("suppressions may also be necessary for otherwise disclosable data that may be used to derive sensitive information from another industry or area"; historically BLS favoured counties over MSAs when choosing which to withhold, [Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)). Do not attempt to recover an `N` cell by subtracting disclosed siblings from the parent: several siblings are usually `N` together.
- From 2004 the establishment count of a suppressed cell is published, which BLS attributes to an approval given in a Federal Register notice ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)); for 2001-2003 it is zero-filled with the other items.

## Government data since 2022

Beginning with the release of 2022-12-06, state and local government data are no longer withheld where the state has designated them public, effective with 2022 Q1 data. About 4.2 million jobs (June 2022) became visible in detail cells; totals did not change. The designation differs by state (25 states plus Puerto Rico and the Virgin Islands fully disclosable, a few public at only one level of government) and may change ([improved usability of state and local government data](https://www.bls.gov/cew/additional-resources/improved-usability-of-state-and-local-government-data.htm), [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm)). A jump in disclosed `own_code` 2 and 3 cells between 2021 and 2022 is a disclosure change, not growth.

## Effect on aggregation

- "The totals published by QCEW include all industries, whether disclosed or suppressed", and "published totals of higher-level aggregations, when disclosed, include the suppressed lower-level data" ([Q&A 9, 13](https://www.bls.gov/cew/questions-and-answers.htm)). The sum of disclosed children is therefore at most the published parent, and usually less.
- Take totals from the row at the level wanted (`agglvl_code`), never by summing lower levels.
- Building an area that BLS does not publish (for example an MSA industry total after 2025 Q2 from county rows) only works if every component county row is disclosed: "if any county in an area is non-disclosed the area total cannot be computed" ([aggregation fact sheet](https://www.bls.gov/cew/publications/factsheets/aggregating-msa-microsa-and-csa-data-from-county-data.htm)).
- Averages and shares computed over rows must exclude flagged rows; a `0` wage on an `N` row otherwise drags them down.
- Suppression can change between preliminary and revised vintages of the same quarter, and between the quarterly and annual tables for the same cell (expected from the method; not measured, unverified).

## References

| Document | What it covers |
|---|---|
| [QCEW questions and answers](https://www.bls.gov/cew/questions-and-answers.htm) | Q6 share suppressed, Q9 totals versus sums, Q13 `N`, `-` and zero-fill rules by era |
| [QCEW overview](https://www.bls.gov/cew/overview.htm) | Confidentiality statement |
| [Handbook of Methods: calculation](https://www.bls.gov/opub/hom/cew/calculation.htm) | Disclosure limitation in the production process |
| [Improved usability of state and local government data](https://www.bls.gov/cew/additional-resources/improved-usability-of-state-and-local-government-data.htm) | State designations of government data as public, from 2022 Q1 |
| [Aggregating MSA, MicroSA and CSA data from county data](https://www.bls.gov/cew/publications/factsheets/aggregating-msa-microsa-and-csa-data-from-county-data.htm) | Building areas from counties and the disclosure caveat |
| [Quarterly layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm) | Disclosure fields in the file layout |
