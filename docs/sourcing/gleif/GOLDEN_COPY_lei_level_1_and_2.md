# Golden Copy: LEI Level 1 and Level 2

Found through GLEIF's [Golden Copy download page](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy).

Raw lake tables: `duckdata.raw.gleif.golden_copy.lei2`, `duckdata.raw.gleif.golden_copy.rr` and `duckdata.raw.gleif.golden_copy.repex`, one per file of a publish, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V36__raw_gleif_golden_copy.sql`). `just scrape --from-scratch gleif golden_copy` downloads the three files of the latest publish into `.cache/raw/gleif/golden_copy/<run>/` ([Access](#access)), then lands them in one transaction ([Landing](#landing)). `just build gleif golden_copy` turns the current publish into the nine tables of `duckdata.data.gleif.golden_copy` (`incubator/V37__data_gleif_golden_copy.sql`): [how they are derived](../../knowledge-base/gleif/golden_copy/clean_tables.md), [every column](../../knowledge-base/gleif/golden_copy/golden_copy_clean_data_dictionary.md), [as RDF](../../knowledge-base/gleif/golden_copy/rdf.md).

**Modes:** `--from-scratch` and `--if-changed`, for the latest publish or the one named: `just scrape --if-changed gleif golden_copy [20261230-1600]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). One publish a command: two are refused.

Level 1 is who is who: one record per Legal Entity Identifier (LEI), with the entity's names, addresses, legal form, status and registration. Level 2 is who owns whom: one record per relationship of a child entity to a parent, fund manager, umbrella or master fund or head office, and one for each level, direct or ultimate, at which an entity reports no accounting parent, with its reasons. GLEIF cuts all three files together three times a day and calls each cut a publish.

| File | Level | One record per | Key | Records, 2026-12-30 16:00 UTC |
|---|---|---|---|---|
| `lei2` | 1 | LEI | `LEI` | 3,544,228 |
| `rr` | 2 | relationship | start node (the child), end node (the parent), `RelationshipType` | 495,893 |
| `repex` | 2 | reporting exception | `LEI`, `ExceptionCategory` (direct or ultimate parent) | 6,581,284 |

Measured 2026-12-30 on the publish of that day's 16:00 UTC, unless dated otherwise.

## Coverage and limitations

- **Every LEI ever published:** GLEIF never deletes an LEI from the Golden Copy, whatever becomes of the entity ([manual, 1.3](https://www.gleif.org/lei-data/gleif-golden-copy/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf)). The file holds each LEI once, in its latest version, so 267,470 records are `RETIRED` and 1,238,449 `LAPSED`.
- **Current relationships only:** the manual (1, 1.3, 1.5) keeps a relationship while its record is `PUBLISHED` or `LAPSED` (its child's LEI was not renewed) and drops it otherwise. The file held 390,924 and 104,960 of those, 8 `PENDING_ARCHIVAL` and 1 `PENDING_TRANSFER`. An ended relationship or exception is just missing from the next publish: only the older landings show it.
- **Exceptions have no date and no status:** only the publishes that hold one date it.
- **One publish, three files, not one instant:** the headers of the XML files put the cut of `lei2` at 16:22, of `repex` at 16:53 and of `rr` at 17:04 UTC. A relationship enters only when its child has an LEI record (manual, 1.3), but the manual says nothing of its parent: do not expect every LEI in Level 2 to be in Level 1. Every child and every LEI of an exception was; the parents of 4 relationships were not.
- **Reported by the entity:** GLEIF validates the issuers' files against the schema only, not their content (manual, 1.9), and it adds geocoded addresses but changes nothing (1.10). Its [conformity flag](https://www.gleif.org/en/lei-data/access-and-use-lei-data/policy-conformity-flag) says whether an entity's registration is current and its parents reported, not whether the data is right.
- **Archive:** the API lists every cut-off from 2018-02-09 00:00 to 2026-12-30 16:00 but one, 2023-10-19 16:00: 9,740 publishes. The scraper reads those from 2022-03-01 00:00, where today's format versions begin: 5,297. Of the old ones, the whole `rr` files of 2022-03-01 and 2023-08-01 were read, and the start of the `repex` file of 2022-03-01 and of the `lei2` files of 2022-03-01 and 2024-01-01. Whole `lei2` and `repex` files of 2022 to 2025 are unverified.

### Short relationship files, August 2023

From 2023-07-31 00:00 to 2023-08-10 16:00 UTC the `rr` file lacks up to 30% of the relationships. Nothing refuses such a publish, as the API's own count agrees with the short file:

| Publish, UTC | `rr` records |
|---|---|
| 2023-07-30 16:00 | 401,524 |
| 2023-07-31 00:00 to 2023-08-03 16:00 | 281,243 to 281,487 |
| 2023-08-04 00:00 to 2023-08-09 16:00 | 289,438, rising to 373,918 |
| 2023-08-10 00:00 | 397,427 |
| 2023-08-11 00:00 | 402,155 |

`repex` did not rise to match, and why GLEIF's files were short is unverified. In a backfill take `20230730-1600` or `20230811-0000` instead: landing 2023-08-01 would show 30% of all relationships ending and coming back. No other publish since 2022-03-01 has 2% fewer `rr` records than the one before it, or 1% fewer `lei2` or `repex` records.

## Links

| Link | Why |
|---|---|
| [About the Golden Copy](https://www.gleif.org/en/lei-data/gleif-golden-copy) | What it is, and how it differs from the concatenated files |
| [Golden Copy and Delta Files manual, v2.3, 2026-11-03](https://www.gleif.org/lei-data/gleif-golden-copy/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf) | The authority on the API, the schedule, and what enters and leaves the files |
| [LEI-CDF 3.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format) | Schema of `lei2` |
| [RR-CDF 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format) | Schema of `rr` |
| [Reporting Exceptions 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format) | Schema of `repex` |
| [GLEIF Data Dictionary v1.2, 2025-11-18](https://www.gleif.org/lei-data/access-and-use-lei-data/gleif-data-dictionary/2025-11-18_gleif-data-dictionary_v1.2_final.pdf) | Each field under its CSV, JSON and XML name |
| [State transition and validation rules 2.8.6, 2026-09-30](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf) | What each status means and which may follow which |
| [Export changes of 2022](https://www.gleif.org/content/4_lei-data/1_access-and-use-lei-data/6_supporting-documents/GC-Export-Breaking-Changes-Documentation.html) | How the JSON and CSV changed with today's format versions |
| [Email notices](https://www.gleif.org/en/lei-data/email-notifications-on-technical-updates) | Where GLEIF announces format changes |

## Access

The [Golden Copy API](https://goldencopy.gleif.org/api/v2/golden-copies/publishes) lists each publish with the URL, size and record count of its files. A publish is named by its cut-off in UTC, `YYYYMMDD-HHMM`. The scraper asks for the name of the latest publish once, then for that name in each of `lei2`, `rr` and `repex`, so a publish that appears in between cannot mix with it; then it downloads the three full JSON files: 1.28 GB.

`{type}` is `lei2`, `rr` or `repex`. Status codes of 2026-12-30:

| Path below `https://goldencopy.gleif.org/api/v2/golden-copies/publishes` | Result | Notes |
|---|---|---|
| (none) | 200, JSON | All three types of each publish, newest first, 10 a page; `?page=2` for the next. `?date=` is ignored |
| [`/latest`](https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest) | 200, JSON | All three types of the newest publish |
| [`/{type}?per_page=100`](https://goldencopy.gleif.org/api/v2/golden-copies/publishes/lei2?per_page=100) | 200, JSON | One type, 100 publishes a page, about 33 days. What `uv run dd-scrape discover gleif golden_copy` prints |
| [`/{type}/latest`](https://goldencopy.gleif.org/api/v2/golden-copies/publishes/lei2/latest), [`/{type}/20261230-1600`](https://goldencopy.gleif.org/api/v2/golden-copies/publishes/rr/20261230-1600) | 200, JSON | One type of one publish. What a scrape reads |
| `/{type}/20261230-1600.json` | 302 to the full file | Also `.csv` and `.xml`, `latest` for the name, and `?delta=LastDay` for a delta |
| `/{type}/20261230-0300` | 404 | No publish of that name, or none yet |
| `/20261230-1600`, `/{type}/20261230` | 400 | The type and the time are both required |

`/rr/20261230-1600`, indented and with its slashes unescaped; the `csv` and `xml` files and `delta_files` are cut:

```json
{
  "data": {
    "type": "rr",
    "publish_date": "2026-12-30 16:00:00",
    "full_file": {
      "json": {
        "type": "rr",
        "format": "json",
        "record_count": 495893,
        "size": 35429638,
        "size_human_readable": "33.79 MB",
        "delta_type": "GoldenCopy",
        "url": "https://goldencopy.gleif.org/storage/golden-copy-files/2026/12/30/1319735/20261230-1600-gleif-goldencopy-rr-golden-copy.json.zip",
        "cdf_version": "RR_2.1"
      }
    }
  }
}
```

### Policy

[LEI Data Terms of Use](https://www.gleif.org/en/meta/lei-data-terms-of-use): the data is CC0, free to download and reuse.

### Keys and accounts

None needed.

### Difficulties

- `publish_date` carries no zone. It is UTC: the same response's `x-gleif-publish-date` header reads `2026-12-30T16:00:00+00:00`.
- The number before the file name in a storage URL cannot be derived. Take the URL from the API.
- No checksum is published, and the `ETag` starts with the size in hex, so it is no hash. The scraper checks the bytes received against `size` and the records read against `record_count`.
- The API and storage hosts answered about 150 requests a second apart on 2026-12-30 with no 429 and no rate-limit header. No limit for them was found in the manual, which asks people who download by hand to wait a random 1 to 120 minutes after each release (2.1).
- `goldencopy.gleif.org/robots.txt` returns 403, so it states no rules; the manual describes automated download in its section 2.2.

### Not collected

- **CSV files:** they keep the first five of a repeated element and drop the rest: 20,725 events on 11,686 entities, 992 other names on 413, 138 successors on 9 and 18 exception reasons on 6. For `097900BIBK0000115876` the event lost is the latest one. They also leave out `Extension` but for the conformity flag: geocoded addresses (2,890,730 entities), Spanish tax ids (160,469) and French business register numbers (139,679).
- **XML files:** the same content as the JSON. Compared record by record, one of the 10.6 million differed, by a leading space.
- **Delta files** (`IntraDay`, `LastDay`, `LastWeek`, `LastMonth`): they do not add up to the full file. The publish of 2026-12-29 16:00 with the `LastDay` delta of 2026-12-30 16:00 applied missed 2,754 changed conformity flags in `lei2` and 28 removals in `rr`; `repex` came out exact. The last three are kept for 31 days only.
- **[Concatenated files](https://www.gleif.org/en/lei-data/gleif-concatenated-file/about-the-concatenated-file):** the issuers' files joined unchanged, once a day, as XML. They hold non-current relationships too (684,858 records in `rr` on 2026-12-30), but may hold an LEI twice or miss an issuer's.
- **[LEI REST API](https://api.gleif.org/docs):** the same records one page at a time, at 60 requests a minute. It adds a history of changed fields per LEI.
- **[AWS mirror](https://registry.opendata.aws/lei/):** a public bucket of the same three files. Whether it is complete and current is unverified.

## Format

Each file is a zip of one member, named as the zip without `.zip`: one JSON object, UTF-8, indented.

| File | Zip, bytes | Unzipped, bytes | Records | `cdf_version` | Wrapper |
|---|---|---|---|---|---|
| `lei2` | 1,183,569,682 | 16,104,366,529 | 3,544,228 | `LEI_3.1` | `{"records":[` |
| `rr` | 35,429,638 | 1,137,938,596 | 495,893 | `RR_2.1` | `{"relations":[` |
| `repex` | 65,913,435 | 1,610,084,351 | 6,581,284 | `REPEX_2.1` | `{"exceptions":[` |

- **One object too big to read:** the whole file is one JSON object, which DuckDB refuses past `maximum_object_size`. Records are separated by `},` and `{` on lines of their own, at the margin, so the scraper cuts the stream there and has DuckDB take each piece apart ([Landing](#landing)). A newline inside a text is written `\n`, so a cut cannot fall inside one.
- **Text and attributes:** an element is an object. Its text is under `$` and its attributes under `@` names, as in `"LegalName": {"@xml:lang": "en", "$": "Fidelity Advisor Leveraged Company Stock Fund"}`. Every value is text, numbers and dates too.
- **An object or an array:** two repeated elements are a bare object when there is one and an array when there are more: `gleif:Geocoding` in `lei2` (object on 2,488,521 records, array on 402,209) and `RelationshipPeriod` in `rr` (194,324 and 301,497; 72 records have none). Every other repeated element checked is always an array.
- **Order of an array:** ten or more items come in the text order of their number: 1, 10, 2, 3. Sort events by `LegalEntityEventRecordedDate`, not by position.
- **`NULL` is a word:** `EntityStatus` is the text `NULL` on 9,191 entities and `RelationshipStatus` on 377 relationships, GLEIF's code for not applicable. Do not read it as a null.
- **Absent, not empty:** an element with nothing to say is left out. The exceptions are `"Extension": null` on 50 `lei2` records and an `Extension` of `{"gleif:Deletion": null}` on 255,767 `repex` records, which says nothing.
- **Dates:** ISO 8601 with an offset always written, but for `gleif:geocoding_date` in `Extension`, which has none. The offset is not always the same one: `Z`, `+01:00`, `+08:00`, `-06:00`, even `+00:53`, with 0 to 3 decimals. Some are out of range: `EntityCreationDate` runs from the year 1 to 2027, relationship periods from 10 to 9999.
- **Spaces:** 125 legal names start or end with one.
- **Versions:** the three `cdf_version`s have been the same since the publish of 2022-03-01 00:00. The scraper refuses another. A field can come without a new version, as the conformity flag did between 2024-01-01 and 2025-01-01 (seen in the CSV header). One below the top level, like that flag, lands inside its JSON column unannounced; a new top-level member, which no column would hold, stops the scraper.

## Raw tables

Three tables in `duckdata.raw.gleif.golden_copy`, declared by `incubator/V36__raw_gleif_golden_copy.sql` and filled by the scraper ([Landing](#landing)). Each has one column per top-level member of the record, lowercased. A member that is one text is that text; any other is its JSON as published. Nothing below the top level is renamed, typed or dropped.

| Table | Row | Source columns | Rows | Lake size |
|---|---|---|---|---|
| `duckdata.raw.gleif.golden_copy.lei2` | LEI | `lei` `varchar`; `entity`, `registration`, `extension` `json` | 3,544,228 | 690 MB |
| `duckdata.raw.gleif.golden_copy.rr` | relationship | `relationship`, `registration` `json` | 495,893 | 20 MB |
| `duckdata.raw.gleif.golden_copy.repex` | reporting exception | `lei`, `exceptioncategory` `varchar`; `exceptionreason`, `exceptionreference`, `extension` `json` | 6,581,284 | 56 MB |

- **`rr`:** the source wraps each record in a `RelationshipRecord`; its two members are the columns.
- **Nulls:** a column is null where the record has no such member: `repex.exceptionreference` on 6,578,299 rows and `repex.extension` on 6,325,517. Every `lei2` record has an `Extension`; the 50 sent as `null` hold the JSON value `null`, not an SQL null.
- **Not held:** the whitespace between JSON tokens, and the order of the records in the file. The order of keys and every value are as published.
- **Paths:** a member is reached by JSON pointer, its text under `/$`. From the current landing:

```sql
select
    lei,
    entity->>'/LegalName/$' as legal_name,
    registration->>'/RegistrationStatus/$' as registration_status
from duckdata.raw.gleif.golden_copy.lei2
where lei = 'HWUPKR0MPOU8FGXBT394'
qualify dense_rank() over (order by dd_as_at_date desc, dd_sourced_at desc) = 1;
```

### Landing

- **Together or not at all:** the three files of a publish are downloaded, checked and parsed before the lake is opened, then added to the three tables in one transaction. The tables only ever receive a publish together, so their [current landings](../../dev/ARCHITECTURE.md#landings) are always of one publish.
- **Current:** the table is the unit, and the latest publish is current: the greatest `dd_as_at_date`, then `dd_sourced_at`. An older publish landed later is held but does not become current.
- **One publish a run:** landings are told apart by their run, so a command that names two publishes is refused before any request.
- **Refused before the lake is opened:** a publish that lacks a full JSON file, another `cdf_version`, a file whose size or record count is not the API's, and any member or attribute that no column would hold, by name.
- **No resume:** a run that stops lands nothing. Run it again.
- **Cost:** 6 to 7 minutes without the download, 9 GB of memory at the peak, and 767 MB in 47 files for each publish (2026-12-30). Every landing is a full copy: monthly that is 9 GB a year, daily 280 GB. A month missed can be landed later, from the [archive](#coverage-and-limitations).

Any publish held can be read whole: the rows of its `dd_as_at_date`, the same in the three tables, with the greatest `dd_sourced_at`.

### Lineage columns

Each is one value for all the rows of a landing, the same in the three tables.

| Column | Value | Example |
|---|---|---|
| `dd_effective_date` | The UTC date of `dd_as_at_date`: a publish is a snapshot, with no period ([rule](../../dev/ARCHITECTURE.md#effective-date)) | `2026-12-30` |
| `dd_as_at_date` | The API's `publish_date`, the cut-off in UTC. Not `Last-Modified`, which differs between the three files by up to half an hour | `2026-12-30 16:00:00+00` |
| `dd_sourced_at` | The run's start, whole UTC seconds | `2026-12-30 22:28:57+00` |

- **The stamp identifies the files:** for the 90 files of 30 publishes from 2022 to 2026 the size served was the API's, and no `Last-Modified` pointed to a later upload.
- **`LastUpdateDate` is not lineage:** `repex` has none, and it does not move with every change. Of the records that changed between the publishes of 2026-12-29 and 2026-12-30 16:00, 2,868 of 12,346 in `lei2` and 309 of 1,930 in `rr` kept theirs. The latest in `lei2` is 39 minutes after its own cut-off.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Three publishes a day, cut at 00:00, 08:00 and 16:00 UTC |
| Publication lag | Usually 1 to 2 hours: files were uploaded 69 to 110 minutes after the cut-off over the 12 publishes to 2026-12-30 16:00, by `Last-Modified`. Up to 17 hours in August 2023. A publish not yet listed is a 404 |
| Late entries | Yes: a record appears in the first publish after its issuer uploads it, whatever its dates |
| Revised in place | Yes, any record at any time. Each publish holds the latest version only; 426,817 `lei2` records, 12%, were in the month's delta to 2026-12-30 16:00 |
| Removed | An LEI never; a relationship or exception when it is no longer current, without a trace in the full file |
| Change detection | `--if-changed` lands nothing when the lake holds the publish, by its cut-off. That costs one small request, or none when the publish is named |
| Vintages | Every publish stays listed, back to 2018-02-09. The manual makes no promise to keep them (none found) |
| `dd_effective_date` | The UTC date of the publish; exceptions carry no date of their own ([Lineage columns](#lineage-columns)) |
