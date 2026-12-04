# HMDA relationships and crosswalks

How the two HMDA tables join to each other, to external reference data, and to the BLS datasets in this lake. Summary and index: [README](README.md). Other HMDA publications of the same filings: [Captures](coverage_and_universe.md#captures-snapshot-and-dynamic) and the sourcing file's [Not collected](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected).

## LAR to TS

```sql
select l.*, t.respondent_name, t.agency_code
from duckdata.raw.ffiec.hmda.lar l
join duckdata.raw.ffiec.hmda.ts t
  on  t.activity_year = l.activity_year
  and t.lei = l.lei
  and t.filename = replace(l.filename, '_lar', '_ts')
where l.filename = 'hmda.snapshot_2025_lar';
```

- One TS row per `lei` per file; the product must match because the snapshot and dynamic filer sets differ. The join keeps every row of the 2025 snapshot LAR (observed).
- `sum(ts.lar_count)` against the LAR row count: see `lar_count` in the [TS dictionary](hmda_ts_data_dictionary.md).
- The Philadelphia Fed reports LEIs duplicated between the LAR and the TS/panel in 2018 and 2019 and one LEI with 23 duplicated LAR records in 2023 ([Lender File methodology](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-methodology)); not checked against the lake (unverified).

## Filer reference data

| Need | Source | Key | Notes |
|---|---|---|---|
| Legal name, legal address, entity status, direct and ultimate parent | [GLEIF](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy) Golden Copy files or API | `lei` | Free. HMDA filer names for 2018+ come from GLEIF ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)). GLEIF publishes no LEI-to-RSSD mapping |
| RSSD id, parent and top-holder RSSD, institution type, CRA entity, pre-2018 respondent id | [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file) ("Avery file"), 2018-2025 plus a legacy 1990-2017 file | `lei` + year | The practical successor to the CFPB Reporter Panel. Self-described as not official; nondepository matches are incomplete ([methodology](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-methodology), [variable definitions](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-variable-definitions)) |
| Assets, parent and top holder for 2018-2023 | CFPB Reporter Panel files ([not loaded](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)) | `lei` + year | Discontinued; none for 2024+ |

An LEI identifies a legal entity, so following a lender through a merger or charter conversion needs the Lender File or GLEIF successor data; `respondent_name` and `tax_id` are not stable keys.

## Property-side reference data

| Need | Source | Key | Notes |
|---|---|---|---|
| Current tract demographics, geometry | Census ACS 5-year and TIGER | `census_tract` | Match the tract vintage ([geography_and_comparability.md](geography_and_comparability.md#census-tracts)) |
| 2010-to-2020 tract bridge | [Census relationship files](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2020.html); [NHGIS crosswalks](https://www.nhgis.org/geographic-crosswalks) | tract GEOID | Many-to-many; needs weights |
| County to CBSA / Metropolitan Division | [Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html) | `county_code` | Use one vintage for the whole series |
| MSA/MD names for `derived_msa_md` | CFPB MSA/MD description file ([not loaded](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)) | code + year | |
| Conforming loan limits | [FHFA](https://www.fhfa.gov/data/conforming-loan-limit) county-level limit files by year | `county_code` + `total_units` + year | Input to `conforming_loan_limit` ([derived_fields.md](derived_fields.md#conforming_loan_limit)) |
| Average prime offer rates | FFIEC APOR tables ([not loaded](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)) | rate-set date, term, fixed/adjustable | Input to `rate_spread`. The rate-set date is not public, so the spread cannot be recomputed from the public file |
| Tract income level and other FFIEC census attributes | [FFIEC census flat files](https://www.ffiec.gov/data/census/flat-files) (unverified) | tract + year | Source of the appended `tract_*` columns |

## BLS datasets in this lake

HMDA shares no classification with [OEWS](../../bls/oews/README.md), [CES](../../bls/ces/README.md), [SAE](../../bls/sae/README.md) or [QCEW](../../bls/qcew/README.md): it has no industry or occupation field, and it is benchmarked to nothing. The only joins are by area and year, on aggregates. CES (national) has no geographic key and serves only as time-series context.

### Keys

Match counts measured on 2026-11-16 on the 2018-2025 snapshot LAR.

| HMDA column | BLS counterpart | Join status |
|---|---|---|
| `county_code` (5-digit FIPS) | QCEW `area_fips` for county rows | Works for the same year: at least 99.994% of rows with a county code match. Misses: Guam `66010` (no QCEW row), Valdez-Cordova `02261` in 2020-2021 (QCEW has `02063`/`02066` from 2020), about 90 malformed 2018 codes. Both switch Connecticut to planning regions in 2024 ([Counties](geography_and_comparability.md#counties)), so re-map it only when a series crosses 2023/2024. HMDA `NA` and QCEW unknown-county codes (`SS999`) have no match |
| `state_code` (USPS abbreviation) | QCEW state `area_fips` (`SS000`), SAE and OEWS state FIPS | Needs an abbreviation-to-FIPS map; `county_code[1:2]` gives the FIPS directly when the county is reported |
| `derived_msa_md` (5-digit CBSA or Metropolitan Division code) | QCEW MSA `area_fips` = `C` + first 4 digits of the CBSA code (`33100` becomes `C3310`) ([QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm)); OEWS metro `area_code` = `00` + CBSA code; SAE area code = CBSA or division code | Fragile. Every code matches QCEW, OEWS and SAE only in 2024-2025. Earlier: QCEW 375 of 381 CBSA codes (2019-2023), OEWS 363-364, SAE 390-394 of 410-412 codes including divisions. Division codes (21-25% of rows) have no QCEW row. See below |
| `activity_year` | Calendar year; QCEW quarters and CES/SAE months aggregate to it | HMDA is annual only; no sub-annual date exists in the public file |

### Why CBSA codes should not be joined directly

- Vintage: HMDA uses the 2020 delineations for 2021-2023 and Bulletin 23-01 from 2024. QCEW uses the February 2013 delineations for 2013-2023 data and Bulletin 23-01 from 2024 Q1 ([QCEW county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)). OEWS adopts 23-01 with the May 2024 estimates ([OEWS notice](https://www.bls.gov/oes/notices/2024/msa-changes.htm)) and SAE with January 2025 data ([SAE notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm)). Only from 2024 do the programs share a delineation.
- New England: before those dates OEWS and SAE metro areas in the six New England states were town-based NECTAs with different codes; HMDA and QCEW were county-based.
- Divisions: in the divided MSAs, HMDA rows carry the Metropolitan Division code (31 codes a year, 37 from 2024). QCEW publishes MSA-level codes only, and OEWS has no division rows after 2017. `'C' || left(code, 4)` on a division code lands on the whole MSA (`31084`, `16984`) or an unrelated area (`47664` becomes Warrensburg MO MicroSA `C4766`). SAE publishes divisions.
- Non-metro: HMDA `99999` pools all non-MSA territory nationwide. It corresponds to neither QCEW micropolitan areas nor OEWS state nonmetropolitan areas.

Recommended pattern: aggregate HMDA by `county_code` and year, join QCEW on county, and roll both up with one county-to-CBSA table of a single vintage. Use `derived_msa_md` directly only within one HMDA vintage span and only against HMDA-side tables.

### Concept mismatches

| | HMDA | QCEW / CES / SAE / OEWS |
|---|---|---|
| What is counted | Flow: applications and loans with final action during the year | Stock: jobs in a reference pay period, and wages paid |
| Location | Where the property is | Where the establishment (workplace) is. Across commuting areas, loans per job at county level mixes residence and workplace |
| Income concept | `income`: gross annual income the lender relied on, any source, possibly several applicants, $ thousands, applicants only | Wages per job from employer reports or surveys |

Reasonable uses: mortgage originations or dollar volume per 1,000 jobs by county-year; home-purchase lending against local employment growth; lender `income` distribution next to area wage levels as context only, not as a ratio of like quantities.
