# SAE series IDs and classifications

Anatomy of `series_id` and of the code systems behind `state_code`, `area_code`, `industry_code` and `data_type_code` in `lake.raw.bls.sae.series`. Counts are from the vintage stamped 2026-10-20. Field definitions are in the [data dictionary](sae_data_dictionary.md); the file layout is in the [sourcing file](../../../sourcing/bls/SAE_state_and_metro_area_employment_hours_and_earnings.md).

## Series ID

20 characters, fixed positions ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm), [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt)):

| Position (1-based) | Length | Component | Column in `sae.series` | Example `SMU19197802023800001` |
|---|---:|---|---|---|
| 1-2 | 2 | Survey prefix | - | `SM` |
| 3 | 1 | Seasonal adjustment | `seasonal` | `U` |
| 4-5 | 2 | State | `state_code` | `19` (Iowa) |
| 6-10 | 5 | Area | `area_code` | `19780` (Des Moines-West Des Moines, IA) |
| 11-18 | 8 | Supersector + industry | `industry_code` (`supersector_code` = first 2) | `20238000` (construction, specialty trade contractors) |
| 19-20 | 2 | Data type | `data_type_code` | `01` (all employees) |

Properties checked against the lake:

- `'SM' || seasonal || state_code || area_code || industry_code || data_type_code` equals `series_id` on every row, and `series_id` is unique.
- `supersector_code` always equals the first two characters of `industry_code`. It is not an extra slice of the id; `sm.txt` lists it as a separate element, which misleads.
- Every code in the eight mapping tables is used by at least one series and every series code resolves, so inner joins lose nothing.
- All components are zero-padded strings. Casting to an integer destroys them.

The id carries no vintage. The same `series_id` returns different values in different pulls (see [revisions_and_breaks.md](revisions_and_breaks.md)).

## State codes

`sae.state` has 55 rows: the 51 FIPS codes of the states and DC, `72` Puerto Rico, `78` Virgin Islands ([Census ANSI/FIPS code lists](https://www.census.gov/library/reference/code-lists/ansi.html)), and two BLS pseudo-states:

| `state_code` | `area_code` | Meaning | Series |
|---|---|---|---|
| `00` | `00000` | All States | 4 diffusion indexes (`21`-`24`), SA, total nonfarm |
| `99` | `99999` | All Metropolitan Statistical Areas | 4 diffusion indexes, SA, total nonfarm |

No employment, hours or earnings series exists for either pseudo-state. `sm.txt` gives Puerto Rico as `43` and the Virgin Islands as `52`; those codes do not occur.

## Area codes

`sae.area` has 433 rows:

| Kind | Count | Notes |
|---|---:|---|
| `00000` Statewide | 1 | Used with every real state and with pseudo-state `00` |
| `99999` All Metropolitan Statistical Areas | 1 | Only with pseudo-state `99` |
| Metropolitan statistical areas, U.S. | 387 | 5-digit OMB CBSA code |
| Metropolitan statistical areas, Puerto Rico | 6 | CBSA codes, filed under state `72` |
| Metropolitan divisions | 37 | 5-digit OMB division code; `area_name` contains `Metropolitan Division` |
| `93561` New York City, NY | 1 | The only nonstandard (non-OMB) area BLS still publishes |

387 + 6 = 393 is the number of MSAs in OMB Bulletin 23-01; the 37 divisions are subdivisions of the largest MSAs ([CES MSA definitions](https://www.bls.gov/sae/additional-resources/metropolitan-statistical-area-definitions.htm), [metro release technical note](https://www.bls.gov/news.release/metro.tn.htm)). The composition of `93561` (presumably the five boroughs) was not confirmed from a BLS page: unverified.

Rules:

- **CBSA, not FIPS.** BLS documentation sometimes labels the field "area FIPS code"; the values are OMB CBSA and metropolitan division codes. The county composition of each code is in the [Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html) (`list1_2023.xlsx`).
- **One delineation vintage.** Every series, back to its first month, is on the July 2023 delineations ([OMB Bulletin 23-01](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)), adopted with January 2025 data and reconstructed historically ([notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm)). There are no NECTA codes (7xxxx) any more.
- **One state per area.** Apart from `00000`, each `area_code` appears under exactly one `state_code`, so area names can be joined on `area_code` alone. Multi-state areas are filed under one state and cover the whole area: `28140` Kansas City, MO-KS under `29`; `47900` Washington-Arlington-Alexandria under `11`; `37980` Philadelphia-Camden-Wilmington under `42`; `35620` New York-Newark-Jersey City under `36`. Filtering metro series by `state_code` therefore both includes out-of-state territory and misses areas filed elsewhere.
- **Overlap.** An MSA and its divisions are published side by side (`35620` and `35614`; `31080` and `31084`), and New York City (`93561`) lies inside both. Never sum across `area_code`.
- **No remainder.** Nonmetropolitan parts of a state have no series. CES publishes no micropolitan or combined statistical areas.

## Industry codes

`industry_code` = 2-digit CES supersector + 6-digit code "related to" NAICS, right-padded with zeros ([code structure page](https://www.bls.gov/sae/additional-resources/state-and-area-ces-series-code-structure-under-naics.htm), [data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm)): `20236000` is NAICS 236 in supersector 20; `42445000` is NAICS 445 in supersector 42; `50517000` is NAICS 517 in supersector 50. The vintage is NAICS 2022, applied to all history ([NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm)).

Supersectors (`sae.supersector`, 22 codes) form a hierarchy that is not encoded in the digits:

```
00 Total Nonfarm
├─ 05 Total Private
│  ├─ 06 Goods Producing          = 10 + 20 + 30   (or 15 + 30)
│  └─ 08 Private Service Providing = 40 + 50 + 55 + 60 + 65 + 70 + 80
└─ 90 Government
07 Service-Providing = 08 + 90
15 Mining, Logging, and Construction = 10 + 20
30 Manufacturing = 31 Durable + 32 Non-Durable
40 Trade, Transportation, and Utilities = 41 Wholesale + 42 Retail + 43 Transportation and Utilities
```

Because `00`, `05`, `06`, `07`, `08`, `15`, `30`/`31`/`32` and `40`/`41`/`42`/`43` nest, summing all supersector rows of an area multiple-counts employment. Supersector `15` is published where mining and logging is too small to stand alone ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)); an area may have `15` without `10` and `20`.

Codes that are not NAICS:

| Code(s) | Title in `sae.industry` | Why it is special |
|---|---|---|
| `00000000`, `05000000`, `06000000`, `07000000`, `08000000` | Totals and aggregates | Sums of supersectors |
| `15000000` | Mining, Logging and Construction | Combined supersector; not in `ce` |
| `41000000` | Wholesale Trade | NAICS 42 lives under CES supersector 41: the supersector digits are not NAICS sector digits |
| `43000000` | Transportation, Warehousing, and Utilities | Includes utilities (`43220000`). In `ce`, `43` excludes utilities, which are supersector `44` |
| `43400089` | Transportation and Warehousing | Synthetic aggregate of NAICS 48-49 inside supersector 43. BLS does not define the `89` suffix (unverified) |
| `90910000`, `90920000`, `90930000` | Federal, State, Local Government | Defined by ownership, not NAICS. Include government hospitals and schools, which NAICS places in sectors 61 and 62 |
| `90912991`, `90912993`, `90912994`, `90922991`, `90922000`, `90932000` | "... excluding ..." | Residuals of government after removing named components |
| `90919110`, `90919118`, `90919119`, `90919120` | Department of Defense variants, U.S. Postal Service | Agency-based |
| `90931150` | Indian Tribes | Tribal employment is classified in local government |
| `90940000`, `90940001` | Total State and Local Government; District of Columbia Government | Aggregates specific to SAE |

Compared with the national `ce.industry` (850 codes): 282 of the 310 `sm` codes also exist there, 28 do not (among them `15000000`, `41000000`, `43220000`, `43400089`, `90940000`), and 23 shared codes carry titles that differ beyond letter case (lake). `sae.industry` has no NAICS column, so the NAICS code must be read from the last six digits, which works only for the non-special codes.

## Data types, seasonal adjustment and where each exists

Series counts by `data_type_code`, `seasonal` and geography:

| `data_type_code` | Measure | `S` statewide | `S` metro | `U` statewide | `U` metro | Earliest `begin_year` |
|---|---|---:|---:|---:|---:|---|
| `01` | AE jobs | 1,744 | 431 | 4,162 | 12,068 | 1939 |
| `26` | AE 3-month average change | 106 | 431 | - | - | 1990 (`begin_period` `M04`) |
| `21`-`24` | Diffusion indexes | 4 (state `00`) | 4 (state `99`) | - | - | 1991 |
| `02`, `03`, `11` | AE weekly hours, hourly earnings, weekly earnings | - | - | 535 each | 431 each | 2007 |
| `06` | PE jobs | - | - | 94 | 43 | 2001 |
| `07`, `08`, `30` | PE weekly hours, hourly earnings, weekly earnings | - | - | 227 each | 87 each | 2001 |

Reading the matrix:

- **Seasonally adjusted series are a minority** (2,720 of 22,927) and exist only for jobs and measures derived from jobs. Statewide `S` employment covers the supersectors plus a handful of industries under `55`, `60`, `65`, `70` and `90`. Metro `S` series exist only for total nonfarm (`00000000`), one `01` and one `26` series per area (431 areas).
- **Type `26`** exists statewide for total nonfarm and total private (53 each) and for metro total nonfarm.
- **AE hours and earnings** in metro areas exist only for total private (`05000000`). At state level they cover total private and most private supersectors.
- **PE series** are concentrated in manufacturing (`30`, `31`, `32`), with scattered construction, trade and service series. `06` (PE jobs) is not always published alongside `07`/`08`/`30`.
- **Government** (`90`) has employment only.
- **1939**: the 46 series starting then are all statewide `U` total nonfarm. `sm.txt` describes the general pattern (total nonfarm from 1939, most others from January 1990).
- The three AE hours-and-earnings types always come as a triple; so do `07`/`08`/`30`.

`period` values: `M01`-`M12` and `M13` (annual average). `M13` occurs only on `U` series of types `01`, `02`, `03`, `06`, `07`, `08`, `11`, `30`, and only for complete calendar years (no `M13` for 2026 in the 2026-10-20 vintage). The quarterly and semiannual codes mentioned in `sm.txt` do not occur.

`footnote_codes` in `sae.series` is null on every row. In the data table the only codes are `P` and `C`; see [revisions_and_breaks.md](revisions_and_breaks.md).
