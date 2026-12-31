# GLEIF code lists

`duckdata.data.gleif.code_lists` says what the codes of the [Golden Copy](../golden_copy/README.md) stand for: legal forms, registers, jurisdictions, regions, countries and LEI issuers. It also has the official roles of each legal form, which no LEI record holds. GLEIF publishes each list on its own; how they are fetched is in the [sourcing file](../../../sourcing/gleif/CODE_LISTS_names_behind_the_codes.md).

- [clean_tables.md](clean_tables.md): how the eight tables are derived, joined and checked
- [code_lists_clean_data_dictionary.md](code_lists_clean_data_dictionary.md): every column of `duckdata.data.gleif.code_lists`
- [code_lists_data_dictionary.md](code_lists_data_dictionary.md): every column of `duckdata.raw.gleif.code_lists`

Counts are of the lists as of 2026-12-31: legal forms 1.6, roles 1.0.0, registration authorities 1.9, jurisdictions 1.6. Counts of LEI records are of the publish of 2026-12-30 16:00 UTC.

## Which list names which code

| Column of `duckdata.data.gleif.golden_copy` | Join | Records without a name |
|---|---|---|
| `lei_entities.legal_form_code` | `legal_forms.legal_form_code`, with `name_no = 1` | `8888` and `9999`, 411,976: they stand for no form |
| `lei_entities.registration_authority_code`, `validation_authority_code`; `lei_other_validation_authorities.authority_code` | `registration_authorities.registration_authority_code` | `RA777777`, `RA888888`, `RA999999`: they stand for no register |
| `lei_entities.legal_jurisdiction` | `jurisdictions.jurisdiction_code` | 1, of `RE`; 4 have no code |
| `lei_addresses.region_code` | `regions.region_code`, with `name_no = 1` | 250 of 5,819,067, on 28 codes |
| `lei_addresses.country_code` | `countries.country_code` | none |
| `lei_entities.managing_lou_lei` | `issuers.issuer_lei` | none |

Every code of the first two rows is in its list.

## Legal forms

A code is one legal form of one country or region: 3,599 codes in 129 countries.

- **A form can have several names.** 277 codes do, one per official language or more: the Swiss `MVII` is *Aktiengesellschaft*, *Société anonyme*, *Società anonima* and "Company limited by shares". The English name is there only where GLEIF lists one, on 1,516 codes.
- **The same name is not the same form.** "Limited Liability Company" is 51 codes, mostly one per US state. Show `country` and `jurisdiction` beside the name.
- **`INAC` is still in use.** 151 codes are no longer to be given out; 42 of them are on 769 LEI records, none of them `ISSUED`.
- **`8888` and `9999` are no forms.** `reason` says what they mean: a code has been asked for, and the entity has no separate legal form.

## Roles

A role is an office in one legal form, such as the *Geschäftsführer* of a German GmbH. ISO 5009 numbers them so that a signature or a credential can say in which capacity a person acts. **No LEI record has a role code,** so this list joins the lake by legal form only: 239 of its 264 forms are those of 2,425,849 LEI records.

- **32 countries.** 1,040 of the 2,127 codes are for US forms, 1,016 of them of a state or the District of Columbia.
- **The same office in two forms has two codes.** Compare roles by `name`.
- **15 legal form codes are not in `legal_forms`:** `QZ85` to `QZ95`, `HLR5`, `HLR6`, `TTB4` and `9О67`, whose second character is a Cyrillic О. Each is on one role. They look like slips in a spreadsheet, a code counted up or typed in the wrong alphabet; that is our reading. They are kept as sent.
- **`HDI4SZ` is on two legal forms,** `S2E3` in English and `EPG7` in Chinese. Every other code is on one.
- **Serbian is `rs`** in `language_code`, on 74 rows. `legal_forms` has the ISO 639-1 code, `sr`.
- **It is the first version,** of June 2023, and none has followed.

## Registration authorities

An `RA` code is a business register or another authority that knows an entity: 1,138 codes.

- **Not all are business registers.** 227 are "to be used as a Validation Authority for funds", by `comments`.
- **The name needs its country.** 156 are called "Commercial Register".
- **Nine serve several countries,** `RA000189` and `RA000192` twelve each: France and its territories. The list has a row per country; the clean table has one row per code, with the countries in lists.
- **A withdrawn code is gone,** without a status or a date. `RA000015` and `RA000912` were dropped with version 1.9. No LEI record has them.

## Jurisdictions, countries and regions

Three lists, as none has all.

- **`jurisdictions`** is where a legal form may come from: 246 two-letter codes and 78 regions with a company law of their own, of which 51 in the United States. It has `EU`, `UN` and `XX`, and lacks the French territories `BL`, `GF`, `GP`, `MF`, `MQ`, `RE` and `YT`, whose law is that of France.
- **`countries`** has those seven, and not the other three. Its names are as ISO words them: "United Arab Emirates (the)".
- **`regions`** has 5,046 codes of 200 countries, in the languages of each country and in Latin letters: 1,443 codes have an English name, and `LU-LU` is "Luxemburg". 961 codes have several names.

## Issuers

The 42 organisations that GLEIF has accredited to issue LEIs, exactly those that keep the records of the Golden Copy. `issuer_jurisdictions` has 1,981 accreditations, each for one country.

- **Two issuers cover all 250 countries,** Business Entity Data and the London Stock Exchange. Ten cover one.
- **One has none:** `254900S3M4RPY4ZKHJ38`, accredited on 2026-09-29.
- **`accredited_as`** is `FULLY/PARTIALLY CORROBORATED` or `ENTITY SUPPLIED ONLY`. GLEIF's API documentation defines neither. We read them as how far the issuer can check an entity there; unverified.
- **Current only.** An issuer that loses its accreditation leaves the list, and `end_date` is null on every row.

## References

| Document | Covers |
|---|---|
| [GLEIF code lists](https://www.gleif.org/en/lei-data/code-lists) | The four published lists and what they are for |
| [Legal forms, ISO 20275](https://www.gleif.org/en/lei-data/code-lists/iso-20275-entity-legal-forms-code-list) | What the list holds, `8888` and `9999`, the last changes |
| [Official roles, ISO 5009](https://www.gleif.org/en/lei-data/code-lists/iso-5009-official-organizational-roles-code-list) | What a role is, and how codes are given |
| [Registration authorities](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list) | The register codes and their last changes |
| [Accepted legal jurisdictions](https://www.gleif.org/en/lei-data/code-lists/gleif-accepted-legal-jurisdictions-code-list) | Which jurisdictions an LEI record may state |
| [GLEIF API](https://api.gleif.org/docs) | Regions, countries, issuers and their accreditations |
| [ISO 20275](https://www.iso.org/obp/ui/#iso:std:iso:20275:ed-1:v1:en), [ISO 5009](https://www.iso.org/obp/ui/#iso:std:iso:5009:ed-1:v1:en), [ISO 3166](https://www.iso.org/iso-3166-country-codes.html) | The standards |
| [State transition and validation rules 2.8.6](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf) | How a record uses the special codes (2.2.3) and jurisdictions (3.21) |
| [ROC policy on fund relationships](https://www.leiroc.org/publications/gls/roc_20190520-1.pdf) | Linked from the registration authorities page |
