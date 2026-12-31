# GLEIF: Global Legal Entity Identifier Foundation

[GLEIF](https://www.gleif.org/en/about/this-is-gleif) is a not-for-profit organisation, founded by the Financial Stability Board in 2014 and overseen by the regulators and authorities of the [Regulatory Oversight Committee](https://www.leiroc.org/). It runs the system behind the [Legal Entity Identifier](https://www.gleif.org/en/organizational-identity/lei-vlei/the-legal-entity-identifier-lei) (LEI), the 20-character code (ISO 17442) by which regulators and counterparties tell one legal entity from another. GLEIF does not register entities itself: some forty accredited [issuers](https://www.gleif.org/en/organizational-identity/get-an-lei-vlei/get-an-lei-find-lei-issuing-organizations) do, check each record against a business register where there is one, and renew it yearly. GLEIF joins their files and publishes them whole, three times a day: who each entity is (Level 1), and [who owns whom](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom) (Level 2), as each entity reports it. The data is an administrative register, not a survey or an estimate. It covers the entities that have an LEI, not all companies. How the data is fetched is in [sourcing](../../sourcing/gleif/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Golden Copy](#golden-copy): every LEI ever published, its entity, its parents, or why it names none; [as RDF](golden_copy/rdf.md), too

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
