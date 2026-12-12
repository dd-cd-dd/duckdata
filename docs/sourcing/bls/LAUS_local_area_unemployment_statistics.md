# LAUS: Local Area Unemployment Statistics (BLS `la`) (not collected)

Found at <https://download.bls.gov/pub/time.series/la/>. Not in the lake yet.

Monthly labor force, employment, unemployment and unemployment rate by residence for 8,351 areas, states from 1976 and most others from 1990. Host, format and [access rules](README.md#access-rules-common-to-every-dataset) match [SAE](SAE_state_and_metro_area_employment_hours_and_earnings.md). Differences (2026-12-12):

- **Series ID**: `LA`, seasonal (1), area code (15), measure (2). The area code's first two letters give the area type: a county is `CN`, FIPS, eight zeros.
- **Files**: no all-data file. The 52 state and two `RegionDivision` files hold each row once (864 MB, 15.7 million rows); the other 17 repeat them. Inferred from `la.series` and file sizes, not row comparison.
- **Method**: regions, divisions, states, seven substate areas and their state balances are modeled; only these and Puerto Rico are seasonally adjusted here. Counties use the Handbook method; cities are disaggregated from them.
- **Revisions**: annual, normally five years back, ten in 2026. 2025 replaced every series from its start: NECTAs dropped, Connecticut planning regions back to 1990 ([QCEW](../../knowledge-base/bls/qcew/methodology_and_comparability.md): from 2024). Replace tables whole.
- **Footnotes**: `P` marks only the latest month; revisions carry none. October 2025 is `-` with `X`.

## Links

| Link | Why |
|---|---|
| [LAUS home](https://www.bls.gov/lau/) | Program entry point: releases, data, methods, notices |
| [`la/` directory](https://download.bls.gov/pub/time.series/la/) | Listing of all 83 files: 71 data files, 2.54 GB uncompressed |
| [`la.txt`](https://download.bls.gov/pub/time.series/la/la.txt) | Layout and fields; says `la.area.type`, the file is `la.area_type` |
| [`la.series`](https://download.bls.gov/pub/time.series/la/la.series) | 33,985 series, 4 MB: codes as columns, title, begin, end; 156 ended, kept |
| [`la.area`](https://download.bls.gov/pub/time.series/la/la.area) | 8,351 area codes with type and name, 440 KB |
| [`la.area_type`](https://download.bls.gov/pub/time.series/la/la.area_type) | 14 types `A` to `N`: `A` state, `B` metro, `F` county, `G`/`H` cities and towns |
| [`la.measure`](https://download.bls.gov/pub/time.series/la/la.measure) | `03` rate, `04` unemployed, `05` employed, `06` labor force; `07`-`09` states |
| [`la.period`](https://download.bls.gov/pub/time.series/la/la.period) | `M01`-`M12`; `M13` annual average, unadjusted series only |
| [`la.footnote`](https://download.bls.gov/pub/time.series/la/la.footnote) | 9 codes; `G` and `X` are new for the 2025 shutdown, so reread at each fetch |
| [`la.state_region_division`](https://download.bls.gov/pub/time.series/la/la.state_region_division) | `srd_code`: state FIPS, `72` Puerto Rico, `80` regions and divisions |
| [`la.data.14.Delaware`](https://download.bls.gov/pub/time.series/la/la.data.14.Delaware) | One of 52 state files, `7.Alabama` to `59.Wyoming`, 1 to 57 MB each |
| [`la.data.4.RegionDivisionU`](https://download.bls.gov/pub/time.series/la/la.data.4.RegionDivisionU) | Census regions and divisions, unadjusted, 1.9 MB; in no state file |
| [`la.data.5.RegionDivisionS`](https://download.bls.gov/pub/time.series/la/la.data.5.RegionDivisionS) | The same, seasonally adjusted, 1.7 MB |
| [`la.data.64.County`](https://download.bls.gov/pub/time.series/la/la.data.64.County) | Cut by area type: 339 MB (34 MB gzipped), about 6.2 million rows |
| [`la.data.65.City`](https://download.bls.gov/pub/time.series/la/la.data.65.City) | Cut by area type: cities and towns, 333 MB, about 6.0 million rows |
| [`la.data.60.Metro`](https://download.bls.gov/pub/time.series/la/la.data.60.Metro) | Cut by area type, 42 MB; `61` divisions, `62` micros, `63` combined areas |
| [`la.data.0.CurrentU25-29`](https://download.bls.gov/pub/time.series/la/la.data.0.CurrentU25-29) | One of 8 five-year cuts of all unadjusted series, 1990 on, 42 to 119 MB |
| [`la.data.1.CurrentS`](https://download.bls.gov/pub/time.series/la/la.data.1.CurrentS) | Cut: every seasonally adjusted series, 1976 on, 14 MB |
| [`la.data.2.AllStatesU`](https://download.bls.gov/pub/time.series/la/la.data.2.AllStatesU) | Cut: statewide unadjusted, 13 MB; `3.AllStatesS` is the adjusted one |
| [Tables and maps](https://www.bls.gov/lau/tables.htm) | Index of the county and metro table downloads |
| [`laucntycur14.zip`](https://www.bls.gov/web/metro/laucntycur14.zip) | All counties, latest 14 months, 2.6 MB: simpler if history is not needed |
| [`laucnty25.xlsx`](https://www.bls.gov/lau/laucnty25.xlsx) | County annual averages, one workbook per year, `laucnty90` to `laucnty25` |
| [Adjusted metro estimates](https://www.bls.gov/lau/metrossa.htm) | Method and notices for the seasonally adjusted metro tables |
| [`ssamatab1.txt`](https://www.bls.gov/web/metro/ssamatab1.txt) | Adjusted data for all metros from 1990, fixed width, 30 MB; not in `la` |
| [Estimation methodology](https://www.bls.gov/lau/laumthd.htm) | Which areas are modeled, Handbook-based or disaggregated |
| [Handbook of Methods](https://www.bls.gov/opub/hom/lau/home.htm) | Full methodology: models, benchmarking, annual processing |
| [Geographic concepts](https://www.bls.gov/lau/laugeo.htm) | Area definitions and the delineations in use |
| [State release schedule](https://www.bls.gov/schedule/news_release/laus.htm) | Dates of the State Employment and Unemployment release |
| [Metro release schedule](https://www.bls.gov/schedule/news_release/metro.htm) | Dates of the Metropolitan Area release, which stamped the files |
| [Annual revisions](https://www.bls.gov/lau/launews1.htm) | What the latest annual revision changed and from which month |
| [Changes in 2025](https://www.bls.gov/lau/geography-and-data-changes-in-2025.htm) | The redesign: 2020-based areas, New England, Connecticut, restarts |
| [Notices](https://www.bls.gov/lau/notices/) | Revision, geography and suspension notices by year |
| [Series ID format](https://www.bls.gov/help/hlpforma.htm#LA) | BLS's own breakdown of the `LA` series ID |
| [API series request](https://api.bls.gov/publicAPI/v2/timeseries/data/LAUCN010010000000003) | Returns the last 3 years of one series as JSON, no key needed |
| [BLS API notes](README.md#public-data-api-alternative-channel-not-used) | Limits: 33,985 series need 680 keyed queries per 20 years; spot checks only |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Monthly. State release about three weeks after the reference month (later for December and January); metro and county release 4 to 12 days after it |
| File stamps | Every data file, `la.series` and seven mapping files: 2026-12-02 15:00 GMT, the October metro release. Whether the state release also restamps them is unverified |
| Monthly revision | Previous month, in place |
| Annual revision | Modeled areas with January data (2026-04-08: January 2021 on); other areas later (2026-05-19: 2016 to 2025) |
| Geography | Redelineated each decade; the 2025 change replaced every series back to 1976 or 1990 |
| Vintages | None. Files are overwritten in place; BLS warns that series can be dropped or recoded |
