# GLEIF golden copy: querying it as RDF

How to put SPARQL to the nine tables of `duckdata.data.gleif.golden_copy`, with DuckDB's community extension [`rdf`](https://duckdb.org/community_extensions/extensions/rdf) and the mapping [gleif.ttl](gleif.ttl). The mapping is [R2RML](https://www.w3.org/TR/r2rml/): it says which column is which predicate, and the extension turns a SPARQL query into SQL over the tables. No triples are stored. The terms are those of [GLEIF's ontology](https://github.com/GLEIF-IT/lei-rdf), version 1.1.

What the columns mean is in the [clean data dictionary](golden_copy_clean_data_dictionary.md), why the tables have this shape in [clean_tables.md](clean_tables.md). Answers are of the publish of 2026-12-30 16:00 UTC, with DuckDB 2.0.1 and `rdf` 2.9.0. Times are of a lake whose catalog is on the same disk: a second or less, unless one is given. Where the catalog is remote, [every query takes longer](#on-a-local-lake).

## Set up

### On the published lake

Two things differ from a SQL query. The extension reads a mapping from a local file only, so fetch it first. And the mapping has bare table names, so `use` the schema.

```sql
install rdf from community;
load rdf;
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);
copy (select content from read_text('https://docs.mallard.fish/knowledge-base/gleif/golden_copy/gleif.ttl'))
to 'gleif.ttl' (format csv, header false, quote '', escape '', delimiter '');
use duckdata.data.gleif.golden_copy;
```

Now `execute_sparql(query, mapping)` is a table. Who has the LEI `HWUPKR0MPOU8FGXBT394`? `Apple Inc.`, active, under the law of California (`US-CA`).

```sql
select v_name, v_status, v_jurisdiction
from execute_sparql($$
PREFIX gleif-base: <https://www.gleif.org/ontology/Base/>
PREFIX gleif-L1: <https://www.gleif.org/ontology/L1/>
SELECT ?name ?status ?jurisdiction {
  ?record gleif-L1:LEI "HWUPKR0MPOU8FGXBT394" ; gleif-L1:identifiesAndRecords ?e .
  ?e gleif-L1:hasLegalName ?name ; gleif-base:hasEntityStatus ?status ;
     gleif-base:hasLegalJurisdiction ?jurisdiction }
$$, 'gleif.ttl');
```

Over https the first of these queries took 0.8 s and the `attach` 1.7 s, the 20 entities [under Apple](#children-and-theirs) 1 s, and each 0.1 s when asked again (2026-12-31, one machine).

### On a local lake

From the repo root the mapping is a file already, and the lake is attached as `lake`:

```python
from duckdata import open_lake

with open_lake() as con:
    con.execute("install rdf from community; load rdf; use lake.data.gleif.golden_copy")
    rows = con.execute(
        "from execute_sparql($query, $mapping)",
        {
            "query": "SELECT ?name { <https://rdf.gleif.org/L1/L-HWUPKR0MPOU8FGXBT394> "
            "<https://www.gleif.org/ontology/L1/hasLegalName> ?name }",
            "mapping": "docs/knowledge-base/gleif/golden_copy/gleif.ttl",
        },
    ).fetchall()
```

The queries below name the mapping `gleif.ttl` and the lake `duckdata`. On a local lake, write the mapping's path from the repo root, `docs/knowledge-base/gleif/golden_copy/gleif.ttl`, wherever `'gleif.ttl'` stands (the macro, `sparql_to_sql` and the export), and swap the prefix `duckdata.` for `lake.`.

This lake's catalog is a remote Postgres, and the extension asks it about the tables for every query. So each query below takes 5 to 7 s here, however little it reads, and [everything about one entity](#everything-about-one-entity) 12 s (2026-12-30).

### Prefixes

Every prefix a query here needs, kept in a variable, and a macro that puts them before a query. The queries below use both.

```sql
set variable prefixes = $$
PREFIX gleif-base: <https://www.gleif.org/ontology/Base/>
PREFIX gleif-L1: <https://www.gleif.org/ontology/L1/>
PREFIX gleif-L2: <https://www.gleif.org/ontology/L2/>
PREFIX gleif-repex: <https://www.gleif.org/ontology/ReportingException/>
PREFIX country: <https://www.omg.org/spec/LCC/Countries/ISO3166-1-CountryCodes-Adjunct/>
PREFIX region: <https://www.omg.org/spec/LCC/Countries/ISO3166-2-SubdivisionCodes-Adjunct/>
PREFIX lcc-cr: <https://www.omg.org/spec/LCC/Countries/CountryRepresentation/>
PREFIX elf: <https://rdf.gleif.org/EntityLegalForm/ELF->
PREFIX lei: <https://rdf.gleif.org/L1/L->
PREFIX dd: <https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
$$;
create or replace temp macro sparql(query) as table
from execute_sparql(getvariable('prefixes') || query, 'gleif.ttl');
```

### Where it does not work

The [lake console](https://console.mallard.fish) and the notebooks run DuckDB in the browser. Its browser build, tested under Node, finds no mapping file, so there is no SPARQL there. `sparql_to_sql(query, mapping)`, run elsewhere, gives the SQL of a query. That SQL needs the `use` but not the extension:

```sql
select sparql_to_sql(getvariable('prefixes') || 'SELECT ?name { lei:HWUPKR0MPOU8FGXBT394 gleif-L1:hasLegalName ?name }',
    'gleif.ttl');
```

## The graph

An entity and its LEI are two things: the company has a name and an address, its LEI record a status and a renewal date. A relationship is a thing too, with a record of its own.

```mermaid
flowchart LR
    record["LEI record<br/>L-{lei}-LEI"] -- identifiesAndRecords --> entity["Entity<br/>L-{lei}"]
    entity -- "dd:hasDirectParent<br/>dd:hasUltimateParent" --> parent["Entity"]
    relationship["Relationship<br/>R-{child}-{parent}-{suffix}"] -- hasChild --> entity
    relationship -- hasParent --> parent
    relrecord["Its record<br/>...-REC"] -- records --> relationship
    exception["Exception<br/>X-{lei}-{D or U}"] -- hasReportingEntity --> entity
    entity -- hasLegalAddress --> address["Address"]
    entity -- hasEvent --> event["Event"]
    entity -- hasRegistrationIdentifier --> register["Register entry<br/>BID-{register}-{id}"]
```

### IRIs and classes

`L1/` stands for `https://rdf.gleif.org/L1/` and `L2/` for `https://rdf.gleif.org/L2/`. These IRIs are names, not addresses: three entities' tried in 2026 answered 404. They follow the patterns of [GLEIF's converter](https://github.com/GLEIF-IT/lei-rdf/tree/master/code), but for four things. It writes the MD5 of a register id that is not a number (46% of them), where we keep the id, as [GLEIF's sample file](https://github.com/GLEIF-IT/lei-rdf/blob/master/ontology/sample/L1Data.ttl) does. It gives a headquarters whose first line is that of the legal address (82% of entities) the legal address, `-LAL`, and likewise in another language or in ASCII; we keep both, as the rest can differ. It gives a period no IRI. And it gives events of one type and time one IRI, where ours end in `-2` and so on.

| Thing | IRI | Class |
|---|---|---|
| Entity | `L1/L-{lei}` | `gleif-L1:RegisteredEntity`, and its category: `gleif-L1:GeneralEntity`, `Fund`, `SoleProprietor`, `Branch`, `InternationalOrganization` or `ResidentGovernmentEntity`; a government entity with a known kind also `CentralGovernment`, `StateGovernment`, `LocalGovernment` or `SocialSecurity` |
| LEI record | `L1/L-{lei}-LEI` | `gleif-L1:LegalEntityIdentifier`, `gleif-L1:LegalEntityIdentifierRegistryEntry` |
| Address | `L1/L-{lei}-{address_suffix}` | `gleif-base:PhysicalAddress` |
| Entry in a business register | `L1/BID-{register code}-{id}` | `gleif-L1:BusinessRegistryIdentifier` |
| Event | `L1/L{lei}-E{event_key}`, with no hyphen after the `L` | `gleif-L1:LegalEntityEvent` |
| Group of events | `L1/L-{lei}-EG{group_id}` | `gleif-L1:LegalEntityEventGroup` |
| Relationship | `L2/R-{child_lei}-{parent_lei}-{relationship_suffix}` | `gleif-L2:DirectConsolidation`, `UltimateConsolidation`, `InternationalBranchRelationship`, `FundManagementRelationship`, `SubFundRelationship` or `FeederMasterFundRelationship` |
| Its record | the relationship's, then `-REC` | `gleif-L2:LegalEntityRelationshipRecord` |
| Period | the relationship's, then `-{period_type}-{period_no}` | `gleif-base:Period` |
| Reporting exception | `https://rdf.gleif.org/ReportingException/X-{lei}-{exception_suffix}` | `gleif-repex:DirectConsolidationReportingException` or `UltimateConsolidationReportingException` |
| Country, region | `country:US`, `region:US-CA`, from OMG's [Languages, Countries and Codes](https://www.omg.org/spec/LCC/) | none |

### Predicates

All of them. The [dictionary](golden_copy_clean_data_dictionary.md) gives the column behind each.

| Of | Predicate | Leads to |
|---|---|---|
| Entity | `gleif-L1:hasLegalName`, `hasPreviousLegalName`, `hasTradingOrOperatingName`, `hasAlternativeLanguageLegalName`, `hasPreferredASCIITransliteratedLegalName`, `hasAutoASCIITransliteratedLegalName` | text |
| | `gleif-base:hasLegalJurisdiction` | a country or a region |
| | `gleif-L1:hasLegalForm`; `gleif-L1:hasLegalFormText` | `elf:` and the ISO 20275 code; text |
| | `gleif-base:hasEntityStatus` | `gleif-base:EntityStatusActive`, `EntityStatusInactive`, `EntityStatusNull` |
| | `gleif-base:hasEntityCreationDate` | `xsd:date` |
| | `gleif-L1:hasLegalAddress`, `hasHeadquartersAddress`; in another language `hasAlternativeLanguageLegalAddress`, `hasAlternativeLanguageHeadquartersAddress`; in ASCII `hasPreferredASCIITransliteratedLegalAddress`, `hasAutoASCIITransliteratedLegalAddress`, `hasPreferredASCIITransliteratedHeadquartersAddress`, `hasAutoASCIITransliteratedHeadquartersAddress` | an address |
| | `gleif-L1:hasRegistrationIdentifier` | its entry in a business register |
| | `gleif-base:hasSuccessor`; `gleif-base:hasSuccessorName` | an entity; text, where the successor has no LEI |
| | `gleif-base:hasEvent` | an event |
| | [`dd:hasDirectParent`](#hasDirectParent), [`dd:hasUltimateParent`](#hasUltimateParent) | an entity |
| LEI record | `gleif-L1:LEI` | the 20 characters |
| | `gleif-L1:identifiesAndRecords` | the entity |
| | `gleif-base:hasRegistrationStatus` | `gleif-L1:RegistrationStatusIssued`, `RegistrationStatusLapsed` and so on |
| | `gleif-base:hasInitialRegistrationDate`, `hasLastUpdateDate`, `hasNextRenewalDate` | `xsd:dateTime` |
| | `gleif-L1:hasManagingLOU` | the issuer, an entity |
| | `gleif-L1:hasValidationSources` | `gleif-L1:ValidationSourceKindFullyCorroborated` and so on |
| | `gleif-L1:hasValidationIdentifier`, `hasOtherValidationIdentifier` | the register entry it was checked against |
| | [`dd:conformityFlag`](#conformityFlag) | text |
| Address | `gleif-base:hasAddressLine1`, `hasAddressLine2`, `hasAddressLine3`, `hasAddressLine4`, `hasAddressNumber`, `hasAddressNumberWithinBuilding`, `hasMailRouting`, `hasCity`, `hasPostalCode` | text |
| | `gleif-base:hasRegion`, `gleif-base:hasCountry` | a region, a country |
| Region | `lcc-cr:isSubregionOf` | its country |
| Register entry | `gleif-L1:hasEntityID` | the id |
| | `gleif-L1:hasRegisteredAuthority` | `https://rdf.gleif.org/RegistrationAuthority/` and the register's code |
| Event | `gleif-base:hasEventKind`, `hasEventStatus` | `gleif-L1:LegalEntityEventKindDissolution` and so on; `gleif-L1:LegalEntityEventStatusCompleted` and so on |
| | `gleif-base:hasEffectiveDate`; `gleif-base:hasRecordedDate` | `xsd:date`; `xsd:dateTime` |
| Event, relationship record | `gleif-base:hasValidationDocuments`; `gleif-base:hasValidationReference` | `gleif-base:ValidationDocumentsKindAccountsFiling` and so on; text |
| Group of events | `gleif-L1:hasLegalEntityEventGroupKind`; `gleif-L1:hasGroupedEvent` | `gleif-L1:LegalEntityEventGroupKindReverseTakeover` and so on; an event |
| Relationship | `gleif-L2:hasChild`, `gleif-L2:hasParent` | an entity |
| | `gleif-L2:hasRelationshipStatus` | `gleif-L2:RelationshipStatusActive`, `RelationshipStatusInactive`, `RelationshipStatusNull` |
| | `gleif-L2:hasAccountingStandard` | `gleif-L2:AccountingStandardIFRS` and so on |
| | `gleif-L2:hasRelationshipPeriod` | a period |
| Relationship record | `gleif-base:records` | the relationship |
| | `gleif-base:hasRegistrationStatus` | `gleif-L2:RegistrationStatusPublished` and so on: `gleif-L2`, not `gleif-L1` |
| | `gleif-base:hasInitialRegistrationDate`, `hasLastUpdateDate`, `hasNextRenewalDate`, `gleif-L1:hasManagingLOU` | as for an LEI record |
| | `gleif-L2:hasValidationSources` | `gleif-L1:ValidationSourceKindFullyCorroborated` and so on |
| | `gleif-L2:hasAccountingPeriod`, `gleif-L2:hasDocumentFilingPeriod` | a period |
| Period | `gleif-base:hasStart`, `gleif-base:hasEnd` | `xsd:date` |
| Exception | `gleif-repex:hasReportingEntity` | the entity |
| | `gleif-repex:hasExceptionReason` | `gleif-repex:ExceptionReasonKindNaturalPersons` and so on |
| | `gleif-repex:hasExceptionReference` | text |

The IRI of a code stands beside it in its table, and cannot be guessed from it (`NO_LEI` is `ExceptionReasonKindNoLEI`). To list the ones of a column:

```sql
select distinct registration_status, registration_status_iri from lei_entities order by all;
```

### Our own predicates

GLEIF's ontology has no term for three things a query wants. Ours are under `https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#`, which is this page.

<a id="hasDirectParent"></a>**`dd:hasDirectParent`**: from an entity to the entity that directly consolidates it in its accounts. One edge per `IS_DIRECTLY_CONSOLIDATED_BY` relationship, 128,140 in all, whatever its status: all but 23 are `ACTIVE`. In this publish no child has two.

<a id="hasUltimateParent"></a>**`dd:hasUltimateParent`**: from an entity to the highest entity that consolidates it. One edge per `IS_ULTIMATELY_CONSOLIDATED_BY` relationship, 134,339 in all, whatever its status: all but 40 are `ACTIVE`. The child reports it; it is not worked out from the direct parents.

<a id="conformityFlag"></a>**`dd:conformityFlag`**: from an LEI record to GLEIF's [policy conformity flag](https://www.gleif.org/en/lei-data/access-and-use-lei-data/policy-conformity-flag), as text: `CONFORMING`, `NON_CONFORMING` or `NOT_APPLICABLE`. It says whether the registration is current and the parents are reported, and not how good the data is.

The first two are there because a property path (`dd:hasDirectParent+`) needs an edge from entity to entity, and GLEIF has a relationship in between. Its status, period and standard are on that relationship.

### Not in the graph

Some columns have no predicate, and are for SQL: the quantifiers of a relationship, the fields an event changed and its place in a group, the language of a name or address, the registers given in words and the numbers in them (`RA888888`, `RA777777`), the SIREN, CIF, French legal category and industry codes, the French fund columns, and the `dd_*` lineage. The extension cannot give a text the language its row names.

`gleif-base:hasEntityCreationDate`, `hasEffectiveDate`, `hasStart` and `hasEnd` are `xsd:date`, where the ontology says `xsd:dateTime`. A day is [all that is meant](clean_tables.md#the-day-an-issuer-meant).

## Queries

### By jurisdiction and legal form

Active Swiss entities by form: `MVII` 14,271, `3EKS` 3,346, `2JZ4` 2,362. What a code stands for is in [`legal_forms`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listslegal_forms), for SQL: the code lists are not in the graph.

```sql
select v_form, v_n
from sparql($$
SELECT ?form (COUNT(?e) AS ?n) {
  ?e gleif-base:hasLegalJurisdiction country:CH ; gleif-L1:hasLegalForm ?form ;
     gleif-base:hasEntityStatus gleif-base:EntityStatusActive }
GROUP BY ?form ORDER BY DESC(?n) LIMIT 3 $$);
```

### A country with its regions

A jurisdiction is a country or a region, and in the US mostly a state. All of the US is 368,997 entities. `country:US` alone finds 26,572: the other 342,425 are under a state's law. The `?` after `isSubregionOf` is what takes both.

```sql
from sparql($$
SELECT (COUNT(?e) AS ?n) { ?e gleif-base:hasLegalJurisdiction/lcc-cr:isSubregionOf? country:US } $$);
```

An address always has its country (`gleif-base:hasCountry`), and four in five have a region. 244,365 addresses name a region of China.

```sql
from sparql($$
SELECT (COUNT(*) AS ?n) { ?a gleif-base:hasRegion/lcc-cr:isSubregionOf country:CN } $$);
```

### Parents

The direct and the ultimate parent of one entity: Desjardins Holding financier (`549300COKYB5EGSU1838`) and the Fédération des caisses Desjardins (`549300B2Q47IR0CR5B54`).

```sql
select v_d, v_u
from sparql($$
SELECT ?d ?u {
  lei:010PWNH4K3BLIC3I7R03 dd:hasUltimateParent ?u .
  OPTIONAL { lei:010PWNH4K3BLIC3I7R03 dd:hasDirectParent ?d } } $$);
```

### Children, and theirs

Apple Inc. is the direct parent of 8 entities.

```sql
select v_c, v_name
from sparql($$
SELECT ?c ?name { ?c dd:hasDirectParent lei:HWUPKR0MPOU8FGXBT394 ; gleif-L1:hasLegalName ?name } $$);
```

With a `+` the path goes down to any depth: 20 entities under Apple. Under `254900MO76FZNAPTU278` it is 40, all direct children. A loop in the data does not make it run on.

```sql
from sparql($$ SELECT ?c { ?c dd:hasDirectParent+ lei:HWUPKR0MPOU8FGXBT394 } $$);
from sparql($$ SELECT ?c { ?c dd:hasDirectParent+ lei:254900MO76FZNAPTU278 } $$);
```

### Siblings

Pairs of entities with the same direct parent, each counted both ways round: 2,746,534. 2 s.

```sql
from sparql($$
SELECT (COUNT(*) AS ?n) { ?a dd:hasDirectParent ?p . ?b dd:hasDirectParent ?p FILTER(?a != ?b) } $$);
```

### The largest groups

Parents by the entities that name them as ultimate parent: Morgan Stanley 1,023, Bank of America 760, Citigroup 748. This one tests the status of the relationship, so it goes over the relationship and not over `dd:hasUltimateParent`.

```sql
select v_name, v_n
from sparql($$
SELECT ?p ?name (COUNT(DISTINCT ?c) AS ?n) {
  ?r a gleif-L2:UltimateConsolidation ; gleif-L2:hasChild ?c ; gleif-L2:hasParent ?p ;
     gleif-L2:hasRelationshipStatus gleif-L2:RelationshipStatusActive .
  ?p gleif-L1:hasLegalName ?name }
GROUP BY ?p ?name ORDER BY DESC(?n) LIMIT 3 $$);
```

### Why no parent is given

Reasons for reporting no direct parent, 10 of them: `NaturalPersons` 1,255,688, `NonConsolidating` 1,127,149, `NoKnownPerson` 677,748, `NoLEI` 128,620, `NonPublic` 110,301, then five that the ontology marks as [deprecated](https://github.com/GLEIF-IT/lei-rdf/blob/master/ontology/ReportingException.ttl). 2 s.

```sql
select v_reason, v_n
from sparql($$
SELECT ?reason (COUNT(?x) AS ?n) {
  ?x a gleif-repex:DirectConsolidationReportingException ; gleif-repex:hasExceptionReason ?reason }
GROUP BY ?reason ORDER BY DESC(?n) $$);
```

### Lapsed registrations

LEIs not renewed, by jurisdiction: `GB` 119,512, `CN` 96,365, `ES` 79,800. The status is the record's, the jurisdiction the entity's.

```sql
select v_j, v_n
from sparql($$
SELECT ?j (COUNT(?e) AS ?n) {
  ?r gleif-base:hasRegistrationStatus gleif-L1:RegistrationStatusLapsed ; gleif-L1:identifiesAndRecords ?e .
  ?e gleif-base:hasLegalJurisdiction ?j }
GROUP BY ?j ORDER BY DESC(?n) LIMIT 3 $$);
```

### By register number

Who is number 806592 in California's register (`RA000598`)? Apple Inc. An id with a space or a slash is percent-encoded in the IRI.

```sql
from sparql($$
SELECT ?e { ?e gleif-L1:hasRegistrationIdentifier <https://rdf.gleif.org/L1/BID-RA000598-806592> } $$);
```

### Everything about one entity

11 rows for Apple. This stands in for `DESCRIBE`.

```sql
select v_p, v_o from sparql($$ SELECT ?p ?o { lei:HWUPKR0MPOU8FGXBT394 ?p ?o } $$);
```

### Back to SQL

An entity's IRI ends in its LEI, so an answer joins any table that has one. The register numbers of the 20 entities under Apple:

```sql
select e.lei, e.legal_name, e.registration_authority_code, e.registration_authority_entity_id
from sparql($$ SELECT ?c { ?c dd:hasDirectParent+ lei:HWUPKR0MPOU8FGXBT394 } $$) as s
inner join lei_entities as e on e.lei = right(s.v_c, 20)
order by e.legal_name;
```

## Traps

- **Read a result by column name, never by position.** The columns are `v_` and the variable. Where a pattern's outermost part is an `OPTIONAL` or a `UNION` they can come in the pattern's order, not the `SELECT`'s: the query on parents above gives `v_u`, then `v_d`. An outer `select v_d, v_u from` settles it.
- **Every result is text**, counts included. Cast before you sort or add: `v_n::bigint`.
- **A misspelt predicate gives no rows and no error.** So does a class above the ones listed, such as `gleif-L2:AccountingConsolidation`: the extension does no reasoning.
- **The same repeating predicate twice on one unknown subject is read as one, and the answer is wrong without an error.** Exceptions with both of two reasons are 11,625, but `?x gleif-repex:hasExceptionReason A , B` finds 0. So does `?e gleif-base:hasEvent ?a . ?e gleif-base:hasEvent ?b` with a kind for each. Ask for the second in a `FILTER EXISTS`:

  ```sql
  from sparql($$
  SELECT (COUNT(?x) AS ?n) {
    ?x gleif-repex:hasExceptionReason gleif-repex:ExceptionReasonKindNaturalPersons
    FILTER EXISTS { ?x gleif-repex:hasExceptionReason gleif-repex:ExceptionReasonKindNoKnownPerson } } $$);
  ```

  Where the second thing is wanted in the answer too, give each a `{ SELECT ?e ?a { ... } }` of its own. This holds for every predicate that can repeat: names other than the legal one, events and the events of a group (`gleif-L1:hasGroupedEvent`), successors, further registers (`gleif-L1:hasOtherValidationIdentifier`), exception reasons and references, accounting standards, accounting periods. With a known subject (`lei:...`) both are found.
- **Two variables on one repeating predicate of a known subject multiply.** `lei:03D0JEWFDFUS0SEEKG89` has 6 former names, and `gleif-L1:hasPreviousLegalName ?a , ?b` gives 36 rows.
- **Go from entity to entity by `dd:hasDirectParent` and `dd:hasUltimateParent`.** The query on siblings over two relationships that share a `gleif-L2:hasParent` ran out of 4 GB of memory and 18 GB of disk.
- **Type a date.** `FILTER(?d >= "2026-12-01"^^xsd:date)` finds 1,545 entities formed since; without `^^xsd:date` it finds none, and says nothing.
- **A creation, effective, start or end date is an `xsd:date`.** As the object of a pattern `"1977-01-03"^^xsd:date` finds 40 entities, and the `xsd:dateTime` of that midnight none. A `FILTER` takes either.
- **Compare an instant in a `FILTER`**: `FILTER(?due < "2026-12-31T00:00:00Z"^^xsd:dateTime)`. As the object of a pattern it matches only as written here, in UTC with three decimals: `"2027-03-08T17:27:20.923Z"^^xsd:dateTime`.
- **Put an IRI in the pattern, not in a `FILTER`.** `FILTER(?e = lei:...)` is right but reads every row: 1.5 s against 0.1 s.
- **A register entry can belong to several entities.** 3,605 are the registration of two or more; the most shared, with 57 and 48, stand for a fund and its parts. Some ids are no number at all: `unknown` or `-`, typed for want of one, joins entities that have nothing in common. `n/a` is left out.
- **`country:US` is not all of the US**, nor `country:CA` all of Canada (22,894 of 60,080): [take the regions too](#a-country-with-its-regions).
- **Never leave `?s ?p ?o` all unbound.** It reads every table once for each predicate.
- **Keep one table of each name attached.** The extension looks up a column's `NOT NULL` by the table's bare name, in every schema. A `lei_entities` of your own elsewhere, with columns that are `NOT NULL`, can add rows that should not be there (seen with `rdf` 2.9.0).
- **`CONSTRUCT` and `DESCRIBE` are refused.** To get triples, [export](#export).
- **One snapshot.** The tables hold the latest publish built. Earlier ones are in `duckdata.raw.gleif.golden_copy`, for SQL only.

## Export

`COPY` with the format `r2rml` writes the triples to a file. It opens a connection of its own, which does not know the `use`, so give it views in memory with the names of the tables. They also choose what goes in: here the entities whose LEI starts with `5493001`.

```sql
use memory;
create view lei_entities as
from duckdata.data.gleif.golden_copy.lei_entities where lei like '5493001%';
create view lei_addresses as
from duckdata.data.gleif.golden_copy.lei_addresses where lei like '5493001%';
create view lei_names as
from duckdata.data.gleif.golden_copy.lei_names where lei like '5493001%';
create view lei_events as
from duckdata.data.gleif.golden_copy.lei_events where lei like '5493001%';
create view lei_successors as
from duckdata.data.gleif.golden_copy.lei_successors where lei like '5493001%';
create view lei_other_validation_authorities as
from duckdata.data.gleif.golden_copy.lei_other_validation_authorities where lei like '5493001%';
create view lei_relationships as
from duckdata.data.gleif.golden_copy.lei_relationships where child_lei like '5493001%';
create view lei_relationship_periods as
from duckdata.data.gleif.golden_copy.lei_relationship_periods where child_lei like '5493001%';
create view lei_reporting_exceptions as
from duckdata.data.gleif.golden_copy.lei_reporting_exceptions where lei like '5493001%';
copy (select 1) to 'gleif.nt' (format r2rml, mapping 'gleif.ttl');
```

These 14,974 entities make 772,509 triples, all distinct, in 3 s and 130 MB (18 s with the remote catalog). `from read_rdf('gleif.nt')` reads them back. The whole graph would be about 180 million triples and 30 GB of text, by proportion; it has not been exported, and we publish no copy.
