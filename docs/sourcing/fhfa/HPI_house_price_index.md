# FHFA House Price Index (not collected)

Found through the [HPI datasets page](https://www.fhfa.gov/data/hpi/datasets). Not in the lake yet. FRED already carries the all-transactions index for the US, divisions, states, metros and most counties, and the purchase-only index for the US and divisions: [housing and construction](../fred/datasets/housing_and_construction.md).

This page covers what FRED lacks: annual tract, ZIP and CBSA indexes, 402 more counties, and the quarterly expanded-data, state and metro purchase-only, distress-free, non-metro, Puerto Rico and manufactured-home indexes, which share one master CSV.

Anonymous HTTPS: curl's default User-Agent gets 200. Nearly all downloads lack `Last-Modified` and `ETag`: detect change by hash. Each release re-estimates the history ([FAQ 13](https://www.fhfa.gov/faqs/hpi)): replace files whole.

Annual files: `HPI` is 100 in the area's first year, with 1990 and 2000 rebasings beside it. Missing values are empty cells, though the file notes promise a period. Workbooks have five title rows above the header. The quarterly ZIP3 workbook stores codes as numbers: pad to three digits.

Tracts use 2020 boundaries: 63,202 of 63,930 codes are in the Census 2020 gazetteer, and the other 728 are Connecticut tracts under planning-region counties. They match HMDA 2024-2025 entirely, 2022-2023 outside Connecticut, and 2018-2021 (2010 tracts) not at all.

Measured 2026-12-12.

| Link | Why |
|---|---|
| [HPI datasets](https://www.fhfa.gov/data/hpi/datasets) | Index of every HPI file |
| [Release dates](https://www.fhfa.gov/data/hpi#ReleaseDates) | Calendar of monthly and quarterly releases |
| [HPI FAQ](https://www.fhfa.gov/faqs/hpi) | Index families, data sources, revisions (FAQ 13) |
| [Local HPI FAQ](https://www.fhfa.gov/sites/default/files/2026-03/faqs_local_hpis-2025.pdf) | Annual files: start rule, missing values, current-geography assignment |
| [Technical description](https://www.fhfa.gov/research/papers/house-price-indexes-hpi-technical-description) | Repeat-sales method: landing page |
| [Technical description PDF](https://www.fhfa.gov/document/d/hpi/hpi-technical-description) | The paper itself |
| [Working Paper 16-01](https://www.fhfa.gov/research/papers/wp1601) | Method of the annual local indexes |
| [`hpi_specifications.xlsx`](https://www.fhfa.gov/document/d/hpi/hpi_specifications.xlsx) | Column layout of every file; annual rows still say "through 2017" |
| [`hpi_dictionary.xlsx`](https://www.fhfa.gov/document/d/hpi/hpi_dictionary.xlsx) | Master fields; stale: omits `rstderr` and `note`, says 90,000 rows |
| [`robots.txt`](https://www.fhfa.gov/robots.txt) | Does not disallow `/hpi/download/` |
| [`hpi_master.csv`](https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv) | 17 MB, 187,213 rows, 12 columns, CRLF: every "in master" file below, long |
| [`hpi_master.json`](https://www.fhfa.gov/hpi/download/monthly/hpi_master.json) | Same 187,213 rows, 61 MB; `.xml` (43 MB) and `.sql` (21 MB) beside it |
| [`hpi_at_tract.csv`](https://www.fhfa.gov/hpi/download/annual/hpi_at_tract.csv) | Annual, 90 MB, 2,179,042 rows, 63,930 tracts, 1975-2025, header on line 1 |
| [`hpi_at_zip5.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_zip5.xlsx) | Annual, 40 MB, 689,533 rows, 19,024 ZIP codes as text |
| [`hpi_at_zip3.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_zip3.xlsx) | Annual, 42,050 rows, 879 three-digit ZIPs as text |
| [`hpi_at_county.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_county.xlsx) | Annual, 106,252 rows, 2,795 counties (FRED: 2,402, 2000 base only) |
| [`hpi_at_cbsa.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_cbsa.xlsx) | Annual, 43,766 rows: 922 CBSAs and 44 state "non CBSA areas" (2-digit code) |
| [`hpi_at_state.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_state.xlsx) | Annual, 2,601 rows, 51 states; a quarterly file has the same name |
| [`hpi_at_national.xlsx`](https://www.fhfa.gov/hpi/download/annual/hpi_at_national.xlsx) | Annual US index, 51 rows |
| [`hpi_at_3zip.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_3zip.xlsx) | Quarterly from 1995, 112,014 rows; `Index Type` flags metro or state fill-ins |
| [`hpi_exp_metro.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_exp_metro.txt) | Expanded-data, 410 metros, tab-delimited; in master; `note` can be a lone tab |
| [`hpi_exp_state.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_exp_state.txt) | Expanded-data, 51 states, from 1991; in master |
| [`hpi_exp_us_and_census.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_exp_us_and_census.txt) | Expanded-data, US and 9 divisions; in master |
| [`hpi_exp_us_nsa.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_exp_us_nsa.xlsx) | Expanded-data US from 1975 Q1; not in master, which starts at 1991 |
| [`hpi_po_state.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_state.txt) | Purchase-only, 51 states, 1991 Q1=100; in master |
| [`hpi_po_metro.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_metro.txt) | Purchase-only, 100 largest metros; in master |
| [`hpi_po_distressfree.txt`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_distressfree.txt) | Distress-free purchase-only, 14 metros; in master |
| [`hpi_at_nonmetro.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_nonmetro.xlsx) | Non-metro areas of 47 states, from 1995; in master |
| [`hpi_at_pr.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_pr.xlsx) | Puerto Rico all-transactions, from 1995; in master |
| [`hpi_po_pr.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_pr.xlsx) | Puerto Rico purchase-only, from 1995; in master |
| [`hpi_at_mh.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_mh.xlsx) | Manufactured homes all-transactions, US only, from 2000; in master |
| [`hpi_po_mh.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_mh.xlsx) | Manufactured homes purchase-only, US only, from 2000; in master |
| [`hpi_at_multid_metro.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_multid_metro.xlsx) | Whole-MSA index for 13 MSAs split into divisions; not in master, 11 not in FRED |
| [`hpi_po_multid_metro.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_po_multid_metro.xlsx) | The same 13 MSAs, purchase-only; not in master |
| [`hpi_exp_multid_metro.xlsx`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_exp_multid_metro.xlsx) | The same 13 MSAs, expanded-data; not in master |
| [`hpi_at_metro.csv`](https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_metro.csv) | 410 metros, 24 with 2023 codes not in FRED; no header, `-` is missing; in master |
| [`hpi-state/json`](https://www.fhfa.gov/hpi-state/json) | Ranking table only (also `hpi-city`, `hpi-regional`); no data API was found |
| [Census 2020 tract gazetteer](https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_tracts_national.zip) | Tract list behind the vintage check |

| Files | Updated | Revised |
|---|---|---|
| Master and quarterly files | Last Tuesday of each month (2027 calendar), about two months after the data month; quarterly indexes in February, May, August and November | Yes: whole history, every release |
| Annual files | Yearly (unverified): workbooks say "Last updated: March 31, 2026" and end at 2025 | Yes, per the file notes; depth unverified |
