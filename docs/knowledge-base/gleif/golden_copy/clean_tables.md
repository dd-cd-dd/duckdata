# GLEIF golden copy: how the clean tables are derived

Why `duckdata.data.gleif.golden_copy` is nine tables, the rules that turn raw into them, how to query them safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](golden_copy_clean_data_dictionary.md); querying the tables as RDF is in [rdf.md](rdf.md). The DDL and comments are [V37](../../../../incubator/V37__data_gleif_golden_copy.sql), the build is [`dd_clean/gleif`](../../../../packages/dd_clean/src/dd_clean/gleif/), the raw tables are in the [sourcing file](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#raw-tables). Counts are of the publish of 2026-12-30 16:00 UTC. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## One table for each thing that repeats

An LEI record is a tree: one entity with any number of names, addresses, events and successors. Each thing that repeats has a table, so no row has to be taken apart and no join multiplies unseen.

| Table | Question | Key | Rows |
|---|---|---|---:|
| **`lei_entities`** | **Who has this LEI, and is it current? Start here** | `lei` | 3,544,228 |
| `lei_addresses` | Where is it registered, and where run from? | `lei`, `address_suffix` | 7,359,833 |
| `lei_names` | Which other names has it, or had it? | `lei`, `name_type`, `name_no` | 682,260 |
| `lei_events` | What happened to it? | `lei`, `event_key` | 1,398,589 |
| `lei_successors` | Which entity took its place? | `lei`, `successor_no` | 55,055 |
| `lei_other_validation_authorities` | Which further registers was it checked against? | `lei`, `authority_no` | 331,427 |
| **`lei_relationships`** | **Who owns, manages or feeds whom?** | `child_lei`, `parent_lei`, `relationship_suffix` | 495,893 |
| `lei_relationship_periods` | Since when, and by which accounts? | the relationship's, `period_type`, `period_no` | 871,417 |
| `lei_reporting_exceptions` | Why does it report no parent? | `lei`, `exception_suffix` | 6,581,284 |

They are also the tables behind the mapping [gleif.ttl](gleif.ttl), and three things about them come from [R2RML](https://www.w3.org/TR/r2rml/) and the extension that reads it:

- **`lei_` before every name.** The mapping names a table by one bare word, and `events` or `names` could be anyone's.
- **An `_iri` column beside each code** that GLEIF's ontology has a term for. A mapping cannot look a code up.
- **One publish only.** Two would give an entity two names and two statuses, which SPARQL would mix.

## Which raw row lands where

| Raw | Clean | Rule |
|---|---|---|
| `lei2` | `lei_entities` | Every record |
| `lei2`, `LegalAddress` and `HeadquartersAddress`, `OtherAddresses`, `TransliteratedOtherAddresses` | `lei_addresses` | Every address |
| `lei2`, `OtherEntityNames`, `TransliteratedOtherEntityNames` | `lei_names` | Every name but the legal one, which is in `lei_entities` |
| `lei2`, `LegalEntityEvents` | `lei_events` | Every event |
| `lei2`, `SuccessorEntity` | `lei_successors` | Every successor |
| `lei2`, `OtherValidationAuthorities` | `lei_other_validation_authorities` | Every one |
| `lei2`, `Extension` | `lei_entities` | The conformity flag, and the Spanish and French register numbers and codes. [Geocoding is left out](#deliberately-left-out) |
| `rr` | `lei_relationships` | Every record |
| `rr`, `RelationshipPeriods` | `lei_relationship_periods` | Every period |
| `repex` | `lei_reporting_exceptions` | Every record; its reasons and references are lists |

Nothing is merged and nothing dropped for being odd.

## The day an issuer meant

`entity_creation_date`, `effective_date`, `start_date` and `end_date` are calendar days, but GLEIF's format has only instants for them. Issuers send a day as its midnight, and many move it into another time zone first. `1981-07-01T18:30:00.001Z`, sent for INFOSYS LIMITED, is midnight on 2 July in India. Neither the first ten characters nor the UTC date is right for all of them.

The build takes the day as written, and the next day where both hold:

- the time written is 15:00 or later;
- the same instant in UTC is 15:00, 16:00, 18:30, 20:00, 21:00, 22:00 or 23:00: midnight in a zone from Japan's to Central Europe's.

**This is our inference, not GLEIF's rule.** Few companies are formed, and few events take effect, on a Sunday. If the rule moved days that were right, Sundays would rise; they fall to what the other rows have:

| Column | Days moved | Sundays as written | Sundays once moved | Sundays among the rest |
|---|---:|---:|---:|---:|
| `entity_creation_date` | 266,366 of 2,946,978 (9.0%) | 17.4% | 2.0% | 2.0% |
| `effective_date` | 164,268 of 1,395,127 (11.8%) | 22.8% | 2.7% | 3.3% |
| `start_date`, `end_date` | 76,741 of 1,143,227 (6.7%) | 22.8% | 5.6% | 7.5% |

Accounting periods agree. 47,587 of them are the calendar year 2025, and 13,359 of those were sent as 2024-12-31 to 2025-12-30. Of the 16,048 that were sent with a start at 23:00 UTC, 16,006 start on a 31 December as written.

- **An offset does not mean the day is right.** 166,158 of the 507,375 stamps moved carry an offset other than UTC. EQS Group, an issuer in Germany, wrote 23:00 with `+01:00` or `+02:00` on 155,319.
- **Left on the day written:** `23:59` (13,062 stamps) and `01:00+02:00` (7,862), where the day written is the likelier one.
- **Probably a day early, and left so:** about 10,000 stamps. Most are creation dates at 05:00 UTC, written `05:00Z`, `06:00+01:00` or `07:00+02:00`. There are 13,922 of them, besides 5,317 on 2016-12-31, one date repeated. By their weekdays about two thirds are a day early, and the stamp does not tell which. The rest are small groups at 22:21 UTC and `20:30+01:00`.
- **The stamp as sent** is in raw. To see it for one entity:

```sql
select entity->>'/EntityCreationDate/$' as as_sent
from duckdata.raw.gleif.golden_copy.lei2
where lei = 'HWUPKR0MPOU8FGXBT394'
qualify dense_rank() over (order by dd_as_at_date desc, dd_sourced_at desc) = 1;
```

Impossible days stay: the year 1 in `entity_creation_date` (1,171), the year 9999 in periods.

## Other rules

- **Codes stay as published.** `NULL` among them: a word GLEIF publishes for a status that does not apply, not a null.
- **An `_iri`** is the code's term in GLEIF's ontology. `legal_form_iri` is null for `8888` and `9999`, which name no form, and `group_type_iri` for `STANDALONE`.
- **Text stays as typed**, spaces included: 125 legal names start or end with one.
- **No id is null.** `n/a`, `n.a`, `N/A.` and the like in an id column become null. Other words for the same (`unknown`, `-`, `n.v.`) stay.
- **Instants** (`*_at`) are `timestamptz`, shown in the time zone of your session.
- **`_no` columns** number the items of one LEI by their content. They are part of the key, and mean neither age nor rank. An item can have another number in the next publish.
- **`event_key`** is the hash GLEIF puts in its own IRIs, of the event's type and recorded time as sent. An event that repeats both gets `-2`, `-3` and so on: 5,090 rows.
- **Suffixes** (`address_suffix`, `relationship_suffix`, `exception_suffix`) are the letters GLEIF's IRIs end in.
- **Lists are empty, never null**, where nothing was sent.
- **Lineage** is raw's, one value for all nine tables.

## Querying safely

### A country with its regions

`legal_jurisdiction` is a country, or a region of one such as `US-DE`. Count by `legal_jurisdiction_country`. The first five are `IN` 424,042, `US` 368,997, `IT` 266,405, `DE` 263,236 and `GB` 237,021.

```sql
select
    legal_jurisdiction_country,
    count(*) as entities,
    count(*) filter (where registration_status = 'ISSUED') as current_leis
from duckdata.data.gleif.golden_copy.lei_entities
group by legal_jurisdiction_country
order by entities desc
limit 5;
```

### An entity by any name it has had

`lei_entities.legal_name` is today's. This finds TD Bank, National Association (`03D0JEWFDFUS0SEEKG89`) by two names of before.

```sql
select e.lei, e.legal_name, n.name_type, n.name
from duckdata.data.gleif.golden_copy.lei_names as n
inner join duckdata.data.gleif.golden_copy.lei_entities as e on n.lei = e.lei
where n.name ilike '%peoples heritage%'
order by n.name;
```

### A parent's children

The 8 entities that Apple Inc. directly consolidates. Join `parent_lei` with a `left join`: 4 relationships name a parent that has no LEI record.

```sql
select c.lei, c.legal_name, c.legal_jurisdiction, r.relationship_status
from duckdata.data.gleif.golden_copy.lei_relationships as r
inner join duckdata.data.gleif.golden_copy.lei_entities as c on r.child_lei = c.lei
where r.parent_lei = 'HWUPKR0MPOU8FGXBT394' and r.relationship_type = 'IS_DIRECTLY_CONSOLIDATED_BY'
order by c.legal_name;
```

### What entities say of their direct parent

A current LEI names its direct parent or gives a reason for naming none, never both. Of the 2,028,770 with `ISSUED`, 90,446 name one and 1,465 say nothing.

```sql
with said as (
    select child_lei as lei, 'names a parent' as says
    from duckdata.data.gleif.golden_copy.lei_relationships
    where relationship_suffix = 'D'
    union all
    select lei, exception_reasons[1] as says
    from duckdata.data.gleif.golden_copy.lei_reporting_exceptions
    where exception_suffix = 'D'
)
select coalesce(s.says, 'nothing') as says, count(*) as entities
from duckdata.data.gleif.golden_copy.lei_entities as e
left join said as s on e.lei = s.lei
where e.registration_status = 'ISSUED'
group by all
order by entities desc;
```

### Traps

| Query | Goes wrong because | Instead |
|---|---|---|
| `legal_jurisdiction = 'US'` | It finds 26,572 of 368,997: the rest are under a state's law | `legal_jurisdiction_country = 'US'` |
| `registration_status = 'LAPSED'` for entities that are gone | The LEI was not renewed; the entity may well live | `entity_status = 'INACTIVE'` |
| `entity_status is null` | The status is the word `NULL` | `entity_status = 'NULL'` |
| Joining `lei_addresses` to an entity | At least two rows an LEI, more for 137,954 | Filter `address_suffix`: `LAL` legal, `HQL` headquarters |
| Joining several of the tables on `lei` at once | Names multiply by events by addresses | Aggregate each first, or `exists` |
| Counting children of all types together | `IS_FUND-MANAGED_BY` is most common, and is no ownership. An entity is under its direct and its ultimate parent | Filter `relationship_type` |
| No row in `lei_relationships` read as "no parent" | Most entities report none, and say why | `lei_reporting_exceptions` |
| `quantifier_amount` as a share owned | It runs from 0 to 213,800, on 11% of the rows | Nothing here gives a share |
| Ordering names or successors by `_no` | It counts by content | There is no date for either; for a change of name see `lei_events` |
| `effective_date` as the past | 361 lie after the publish | Filter it |
| Comparing two builds by `_no` | The numbers move | Compare the content |

## How it is written

`just build gleif golden_copy` reads the latest publish raw holds, builds all nine tables, checks them, then replaces them in one transaction. They are one snapshot, so no table can be named alone, and a failed check leaves all nine as they were.

```sh
just scrape --from-scratch gleif golden_copy
just build gleif golden_copy
```

`just build gleif` builds the [code lists](../code_lists/clean_tables.md) first, then these.

It takes 101 s and 8.4 GB of memory at the peak (one run, 2026-12-31): run it alone. The tables take 469 MB in 32 files, the largest 21.2 MiB. The clean tables of other sources are held as polars frames before they are written; these would take 12 GB or more, so DuckDB builds them as temporary tables, under a limit of 8 GB and 6 threads, and spills to disk past it.

A relationship or exception that GLEIF drops from its file leaves these tables with the next build. Raw keeps every publish landed.

## What a person does when a check refuses

The command logs the check, with the first rows that fail it, and exits 1 with `tables failed: golden_copy`.

| Check | Refuses | What to do |
|---|---|---|
| `one_publish` | A raw table with no current rows, or three that are not of one landing | Scrape again. A scrape lands all three together, so look for what else wrote to raw |
| `GLEIF code not in _tables.py: X` | A code the build does not know | Find `X` in the [ontology](https://github.com/GLEIF-IT/lei-rdf/tree/master/ontology), add it with the end of its IRI to `CODES` in [`_tables.py`](../../../../packages/dd_clean/src/dd_clean/gleif/_tables.py), name it in the [dictionary](golden_copy_clean_data_dictionary.md), and build again. If the ontology lacks it, that is a decision: without an IRI its rows would be missing from SPARQL answers |
| `unique_key` | A repeated key | Two raw records share a key GLEIF means to be unique. Read both before changing the key |
| `GLEIF sent $.X.Y in a form not in _tables.py` | Something that repeats (names, addresses and their lines, events and the fields they changed, successors, further registers, qualifiers, quantifiers, periods, reasons, references) in a form the build cannot read: neither one object nor an array of them, or gone from the member that wraps it. Read as none, its rows would vanish without an error | Read the record in raw: the message has its start. Change the path in `_tables.py` to where GLEIF now puts it |
| `nothing to write` | A table with no rows | As above: GLEIF has renamed a member. Compare the member names in raw with the paths in `_tables.py` |
| `column_emptied` | A column that has values in the tables being replaced and none in the new build. A first build has nothing to compare with | GLEIF has renamed or moved a member it sends once a record, which then reads as null in every row. Compare the member names in raw with the paths in `_tables.py` |
| `ends_have_leis` | More than 100 relationships whose child or parent has no LEI record. There are 4 | Look at the rows. If GLEIF's files are out of step, wait for the next publish and scrape it. If the rows are right, raise `_DANGLING` in [`_write.py`](../../../../packages/dd_clean/src/dd_clean/gleif/_write.py) |
| A not-null constraint | A column that has always been sent is missing, as when an LEI has no legal or no headquarters address | Read the record in raw. If it is right, allow the null in a new migration, and in the dictionary |

## Decisions

Three designs were written and compared: one led by RDF, one by fidelity to the source, one by the cost of running it. This is the first, with parts of the others.

| Question | Decision | Why |
|---|---|---|
| How many tables? | Nine | Twelve gave every list its own; for the reasons of an exception a list does, as 99.8% have one |
| A row per exception, or per reason? | Per exception, with the reasons in a list | Two rows for one exception count it twice, and give RDF two of one thing |
| Calendar dates: the day written, the UTC time, or the day meant? | The day meant | The day written is a day early on 9% of creation dates. A time in UTC keeps the fault and hides it |
| Correct only stamps in UTC? | No, those with an offset too | It would miss a third of them |
| Store triples? | No | The mapping makes them from the tables when asked |
| Keep earlier publishes in clean? | No | See [above](#one-table-for-each-thing-that-repeats). Raw has them |
| Write through polars, as other sources do? | No | 12 GB and more |

## Deliberately left out

- **Geocoded addresses.** GLEIF adds coordinates and a cleaned address to 2,890,730 records. They stay in `duckdata.raw.gleif.golden_copy.lei2.extension`.
- **Members with one value on every row that has them:** `NodeIDType` (`LEI`), `QualifierDimension` (`ACCOUNTING_STANDARD`), the `@uri` of the French legal category, and `gleif:Deletion` (null).
- **What a code stands for.** Names of legal forms, registers, places and issuers are in other lists of GLEIF's and tables of their own: [code_lists](../code_lists/README.md).
- **Any matching or cleaning of names, cities and register numbers.**
- **A tree of each group.** A [query with a `+`](rdf.md#children-and-theirs) gives it.
- **History.** Query raw by `dd_as_at_date`.

## Reference figures

Of the publish of 2026-12-30 16:00 UTC. A later publish moves them; no check holds them. The answers in [rdf.md](rdf.md#queries) are of the same publish.

| Figure | Value |
|---|---|
| Rows of each table | [above](#one-table-for-each-thing-that-repeats) |
| `lei_entities.entity_status` | `ACTIVE` 3,267,937, `INACTIVE` 267,100, `NULL` 9,191 |
| `lei_entities.registration_status` | `ISSUED` 2,028,770, `LAPSED` 1,238,449, `RETIRED` 267,470, `DUPLICATE` 6,550, `ANNULLED` 1,814, `PENDING_TRANSFER` 604, `PENDING_ARCHIVAL` 571 |
| `lei_entities.entity_creation_date` null | 597,250 |
| `lei_relationships.relationship_type` | `IS_FUND-MANAGED_BY` 154,204, `IS_ULTIMATELY_CONSOLIDATED_BY` 134,339, `IS_DIRECTLY_CONSOLIDATED_BY` 128,140, `IS_SUBFUND_OF` 75,756, `IS_INTERNATIONAL_BRANCH_OF` 2,029, `IS_FEEDER_TO` 1,425 |
| `lei_relationships`: children, parents | 308,003, 79,104 |
| `lei_reporting_exceptions` | direct 3,294,276, ultimate 3,287,008, of 3,303,921 entities |
| `lei_events`: entities | 766,098 |
| `lei_names`: entities | 578,143 |
| `lei_successors`: entities | 54,140 |
| `lei_relationship_periods` | relationship 495,819, accounting 263,579, filing 112,019 |
