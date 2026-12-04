# QCEW clean tables data dictionary (`duckdata.data.bls.qcew.<geography>_<grain>`)

## Tables

One row per cell BLS publishes or suppresses; shape, row counts and queries are in [clean_tables.md](clean_tables.md).
Presence notes hold for every period built, 1990 Q1-2026 Q1 (2026-08-28 release).

| Table | Key | Columns |
|---|---|---|
| `national_quarterly` | `(year, quarter, ownership_code, industry_code)` | period, ownership and industry, 8 quarterly measures, lineage (21) |
| `state_quarterly` | `(year, quarter, area_code, ownership_code, industry_code)` | as national plus area with `state_fips` (25) |
| `county_quarterly` | same | as `state_quarterly` (25) |
| `msa_quarterly` | same | as national plus area with `metro_code` (25) |
| `microsa_quarterly` | `(year, quarter, area_code)` | period, area, measures, lineage (18) |
| `csa_quarterly` | `(year, quarter, area_code)` | as `microsa_quarterly` (18) |
| `national_annual` | `(year, ownership_code, industry_code)` | as quarterly without `quarter` and `date`, 7 annual measures (18) |
| `state_annual` | `(year, area_code, ownership_code, industry_code)` | (22) |
| `county_annual` | same | (22) |
| `msa_annual` | same | (22) |
| `microsa_annual` | `(year, area_code)` | (15) |
| `csa_annual` | `(year, area_code)` | (15) |

## Columns

"In" names the tables that have the column; "detailed" is national, state, county and msa.

| Field | Type | In | Presence | Semantics |
|---|---|---|---|---|
| `year` | smallint | all | Always (NOT NULL). | Calendar year (raw `year`). |
| `quarter` | tinyint | quarterly | Always; 1-4. | Calendar quarter (raw `qtr`). |
| `date` | date | quarterly | Always. | First day of the quarter (`2026-01-01` for 2026 Q1): the latest quarter is `max(date)`. |
| `preliminary` | boolean | all | Always. | True on every row of the latest year the quarterly single file holds, quarterly and annual; BLS revises those until the next year's Q1 release ([revisions](https://www.bls.gov/cew/revisions/)). Reset on all twelve tables by every build. |
| `area_code` | varchar | all but national | Always. MSA, MicroSA and CSA codes follow the delineation of the data year: a code is one area only within one [delineation](methodology_and_comparability.md#metro-delineations). | Raw `area_fips`, verbatim: `SS000` state, `SSCCC` county, `SS999` unknown county of the state, `C` + 4 CBSA digits (MSA, MicroSA; two MicroSAs end in a letter, `C257A`, `C368A`), `CS` + 3 digits (CSA). Not a FIPS code for the lettered forms. |
| `metro_code` | varchar | msa | Always. | The 5-digit CBSA code, `substr(area_code, 2) \|\| '0'` (`C1018` -> `10180`): OEWS's `metro_code`, `join using (metro_code)`. |
| `area_name` | varchar | all but national | Always. | `area_titles.area_title` without its type suffix: `Wyoming`, `Weston County, Wyoming`, `Abilene, TX`, `Unknown Or Undefined, Wyoming`. The code's current or last BLS title is used for every year, so for a metro code on an earlier delineation the name can be wrong (`C4154` `Salisbury, MD` covers Sussex County, DE in 2013-2023). Unique within a year of each table, not across years (`Peoria-Canton, IL` is `CS426` to 2023 and `CS427` from 2024). Key on `area_code`, and identify a metro by `(area_code, delineation)`, not by name. |
| `state_fips` | varchar | state, county | Always. | `left(area_code, 2)`; joins OEWS `state.state_fips`. |
| `in_us_total` | boolean | all but national | Always. | False for areas of Puerto Rico and the Virgin Islands (state FIPS `72`, `78`; CBSA and CSA titles listing `PR` or `VI`), which US000 excludes. `where in_us_total` makes a table add up to the national row. |
| `ownership_code` | varchar | detailed | Always; `0`, `1`, `2`, `3`, `5`. | Raw `own_code`. `0` exists only at `aggregation_level = 'total'`; the leaves `1`, `2`, `3`, `5` are disjoint. BLS's rollups `8` and `9` are not carried ([recipes](clean_tables.md#what-is-not-carried-and-how-to-recompute-it)). |
| `ownership` | varchar | detailed | Always; `all`, `federal`, `state`, `local`, `private`. | The label of `ownership_code`. Government is an ownership, not an industry. |
| `industry_code` | varchar | detailed | Always. NAICS vintage of the data year. | Raw `industry_code`, verbatim: `10` all industries, `101`/`102` domains, `1011`-`1029` supersectors, sectors (`31-33`, `44-45`, `48-49` hyphenated), 3- to 6-digit NAICS. `10` is at two levels (`total` and `ownership_total`): never filter on it alone. |
| `industry_name` | varchar | detailed | Always. | `industry_titles.industry_title` without its code prefix (`NAICS 31-33 Manufacturing` -> `Manufacturing`; `NAICS12 21111 ...` too). |
| `aggregation_level` | varchar | detailed | Always; `total`, `ownership_total`, `domain`, `supersector`, `sector`, `naics3`, `naics4`, `naics5`, `naics6`. | From `agglvl_code`. The only thing that nests in a table: fix it before summing. `total` is the area's all-ownership, all-industry row, never suppressed. |
| `agglvl_code` | varchar | detailed | Always. | BLS's aggregation level, verbatim (`10`-`18`, `40`-`48`, `50`-`58`, `70`-`78`). |
| `establishments` | bigint | quarterly | Nullable. Null on suppressed rows before 2004 only; from 2004 present on every row. | Raw `qtrly_estabs`: establishments (locations, not firms) in the quarter. Adds up through suppression. |
| `employment_month1` | bigint | quarterly | Nullable: null when BLS suppresses the cell (`N`). A 0 is a real 0. Never null in `csa_*` (NOT NULL: no CSA total suppressed in 1990-2026); in `microsa_*` only for Safford, AZ (`C4094`) in 2001-2003. | Raw `month1_emplvl`: covered jobs in the pay period including the 12th of the quarter's first month. |
| `employment_month2` | bigint | quarterly | Nullable, with `employment_month1`. | Raw `month2_emplvl`: the second month. |
| `employment_month3` | bigint | quarterly | Nullable, with `employment_month1`. | Raw `month3_emplvl`: the third month (March for Q1, the CES benchmark month). |
| `total_wages` | bigint | all | Nullable, with employment. | Raw `total_qtrly_wages` / `total_annual_wages`: whole U.S. dollars paid in the period. Nominal. |
| `ui_taxable_wages` | bigint | all | Nullable, with employment. 0 on every published federal row. | Raw `taxable_qtrly_wages` / `taxable_annual_wages`: wages subject to state UI tax; the wage base differs by state. |
| `ui_contributions` | bigint | all | Nullable, with employment. 0 on federal rows. | Raw `qtrly_contributions` / `annual_contributions`: employer UI contributions, whole dollars. |
| `avg_weekly_wage` | bigint | all | Nullable: suppressed, or published with no employment (quarterly: the three months sum to 0; annual: `avg_employment` and `avg_annual_pay` both 0), where BLS writes 0. | Raw `avg_wkly_wage` / `annual_avg_wkly_wage`, whole dollars as BLS rounds them. |
| `avg_establishments` | bigint | annual | Nullable: suppressed rows before 2004. Can be 0 (the mean rounds to 0). | Raw `annual_avg_estabs`: mean of the four quarterly counts. |
| `avg_employment` | bigint | annual | Nullable: suppressed. Can be 0 with jobs in some months. | Raw `annual_avg_emplvl`: the 12 monthly levels / 12. |
| `avg_annual_pay` | bigint | annual | Nullable, with `avg_weekly_wage`. Kept with `avg_employment` 0 where wages were paid. | Raw `avg_annual_pay`: `total_wages` / the unrounded average employment, per job. |
| `dd_effective_date` | date | all | Always. | Lineage of the raw row: first day of the period's scheduled release month ([rule](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md#lineage-columns)). |
| `dd_as_at_date` | timestamptz | all | Always. | Lineage: BLS `Last-Modified` of the row's yearly file, UTC. |
| `dd_sourced_at` | timestamptz | all | Always. | Lineage: UTC start of the `dd-scrape` run that downloaded the file; never the build's clock. |
