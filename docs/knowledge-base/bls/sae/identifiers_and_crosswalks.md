# SAE identifiers and crosswalks

The code systems behind `series_id` (state, area, industry, data type), which series exist for which geography,
and how SAE differs from the other datasets in the lake. Join keys and match counts for the clean tables are in
[clean_tables.md](clean_tables.md#using-the-tables); field definitions in the [raw](sae_data_dictionary.md) and
[clean](sae_clean_data_dictionary.md) data dictionaries; the vintage of the counts in the [README](README.md).

## Series ID

20 characters, fixed positions ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm),
[`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt)):

| Position | Length | Component | Column in `duckdata.raw.bls.sae.series` | Example `SMU19197802023800001` |
|---|---:|---|---|---|
| 1-2 | 2 | Survey prefix | | `SM` |
| 3 | 1 | Seasonal adjustment | `seasonal` | `U` |
| 4-5 | 2 | State | `state_code` | `19` (Iowa) |
| 6-10 | 5 | Area | `area_code` | `19780` (Des Moines-West Des Moines, IA) |
| 11-18 | 8 | Supersector + industry | `industry_code` | `20238000` (specialty trade contractors) |
| 19-20 | 2 | Data type | `data_type_code` | `01` (all employees) |

- `'SM' || seasonal || state_code || area_code || industry_code || data_type_code` equals `series_id` on all 22,927
  series (2026-10-20 upload), and `supersector_code` always equals the first two characters of `industry_code`: neither carries
  anything beyond the other columns. `duckdata.raw.bls.sae.series` and `data_1_alldata` hold the same 22,927 ids.
- Every code of the label tables is used by a series and every series' code resolves, so inner joins lose nothing.
- All components are zero-padded strings; casting one to an integer destroys it.
- The id carries no vintage: the same id returns other values in another upload
  ([methodology](methodology_and_comparability.md#revisions)).

## States

`duckdata.raw.bls.sae.state` has 55 rows: the 50 states and DC (FIPS), `72` Puerto Rico, `78` Virgin Islands, and two
pseudo-states that carry only the 8 diffusion-index series: `00` All States (filed under area `00000`, so a filter
`area_code = '00000'` also returns its 4 series) and `99` All Metropolitan Statistical Areas (area `99999`). There is
no U.S. total and BLS compiles no sum-of-states series.

## Areas

`duckdata.raw.bls.sae.area` has 433 codes, and the last digit gives the kind exactly:

| Kind | Last digit | Count | Clean table |
|---|---|---:|---|
| `00000` Statewide | `0` | 1 | `state_*` |
| Metropolitan statistical areas: 387 U.S. (the metro release's set) + 6 Puerto Rico | `0` | 393 | `metro_*` |
| Metropolitan divisions (names contain `Metropolitan Division`) | `4` | 37 | `metro_division_*` |
| `93561` New York City | `1` | 1 | `new_york_city_*` |
| `99999` All MSAs | `9` | 1 | (diffusion only) |

- **CBSA, not FIPS.** The codes are OMB CBSA and division codes on the July 2023 delineations
  ([OMB Bulletin 23-01](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)),
  for all history: BLS rebuilt the series of changed areas when it adopted them with January 2025 data
  ([methodology](methodology_and_comparability.md#classification-and-delineation-vintages)). No NECTA codes remain;
  there is no area-vintage column. County composition: the
  [Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html).
- **New York City** is the one nonstandard area BLS publishes
  ([MSA definitions](https://www.bls.gov/sae/additional-resources/metropolitan-statistical-area-definitions.htm),
  which do not list its counties). The New York State Department of Labor defines the New York City labour market
  area as the five boroughs (Bronx, Kings, New York, Queens, Richmond;
  [NYS DOL](https://dol.ny.gov/new-york-state-geography)). It lies strictly inside division `35614`, inside MSA
  `35620`, in all 441 monthly total nonfarm values since 1990 (2026-09, 2026-10-20 upload: 4,801,900 < 6,390,300 < 10,019,900).
- **A state code is a filing key, not containment.** Each area appears under exactly one `state_code`; 47 of the 431
  metro areas are multi-state (Washington `47900` is under `11`), and a division is often filed under another state
  than its MSA. The clean tables carry no state on a metro: its states are the postal codes after the last `, ` of
  its name.
- **No roll-up to states.** The MSAs filed under a state can exceed its statewide total (DC 4.58x in 2026-09), and
  nonmetropolitan territory has no series, so "statewide minus metros" is not computable. No micropolitan or county
  series exist.

### Metropolitan divisions and their MSA

No BLS file links a division to its MSA. This map is OMB's (Bulletin 23-01), checked against the data: the
divisions' unadjusted employment sums to the MSA's in all 212,703 monthly (MSA, industry, month) cells where every
division of the MSA is published, with 0 differences.

| `metro_code` | MSA | `division_code`s |
|---|---|---|
| `12060` | Atlanta-Sandy Springs-Roswell, GA | `12054`, `31924` |
| `14460` | Boston-Cambridge-Newton, MA-NH | `14454`, `15764`, `40484` |
| `16980` | Chicago-Naperville-Elgin, IL-IN | `16984`, `20994`, `29404`, `29414` |
| `19100` | Dallas-Fort Worth-Arlington, TX | `19124`, `23104` |
| `19820` | Detroit-Warren-Dearborn, MI | `19804`, `47664` |
| `31080` | Los Angeles-Long Beach-Anaheim, CA | `11244`, `31084` |
| `33100` | Miami-Fort Lauderdale-West Palm Beach, FL | `22744`, `33124`, `48424` |
| `35620` | New York-Newark-Jersey City, NY-NJ | `29484`, `35004`, `35084`, `35614` |
| `37980` | Philadelphia-Camden-Wilmington, PA-NJ-DE-MD | `15804`, `33874`, `37964`, `48864` |
| `41860` | San Francisco-Oakland-Fremont, CA | `36084`, `41884`, `42034` |
| `42660` | Seattle-Tacoma-Bellevue, WA | `21794`, `42644`, `45104` |
| `45300` | Tampa-St. Petersburg-Clearwater, FL | `41304`, `45294` |
| `47900` | Washington-Arlington-Alexandria, DC-VA-MD-WV | `11694`, `23224`, `47764` |

Seasonally adjusted divisions do not add (BLS adjusts MSA and division total nonfarm directly), nor do annual
averages: [clean_tables.md](clean_tables.md#using-the-tables). Tacoma-Lakewood `45104` begins in 1950, its MSA
in 1990.

## Industries

`industry_code` = 2-digit CES supersector + a 6-digit NAICS-2022-based code, right-padded with zeros
([code structure](https://www.bls.gov/sae/additional-resources/state-and-area-ces-series-code-structure-under-naics.htm)):
`20236000` is NAICS 236, `42445000` NAICS 445. `duckdata.raw.bls.sae.industry` has 310 codes and only a code and a name:
no level, parent or NAICS column. The clean tables' `industry_level` and `supersector_code` supply them
([clean_tables.md](clean_tables.md#decode-rules)).

The 22 supersector codes (`duckdata.raw.bls.sae.supersector`) form a hierarchy the digits do not encode:

```
00 Total Nonfarm = 05 Total Private + 90 Government
05 = 06 Goods Producing + 08 Private Service Providing
07 Service-Providing = 08 + 90
06 = 15 + 30;  15 Mining, Logging, and Construction = 10 + 20
30 Manufacturing = 31 Durable + 32 Nondurable
40 Trade, Transportation, and Utilities = 41 Wholesale + 42 Retail + 43 Transportation and Utilities
08 = 40 + 50 + 55 + 60 + 65 + 70 + 80
```

These identities hold exactly on monthly rows wherever every term is published (U statewide and metro, S
statewide), with the exceptions in [methodology](methodology_and_comparability.md#how-the-estimates-are-made).
Supersector `15` is published beside its own parts: all 53 statewide units and 371 of 431 metro areas publish `15`;
116 areas also publish `20`; 54 metros publish neither. Every area publishes `00`, `05`, `06`, `07`, `08` and `90`.

Codes that are not plain NAICS (totals, aggregates, NAICS 2-digit sectors and government codes are told apart by
the clean tables' `industry_level`: [clean_tables.md](clean_tables.md#decode-rules)):

| Code | Title | Note |
|---|---|---|
| `15000000` | Mining, Logging and Construction | Combined supersector; no CES national code |
| `41000000` | Wholesale Trade | NAICS 42 under CES supersector 41 |
| `43000000` | Transportation, Warehousing, and Utilities | Includes utilities `43220000`; `duckdata.raw.bls.sae.supersector` names `43` "Transportation and Utilities" |
| `43400089` | Transportation and Warehousing | NAICS 48-49 inside supersector 43; BLS does not define the `89` suffix (unverified) |
| `70722590` | Limited-Service Restaurants and Other Eating Places | A CES combination of six-digit industries, beside `70722511` Full-Service Restaurants |
| `90940000` | Total State and Local Government | Replaces the state/local split in 12 areas (6 Alabama and 5 Arizona MSAs, DC statewide), which publish no `90920000` or `90930000` in any month. Government codes are by ownership, not NAICS: they include public schools and hospitals |

Which series exist is set by BLS's publication rules, not the classification
([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)):
statewide units publish 31 to 242 industries (median 72), metro areas 6 to 132 (median 24). A missing (area,
industry) means "not published", never 0.

## Data types and where each exists

Series counts by `data_type_code`, `seasonal` and geography (2026-10-20 upload):

| `data_type_code` | Measure | S statewide | S metro | U statewide | U metro | First year |
|---|---|---:|---:|---:|---:|---|
| `01` | AE jobs, thousands | 1,744 | 431 | 4,162 | 12,068 | 1939 |
| `26` | AE 3-month average change, thousands | 106 | 431 | | | 1990 (`M04`) |
| `21`-`24` | Diffusion index, 1/3/6/12-month span | 4 (state `00`) | 4 (state `99`) | | | 1991 |
| `02`, `03`, `11` | AE weekly hours, hourly earnings, weekly earnings | | | 535 each | 431 each | 2007 |
| `06` | PE jobs, thousands | | | 94 | 43 | 2001 |
| `07`, `08`, `30` | PE weekly hours, hourly earnings, weekly earnings | | | 227 each | 87 each | 2001 |

- Only employment and its derivatives are adjusted (2,720 of 22,927 series). Statewide S employment covers 34
  industries; metro S series are total nonfarm only. Every S employment series has a U twin.
- AE hours and earnings: metro areas for total private only; statewide for total private (52 units, none for VI)
  and most private supersectors. The triple `02`/`03`/`11` is always complete.
- PE series: 180 of the 314 PE-hours series are manufacturing; metro PE hours and earnings exist for 17 industries,
  not total private. The PE triple is not always complete: 429 rows of 2001-2004 carry only `30` or only `07` and
  `08`; 180 PE-hours keys have no PE employment.
- Government (`90`) has employment only: CES does not collect government hours or earnings
  ([SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm)).
- SAE publishes no aggregate hours, payrolls, indexes, real earnings, women employees or overtime, so an average of
  hours or earnings across areas cannot be weighted from SAE alone.
- `period` is `M01`-`M12` and `M13` (annual average, U series of the eight level types only, including 40 partial
  years: [methodology](methodology_and_comparability.md#annual-averages-m13)). No quarterly or semiannual period
  occurs.

## Other datasets

What SAE shares with each, and where the concepts differ. Join keys, match counts and vintage caveats for the clean
tables are in one place: [clean_tables.md](clean_tables.md#using-the-tables).

### CES national

The same monthly survey and sample, estimated separately with other cells, models and benchmark timing.

- **No additivity.** State estimates "are not forced to sum to national totals" and BLS compiles no sum-of-states
  series ([state release technical note](https://www.bls.gov/news.release/laus.tn.htm),
  [Q&A](https://www.bls.gov/sae/questions-and-answers.htm)). The gap changes sign: unadjusted 50 states + DC against
  `CEU0000000001` were 158,191.4 against 158,729 thousand in September 2025 and 159,176.8 against 159,032 in May
  2025 ([API](https://api.bls.gov/publicAPI/v2/timeseries/data/CEU0000000001)).
- **Benchmark.** National CES replaces the March level, published in February; SAE replaces data through September,
  published in March ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)).
- **Codes.** `ce` series ids have no geography, so the join is on `industry_code`, seasonal adjustment and period.
  Codes that do not mean the same industry: `15000000` (none in `ce`), `41000000` (`ce` wholesale is `41420000`),
  `43000000` (here with utilities, in `ce` without), `43220000` (`ce` utilities is `44220000`, supersector `44`),
  `43400089` (`ce` transportation and warehousing is `43000000`) ([CES identifiers](../ces/identifiers_and_crosswalks.md));
  also `55522000`/`55522100` (SAE includes the central bank) and `65611300` (SAE excludes junior colleges). The
  other 19 of the 22 supersector-level codes join like for like. SAE's clean `supersector_code` is 2 digits (`30`),
  CES's `supersector_industry_code` an 8-character `industry_code` (`30000000`).
- **Measures.** `sm` has 13 of `ce`'s data types under the same codes. The diffusion indexes share `21`-`24` but
  average over industries in `ce` and over areas here.

### QCEW

A quarterly census of UI-covered employment, SAE's sampling frame and the source of its benchmark, so benchmarked
SAE months are QCEW plus noncovered employment, not an independent measurement
([HOM QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)).

| Aspect | SAE | QCEW |
|---|---|---|
| Source | Sample of about 622,000 worksites plus models | Census of UI-covered employers |
| Employment | Jobs in the pay period including the 12th, place of work | Same |
| Agriculture, private households | Excluded | Included where UI-covered |
| Noncovered employment (railroads, some religious organisations) | Included | Excluded |
| Seasonal adjustment | S and U | Not adjusted |
| Earnings | Average hourly and weekly, regular pay, private only | Total wages incl. bonuses, all ownerships |
| Government | Supersector `90` by ownership | NAICS industry plus ownership code |

- Compare only unadjusted employment with QCEW. SAE annual averages are conceptually comparable with QCEW's.
- Raw QCEW `area_fips` ([QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm)): state
  `SS000`; MSA `C` + the first four CBSA digits (`33100` -> `C3310`). The clean QCEW tables carry `state_fips` and
  `metro_code` as SAE writes them. QCEW has no divisions (0 division titles in its area file) and no NYC area.
- QCEW uses the delineation of its data year: the July 2023 one from 2024
  ([county-MSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)). From Q3
  2025 data it publishes only totals per MSA; industry detail must be summed from counties
  ([notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm)).
- QCEW 2017-2021 data are on NAICS 2017; SAE history is all NAICS 2022
  ([NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm)).

### OEWS

Employment and wages by occupation, annually (May), for states, metros and nonmetropolitan areas.

- **Codes.** The clean OEWS tables write the codes as SAE does (`state_fips`, `metro_code`, `division_code`).
  `oews.series.area_code` and the raw `oe.area` are 7 characters (`'00' || metro_code`, `state_fips || '00000'`)
  ([OEWS identifiers](../oews/identifiers_and_crosswalks.md)). OEWS has Guam and nonmetropolitan areas SAE lacks.
- **Not a time series.** OEWS pools three years of sample ([OEWS Q&A](https://www.bls.gov/oes/oes_ques.htm)). Its
  wages are straight-time pay by occupation, not SAE's payroll per hour paid.

### HMDA

Loan-level mortgage data; the only bridge is metro geography.

- HMDA `derived_msa_md` is a 5-digit MSA or division code and reports the division where an MSA has divisions; SAE
  publishes both levels, so it matches `metro_code` or `division_code`
  ([LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)).
- HMDA follows the delineations of its reporting year: July 2023 from 2024 data
  ([CFPB 2023 summary](https://www.consumerfinance.gov/data-research/hmda/summary-of-2023-data-on-mortgage-lending)).
- `99999` is "not in an MSA/MD" in HMDA and "All MSAs" here: drop both sides' sentinel.
