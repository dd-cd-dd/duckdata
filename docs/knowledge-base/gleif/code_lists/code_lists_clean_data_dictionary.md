# GLEIF code lists: clean tables data dictionary (`duckdata.data.gleif.code_lists.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). What the codes mean: [README](README.md). Types from [V39](../../../../incubator/V39__data_gleif_code_lists.sql). Counts are of the lists as of 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.gleif.code_lists`) |
|---|---|---:|---|
| [`duckdata.data.gleif.code_lists.legal_forms`](#duckdatadatagleifcode_listslegal_forms) | One row per name of a form: (`legal_form_code`, `name_no`). | 4,002 | `legal_forms` |
| [`duckdata.data.gleif.code_lists.roles`](#duckdatadatagleifcode_listsroles) | One row per name of a role: (`role_code`, `name_no`). | 2,409 | `roles` |
| [`duckdata.data.gleif.code_lists.registration_authorities`](#duckdatadatagleifcode_listsregistration_authorities) | One row per authority: `registration_authority_code`. | 1,138 | `registration_authorities` |
| [`duckdata.data.gleif.code_lists.jurisdictions`](#duckdatadatagleifcode_listsjurisdictions) | One row per jurisdiction: `jurisdiction_code`. | 324 | `jurisdictions` |
| [`duckdata.data.gleif.code_lists.regions`](#duckdatadatagleifcode_listsregions) | One row per name of a region: (`region_code`, `name_no`). | 6,250 | `regions` |
| [`duckdata.data.gleif.code_lists.countries`](#duckdatadatagleifcode_listscountries) | One row per country: `country_code`. | 250 | `countries` |
| [`duckdata.data.gleif.code_lists.issuers`](#duckdatadatagleifcode_listsissuers) | One row per issuer: `issuer_lei`. | 42 | `issuers` |
| [`duckdata.data.gleif.code_lists.issuer_jurisdictions`](#duckdatadatagleifcode_listsissuer_jurisdictions) | One row per accreditation: `accreditation_id`. | 1,981 | `issuers` |

| All tables | |
|---|---|
| Rebuilt | Each on its own, from the last landing of its list, replaced whole; `issuers` and `issuer_jurisdictions` together. |
| Presence | "Always" is a not-null constraint. |
| Lists | Empty, never null, where nothing was sent. |
| Row order | Not guaranteed: use `order by`. |
| `list_version` | In the four tables made from a CSV: the version of the list, from its file's name. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.gleif.code_lists.legal_forms`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `legal_form_code` | varchar | Always. | ISO 20275 (ELF) code. Joins `lei_entities.legal_form_code`. |
| `name_no` | bigint | Always. | Numbers the names of a code, up to 4. 1 is the English name, else the first GLEIF lists: filter on it for one row per code. |
| `name` | varchar | 4,000. Null on `8888` and `9999`. | The form in `language_code`, in its own script. |
| `transliterated_name` | varchar | 4,000. Null on the same 2. | `name` in Latin letters; the same where it has them. |
| `language_code` | varchar | 4,000. Null on the same 2. | ISO 639-1; 48 languages. |
| `abbreviations` | varchar | 1,518. | Short forms, as sent: `BV;bv;B.V.;b.v.`. |
| `transliterated_abbreviations` | varchar | 56. | The same in Latin letters. |
| `country_code` | varchar | 4,000. Null on the same 2. | ISO 3166-1 country whose law has the form; 129. |
| `country` | varchar | 4,000. Null on the same 2. | The country in English. |
| `region_code` | varchar | 1,053. | ISO 3166-2 region whose law has the form. Null where it is the country's. |
| `jurisdiction` | varchar | 1,079. | The region in words. Without a `region_code` on 26: Canada's federal forms, Guernsey, Alderney. |
| `status` | varchar | Always. | `ACTV` 3,790 rows, `INAC` 212: no longer to be used. |
| `created_date` | date | Always. | Day the code was added. |
| `modification` | varchar | 942. | What was last changed: `change of country name`. |
| `modified_date` | date | 909. | Day of that change. |
| `reason` | varchar | 1,010. | Why; for `8888` and `9999`, what they mean. |
| `list_version` | varchar | Always. | `1.6`. |

## `duckdata.data.gleif.code_lists.roles`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `role_code` | varchar | Always. | ISO 5009 (OOR) code. In no LEI record. |
| `name_no` | bigint | Always. | As in `legal_forms`, up to 3. |
| `name` | varchar | Always. | The role in `language_code`, in its own script: `Geschäftsführer`. |
| `transliterated_name` | varchar | Always. | `name` in Latin letters. |
| `language_code` | varchar | Always. | ISO 639-1, but `rs` for Serbian (74 rows), which `legal_forms` has as `sr`; 17 languages. |
| `abbreviations` | varchar | 311. | Short forms, as sent: `M.D., MD`. |
| `transliterated_abbreviations` | varchar | 60. | The same in Latin letters. |
| `legal_form_code` | varchar | Always. | Form it is a role in. Joins `legal_forms`, but for [15 codes](README.md#roles). |
| `legal_form_name` | varchar | Always. | The form as this list words it. |
| `country_code` | varchar | Always. | ISO 3166-1 country whose law has the role; 32. |
| `country` | varchar | Always. | The country in English. |
| `region_code` | varchar | 1,142. | ISO 3166-2 region whose law has the role. |
| `jurisdiction` | varchar | 1,231. | The region in words. Without a `region_code` on 89, Canada's federal forms. |
| `status` | varchar | Always. | `ACTV` on every row. |
| `created_date` | date | Always. | 2023-06-28 on every row. |
| `legislation` | varchar | Always. | The law the role is from. |
| `list_version` | varchar | Always. | `1.0.0`. |

## `duckdata.data.gleif.code_lists.registration_authorities`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registration_authority_code` | varchar | Always. | GLEIF's code. Joins `registration_authority_code` and `validation_authority_code` of `lei_entities`. |
| `name` | varchar | 1,135. Null on `RA777777`, `RA888888`, `RA999999`. | The first there is of the next four. |
| `register_name` | varchar | 668. | The register, in English. |
| `register_local_name` | varchar | 603. | The register, in its own language. |
| `organisation_name` | varchar | 1,040. | Who keeps it, in English. |
| `organisation_local_name` | varchar | 906. | Who keeps it, in its own language. |
| `website` | varchar | 1,128. | As sent: 276 start without `http`. |
| `country_codes` | varchar[] | Always; empty on the 3 special codes. | ISO 3166-1 countries it serves, in the list's order, and `EU` and `UN`, one code each. More than one on 9 codes. |
| `countries` | varchar[] | As `country_codes`. | The same in English. |
| `jurisdictions` | varchar[] | As `country_codes`. | The region it serves in each, in words, or the country again. |
| `comments` | varchar[] | Always; empty on 707. | GLEIF's remarks: what changed, or what the code is for. |
| `list_version` | varchar | Always. | `1.9`. |

## `duckdata.data.gleif.code_lists.jurisdictions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `jurisdiction_code` | varchar | Always. | ISO 3166-1 (246) or 3166-2 (78) code. Joins `lei_entities.legal_jurisdiction`. |
| `name` | varchar | Always. | In English, a region with its country: `Sharjah (United Arab Emirates)`. |
| `country_code` | varchar | Always. | First two letters of `jurisdiction_code`. |
| `jurisdiction_type` | varchar | Always. | `COUNTRY_ONLY` 235; `COUNTRY_AND_SUBDIVISION` 86, the regions and their 8 countries; `EXCEPTIONALLY_RESERVED` 2 (`EU`, `UN`); `USER_ASSIGNED_CODE` 1 (`XX`). |
| `list_version` | varchar | Always. | `1.6`. |

## `duckdata.data.gleif.code_lists.regions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `region_code` | varchar | Always. | ISO 3166-2. Joins `lei_addresses.region_code`. |
| `name_no` | bigint | Always. | As in `legal_forms`, up to 11. |
| `name` | varchar | Always. | In `language_code`, in Latin letters. |
| `language_code` | varchar | 6,154. | ISO 639-1; 101 languages. |
| `country_code` | varchar | Always. | First two letters of `region_code`; 200. |

## `duckdata.data.gleif.code_lists.countries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `country_code` | varchar | Always. | ISO 3166-1. Joins `lei_addresses.country_code`. |
| `name` | varchar | Always. | In English, as ISO words it. |

## `duckdata.data.gleif.code_lists.issuers`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `issuer_lei` | varchar | Always. | The issuer's own LEI. Joins `lei_entities.managing_lou_lei`. |
| `name` | varchar | Always. | Legal name. |
| `marketing_name` | varchar | Always. | Name it goes by. |
| `website` | varchar | Always. | Where it issues LEIs. |
| `accreditation_date` | date | Always. | Day GLEIF accredited it: 2016-12-21 to 2026-09-29. |

## `duckdata.data.gleif.code_lists.issuer_jurisdictions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `issuer_lei` | varchar | Always. | Joins `issuers`. |
| `accreditation_id` | varchar | Always. | GLEIF's id of the accreditation. |
| `country_code` | varchar | Always. | Country it is for, never a region. Two issuers have one country twice (`QA`, `EE`). |
| `accredited_as` | varchar | Always. | `FULLY/PARTIALLY CORROBORATED` 1,915, `ENTITY SUPPLIED ONLY` 66. |
| `start_date` | date | Always. | Day it began. |
| `end_date` | date | None. | Day it ended; null while it lasts. |
| `accredited_for_funds` | boolean | Always. | Whether it is for funds too: 923. |
