-- Builds counts.csv: how many statements each predicate of the GLEIF graph has, and how many things are of each
-- class (rdf:type), split into Level 1 (who is who) and Level 2 (who owns whom).
--
-- The graph is the nine clean tables as gleif.ttl maps them to RDF. The predicates are read from that mapping,
-- each is counted by a SPARQL query of its own, and a statement made twice counts once. The one pattern `?s ?p ?o`
-- would write out every statement first, and runs out of memory.
--
-- Run from the repo root with the rdf extension installed (`install rdf from community`) and the nine tables of
-- lake.data.gleif.golden_copy in the current schema (`use`), and write the rows as CSV with a header. Snapshot:
-- GLEIF 2026-12-30 16:00 UTC. It takes a minute and a half, in 4 GB of memory with the two
-- settings below; more threads need more.
load rdf;
set preserve_insertion_order = false;
set threads = 2;

set variable mapping = 'docs/knowledge-base/gleif/golden_copy/gleif.ttl';
set variable prefixes = '
prefix gleif-base: <https://www.gleif.org/ontology/Base/>
prefix gleif-L1: <https://www.gleif.org/ontology/L1/>
prefix gleif-L2: <https://www.gleif.org/ontology/L2/>
prefix gleif-repex: <https://www.gleif.org/ontology/ReportingException/>
prefix lcc-cr: <https://www.omg.org/spec/LCC/Countries/CountryRepresentation/>
prefix dd: <https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#>
';

-- Whether a predicate is said of Level 1 things, of Level 2 things or of both, by the IRIs of its subjects in the
-- mapping. Our own edges from entity to parent are Level 2, though their subject is an entity.
create or replace temp table predicates as
with mapping as (
    select subject, predicate, object from read_rdf(getvariable('mapping'))
),

said as (
    select
        p.object as term,
        coalesce(regexp_matches(iri.object, '^https://rdf.gleif.org/(L2|ReportingException)/'), false)
        or p.object in ('dd:hasDirectParent', 'dd:hasUltimateParent') as is_level_2
    from mapping as p
    inner join mapping as pom on p.subject = pom.object and pom.predicate = 'rr:predicateObjectMap'
    inner join mapping as s on pom.subject = s.subject and s.predicate = 'rr:subjectMap'
    left join mapping as iri on s.object = iri.subject and iri.predicate = 'rr:template'
    where p.predicate = 'rr:predicate' and p.object <> 'rdf:type'
)

select term, bool_or(is_level_2) as in_level_2, bool_or(not is_level_2) as in_level_1
from said
group by term;

-- One SQL query for all the counts: of each predicate, and again of each that is on both levels, there on a
-- relationship's record, the one thing of Level 2 whose predicates an LEI record or an event has too.
set variable counts = (
    with patterns as (
        select term, false as of_record, format('?s {} ?o', term) as pattern
        from predicates
        union all
        select term, true as of_record, format('?s gleif-base:records ?r ; {} ?o', term) as pattern
        from predicates
        where in_level_1 and in_level_2
    )

    select
        string_agg(
            format('select ''{}'' as term, {} as of_record, v_n::bigint as n from ({})', term, of_record, sparql_to_sql(
                getvariable('prefixes') || 'select (count(*) as ?n) { ' || pattern || ' }', getvariable('mapping')
            )),
            ' union all '
        )
    from patterns
);

with classes as (
    select
        replace(
            replace(
                replace(
                    replace(v_class, 'https://www.gleif.org/ontology/Base/', 'gleif-base:'),
                    'https://www.gleif.org/ontology/L1/', 'gleif-L1:'
                ),
                'https://www.gleif.org/ontology/L2/', 'gleif-L2:'
            ),
            'https://www.gleif.org/ontology/ReportingException/', 'gleif-repex:'
        ) as term,
        v_n::bigint as n
    from execute_sparql('select ?class (count(*) as ?n) { ?s a ?class } group by ?class', getvariable('mapping'))
),

counted as (
    select
        'predicate' as kind,
        p.term,
        max(q.n) filter (not q.of_record) as n,
        case
            when not p.in_level_2 then 0
            when not p.in_level_1 then max(q.n)
            else max(q.n) filter (q.of_record)
        end as level_2
    from query(getvariable('counts')) as q
    inner join predicates as p on q.term = p.term
    group by p.term, p.in_level_1, p.in_level_2
    union all
    select
        'class' as kind,
        term,
        n,
        case when regexp_matches(term, '^gleif-(L2|repex):|:Period$') then n else 0 end as level_2
    from classes
)

select kind, term, n - level_2 as level_1, level_2
from counted
order by kind desc, n desc, term;
