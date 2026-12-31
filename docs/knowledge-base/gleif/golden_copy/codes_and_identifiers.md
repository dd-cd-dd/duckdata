# Codes and identifiers

What the codes in `duckdata.raw.gleif.golden_copy.lei2` mean, which of them mean "none", and what joins to what. "The rules" are GLEIF's [state transition and validation rules 2.8.6](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf), by section. Counts are of the publish of 2026-12-30 16:00 UTC, 3,544,228 rows. The names of legal forms, registers, jurisdictions, regions, countries and issuers are in [`duckdata.data.gleif.code_lists`](../code_lists/README.md), from GLEIF's [code lists](https://www.gleif.org/en/lei-data/code-lists).

## The LEI

Twenty digits and capital letters, the standard ISO 17442.

| Characters | Are |
|---|---|
| 1 to 4 | A prefix that keeps the codes of different issuers apart. It has no meaning, and old ones match no issuer ([Q&A, 2.6](https://www.gleif.org/lei-data/access-and-use-lei-data/2022-02-22_cdf_questions_and_answers_v2.4.pdf)) |
| 5 to 18 | The entity's part, without meaning |
| 19 to 20 | Two check digits: with letters as numbers (A is 10, Z is 35) the whole number leaves 1 when divided by 97 |

- **Do not read the issuer off the prefix.** It is that of the current issuer on 1,986,754 rows, 56%: LEIs move between issuers. Use `/ManagingLOU/$`.
- **256 fail the check digits,** 255 of them `ANNULLED` and one `DUPLICATE`.
- **One entity, one LEI.** A second is an error, marked `DUPLICATE`, and `SuccessorLEI` names the one that stays (rules, 3.27).

## Registration status

`registration->>'/RegistrationStatus/$'`: the state of the LEI, not of the entity (rules, 2.3).

| Value | Rows | Means |
|---|---:|---|
| `ISSUED` | 2,028,770 | Current: checked when issued, and again at each yearly renewal |
| `LAPSED` | 1,238,449 | Not renewed when due. The entity was operating when last checked. Can be renewed at any time |
| `RETIRED` | 267,470 | The entity ended, by dissolution or merger. Final |
| `DUPLICATE` | 6,550 | The entity has another LEI, in `SuccessorEntity`. Final |
| `ANNULLED` | 1,814 | Issued in error. Final |
| `PENDING_TRANSFER`, `PENDING_ARCHIVAL` | 1,175 | Moving to another issuer |

`/NextRenewalDate/$` is not moved when a registration lapses, so it says since when: 1,041,640 of the lapsed ones were due before 2025-12-30. `MERGED` is in older files only; `PENDING_VALIDATION`, `CANCELLED` and `TRANSFERRED` are never published.

## Entity status

`entity->>'/EntityStatus/$'`: whether the entity operates (rules, 3.25).

| Value | Rows | Goes with |
|---|---:|---|
| `ACTIVE` | 3,267,937 | `ISSUED`, `LAPSED`, a transfer |
| `INACTIVE` | 267,100 | `RETIRED`, but for four |
| `NULL`, a word | 9,191 | `DUPLICATE` (6,550), `ANNULLED` (1,814), `ISSUED` (453), `RETIRED` (374) |

`NULL` means not applicable. The rules (3.25) foresee an `ISSUED` one for a fund that needs its LEI before it can be registered, and name Spain; in the file they are mostly Irish, Luxembourg and US funds. For entities in operation and checked, take `ACTIVE` with `ISSUED`; `ACTIVE` alone adds the lapsed.

## Categories

| `EntityCategory` | Rows | Note |
|---|---:|---|
| `GENERAL` | 3,137,180 | All that is not one of the below |
| `FUND` | 258,453 | Sub-funds have LEIs of their own |
| `SOLE_PROPRIETOR` | 138,430 | A natural person in business |
| `RESIDENT_GOVERNMENT_ENTITY` | 8,085 | `EntitySubCategory`: `LOCAL_GOVERNMENT` 5,854, `STATE_GOVERNMENT` 681, `CENTRAL_GOVERNMENT` 581, `SOCIAL_SECURITY` 199, none 770 |
| `BRANCH` | 1,990 | Same legal person as its head office, whose legal form and jurisdiction it carries (rules, 3.21, 3.24) |
| `INTERNATIONAL_ORGANIZATION` | 90 | Founded by treaty |

## Jurisdictions

`entity->>'/LegalJurisdiction/$'` is where the legal form comes from, not where the entity sits: its country differs from that of the legal address on 7,374 rows. It is a country (ISO 3166-1, 3,158,394 rows) or a subdivision (ISO 3166-2, 385,830), as GLEIF's [accepted list](https://www.gleif.org/en/lei-data/code-lists/gleif-accepted-legal-jurisdictions-code-list) has it, whose names are in [`jurisdictions`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsjurisdictions). Four rows have none.

- **Take the first two characters for a country.** `US` alone is on 26,572 of the 368,997 US rows; the others name a state.
- **Not countries:** `XX` (57), an international organisation; `UN` (25); `EU` (7) (rules, 3.21). `XK` (46) is Kosovo, by a code ISO leaves to its users.

Which jurisdictions have the most LEIs? India, 424,042, of which 348,830 are issued; the United States, 368,997, of which only 139,493 are; then Italy, Germany and the United Kingdom.

```sql
select
    left(entity->>'/LegalJurisdiction/$', 2) as country,
    count(*) as entities,
    count(*) filter (registration->>'/RegistrationStatus/$' = 'ISSUED') as issued
from duckdata.raw.gleif.golden_copy.lei2
where dd_sourced_at = (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from duckdata.raw.gleif.golden_copy.lei2
)
group by country
order by entities desc
limit 5;
```

## Legal forms

`entity->>'/LegalForm/EntityLegalFormCode/$'` is a four-character code of ISO 20275, named in [`legal_forms`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listslegal_forms), from GLEIF's [list](https://www.gleif.org/en/lei-data/code-lists/iso-20275-entity-legal-forms-code-list). A code belongs to one jurisdiction: `54M6` is the Dutch *besloten vennootschap* (170,346 rows), `2HBR` a German form (150,782). Forms of two countries that mean the same have different codes. 2,502 are in use, besides the two below.

| Code | Rows | Means | `OtherLegalForm` |
|---|---:|---|---|
| `8888` | 324,610 | The form is not in the list; its addition was asked for | In words on 322,074 |
| `9999` | 87,366 | No separate legal form; 53,600 are funds | In words on 82,668 |

## Registration authorities

`entity->>'/RegistrationAuthority/RegistrationAuthorityID/$'` names the register the entity is in, and `/RegistrationAuthorityEntityID/$` its number there. The codes are GLEIF's own, with the register's name and site in [`registration_authorities`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsregistration_authorities), from its [list](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list): `RA000407` is the Italian Business Register, `RA000463` the Dutch, `RA000598` California's. 974 are in use, besides `RA888888` and `RA999999`.

| Code | Rows | Means (rules, 2.2.3) |
|---|---:|---|
| `RA999999` | 270,735 | In no register: no number |
| `RA888888` | 4,106 | The register is not in the list yet; its name is in `OtherRegistrationAuthorityID` |
| `RA777777` | 535, only as `ValidationAuthorityID` | Checked against a law or statute, for public bodies |

- **Join on both,** the code and the number: a number alone is not unique.
- **Even both are not a key.** 3,671 pairs are on more than one LEI, 10,331 in all. 2,250 of them hold a `DUPLICATE` record, mostly beside the LEI that replaced it. Without `DUPLICATE` and `ANNULLED` 1,297 pairs are left, on 5,492 LEIs: often the sub-funds of one umbrella, as `B0032327` in Luxembourg on 48, or a placeholder.
- **Placeholders:** 1,690 numbers are a form of `n/a`; `n.v.`, `exento` and `FI0000000` occur too.
- **Numbers are as the issuer typed them,** with or without spaces, dots and leading zeros. Compare with the register's own form before a join.

Which entity is number 806592 in California's register? Apple Inc.

```sql
select
    lei,
    entity->>'/LegalName/$' as legal_name,
    registration->>'/RegistrationStatus/$' as registration_status
from duckdata.raw.gleif.golden_copy.lei2
where entity->>'/RegistrationAuthority/RegistrationAuthorityID/$' = 'RA000598'
    and entity->>'/RegistrationAuthority/RegistrationAuthorityEntityID/$' = '806592'
    and dd_sourced_at = (
        select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from duckdata.raw.gleif.golden_copy.lei2
    );
```

## SIREN and CIF

Two national numbers come in `extension`, outside the common format.

| Path | Rows | Is |
|---|---:|---|
| `extension->>'/leifr:SIREN/$'` | 139,679 | The [SIREN](https://www.insee.fr/fr/metadonnees/definition/c2047): nine digits, the French number of a business. On 139,670 of 198,131 entities of French jurisdiction. The same as the number in the register `RA000189`, without its spaces |
| `extension->>'/ext:CIF/$'` | 160,469 | The Spanish [tax number of a legal person](https://www.boe.es/buscar/act.php?id=BOE-A-2008-3580): a letter for the kind of entity, seven digits and a check character. On 160,440 of 197,959 entities of Spanish jurisdiction. 14 are a person's number instead, eight digits and a letter, nearly all on sole proprietors; one value is only `c` |

Both can be on more than one LEI (139,637 and 160,387 distinct values). The CIF is rarely the number in the register: 2,850 are.

Which LEI has the SIREN 552032534? Danone, `969500KMUQ2B6CBAF162`.

```sql
select lei, entity->>'/LegalName/$' as legal_name
from duckdata.raw.gleif.golden_copy.lei2
where extension->>'/leifr:SIREN/$' = '552032534'
    and dd_sourced_at = (
        select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from duckdata.raw.gleif.golden_copy.lei2
    );
```

## Issuers

`registration->>'/ManagingLOU/$'` is the LEI of the issuer that keeps the record, a Local Operating Unit in GLEIF's words. 42 keep all of them, and each has an LEI record of its own, so its name is a join away. [`issuers`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsissuers) has the names too, and `issuer_jurisdictions` where each may issue. The five largest: Bloomberg Finance L.P. (546,047), Ubisecure Oy (502,593), London Stock Exchange LEI Limited (298,679), EQS Group GmbH (278,695) and WM of Germany (225,702).

```sql
with landing as (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at)) as run
    from duckdata.raw.gleif.golden_copy.lei2
), issuers as (
    select registration->>'/ManagingLOU/$' as lei, count(*) as entities
    from duckdata.raw.gleif.golden_copy.lei2
    join landing on dd_sourced_at = run
    group by registration->>'/ManagingLOU/$'
)
select i.lei, e.entity->>'/LegalName/$' as issuer, i.entities
from issuers as i
join duckdata.raw.gleif.golden_copy.lei2 as e on e.lei = i.lei
join landing on e.dd_sourced_at = landing.run
order by i.entities desc
limit 5;
```
