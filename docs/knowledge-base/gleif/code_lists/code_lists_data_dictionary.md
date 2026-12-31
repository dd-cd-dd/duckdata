# GLEIF code lists: raw tables data dictionary (`duckdata.raw.gleif.code_lists.*`)

Types from [V38](../../../../incubator/V38__raw_gleif_code_lists.sql). How each list is fetched and landed: [sourcing file](../../../sourcing/gleif/CODE_LISTS_names_behind_the_codes.md#raw-tables). What the codes mean: [README](README.md). Counts are of the lists as of 2026-12-31.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.gleif.code_lists.legal_forms`](#duckdatarawgleifcode_listslegal_forms) | Name of a legal form | `elf_code`, `language_code`, `local_name` | 4,002 |
| [`duckdata.raw.gleif.code_lists.roles`](#duckdatarawgleifcode_listsroles) | Name of a role | `oor_code`, `language_code`, `official_organizational_role` | 2,409 |
| [`duckdata.raw.gleif.code_lists.registration_authorities`](#duckdatarawgleifcode_listsregistration_authorities) | Authority and country it serves | `registration_authority_code`, `country_code` | 1,181 |
| [`duckdata.raw.gleif.code_lists.jurisdictions`](#duckdatarawgleifcode_listsjurisdictions) | Jurisdiction | `code` | 324 |
| [`duckdata.raw.gleif.code_lists.regions`](#duckdatarawgleifcode_listsregions) | Region | `code` | 5,046 |
| [`duckdata.raw.gleif.code_lists.countries`](#duckdatarawgleifcode_listscountries) | Country | `code` | 250 |
| [`duckdata.raw.gleif.code_lists.issuers`](#duckdatarawgleifcode_listsissuers) | LEI issuer | `lei` | 42 |

## Columns every table has

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place in the list as sent, from 1. |
| `version` | varchar | Always, in the four CSV tables; the other three have no such column. | Version of the list, from the file's name: `1.6`. |
| `source_url` | varchar | Always. | Address of the CSV, or the API's endpoint. |
| `dd_effective_date` | date | Always. | The UTC date of `dd_as_at_date` ([lineage](../../../dev/ARCHITECTURE.md#lineage)). |
| `dd_as_at_date` | timestamptz | Always. | CSV: when the file was put on GLEIF's site. API: the time of the response. |
| `dd_sourced_at` | timestamptz | Always. | The start of the run that landed it. |

"Empty" below is the empty string, as the CSVs send it. No column of a CSV is null.

## duckdata.raw.gleif.code_lists.legal_forms

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `elf_code` | varchar | Always. | ISO 20275 code of the form: `MVII`. |
| `country_of_formation` | varchar | Empty on 2: `8888`, `9999`. | Country in English. |
| `country_code` | varchar | Empty on the same 2. | ISO 3166-1. |
| `jurisdiction_of_formation` | varchar | Empty on 2,923. | Region in words, where the form is a region's. |
| `country_sub_division_code` | varchar | Empty on 2,949. | ISO 3166-2. Missing beside a jurisdiction on 26: Canada's federal forms, Guernsey, Alderney. |
| `local_name` | varchar | Empty on the same 2. | The form in its language and script. |
| `language` | varchar | Empty on the same 2. | Language in English, spelt in several ways. |
| `language_code` | varchar | Empty on the same 2. | ISO 639-1. |
| `transliterated_name` | varchar | Empty on the same 2. | `local_name` in Latin letters; the same where it has them. |
| `abbreviations_local_language` | varchar | Empty on 2,484. | Short forms, parted by `;`. |
| `abbreviations_transliterated` | varchar | Empty on 3,946. | The same in Latin letters. |
| `date_created` | varchar | Always. | Day the code was added, `YYYY-MM-DD`. |
| `elf_status` | varchar | Always. | `ACTV` 3,790, `INAC` 212. |
| `modification` | varchar | Empty on 3,060. | What was last changed. |
| `modification_date` | varchar | Empty on 3,093. | Day of that change. |
| `reason` | varchar | Empty on 2,992. | Why; for `8888` and `9999`, what they mean. |

## duckdata.raw.gleif.code_lists.roles

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `oor_code` | varchar | Always. | ISO 5009 code of the role: `O3E52H`. |
| `country_of_formation` | varchar | Always. | Country of the legal form, in English. |
| `country_code` | varchar | Always. | ISO 3166-1. |
| `jurisdiction_of_formation` | varchar | Empty on 1,178. | Region in words. |
| `country_sub_division_code` | varchar | Empty on 1,267. | ISO 3166-2. Missing beside a jurisdiction on 89, Canada's federal forms. |
| `elf_local_name` | varchar | Always. | Name of the legal form. |
| `elf_code` | varchar | Always. | Legal form the role is in. 15 codes are [not in `legal_forms`](README.md#roles). |
| `official_organizational_role` | varchar | Always. | The role in its language and script. |
| `language` | varchar | Always. | Language in English. |
| `language_code` | varchar | Always. | ISO 639-1, but `rs` for Serbian (74 rows), which `legal_forms` has as `sr`. |
| `transliterated_name` | varchar | Always. | The role in Latin letters. |
| `abbreviations_local_language` | varchar | Empty on 2,098. | Short forms, parted by `, `. |
| `abbreviations_transliterated` | varchar | Empty on 2,349. | The same in Latin letters. |
| `date_created` | varchar | Always. | `2023-06-28` on every row. |
| `oor_status` | varchar | Always. | `ACTV` on every row. |
| `modification` | varchar | Empty on every row. | As in `legal_forms`. |
| `modification_date` | varchar | Empty on every row. | |
| `reason` | varchar | Empty on every row. | |
| `applicable_legislation_regulation` | varchar | Always. | The law the role is from. |

## duckdata.raw.gleif.code_lists.registration_authorities

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registration_authority_code` | varchar | Always. | GLEIF's code: `RA000598`. |
| `country` | varchar | Empty on 3: `RA777777`, `RA888888`, `RA999999`. | Country it serves, in English. |
| `country_code` | varchar | Empty on the same 3. | ISO 3166-1. `NA` is Namibia. |
| `jurisdiction` | varchar | Empty on the same 3. | Region it serves, in words, or the country again. |
| `register_international_name` | varchar | Empty on 484. | The register, in English. |
| `register_local_name` | varchar | Empty on 549. | The register, in its language. |
| `organisation_international_name` | varchar | Empty on 98. | Who keeps it, in English. |
| `organisation_local_name` | varchar | Empty on 232. | Who keeps it, in its language. |
| `website` | varchar | Empty on 10. | Often without `http://`. |
| `comments` | varchar | Empty on 733. | What changed, or what the code is for. |

## duckdata.raw.gleif.code_lists.jurisdictions

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `jurisdiction` | varchar | Always. | Name in English. |
| `code` | varchar | Always. | ISO 3166-1 or 3166-2 code. `NA` is Namibia. |
| `type` | varchar | Always. | `COUNTRY_ONLY` 235, `COUNTRY_AND_SUBDIVISION` 86, `EXCEPTIONALLY_RESERVED` 2 (`EU`, `UN`), `USER_ASSIGNED_CODE` 1 (`XX`). |

## duckdata.raw.gleif.code_lists.regions

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `code` | varchar | Always. | ISO 3166-2: `US-CA`. |
| `name` | varchar | Null on every row. | GLEIF sends it so: see `names`. |
| `names` | json | Always. | List of 1 to 11 objects of `language` (ISO 639-1; null on 96 of 6,260) and `name`. |

## duckdata.raw.gleif.code_lists.countries

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `code` | varchar | Always. | ISO 3166-1. |
| `name` | varchar | Always. | In English, as ISO words it. |

## duckdata.raw.gleif.code_lists.issuers

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lei` | varchar | Always. | The issuer's own LEI. |
| `name` | varchar | Always. | Legal name. |
| `marketingname` | varchar | Always. | Name it goes by. |
| `website` | varchar | Always. | Where it issues LEIs. |
| `accreditationdate` | varchar | Always. | Day it was accredited, as midnight UTC: `2018-02-20T00:00:00+00:00`. |
| `jurisdictions` | json | Always; an empty list on 1. | Its accreditations as sent, each with `id` and `attributes`: `countryCode`, `accreditedAs`, `startDate`, `endDate` (null on all), `isAccreditedForFunds`. |
