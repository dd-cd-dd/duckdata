# Code lists: the names behind GLEIF's codes

Found through GLEIF's [code lists page](https://www.gleif.org/en/lei-data/code-lists), and for the lists that are not there its [API documentation](https://api.gleif.org/docs).

Raw lake tables: seven in `duckdata.raw.gleif.code_lists`, one per list, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V38__raw_gleif_code_lists.sql`). `just build gleif code_lists` turns them into the eight tables of `duckdata.data.gleif.code_lists` (`incubator/V39__data_gleif_code_lists.sql`): [how they are derived](../../knowledge-base/gleif/code_lists/clean_tables.md), [every column](../../knowledge-base/gleif/code_lists/code_lists_clean_data_dictionary.md).

**Modes:** `--from-scratch` and `--if-changed`, for all seven lists or those named: `just scrape --if-changed gleif code_lists [roles issuers]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)).

The [Golden Copy](GOLDEN_COPY_lei_level_1_and_2.md) states legal forms, registers, jurisdictions, regions, countries and issuers as codes. These lists say what the codes stand for. The roles are the one list whose codes no LEI record holds: they are the offices of each legal form.

| List, table and subset | Names | Source | Version | Rows |
|---|---|---|---|---:|
| `legal_forms` | Entity legal forms, ISO 20275 (ELF) | CSV | 1.6 | 4,002 |
| `roles` | Official organisational roles, ISO 5009 (OOR) | CSV | 1.0.0 | 2,409 |
| `registration_authorities` | Business registers and other authorities, the `RA` codes | CSV | 1.9 | 1,181 |
| `jurisdictions` | Legal jurisdictions an LEI record may state | CSV | 1.6 | 324 |
| `regions` | Regions, ISO 3166-2 | API | none | 5,046 |
| `countries` | Countries, ISO 3166-1 | API | none | 250 |
| `issuers` | LEI issuers, with the countries each is accredited for | API | none | 42 |

Measured 2026-12-31, unless dated otherwise.

## Links

| List | Page | File or endpoint | Changes | Standard |
|---|---|---|---|---|
| `legal_forms` | [ISO 20275 code list](https://www.gleif.org/en/lei-data/code-lists/iso-20275-entity-legal-forms-code-list) | [2026-02-19-elf-code-list-v1.6.csv](https://www.gleif.org/lei-data/code-lists/iso-20275-entity-legal-forms-code-list/2026-02-19-elf-code-list-v1.6.csv) | [v1.5 to v1.6, xlsx](https://www.gleif.org/lei-data/code-lists/iso-20275-entity-legal-forms-code-list/2026-02-19-elf-code-list-changes-from-v1.5-to-v1.6.xlsx) | [ISO 20275](https://www.iso.org/obp/ui/#iso:std:iso:20275:ed-1:v1:en), [maintenance agency](https://www.iso.org/maintenance_agencies.html#20275) |
| `roles` | [ISO 5009 code list](https://www.gleif.org/en/lei-data/code-lists/iso-5009-official-organizational-roles-code-list) | [officialorganizationalroles_v1.0.0.csv](https://www.gleif.org/lei-data/code-lists/iso-5009-official-organizational-roles-code-list/officialorganizationalroles_v1.0.0.csv) | None: the first version. [As PDF](https://www.gleif.org/lei-data/code-lists/iso-5009-official-organizational-roles-code-list/official-organizational-roles-code-list-version-1.0.pdf) | [ISO 5009](https://www.iso.org/obp/ui/#iso:std:iso:5009:ed-1:v1:en) |
| `registration_authorities` | [Registration authorities list](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list) | [2026-09-30_ra-list-v1.9.csv](https://www.gleif.org/lei-data/code-lists/gleif-registration-authorities-list/2026-09-30_ra-list-v1.9.csv) | [v1.9, xlsx](https://www.gleif.org/lei-data/code-lists/gleif-registration-authorities-list/2026-09-30_ra-list-v1.9-changelog.xlsx) | GLEIF's own |
| `jurisdictions` | [Accepted legal jurisdictions](https://www.gleif.org/en/lei-data/code-lists/gleif-accepted-legal-jurisdictions-code-list) | [gleif_acceptedjurisdictions_v1.6.csv](https://www.gleif.org/lei-data/code-lists/gleif-accepted-legal-jurisdictions-code-list/gleif_acceptedjurisdictions_v1.6.csv) | [v1.6, xlsx](https://www.gleif.org/lei-data/code-lists/gleif-accepted-legal-jurisdictions-code-list/gleif_acceptedjurisdictions_v1.6-changelog.xlsx) | [ISO 3166](https://www.iso.org/iso-3166-country-codes.html), and GLEIF's choice from it |
| `regions` | [API documentation](https://api.gleif.org/docs) | [`/regions`](https://api.gleif.org/api/v1/regions) | Not published | ISO 3166-2 |
| `countries` | The same | [`/countries`](https://api.gleif.org/api/v1/countries) | Not published | ISO 3166-1 |
| `issuers` | The same; [issuers on GLEIF's site](https://www.gleif.org/en/organizational-identity/get-an-lei-vlei/get-an-lei-find-lei-issuing-organizations) | [`/lei-issuers`](https://api.gleif.org/api/v1/lei-issuers), [`/lei-issuers/{lei}/jurisdictions`](https://api.gleif.org/api/v1/lei-issuers/029200067A7K6CH0H586/jurisdictions) | Not published | |

The file addresses are those of today's versions. The scraper reads them off the pages.

## Access

### The four CSVs

- **Found on the page:** each page links one `.csv`, in the folder of its own name, under a name that ends in the version. The names follow no pattern, so the scraper takes the link. No link to a CSV, two, or one of another form is refused.
- **Redirects:** the address answers 307 to `/media/pages/lei-data/code-lists/<list>/<hash>-<unix time>/<file>`, which may answer 307 to the same path with another time, back and forth, before a 200. 1 to 13 hops were seen. Probably two servers, each with its own copy; unverified.
- **`Last-Modified` is a cache's,** some hour of the day before for every file. It says nothing of the list ([what is used instead](#lineage-columns)).
- **Old versions are gone.** The CSVs of legal forms 1.5 and jurisdictions 1.5 answer 404 and no page links an older version, so there is nothing to backfill: an older version is in the lake only if it was landed when current.

### The three API lists

- **One response:** the scraper asks for `page[size]=10000`, more than any list has, so a list cannot change between two pages. It reads every page the API says there is all the same, and refuses a list whose pages state different totals, whose items are not as many as the total, or whose ids repeat.
- **No version and no date:** neither the body nor a header has one, but for `Date`, the time of the response.
- **Issuers are 44 requests:** the list, one for the accreditations of each of the 42, and the list again. If it changed meanwhile, nothing lands. An accreditation that changes during that minute is not noticed.
- **Limit:** 60 requests a minute, by the API documentation. The scraper waits a second before each.

### Policy

[LEI Data Terms of Use](https://www.gleif.org/en/meta/lei-data-terms-of-use): the data is CC0, free to download and reuse.

### Keys and accounts

None needed. `www.gleif.org/robots.txt` disallows addresses with a query string, which the CSVs do not need; `api.gleif.org/robots.txt` disallows nothing.

### Not collected

- **The CSVs' lists from the API** (`/entity-legal-forms`, `/registration-authorities`, `/official-organizational-roles`): the same codes, one item each (3,599, 1,138 and 2,127) with its names or countries nested, without abbreviations, changes, comments and laws.
- **`/jurisdictions`:** the 250 countries and 5,046 regions in one list, without EU, UN and XX.
- **`/lei-issuers/{lei}/fundJurisdictions`:** the accreditations that `/jurisdictions` marks `isAccreditedForFunds`, for all 42 issuers.
- **`/registration-agents`:** 78 resellers of a few issuers. No LEI record names one.
- **The xlsx and PDF** of each list, which repeat the CSV, and the change logs, which compare it with the version before.

## Format

The four CSVs are UTF-8 with every cell in quotes and no line break in one. An empty cell is an empty string. Legal forms has no byte order mark, the other three do.

- **`NA` is Namibia,** in `jurisdictions` and `registration_authorities`. Do not let a reader take it for a missing value.
- **Outer spaces,** mostly no-break ones: 20 names, 15 transliterated names, 12 languages and 3 abbreviations in `legal_forms`, 2 names in `registration_authorities`. Raw keeps them.
- **`language` is spelt in several ways** (`Portugese`). Use `language_code`.
- **`language_code` is `rs` for Serbian** on 74 rows of `roles`. `legal_forms` has the ISO 639-1 code, `sr`.
- **Several abbreviations** share a cell, parted by `;` in `legal_forms` and by `, ` in `roles`.

The API sends [JSON:API](https://jsonapi.org/): `data` is the items, each with an `id` and `attributes`, and `meta.pagination` states the total.

- **`/regions`: `name` is null on all 5,046.** The names are in `names`, a list of 1 to 11 with their languages. 96 have no language, and 10 are in their list twice.
- **`accreditedAs`** has a backslash: `FULLY\/PARTIALLY CORROBORATED`. Raw keeps it.

## Raw tables

Every column is the text as sent. A CSV column is its header, shortened to snake case; an API column is the attribute's name, lowercased. [Every column](../../knowledge-base/gleif/code_lists/code_lists_data_dictionary.md).

- **`row_no`** is the row's place in the list, from 1.
- **`version`** is that of the CSV, from its name. The API's lists have no such column.
- **`source_url`** is the address of the CSV, or the endpoint.
- **An unknown column stops the list:** a CSV with other headers or another order, or an API item with other attributes, is refused by name.

```sql
select elf_code, language_code, local_name, version, source_url
from duckdata.raw.gleif.code_lists.legal_forms
where elf_code = 'MVII'
    and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.gleif.code_lists.legal_forms)
order by row_no;
```

### Landing

- **One list, one landing:** each list is downloaded and checked whole, then lands in a transaction of its own, or not at all. A list that fails leaves the others' landings as they are, and the scrape ends with the command for those that failed.
- **One version:** all rows of a landing are of one file, or of one reading of the API.
- **`--if-changed` compares the rows,** with `version` and `source_url`, after downloading the list. If they equal the current landing nothing lands, whatever the dates say.
- **The last landing is current,** by `dd_sourced_at`. If GLEIF takes a version back and links the older file again, that file lands once more and is what readers get.
- **Lists are not compared with each other.** GLEIF issues each on its own, and they disagree: 15 legal form codes of `roles` are not in `legal_forms` ([which](../../knowledge-base/gleif/code_lists/README.md#roles)).
- **Cost:** all seven take 58 requests, under 90 seconds and 0.4 MB of lake.

### Lineage columns

Each is one value for all the rows of a landing.

| Column | CSVs | API |
|---|---|---|
| `dd_effective_date` | The UTC date of `dd_as_at_date`: a list has no period ([rule](../../dev/ARCHITECTURE.md#effective-date)) | The same |
| `dd_as_at_date` | When the file was put on GLEIF's site | The `Date` of the response; of `issuers`, that of the second reading of the list. Later than the run's start |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same |

When a CSV was put on the site is the unix time in the address that finally answers. [Kirby](https://github.com/getkirby/kirby/blob/main/src/Cms/File.php), a content system, writes a file's address so, with the time the file was last modified. That GLEIF's site is a Kirby is our inference. The two copies of a file are 33 to 109 seconds apart, and `dd_as_at_date` is that of the copy that answered.

| List | Put on the site, UTC (the earlier copy) | Date in the file's name | GLEIF's page says |
|---|---|---|---|
| `legal_forms` | 2026-02-23 08:01:35 | 2026-02-19 | February 2026 |
| `roles` | 2025-05-05 11:32:27 | none | June 2023 |
| `registration_authorities` | 2026-09-30 07:34:48 | 2026-09-30 | September 2026 |
| `jurisdictions` | 2026-11-26 09:17:19 | none | nothing |

It is the only date all four have, and like any `dd_as_at_date` an [upper bound](../../dev/ARCHITECTURE.md#what-dd_as_at_date-does-and-does-not-say): the list of roles is two years older than its file.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | No schedule. Legal forms and roles "periodically", by their pages; the other pages name no interval. The API's lists: unverified |
| Last version | Legal forms 2026-02, after 1.5 of 2023-09; registration authorities 2026-09; jurisdictions 2026-11; roles 2023-06 |
| Revised in place | A new version replaces the file, under a new name. Whether a file changes under the same name is unverified; `--if-changed` would see it |
| Removed | A legal form stays, as `INAC`. A registration authority goes: `RA000015` and `RA000912` ended 2026-09-30 and are in the change log of 1.9, not in the list. Only an older landing has them |
| Change detection | `--if-changed` downloads the list and compares its rows with the current landing |
| Vintages | None at the source. The lake keeps every version landed |
| `dd_effective_date` | The UTC date of `dd_as_at_date` ([Lineage columns](#lineage-columns)) |
