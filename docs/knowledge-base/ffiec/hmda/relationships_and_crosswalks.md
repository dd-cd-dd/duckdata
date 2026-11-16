# HMDA relationships and crosswalks

How the two HMDA tables join to each other, to external reference data, and to the BLS datasets in this lake. Summary and index: [README](README.md).

## LAR to TS

```sql
select l.*, t.respondent_name, t.agency_code
from lake.raw.ffiec.hmda.lar l
join lake.raw.ffiec.hmda.ts t
  on  t.activity_year = l.activity_year
  and t.lei = l.lei
  and t.filename = replace(l.filename, '_lar', '_ts')
where l.filename = 'hmda.snapshot_2025_lar';
```

- One TS row per `lei` per file; the product must match because the snapshot and dynamic filer sets differ.
- `sum(ts.lar_count)` equals the LAR row count of the same file for the 2019-2025 snapshots (observed). The 2018 snapshot LAR has 562 fewer rows than its TS sum (15,119,651 vs 15,120,213); which filers account for the gap was not checked. Unverified for the dynamic files.
- The Philadelphia Fed reports LEIs duplicated between the LAR and the TS/panel in 2018 and 2019 and one LEI with 23 duplicated LAR records in 2023 ([Lender File methodology](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-methodology)); not checked against the lake (unverified).

## Filer reference data

| Need | Source | Key | Notes |
|---|---|---|---|
| Legal name, legal address, entity status, direct and ultimate parent | [GLEIF](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy) Golden Copy files or API | `lei` | Free. HMDA filer names for 2018+ come from GLEIF ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)). GLEIF publishes no LEI-to-RSSD mapping |
| RSSD id, parent and top-holder RSSD, institution type, CRA entity, pre-2018 respondent id | [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file) ("Avery file"), 2018-2025 plus a legacy 1990-2017 file | `lei` + year | The practical successor to the CFPB Reporter Panel, which ended after 2023 data. Built by matching LEIs to the Fed's National Information Center, Call Reports and NCUA data. Self-described as not official; nondepository matches are incomplete ([methodology](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-methodology), [variable definitions](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-variable-definitions)) |
| Assets, parent and top holder for 2018-2023 | CFPB Reporter Panel files (not loaded; location in the [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)) | `lei` + year | Discontinued; none for 2024+ |
| 2017 and earlier filer ids | CFPB ARID2017-to-LEI table ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)) | agency code + respondent id to `lei` | Needed only to extend a lender series before 2018 |

Lender continuity: an LEI identifies a legal entity. After a merger the acquired entity's filings stop and the survivor's LEI continues; a charter conversion can change `agency_code` without changing the LEI. Following a lender through time therefore needs the Lender File or GLEIF successor data. `respondent_name` and `tax_id` are not stable keys.

## Property-side reference data

| Need | Source | Key | Notes |
|---|---|---|---|
| Current tract demographics, geometry | Census ACS 5-year and TIGER | `census_tract` | Match the tract vintage: 2010 tracts for 2018-2021 data, 2020 tracts from 2022 ([geography_and_comparability.md](geography_and_comparability.md#census-tracts)) |
| 2010-to-2020 tract bridge | [Census relationship files](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2020.html); [NHGIS crosswalks](https://www.nhgis.org/geographic-crosswalks) | tract GEOID | Many-to-many; needs weights |
| County to CBSA / Metropolitan Division | [Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html) | `county_code` | Use one vintage for the whole series |
| MSA/MD names for `derived_msa_md` | CFPB MSA/MD description file (not loaded) | code + year | |
| Conforming loan limits | [FHFA](https://www.fhfa.gov/data/conforming-loan-limit) county-level limit files by year | `county_code` + `total_units` + year | Input to `conforming_loan_limit` ([derived_fields.md](derived_fields.md#conforming_loan_limit)) |
| Average prime offer rates | FFIEC APOR tables (location in the sourcing file) | rate-set date, term, fixed/adjustable | Input to `rate_spread`. The rate-set date is not public, so the spread cannot be recomputed from the public file |
| Tract income level and other FFIEC census attributes | [FFIEC census flat files](https://www.ffiec.gov/data/census/flat-files) (page blocks automated access; unverified) | tract + year | Source of the appended `tract_*` columns |

## Other HMDA publications

| Publication | Relation to the lake tables |
|---|---|
| One Year / Three Year datasets | Same 99 columns, later captures of the same filings. Counts differ from both lake products ([coverage_and_universe.md](coverage_and_universe.md#captures-snapshot-and-dynamic)) |
| Modified LAR | Per-institution files, earlier release, different layout, no derived or tract columns |
| CFPB Data Browser | Reads the latest static product per year ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)); its column headers use hyphens in some names (`derived_msa-md`). Use it to cross-check aggregates, expecting small differences from the snapshot for years with a One Year or Three Year dataset |
| Aggregate and disclosure reports | Precomputed tables from the same data |
| 2007-2017 historic LAR | Different schema and filer key ([geography_and_comparability.md](geography_and_comparability.md#the-20172018-break)) |

## BLS datasets in this lake

HMDA shares no classification with [OEWS](../../bls/oews/README.md), [CES](../../bls/ces/README.md), [SAE](../../bls/sae/README.md) or [QCEW](../../bls/qcew/README.md): it has no industry or occupation field. The BLS programs are linked to each other (CES and OEWS are benchmarked or controlled to QCEW); HMDA is outside that chain and is benchmarked to nothing. The only joins are by area and year, on aggregates.

### Keys

| HMDA column | BLS counterpart | Join status |
|---|---|---|
| `county_code` (5-digit FIPS) | QCEW `area_fips` for county rows | Works for the same year: measured on 2026-11-16 on the 2018-2025 snapshot LAR, at least 99.994% of rows with a county code match (97.1-98.9% of all rows); the misses are Guam `66010` (no QCEW row), Valdez-Cordova `02261` in 2020-2021 (QCEW has `02063`/`02066` from 2020) and about 90 malformed 2018 codes. Both switch Connecticut to planning regions in 2024, so exclude or re-map it only when a series crosses 2023/2024. HMDA `NA` and QCEW unknown-county codes (`SS999`) have no match |
| `state_code` (USPS abbreviation) | QCEW state `area_fips` (`SS000`), SAE and OEWS state FIPS | Needs an abbreviation-to-FIPS map; `county_code[1:2]` gives the FIPS directly when the county is reported |
| `derived_msa_md` (5-digit CBSA or Metropolitan Division code) | QCEW MSA `area_fips` = `C` + first 4 digits of the CBSA code (`33100` becomes `C3310`) ([QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm)); OEWS metro `area_code` = `00` + CBSA code; SAE area code = CBSA or division code | Fragile. Measured on 2026-11-16 (snapshot LAR 2018-2025, `99999` and `0` excluded): CBSA codes match QCEW for 380 of 380 in 2024-2025, 375 of 381 in 2019-2023 and 377 of 379 in 2018; OEWS metros 380 of 380 in 2024-2025 and 363-364 earlier (New England are NECTAs in OEWS); SAE metros or divisions 417 of 417 in 2024-2025 and 390-394 of 410-412 earlier. Division codes (31 a year, 37 from 2024; 21-25% of rows) have no QCEW row, nor an OEWS one after 2017. See below |
| `activity_year` | Calendar year; QCEW quarters and CES/SAE months aggregate to it | HMDA is annual only; no sub-annual date exists in the public file |

### Why CBSA codes should not be joined directly

- Vintage: HMDA uses the 2020 delineations for 2021-2023 and Bulletin 23-01 from 2024. QCEW uses the February 2013 delineations for 2013-2023 data and Bulletin 23-01 from 2024 Q1 ([QCEW county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)). OEWS adopts 23-01 with the May 2024 estimates ([OEWS notice](https://www.bls.gov/oes/notices/2024/msa-changes.htm)) and SAE with January 2025 data ([SAE notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm)). Only from 2024 do the programs share a delineation.
- New England: before those dates OEWS and SAE metro areas in the six New England states were town-based NECTAs with different codes; HMDA and QCEW were county-based.
- Divisions: in the divided MSAs, HMDA rows carry the Metropolitan Division code. QCEW publishes MSA-level codes only: no `qcew.area_titles` title is a Metropolitan Division and every `msa_annual` `metro_code` ends in `0` (measured 2026-11-16). `'C' || left(code, 4)` on a division code lands on the whole MSA (`31084`, `16984`) or an unrelated area (`47664` becomes Warrensburg MO MicroSA `C4766`). SAE publishes divisions.
- Non-metro: HMDA `99999` pools all non-MSA territory nationwide. It corresponds to neither QCEW micropolitan areas nor OEWS state nonmetropolitan areas.

Recommended pattern: aggregate HMDA by `county_code` and year, join QCEW on county, and roll both up with one county-to-CBSA table of a single vintage. Use `derived_msa_md` directly only within one HMDA vintage span and only against HMDA-side tables.

### Concept mismatches

| | HMDA | QCEW / CES / SAE / OEWS |
|---|---|---|
| What is counted | Flow: applications and loans with final action during the year | Stock: jobs in a reference pay period, and wages paid |
| Location | Where the property is | Where the establishment (workplace) is. Across commuting areas, loans per job at county level mixes residence and workplace |
| Income concept | `income`: gross annual income the lender relied on, any source, possibly several applicants, $ thousands, selected population (applicants) | Wages per job from employer reports or surveys |
| Coverage | Lenders meeting Regulation C tests, about 90% of originations, weaker in rural areas | QCEW: over 95% of U.S. jobs ([QCEW overview](https://www.bls.gov/cew/overview.htm)) |
| Revision | Snapshot frozen; dynamic revised weekly for three years | Each program has its own revision cycle (see its README) |

Reasonable uses: mortgage originations or dollar volume per 1,000 jobs by county-year; home-purchase lending against local employment growth; lender `income` distribution next to area wage levels as context only, not as a ratio of like quantities.
