# GLEIF: Global Legal Entity Identifier Foundation

[GLEIF](https://www.gleif.org/en/about/this-is-gleif) is a not-for-profit organisation, founded by the Financial Stability Board in 2014 and overseen by the regulators and authorities of the [Regulatory Oversight Committee](https://www.leiroc.org/). It runs the system behind the [Legal Entity Identifier](https://www.gleif.org/en/organizational-identity/lei-vlei/the-legal-entity-identifier-lei) (LEI), the 20-character code (ISO 17442) by which regulators and counterparties tell one legal entity from another. GLEIF does not register entities itself: some forty accredited [issuers](https://www.gleif.org/en/organizational-identity/get-an-lei-vlei/get-an-lei-find-lei-issuing-organizations) do, check each record against a business register where there is one, and renew it yearly. GLEIF joins their files and publishes them whole, three times a day: who each entity is (Level 1), and [who owns whom](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom) (Level 2), as each entity reports it. The data is an administrative register, not a survey or an estimate. It covers the entities that have an LEI, not all companies. How the data is fetched is in [sourcing](../../sourcing/gleif/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Golden Copy](#golden-copy): every LEI ever published, its entity, its parents, or why it names none; [as RDF](golden_copy/rdf.md), too
- [Code lists](#code-lists): what the codes stand for: legal forms, registers, places and issuers, and the roles of each legal form

## Golden Copy

Nine clean tables, `duckdata.data.gleif.golden_copy`, one per thing that repeats in a record. Start with `lei_entities` and `lei_relationships`. Counts are of the publish of 2026-12-30 16:00 UTC. Overview and quirks: [golden_copy/README.md](golden_copy/README.md); how the tables are derived and queried: [clean_tables.md](golden_copy/clean_tables.md); every column: [clean data dictionary](golden_copy/golden_copy_clean_data_dictionary.md); SPARQL over them, with GLEIF's own ontology: [rdf.md](golden_copy/rdf.md).

### Clean Data: `duckdata.data.gleif.golden_copy.lei_entities`
Who is who: one row per LEI, with name, jurisdiction, legal form, status, register number and registration. 3,544,228 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_entities)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_addresses`
Where an entity is registered and where it is run from, and both in other languages or in ASCII. 7,359,833 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_addresses)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_names`
Former, trading and translated names. 682,260 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_names)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_events`
What happened to an entity: moved, renamed, merged, dissolved. 1,398,589 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_events)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_successors`
From an entity that has gone to the one in its place. 55,055 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_successors)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_other_validation_authorities`
The further registers an entity was checked against. 331,427 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_other_validation_authorities)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_relationships`
Who owns whom: one row per child, parent and type of relationship. 495,893 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_relationships)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_relationship_periods`
Since when a relationship has held, and the accounts that show it. 871,417 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_relationship_periods)

### Clean Data: `duckdata.data.gleif.golden_copy.lei_reporting_exceptions`
Who names no parent, and why: one row per LEI and level, direct or ultimate. 6,581,284 rows. [Knowledge Base](golden_copy/golden_copy_clean_data_dictionary.md#duckdatadatagleifgolden_copylei_reporting_exceptions)

### Raw Data: `duckdata.raw.gleif.golden_copy.lei2`
Who is who: one row per LEI, with names, addresses, legal form, status and registration. 3,544,228 rows. [Data dictionary](golden_copy/golden_copy_data_dictionary.md#duckdatarawgleifgolden_copylei2)

### Raw Data: `duckdata.raw.gleif.golden_copy.rr`
Who owns whom: one row per child, parent and type of relationship: consolidated by, managed by, sub-fund, feeder or branch of. 495,893 rows. [Data dictionary](golden_copy/golden_copy_data_dictionary.md#duckdatarawgleifgolden_copyrr)

### Raw Data: `duckdata.raw.gleif.golden_copy.repex`
Who names no parent, and why: one row per LEI and level, direct or ultimate. 6,581,284 rows. [Data dictionary](golden_copy/golden_copy_data_dictionary.md#duckdatarawgleifgolden_copyrepex)

### Key details
- **Counted, not modelled.** Every row is a record. The entity reports it, an issuer checks it, GLEIF validates only the format of the files it joins ([limits](../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#coverage-and-limitations)). The results of its [data quality checks](https://www.gleif.org/en/lei-data/gleif-data-quality-management) are not in the tables.
- **Three publishes a day,** each the whole state at 00:00, 08:00 or 16:00 UTC, out 1 to 2 hours later. The clean tables hold one publish, the latest built. Raw keeps every one landed, always all three files together: read its [current landing](../../dev/ARCHITECTURE.md#landings).
- **Nothing is deleted from Level 1.** 1,238,449 registrations have lapsed and 267,470 are retired. Filter on status, and see [which one](golden_copy/codes_and_identifiers.md#registration-status).
- **An ended relationship is simply gone** from the next publish. History is the difference between landings.
- **Most entities name no parent.** 495,893 relationships against 6,581,284 exceptions; the most frequent reason is that natural persons control the entity ([reasons](golden_copy/relationships_and_exceptions.md#ten-reasons)).
- **A parent is an accounting parent,** the one that consolidates the entity's accounts, not every owner or controller ([meaning](golden_copy/relationships_and_exceptions.md#a-parent-is-accounting-consolidation)).

### Usage
How many entities have each registration status? 2,028,770 are `ISSUED`, all but 453 of them `ACTIVE`. The 1,238,449 `LAPSED` are `ACTIVE` too, but for one: nobody renewed the LEI, so that is the entity's status when it was last checked.

```sql
select registration_status, entity_status, count(*) as entities
from duckdata.data.gleif.golden_copy.lei_entities
group by all
order by entities desc;
```

Who are the parents of one LEI, here Gestion Placements Desjardins inc.? Directly Desjardins Holding financier inc., ultimately the Fédération des caisses Desjardins du Québec. No row would mean that the entity names no parent: `lei_reporting_exceptions` [says why](golden_copy/relationships_and_exceptions.md#what-an-entity-can-say-of-its-parents).

```sql
select r.relationship_type, r.parent_lei, p.legal_name as parent
from duckdata.data.gleif.golden_copy.lei_relationships as r
left join duckdata.data.gleif.golden_copy.lei_entities as p on r.parent_lei = p.lei
where r.child_lei = '010PWNH4K3BLIC3I7R03'
order by r.relationship_type;
```

Which entities are under Apple Inc., at any depth? 20. This is SPARQL, through DuckDB's `rdf` extension; `gleif.ttl` is [fetched first](golden_copy/rdf.md#on-the-published-lake).

```sql
load rdf;
use duckdata.data.gleif.golden_copy;
select v_name, v_entity
from execute_sparql($$
PREFIX gleif-L1: <https://www.gleif.org/ontology/L1/>
PREFIX dd: <https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#>
SELECT ?entity ?name {
  ?entity dd:hasDirectParent+ <https://rdf.gleif.org/L1/L-HWUPKR0MPOU8FGXBT394> ;
          gleif-L1:hasLegalName ?name }
$$, 'gleif.ttl')
order by v_name;
```

## Code lists

What the codes of the Golden Copy stand for, `duckdata.data.gleif.code_lists`: eight clean tables from seven lists that GLEIF keeps apart from its records. Counts are of the lists as of 2026-12-31. Overview and quirks: [code_lists/README.md](code_lists/README.md); how the tables are derived and joined: [clean_tables.md](code_lists/clean_tables.md); every column: [clean](code_lists/code_lists_clean_data_dictionary.md) and [raw data dictionary](code_lists/code_lists_data_dictionary.md).

### Clean Data: `duckdata.data.gleif.code_lists.legal_forms`
Legal forms, ISO 20275: *Gesellschaft mit beschränkter Haftung*, with abbreviations and place. 4,002 rows, one per name of 3,599 codes. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listslegal_forms)

### Clean Data: `duckdata.data.gleif.code_lists.roles`
Official roles in each legal form, ISO 5009: *Geschäftsführer*, with the law behind it. 2,409 rows, one per name of 2,127 codes. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsroles)

### Clean Data: `duckdata.data.gleif.code_lists.registration_authorities`
Business registers and other authorities behind the `RA` codes, with the countries they serve. 1,138 rows. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsregistration_authorities)

### Clean Data: `duckdata.data.gleif.code_lists.jurisdictions`
The countries and regions a legal form can be of. 324 rows. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsjurisdictions)

### Clean Data: `duckdata.data.gleif.code_lists.regions`
States, provinces and other regions, ISO 3166-2. 6,250 rows, one per name of 5,046 codes. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsregions)

### Clean Data: `duckdata.data.gleif.code_lists.countries`
Countries, ISO 3166-1. 250 rows. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listscountries)

### Clean Data: `duckdata.data.gleif.code_lists.issuers`
The accredited issuers of LEIs. 42 rows. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsissuers)

### Clean Data: `duckdata.data.gleif.code_lists.issuer_jurisdictions`
The countries each issuer is accredited for. 1,981 rows. [Knowledge Base](code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsissuer_jurisdictions)

### Raw Data: `duckdata.raw.gleif.code_lists`
Seven tables, one per list, as sent: `legal_forms`, `roles`, `registration_authorities`, `jurisdictions`, `regions`, `countries`, `issuers`. [Data dictionary](code_lists/code_lists_data_dictionary.md)

### Key details
- **Filter `name_no = 1`** when you join `legal_forms`, `regions` or `roles`: a code can have several names, and 1 is the English one, else the first GLEIF lists.
- **Join left.** `8888` and `9999` are no legal forms, and 28 region codes have no name.
- **A name needs its place.** "Limited Liability Company" is 51 codes, "Commercial Register" 156.
- **No LEI record has a role.** The roles say which offices a legal form has, not who holds them.
- **No schedule.** GLEIF issues a new version of a list when it has one, and takes the old one down. Each row has the version it is from; `regions`, `countries` and the issuers have none, only the time they were read.

### Usage
Who is Apple Inc., in words? A "For-Profit Corporation General Stock" of California, in the state's "Business Entity Records", its LEI kept by Bloomberg.

```sql
select
    e.legal_name,
    f.name as legal_form,
    j.name as jurisdiction,
    r.name as register,
    i.marketing_name as issuer
from duckdata.data.gleif.golden_copy.lei_entities as e
left join duckdata.data.gleif.code_lists.legal_forms as f
    on e.legal_form_code = f.legal_form_code and f.name_no = 1
left join duckdata.data.gleif.code_lists.jurisdictions as j on e.legal_jurisdiction = j.jurisdiction_code
left join duckdata.data.gleif.code_lists.registration_authorities as r
    on e.registration_authority_code = r.registration_authority_code
left join duckdata.data.gleif.code_lists.issuers as i on e.managing_lou_lei = i.issuer_lei
where e.lei = 'HWUPKR0MPOU8FGXBT394';
```

Which legal forms do active Swiss entities have? 14,271 are a "Company limited by shares", 3,346 a "Limited liability company", 2,362 a "Foundation".

```sql
select f.name, count(*) as entities
from duckdata.data.gleif.golden_copy.lei_entities as e
left join duckdata.data.gleif.code_lists.legal_forms as f
    on e.legal_form_code = f.legal_form_code and f.name_no = 1
where e.legal_jurisdiction = 'CH' and e.entity_status = 'ACTIVE'
group by e.legal_form_code, f.name
order by entities desc
limit 3;
```

Which roles does a German GmbH have? Five: *Geschäftsführer*, *Gesellschafter*, *Grűnder* (GLEIF's spelling), *Liquidator* and *Mitglied des Aufsichtsrats*.

```sql
select role_code, name, legislation
from duckdata.data.gleif.code_lists.roles
where legal_form_code = '2HBR'
order by name;
```
