# OEWS clean tables data dictionary (`lake.bls.data.oews_national`, `lake.bls.data.oews_geo`)

## `lake.bls.data.oews_national`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per (`year`, `industry_code`, `occupation_code`) that has at least one observation of areatype `N`; 134,477 rows for May 2025, out of 444 x 1,104 possible cells. | Built by `dd-clean bls build`: a pivot of `lake.bls.raw.oe_data_1_alldata` (series_id char 4 = `N`), one column per [OEWS datatype](https://download.bls.gov/pub/time.series/oe/oe.datatype) 01-15, with names left-joined from `oe_industry`, `oe_sector`, `oe_occupation`. Key is unique (checked at write; DuckLake has no UNIQUE). |
| `year` | smallint | Always (NOT NULL). Years accumulate: each build deletes and re-inserts only the years present in raw, and raw holds only the current BLS release, so earlier years survive later builds. | OEWS reference year; estimates refer to May of this year (raw `year`, period `A01`). Each year is a 3-year pooled cross-section; BLS [does not encourage time-series use](https://www.bls.gov/oes/oes_ques.htm#qf1). |
| `industry_code` | varchar | Always. | BLS OEWS industry code, verbatim from series_id chars 12-17: `000000` cross-industry, `000001` private, `999001` all government, sectors like `31--34`, NAICS-based `113300`, `221111`; government is OEWS-specific `999xxx`, and codes `611/622` ending 2/3/5 are state/local/private ownership splits. Not plain NAICS; map explicitly before joining to QCEW/CES. |
| `industry_name` | varchar | Always. | `oe_industry.industry_name` for the code, as of the build's raw vintage. |
| `industry_level` | tinyint | Always; values 0-5. | `oe_industry.display_level`: 0 cross-industry; 1 ownership (private, all government; sums to total); 2 the 20 sectors plus `999101/201/301` (Federal/State/Local, overlapping sectors); 3 3-digit NAICS plus `999000` (sums to total within rounding); 4 and 5 partial 4-digit and 5/6-digit detail with overlapping ownership splits. Filter to one level before summing employment. |
| `sector_code` | varchar | Always; 21 values. | Parent sector of the industry (`00--01` cross-industry, `11--12` ... `81--82`, `99-100` government excl. state/local schools, hospitals and USPS), from `oe_series.sector_code` (areatype `N`, 1:1 with `industry_code`). The only roll-up path from detail to sector. |
| `sector_name` | varchar | Always. | `oe_sector.sector_name`, e.g. "Sector 99 - Federal, State, and Local Government, excl. State & Local Schools & Hospitals & USPS". |
| `occupation_code` | varchar | Always. | 6-char SOC 2018 code without the hyphen (series_id chars 18-23); `000000` All Occupations; some codes are OEWS aggregates (e.g. `131020`, `132020`). Re-insert the hyphen (`13-1020`) to join SOC/O*NET files. |
| `occupation_name` | varchar | Always. | `oe_occupation.occupation_name`. |
| `occupation_level` | tinyint | Always; values 0-3. | `oe_occupation.display_level`: 0 All Occupations plus 22 major groups; 1 88 minor groups (partial; 11 carry their single broad group's code, e.g. `195010`); 2 163 multi-detail broad groups (partial); 3 830 detailed occupations, the only complete partition. BLS display levels, not the xlsx `O_GROUP`. |
| `employment` | bigint | Nullable. Null when BLS released no employment estimate (obs footnote 8; 8,409 rows in May 2025). | Datatype 01: wage-and-salary jobs (not persons), rounded to 10, excluding the self-employed; totals include occupations not shown separately, so detailed rows do not sum to them ([oe.footnote](https://download.bls.gov/pub/time.series/oe/oe.footnote) 1). Raw Float64 cast to integer. |
| `employment_rse_pct` | double | Nullable; null together with `employment`. | Datatype 02: percent relative standard error of `employment` (model error only, 1 decimal; [methods](https://www.bls.gov/oes/methods_25.pdf)). A 90% interval is about +/-1.6 x RSE. |
| `hourly_mean_wage` | double | Nullable. Null when wages not released (fn 8), for annual-only occupations (fn 4, e.g. teachers, pilots), or top-coded (fn 5, see `hourly_wages_top_coded`). | Datatype 03: employment-weighted mean straight-time gross pay, USD/hour, 2 decimals; excludes overtime, shift differentials, nonproduction bonuses and benefits ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). |
| `hourly_p10_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Datatype 06: 10th percentile hourly wage, USD. |
| `hourly_p25_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Datatype 07: 25th percentile hourly wage, USD. |
| `hourly_median_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Datatype 08: median hourly wage, USD. Usually the headline wage. |
| `hourly_p75_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Datatype 09: 75th percentile hourly wage, USD. |
| `hourly_p90_wage` | double | Nullable; same causes, top-coding most often here. | Datatype 10: 90th percentile hourly wage, USD. |
| `annual_mean_wage` | double | Nullable. Null when wages not released (fn 8), for hourly-only occupations (fn 4, e.g. actors, musicians), or top-coded (fn 5, see `annual_wages_top_coded`). | Datatype 04: USD/year. BLS hourly x 2,080 where an hourly wage exists, else the reported annual wage ([oe.footnote](https://download.bls.gov/pub/time.series/oe/oe.footnote) 2). Observed as multiples of $10 in May 2025 and up to about $15 off published hourly x 2,080 (computed from unrounded hourly); oe.txt's "nearest dollar" wording is not what the data show (unverified with BLS). |
| `annual_p10_wage` | double | Nullable; same causes as `annual_mean_wage`. | Datatype 11: 10th percentile annual wage, USD (same 2,080-hour rule). |
| `annual_p25_wage` | double | Nullable; same causes as `annual_mean_wage`. | Datatype 12: 25th percentile annual wage, USD. |
| `annual_median_wage` | double | Nullable; same causes as `annual_mean_wage`. | Datatype 13: median annual wage, USD. |
| `annual_p75_wage` | double | Nullable; same causes as `annual_mean_wage`. | Datatype 14: 75th percentile annual wage, USD. |
| `annual_p90_wage` | double | Nullable; same causes, top-coding most often here. | Datatype 15: 90th percentile annual wage, USD. |
| `mean_wage_rse_pct` | double | Nullable; null when wages not released (fn 8). Still present when the whole wage distribution is top-coded. | Datatype 05: percent relative standard error of the mean wage (model error, 1 decimal). No RSE is published for percentiles. |
| `hourly_wages_top_coded` | boolean | Always (NOT NULL); false when no hourly cell has obs footnote 5. | True if any hourly cell (datatypes 03, 06-10) of the row carries obs footnote 5; exactly those hourly cells are null. BLS words fn 5 as ">= $115.00 per hour or $239,200 per year" (2025): a lower bound, not a cap, since unflagged published wages reach $467.53/h. From May 2025 BLS publishes many formerly top-coded percentiles ([FAQ](https://www.bls.gov/oes/oes_ques.htm)), so true is rare. |
| `annual_wages_top_coded` | boolean | Always (NOT NULL); false when no annual cell has obs footnote 5. | Same for annual cells (datatypes 04, 11-15). Separate from the hourly flag because annual-only occupations can be top-coded in annual cells only. |
| `dd_extracted_at` | timestamptz | Always. | Lineage: UTC start of the `dd-scrape bls fetch` run that landed `oe.data.1.AllData` (max over the row's observations). Not of analytic interest. |
| `dd_src_modified_at` | timestamptz | Always. | Lineage: BLS HTTP Last-Modified of `oe.data.1.AllData` in UTC (max over the row's observations); identifies the release vintage, e.g. 2026-05-15 14:00 for May 2025. |

## `lake.bls.data.oews_geo`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per (`year`, `geo_area`, `occupation_code`) with at least one cross-industry (`000000`) observation; 236,799 rows for May 2025: national 1,104; state 37,408 (54 areas); metro 150,023 (393); nonmetro 48,264 (135). | Pivot of `lake.bls.raw.oe_data_1_alldata` filtered to series_id industry `000000`, datatypes 01-17, names from `oe_area` and `oe_occupation`. No industry columns: BLS publishes no industry detail below the nation. The `national` rows equal `oews_national` rows with `industry_code = '000000'`; the tables join on (`year`, `occupation_code`). |
| `year` | smallint | Always; accumulates per build as in `oews_national`. | OEWS reference year (May). Area delineations change across years (OMB Bulletin 23-01 from May 2024 per the [Handbook](https://www.bls.gov/opub/hom/oews/history.htm)), so the same `geo_area` may cover different counties in different years. |
| `geo_type` | varchar | Always; one of `national`, `state`, `metro`, `nonmetro`. | Derived: areatype `N` -> national, `S` -> state, `M` with `geo_area` starting `00` -> metro (MSA), other `M` -> nonmetro (OEWS-defined group of a state's non-metro counties, not a CBSA). Name-based detection is wrong for `3900002`. No county level exists. |
| `geo_area` | varchar | Always; 583 distinct values in May 2025. | BLS 7-char `area_code` from series_id chars 5-11: `0000000` nation; state FIPS + `00000` (`0600000`; includes DC, Guam `66`, Puerto Rico `72`, Virgin Islands `78`); `00` + 5-digit CBSA for metros (`0010180`); state FIPS + 5-digit number for nonmetros (`0100001`). CBSA = `substr(geo_area, 3)` for metros; state FIPS = `substr(geo_area, 1, 2)` for states and nonmetros only (`00` for every metro). |
| `geo_name` | varchar | Always. | `oe_area.area_name`, e.g. `California`, `Abilene, TX`. A metro's states are the postal codes after the last `, ` split on `-` (`New York-Newark-Jersey City, NY-NJ`; 43 of 393 metros span states). Do not use raw `oe_area.state_code` (primary state only) to roll metros up to states. |
| `occupation_code` | varchar | Always. | As in `oews_national`: hyphenless 6-char SOC 2018 or OEWS aggregate; `000000` All Occupations. Fewer occupations are published per area (852 state, 847 M-area codes vs 1,104 national). |
| `occupation_name` | varchar | Always. | `oe_occupation.occupation_name`. |
| `occupation_level` | tinyint | Always; 0-3. | As in `oews_national` (BLS display level; level 3 is the only complete partition). |
| `employment` | bigint | Nullable; null when not released (fn 8; 5,010 rows in May 2025). | Datatype 01: jobs rounded to 10, excluding self-employed; area totals include occupations not shown separately. |
| `employment_rse_pct` | double | Nullable; null with `employment`. | Datatype 02: percent relative standard error of `employment`. |
| `employment_per_1000_jobs` | double | Nullable; always null on `national` rows (not produced), and null when employment is not released. | Datatype 16: the occupation's jobs per 1,000 jobs in the area ([About the data](https://www.bls.gov/oes/current/oes_abo.htm)). Present for state, metro and nonmetro rows. |
| `location_quotient` | double | Nullable; always null on `national` rows, and null when employment is not released. | Datatype 17: (area occupation share of employment) / (U.S. occupation share); above 1 means more concentrated than nationally ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). |
| `hourly_mean_wage` | double | Nullable; null for fn 8, annual-only occupations (fn 4), or fn 5 top-coding. | Datatype 03: mean hourly wage, USD, as in `oews_national`. |
| `hourly_p10_wage` | double | Nullable; as `hourly_mean_wage`. | Datatype 06: 10th percentile hourly wage, USD. |
| `hourly_p25_wage` | double | Nullable; as `hourly_mean_wage`. | Datatype 07: 25th percentile hourly wage, USD. |
| `hourly_median_wage` | double | Nullable; as `hourly_mean_wage`. | Datatype 08: median hourly wage, USD. |
| `hourly_p75_wage` | double | Nullable; as `hourly_mean_wage`. | Datatype 09: 75th percentile hourly wage, USD. |
| `hourly_p90_wage` | double | Nullable; as `hourly_mean_wage`. | Datatype 10: 90th percentile hourly wage, USD. |
| `annual_mean_wage` | double | Nullable; null for fn 8, hourly-only occupations (fn 4), or fn 5 top-coding. | Datatype 04: mean annual wage, USD; hourly x 2,080 rounded where hourly exists, else reported, as in `oews_national`. |
| `annual_p10_wage` | double | Nullable; as `annual_mean_wage`. | Datatype 11: 10th percentile annual wage, USD. |
| `annual_p25_wage` | double | Nullable; as `annual_mean_wage`. | Datatype 12: 25th percentile annual wage, USD. |
| `annual_median_wage` | double | Nullable; as `annual_mean_wage`. | Datatype 13: median annual wage, USD. |
| `annual_p75_wage` | double | Nullable; as `annual_mean_wage`. | Datatype 14: 75th percentile annual wage, USD. |
| `annual_p90_wage` | double | Nullable; as `annual_mean_wage`. | Datatype 15: 90th percentile annual wage, USD. |
| `mean_wage_rse_pct` | double | Nullable; null when wages not released (fn 8). | Datatype 05: percent relative standard error of the mean wage. |
| `hourly_wages_top_coded` | boolean | Always (NOT NULL). | True if any hourly cell (03, 06-10) carries obs footnote 5; those cells are null. Same meaning as in `oews_national`. |
| `annual_wages_top_coded` | boolean | Always (NOT NULL). | True if any annual cell (04, 11-15) carries obs footnote 5; those cells are null. |
| `dd_extracted_at` | timestamptz | Always. | Lineage: UTC start of the `dd-scrape` run that landed the observations. |
| `dd_src_modified_at` | timestamptz | Always. | Lineage: BLS Last-Modified of `oe.data.1.AllData`, UTC. |
