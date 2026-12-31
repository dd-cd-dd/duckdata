# Golden Copy: LEI Level 1 and Level 2 (`gleif/golden_copy`)

Every Legal Entity Identifier ever published, the entity it names, and the parents that entity reports or its reason for reporting none. How it is fetched: [sourcing](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md). Counts are of the publish of 2026-12-30 16:00 UTC.

An LEI is a 20-character code for one legal entity: a company, a fund, a sole trader, a public body, a foreign branch. The code itself says nothing of the entity; the record behind it does. **Level 1** is that record, who is who. **Level 2** is who owns whom: for each entity its direct and ultimate accounting parent, and for a fund its manager, umbrella and master fund, for a branch its head office.

| Aspect | Value |
|---|---|
| Unit | `lei2`: an LEI. `rr`: a child, a parent and a type. `repex`: an LEI and a level, direct or ultimate |
| Producer | The entity reports, its [issuer](codes_and_identifiers.md#issuers) checks and keeps the record, [GLEIF](https://www.gleif.org/en/about/this-is-gleif) joins and publishes |
| Tables | Clean: nine in `duckdata.data.gleif.golden_copy`; start with `lei_entities` and `lei_relationships`. Raw: `duckdata.raw.gleif.golden_copy.lei2`, `duckdata.raw.gleif.golden_copy.rr`, `duckdata.raw.gleif.golden_copy.repex` |
| Time span | A snapshot. Parents have been collected [since May 2017](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom) |
| Size | 3,544,228 LEIs, 2,028,770 of them `ISSUED`; 495,893 relationships; 6,581,284 exceptions |
| Frequency and lag | Three publishes a day, out 1 to 2 hours after their cut-off |
| Revised | Any record, at any time; a publish holds the latest version only |
| Not in it | Entities without an LEI, owners who are natural persons, shares held, financial figures, subsidiaries as the parent lists them |

## Coverage

This is a register of those who applied for an LEI, not a census of companies. Rules decide who needs one: [EU law](https://www.esma.europa.eu/sites/default/files/library/esma70-145-238_lei_briefing_note.pdf) asks it of the parties to a derivative, issuers of listed securities and investment funds, among others, and the Reserve Bank of India of [every borrower of ₹5 crore (50 million rupees) or more](https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=13153) that is not an individual. India has 348,830 of the 2,028,770 current LEIs, more than any other country. A company outside such rules need not have one, and in the UK few do: 95,182 entities of all kinds under UK law hold a current LEI, against [5,479,045 companies](https://www.gov.uk/government/statistics/incorporated-companies-in-the-uk-january-to-march-2026/incorporated-companies-in-the-uk-january-to-march-2026) on the UK's register in March 2026. A person can have one only for [a registered business](https://www.leiroc.org/publications/gls/lou_20150930-1.pdf).

**Level 2 is thinner.** Every LEI has a Level 1 record, but only 99,443 current ones, 1 in 20, name a parent that consolidates their accounts; 144,731 more name just a fund's manager, umbrella or master fund, or a branch's head office. Nearly all the others [give a reason](relationships_and_exceptions.md#ten-reasons) for naming no parent, and a parent without an LEI [cannot be named](relationships_and_exceptions.md#a-parent-is-accounting-consolidation).

## Quirks

1. **`LAPSED` is the registration, not the entity.** Nobody renewed it, so nobody checked the record since; 1,238,448 of the 1,238,449 are `ACTIVE` entities. An entity that ended is `RETIRED`. [Registration status](codes_and_identifiers.md#registration-status).
2. **`NULL` is a word.** `EntityStatus` is the text `NULL` on 9,191 rows and `RelationshipStatus` on 377: not applicable. `is null` finds none of them. [Entity status](codes_and_identifiers.md#entity-status).
3. **A missing parent is a row, not a gap.** An entity without a parent to name gives a reason at each level, in `repex`. 119,663 LEIs, mostly lapsed or retired, have neither. [What an entity can say](relationships_and_exceptions.md#what-an-entity-can-say-of-its-parents).
4. **No parent is not no owner.** The most frequent reason, `NATURAL_PERSONS`, says that people control the entity, and does not name them. [Ten reasons](relationships_and_exceptions.md#ten-reasons).
5. **A parent consolidates; it need not control, nor hold all.** The test is the parent's accounting standard. [Accounting consolidation](relationships_and_exceptions.md#a-parent-is-accounting-consolidation).
6. **The ultimate parent is reported, not computed.** 187 of 39,373 name an ultimate parent of their own, which the rules forbid. [Chains](relationships_and_exceptions.md#chains-and-cycles).
7. **Relationships can loop.** Nine pairs of entities are each other's parent, and 3,286 name themselves. A recursive query needs `union`, not `union all`. [Cycles](relationships_and_exceptions.md#chains-and-cycles).
8. **What ended is not marked, it is missing.** Relationships and exceptions leave the file; only 59 relationships are `INACTIVE`. [Periods](relationships_and_exceptions.md#periods).
9. **A day is sent as a midnight,** often of another time zone, and turned into UTC it is often the day before. [Below](#days-sent-as-midnights).
10. **A code can stand for no code.** `8888`, `9999`, `RA888888`, `RA999999` and `XX` are not a form, a register or a place. [Codes](codes_and_identifiers.md#legal-forms).
11. **`US` misses most US entities.** The jurisdiction of 342,425 of 368,997 is a state, such as `US-DE`. [Jurisdictions](codes_and_identifiers.md#jurisdictions).
12. **The conformity flag is about policy, not truth.** It says that the registration is current and the parents reported ([GLEIF](https://www.gleif.org/en/lei-data/access-and-use-lei-data/policy-conformity-flag)).
13. **Coordinates are GLEIF's, not the issuer's.** They come from a geocoder, one item per address looked up, and can be another place: read `gleif:relevance` and `gleif:mapped_city` before a point, and leave out items with `gleif:geocoding_failed`, [some of which say 0, 0](golden_copy_data_dictionary.md#lei2extension-gleifgeocoding).
14. **Names are not keys.** The 3,544,228 legal names have 3,480,047 distinct spellings, case and outer spaces aside. Join on the LEI, or on a [register and its number](codes_and_identifiers.md#registration-authorities).

How the JSON is laid out (text under `$`, one item or an array, order of an array) is in [sourcing, Format](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#format).

### Days sent as midnights

Fields that mean a day are sent as a date and time with an offset: the creation of an entity, the day an event takes effect, the ends of a period. The [rules](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf) ask for midnight, in any zone, for events (3.31) and fix no time for a creation (3.26). What the issuers send for `EntityCreationDate`:

| As written | Rows | What it does |
|---|---:|---|
| All | 2,946,978 | |
| At 00:00 | 2,285,848 | The day is the day written |
| UTC date is the day before | 1,089,772 | `2020-06-01T00:00:00+02:00` is 31 May in UTC: cast to `timestamptz`, it loses its day |
| At 15:00 or later | 274,022 | The day meant is often the next one |

Infosys Limited is written `1981-07-01T18:30:00.001Z`: midnight of 2 July in India. That this is common shows in the days of the week: 17.1% of the rows at 15:00 or later fall on a Sunday, and 2.1% if moved to the day after, against 2.0% of all others. So the first ten characters are the day for most rows, and one day early for many of those late in the day. The clean tables hold [the day meant](clean_tables.md#the-day-an-issuer-meant), by a rule of ours.

Some days are out of range: as written, 3,602 creations are before 1800 and 59 after the publish.

## Files in this directory

| File | Covers |
|---|---|
| [relationships_and_exceptions.md](relationships_and_exceptions.md) | The six types and who is the parent, reasons for naming none, periods, status, chains and cycles, with queries |
| [codes_and_identifiers.md](codes_and_identifiers.md) | The LEI, statuses, categories, jurisdictions, legal forms, registers, issuers, SIREN and CIF |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried; what to do when a check refuses; decisions |
| [golden_copy_clean_data_dictionary.md](golden_copy_clean_data_dictionary.md) | Every column of the nine clean tables, with its RDF predicate |
| [rdf.md](rdf.md) | Querying the clean tables with SPARQL: set-up, classes and predicates, queries, traps, export |
| [gleif.ttl](gleif.ttl) | The mapping from the clean tables to GLEIF's ontology, in R2RML |
| [golden_copy_data_dictionary.md](golden_copy_data_dictionary.md) | Every column and JSON path of the three raw tables |

## References

| Document | What it covers |
|---|---|
| [State transition and validation rules 2.8.6](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf) (2026-09-30) | What issuers must put in each field, and which status may follow which. The authority for most of these pages, cited as "the rules" |
| [LEI-CDF 3.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format) and its [schema](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2021-03-04_lei-cdf-v3-1.xsd) | Fields and codes of `lei2` |
| [RR-CDF 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format) and its [schema](https://www.gleif.org/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format/2021-03-04_rr-cdf-v2-1.xsd) | Fields and codes of `rr` |
| [Reporting Exceptions 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format) and its [schema](https://www.gleif.org/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format/2021-07-20_reporting-exceptions-format-v2-1.xsd) | Fields and codes of `repex` |
| [GLEIF Data Dictionary v1.2](https://www.gleif.org/lei-data/access-and-use-lei-data/gleif-data-dictionary/2025-11-18_gleif-data-dictionary_v1.2_final.pdf) (2025-11-18) | Each field in words, with what GLEIF adds |
| [Golden Copy manual v2.3](https://www.gleif.org/lei-data/gleif-golden-copy/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf) (2026-11-03) | What enters and leaves the files |
| [Questions and answers on the formats, v2.4](https://www.gleif.org/lei-data/access-and-use-lei-data/2022-02-22_cdf_questions_and_answers_v2.4.pdf) (2022-02-22) | Structure of the LEI, exceptions |
| [Policy on parents and opt-outs](https://www.leiroc.org/publications/gls/roc_20220107.pdf) (2022-01-07) | Why nine reasons became five |
| [Policy on fund relationships](https://www.leiroc.org/publications/gls/roc_20190520-1.pdf) (2019-05-20) | Managers, umbrellas, feeders |
| [Code lists](https://www.gleif.org/en/lei-data/code-lists) | Legal forms, registers, jurisdictions; in the lake as [code_lists](../code_lists/README.md) |
