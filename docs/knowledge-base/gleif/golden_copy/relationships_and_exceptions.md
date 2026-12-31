# Relationships and reporting exceptions

What a row of `duckdata.raw.gleif.golden_copy.rr` and of `duckdata.raw.gleif.golden_copy.repex` states, and how to follow a chain of parents. "The rules" are GLEIF's [state transition and validation rules 2.8.6](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf), by section. Counts are of the publish of 2026-12-30 16:00 UTC. Every column: [data dictionary](golden_copy_data_dictionary.md#duckdatarawgleifgolden_copyrr).

## Six types

A relationship points from the entity that reports it, `StartNode`, to the one above it, `EndNode`: the end node is always the parent. The key is the start node and the type, so an entity names one parent of a type.

| `RelationshipType` | Start node | End node | Rows | End nodes |
|---|---|---|---:|---:|
| `IS_FUND-MANAGED_BY` | Fund | The entity legally responsible for setting up and running it | 154,204 | 14,010 |
| `IS_ULTIMATELY_CONSOLIDATED_BY` | Entity | The highest entity whose accounts consolidate it | 134,339 | 39,373 |
| `IS_DIRECTLY_CONSOLIDATED_BY` | Entity | The lowest entity whose accounts consolidate it | 128,140 | 52,660 |
| `IS_SUBFUND_OF` | Sub-fund or compartment | Umbrella fund | 75,756 | 9,694 |
| `IS_INTERNATIONAL_BRANCH_OF` | Foreign branch | Head office: the same legal person | 2,029 | 1,498 |
| `IS_FEEDER_TO` | Feeder fund | The master fund it invests in, almost only | 1,425 | 1,031 |

Defined in the rules, 2.1.2 and 3.50. `IS_FUND-MANAGED_BY` has a hyphen. The manager, umbrella and master of a fund are not its accounting parents: a fund can have both.

```sql
select
    relationship->>'/RelationshipType/$' as type,
    count(*) as relationships,
    count(distinct relationship->>'/EndNode/NodeID/$') as parents
from duckdata.raw.gleif.golden_copy.rr
where dd_sourced_at = (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from duckdata.raw.gleif.golden_copy.rr
)
group by type
order by relationships desc;
```

## A parent is accounting consolidation

- **The test is the accounts.** The direct and the ultimate parent are the lowest and the highest entity that prepare consolidated accounts which include the child, under the parent's own standard: IFRS, US GAAP or another (rules, 2.1.2). An entity that is controlled but not consolidated has no parent here.
- **Not a share.** The file does not say how much a parent holds. `QuantifierAmount`, on 53,696 rows, is mostly 100, sometimes 0 or 1, and runs to 213,800.
- **The child reports,** never the parent (rules, 2.1.2). A group is the children that hold an LEI and name it, not a list of its subsidiaries. A parent without an LEI cannot be named: the child gives the reason `NO_LEI`.
- **Direct and ultimate can be one.** Of the entities that name both, 90,556 name the same parent twice and 30,010 two different ones.

## What an entity can say of its parents

At each level, direct and ultimate, an entity either names a parent in `rr` or gives a reason in `repex`; none does both. Branches must do neither (rules, 2.1.2).

| Direct | Ultimate | LEIs |
|---|---|---:|
| Reason | Reason | 3,277,363 |
| Parent | Parent | 120,566 |
| Nothing | Nothing | 119,663 |
| Reason | Parent | 13,725 |
| Parent | Reason | 7,544 |
| One level only | | 5,367 |

Of those that say nothing, 68,761 are `LAPSED`, 46,193 `RETIRED`, 1,448 `ISSUED`, and 1,922 are branches. So to say that an entity has no parent, find its reason; do not infer it from a missing row in `rr`.

Why does Apple Inc. name no parent? `NATURAL_PERSONS`, at both levels.

```sql
select
    exceptioncategory,
    list_transform(from_json(exceptionreason, '["json"]'), lambda x: x->>'/$') as reasons
from duckdata.raw.gleif.golden_copy.repex
where lei = 'HWUPKR0MPOU8FGXBT394'
    and dd_sourced_at = (
        select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from duckdata.raw.gleif.golden_copy.repex
    )
order by exceptioncategory;
```

The reason is the entity's own word: issuers do not check it (rules, 2.2.2).

## Ten reasons

| `ExceptionReason` | What it says | Is there a parent? | Direct | Ultimate |
|---|---|---|---:|---:|
| `NATURAL_PERSONS` | Natural persons control the entity | No | 1,255,688 | 1,256,902 |
| `NON_CONSOLIDATING` | Legal entities control it that need not consolidate | No | 1,127,149 | 1,123,620 |
| `NO_KNOWN_PERSON` | No known person controls it, as with widely held shares | No | 677,748 | 679,087 |
| `NO_LEI` | The parent does not consent to have an LEI | Yes, not named | 128,620 | 123,145 |
| `NON_PUBLIC` | Something prevents naming the parent, or it would do harm | Yes, not named | 110,301 | 109,138 |
| `CONSENT_NOT_OBTAINED` | Deprecated: the parent did not consent | Yes, not named | 1,389 | 1,406 |
| `BINDING_LEGAL_COMMITMENTS` | Deprecated: a contract or the articles forbid it | Yes, not named | 185 | 183 |
| `DETRIMENT_NOT_EXCLUDED` | Deprecated: harm could not be ruled out | Yes, not named | 169 | 172 |
| `DISCLOSURE_DETRIMENTAL` | Deprecated: it would do harm | Yes, not named | 153 | 158 |
| `LEGAL_OBSTACLES` | Deprecated: a law forbids it | Yes, not named | 116 | 117 |

- **Five are deprecated,** folded into `NON_PUBLIC` by the [policy of January 2022](https://www.leiroc.org/publications/gls/roc_20220107.pdf). For "withheld", take all six.
- **An exception can give several reasons:** 13,518 of 6,581,284 do, up to eight, and 164 repeat one. Count LEIs, not reasons. 297 say both that there is no parent and that there is one.
- **The level** is written `DIRECT_ACCOUNTING_CONSOLIDATION_PARENT` or `ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT`, as in the [schema](https://www.gleif.org/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format/2021-07-20_reporting-exceptions-format-v2-1.xsd); the rules spell it `CONSOLIDATING`.
- **`ExceptionReference`** was meant for the law relied on. The 2,985 filled hold mostly the reason in words, or the name of a parent.

```sql
with exceptions as (
    select lei, exceptioncategory, unnest(from_json(exceptionreason, '["json"]'))->>'/$' as reason
    from duckdata.raw.gleif.golden_copy.repex
    where dd_sourced_at = (
        select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from duckdata.raw.gleif.golden_copy.repex
    )
)
select
    reason,
    count(distinct lei) filter (exceptioncategory = 'DIRECT_ACCOUNTING_CONSOLIDATION_PARENT') as direct,
    count(distinct lei) filter (exceptioncategory = 'ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT') as ultimate
from exceptions
group by reason
order by direct desc;
```

## Status

A relationship has two, and they answer different questions.

| Path | Value | Rows | Says |
|---|---|---:|---|
| `relationship->>'/RelationshipStatus/$'` | `ACTIVE` | 495,457 | The relationship is current |
| | `NULL`, a word | 377 | Not applicable, mostly a fund in formation (rules, 3.52) |
| | `INACTIVE` | 59 | One end has ceased, or the relationship has |
| `registration->>'/RegistrationStatus/$'` | `PUBLISHED` | 390,924 | The record is maintained |
| | `LAPSED` | 104,960 | The child's LEI was not renewed: last known, not checked since |
| | `PENDING_ARCHIVAL`, `PENDING_TRANSFER` | 9 | The record is moving to another issuer |

`ACTIVE` does not mean checked lately: `LAPSED` records say `ACTIVE` too. For relationships checked within the year ask for `ACTIVE` and `PUBLISHED`.

## Periods

`RelationshipPeriods` holds up to three kinds of period (rules, 3.51), and only the first is about the relationship:

| `PeriodType` | Is | On |
|---|---|---|
| `RELATIONSHIP_PERIOD` | Since when, as far as known: when the start is not known it is the earliest day that could be proved | 495,819 of 495,893 rows. 23 have an end |
| `ACCOUNTING_PERIOD` | The accounts that prove a consolidation | 263,574 rows, consolidation and branches only |
| `DOCUMENT_FILING_PERIOD` | The day the proof was filed; its end is that of the period it covers | 112,019 rows, of all types |

- **An end is not the end of the relationship** unless the type is `RELATIONSHIP_PERIOD`. 598,896 of 871,417 periods have none.
- **Ends are not kept.** A relationship that ends leaves the file, so date it by the last landing that holds it.
- **An object or an array:** one period is a bare object, more are an array ([counts](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#format)). A query must take both, as below.

Since when is Gestion Placements Desjardins inc. consolidated by its parents? By this file, 6 December 2017; the proof is the accounts of 2021.

```sql
with relationships as (
    select relationship, relationship->'/RelationshipPeriods/RelationshipPeriod' as periods
    from duckdata.raw.gleif.golden_copy.rr
    where relationship->>'/StartNode/NodeID/$' = '010PWNH4K3BLIC3I7R03'
        and dd_sourced_at = (
            select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
            from duckdata.raw.gleif.golden_copy.rr
        )
), periods as (
    select
        relationship->>'/RelationshipType/$' as type,
        unnest(case json_type(periods)
            when 'ARRAY' then from_json(periods, '["json"]')
            when 'OBJECT' then [periods]
        end) as period
    from relationships
)
select
    type,
    period->>'/PeriodType/$' as period_type,
    period->>'/StartDate/$' as starts,
    period->>'/EndDate/$' as ends
from periods
order by type, period_type desc;
```

## Chains and cycles

- **Two entities can be each other's parent.** Nine pairs are, within one type: four of sub-funds, two of feeders, two of direct consolidation, one of managers. JYP Orlando (`549300LFMTIIB6GGZG53`) and JYP Orlando Mezz (`549300EYI6SKBDJ6MN91`) consolidate each other. A recursive query with `union all` never ends on them; `union` drops what it has seen and does.
- **3,286 relationships are of an entity with itself.** 3,271 are funds that name themselves as manager, which the rules allow for a self-managed fund (2.1.2). The rest are errors: 5 sub-funds, 5 branches, 2 direct and 2 ultimate parents, 1 feeder.
- **The ultimate parent is a report, not the top of the chain.** 187 of 39,373 ultimate parents name an ultimate parent themselves. Following direct parents to the top gives the reported ultimate parent for 115,516 of 120,563 entities, 96%.
- **Direct chains are short:** 27,793 entities have a parent that has a parent, 300 a chain of six to nine, and on the four of the two cycles it has no end.
- **Four parents are not in `lei2`,** all on `LAPSED` records of two children, `6488Q62EIUP3172T9U11` and `64887H2S5T9SH879KV12`. Their codes begin `6488PNI`, so they look like the provisional identifiers the rules have since dropped (inference). Use a left join to names.

Which entities are below Turning Point Holding Company, LLC, at any depth? 40, all by direct consolidation.

```sql
with recursive landing as (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at)) as run
    from duckdata.raw.gleif.golden_copy.rr
), edges as (
    select
        relationship->>'/StartNode/NodeID/$' as child,
        relationship->>'/EndNode/NodeID/$' as parent
    from duckdata.raw.gleif.golden_copy.rr
    join landing on dd_sourced_at = run
    where relationship->>'/RelationshipType/$' = 'IS_DIRECTLY_CONSOLIDATED_BY'
        and relationship->>'/RelationshipStatus/$' = 'ACTIVE'
), below as (
    select child as lei from edges where parent = '254900MO76FZNAPTU278'
    union
    select edges.child from below join edges on edges.parent = below.lei
)
select e.lei, e.entity->>'/LegalName/$' as legal_name
from below
join duckdata.raw.gleif.golden_copy.lei2 as e on e.lei = below.lei
join landing on e.dd_sourced_at = landing.run
order by legal_name;
```
