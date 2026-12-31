-- Builds matches.csv: one row per client name of the lobbying register that names an entity with an LEI.
--
-- Names are compared folded, never by likeness: case, accents, punctuation, a leading "the", "&" for
-- "and", "Ltd" for "Limited" and the like are ignored, then the legal form at the end. A name left over is
-- then compared with entities under UK law only, without its spaces, and with "UK", "GB", "Group" or
-- "Holdings" added, or "UK" or "GB" dropped. A name that no entity bears stays unmatched, and so does one that
-- several unrelated entities bear.
--
-- Run on the lake, attached as `lake`, and write the rows as CSV with a header. Snapshots: ORCL
-- 2026-12-21, GLEIF 2026-12-30.
create or replace temp macro folded(s) as trim(
    regexp_replace(
        regexp_replace(
            regexp_replace(replace(lower(strip_accents(s)), '&', ' and '), '[''’`´.]', '', 'g'),
            '[^a-z0-9]+', ' ', 'g'
        ),
        '^ ?the | the ?$', '', 'g'
    )
);

create or replace temp macro spelt(s) as regexp_replace(
    regexp_replace(
        regexp_replace(
            regexp_replace(
                regexp_replace(
                    regexp_replace(folded(s), '\bltd\b', 'limited', 'g'),
                    '\bpublic limited company\b', 'plc', 'g'
                ),
                '\blimited liability partnership\b', 'llp', 'g'
            ),
            '\bincorporated\b', 'inc', 'g'
        ),
        '\bcorporation\b', 'corp', 'g'
    ),
    '\bunited kingdom\b', 'uk', 'g'
);

create or replace temp macro bare(s) as regexp_replace(
    s,
    '( (limited|plc|llp|lp|inc|llc|corp|company|co|and co|and company|sa|ag|se|nv|bv|gmbh|spa|srl|sarl|ab|asa|as'
    || '|oy|oyj|cic|cio|ltda|kg|kgaa|pty|pte|sas|kk|pjsc|jsc))+$',
    ''
);

-- Pairs that agree on the name and were read by eye as two organisations, as another country's subsidiary, or
-- as too open to call, or whose name has passed to another entity: the client's folded name, without its form.
create or replace temp table misread as
select unnest([
    -- An entity in the United Kingdom of the same name.
    'adso', 'affinity', 'alstom', 'ase', 'bhp', 'british marine', 'cavendish', 'dcc', 'e3g',
    'eden trust', 'edp', 'fox', 'ge', 'henderson group', 'ids', 'key',
    'kindred group', 'macmillan', 'muse', 'nalc', 'natwest', 'ocado', 'phoenix', 'retreat', 'richmond group',
    'standard bank', 'three', 'winton', 'wise', 'wolseley', 'just', 'invesco', 'cpl industries', 'liberty global',
    -- One abroad.
    '10 10', 'aberdeen asset management', 'aberdeen standard investments', 'accenture', 'amgen', 'arch capital',
    'astellas', 'atos', 'aw group', 'azura', 'b l', 'b lab', 'babcock', 'bumper', 'cardano',
    'care international', 'chiesi', 'circle foundation', 'citibank', 'compass', 'crown estate', 'csg',
    'csl behring', 'cwp energy', 'danone nutricia', 'deriv', 'discovery', 'ect', 'eden',
    'embassy of state of qatar', 'embassy of the state of qatar', 'enterprise holdings', 'equans', 'era', 'erg',
    'essity', 'fairfax', 'family first', 'fantastic services', 'farm energy', 'find', 'first rail', 'gap group',
    'goodman group', 'green alliance', 'grundfos', 'hestia', 'hg capital', 'honeywell', 'horizon development',
    'howden', 'ig', 'ikea', 'infinium', 'ingka services', 'janssen', 'johnson and johnson innovative medicine',
    'kaiko', 'kerry', 'kfc', 'kids planet', 'klarna', 'liberty house', 'london penthouse', 'lycamobile',
    'mccain', 'merck', 'merit holdings', 'mission street', 'nec', 'neo energy', 'nuvia group', 'o2',
    'octopus group', 'omni executive', 'one medical group', 'oxford international', 'pa consulting',
    'philip morris', 'phoenix group', 'pimlico group', 'pizza hut', 'pratt and whitney', 'rail partners',
    'resource management', 'rha', 'rvl group', 'ryze', 's4c', 'sage', 'sav group', 'sgn group', 'sky group',
    'sopra steria', 'southern water', 'st engineering', 'star energy', 'star foundation', 'torch partners',
    'trade up', 'trading 212', 'triple p', 'vaillant', 'viessmann', 'watertight international',
    'world duty free', 'young mens christian association'
]) as name;

-- The same for the wider comparison with UK entities, which 'misread' does not hold back: "Ocado" is not Ocado
-- Retail, but it is Ocado Group.
create or replace temp table misread_wider as
select unnest([
    'abi', 'adm', 'alstom', 'anchor', 'babcock', 'bluefield', 'bsr', 'cantor fitzgerald', 'city of london',
    'connect', 'cubico', 'dc01 uk', 'dji', 'eden', 'edp', 'era', 'evans cycles uk', 'firenze', 'fox', 'ge',
    'germinal', 'glide', 'heart uk', 'ifi', 'itm', 'jamie oliver', 'link', 'lotus', 'paragon', 'pdr',
    'peopleplus', 'plessey', 'raytheon uk', 'rea', 'ripple', 'samsung', 'se land', 'tandem', 'tes', 'wolseley'
]) as name;

create or replace temp table clients as
with written as (
    select distinct client_name, client_name as name, false as bracket_dropped
    from lake.data.orcl.rcl.return_clients
    union all
    -- "British International Investment (BII)" is also looked for without its last bracket, if words are left.
    select distinct
        client_name,
        regexp_replace(client_name, '\s*\([^()]*\)\s*$', '') as name,
        true as bracket_dropped
    from lake.data.orcl.rcl.return_clients
    where regexp_matches(client_name, '\w+\W+\w.*\([^()]*\)\s*$')
)

select client_name, bracket_dropped, spelt(name) as name, bare(spelt(name)) as bare_name
from written;

create or replace temp table candidates as
with names as (
    select lei, legal_name as name, 'legal' as kind from lake.data.gleif.golden_copy.lei_entities
    union all
    select
        lei,
        name,
        case name_type
            when 'PREVIOUS_LEGAL_NAME' then 'former' when 'TRADING_OR_OPERATING_NAME' then 'trading' else 'translated'
        end as kind
    from lake.data.gleif.golden_copy.lei_names
),

spelt_names as (
    select lei, kind, spelt(name) as name, bare(spelt(name)) as bare_name
    from names
    -- Folding keeps Latin letters only, so a name with others in it would be compared by half.
    where not regexp_matches(name, '[^\p{Latin}\P{L}]')
),

ultimate as (
    select child_lei, parent_lei
    from lake.data.gleif.golden_copy.lei_relationships
    where relationship_type = 'IS_ULTIMATELY_CONSOLIDATED_BY' and child_lei <> parent_lei
),

-- The entities under each ultimate parent, and those of them under the law of the United Kingdom.
groups as (
    select u.parent_lei, count(*) as members, count(*) filter (where e.legal_jurisdiction_country = 'GB') as british
    from ultimate as u
    inner join lake.data.gleif.golden_copy.lei_entities as e on u.child_lei = e.lei
    group by u.parent_lei
)

select
    c.client_name,
    c.bracket_dropped,
    n.kind,
    e.lei,
    e.legal_jurisdiction_country = 'GB' as in_uk,
    c.name = n.name as same_form,
    c.name = n.name and c.name <> c.bare_name as form_agrees,
    contains(c.bare_name, ' ') as several_words,
    coalesce(u.parent_lei, e.lei) as group_lei,
    coalesce(g.members, 0) as members,
    coalesce(g.british, 0) as british,
    -- The better name first (today's legal name, then the same legal form), then the better entity (live, no
    -- branch, a current LEI).
    (case when n.kind = 'legal' then 0 else 8 end)
    + (case when c.name = n.name then 0 else 4 end)
    + (case when e.entity_status = 'ACTIVE' and e.entity_category <> 'BRANCH' then 0 else 2 end)
    + (case when e.registration_status = 'ISSUED' then 0 else 1 end) as distance
from clients as c
inner join spelt_names as n on c.bare_name = n.bare_name
inner join lake.data.gleif.golden_copy.lei_entities as e on n.lei = e.lei
left join ultimate as u on e.lei = u.child_lei
left join groups as g on coalesce(u.parent_lei, e.lei) = g.parent_lei
where
    length(c.bare_name) > 1
    and (not c.bracket_dropped or contains(c.bare_name, ' '))
    -- People in business, and funds, are not what a firm lobbies for under a bare name.
    and e.entity_category not in ('SOLE_PROPRIETOR', 'FUND')
    and e.registration_status not in ('DUPLICATE', 'ANNULLED')
    and c.bare_name not in (select m.name from misread as m)
    -- "Liberty Global B.V." is not under UK law, whatever a UK entity of the name.
    and not (
        e.legal_jurisdiction_country = 'GB'
        and regexp_matches(c.name, ' (bv|nv|gmbh|spa|srl|sarl|ab|ag|se|sa|sas|asa|inc|llc)$')
    );

-- The wider comparison, for the names no entity bears as they are.
create or replace temp table wider as
with entities as (
    select e.lei, e.legal_name, s.name as other, s.kind, e.entity_status, e.entity_category, e.registration_status
    from lake.data.gleif.golden_copy.lei_entities as e
    inner join (
        select lei, legal_name as name, 'legal' as kind from lake.data.gleif.golden_copy.lei_entities
        union all
        select lei, name, 'other' as kind from lake.data.gleif.golden_copy.lei_names
    ) as s on e.lei = s.lei
    where
        e.legal_jurisdiction_country = 'GB'
        and e.entity_category not in ('SOLE_PROPRIETOR', 'FUND')
        and e.registration_status not in ('DUPLICATE', 'ANNULLED')
        and not regexp_matches(s.name, '[^\p{Latin}\P{L}]')
),

keys as (
    select
        lei, legal_name, bare(spelt(other)) as key,
        (case when kind = 'legal' then 0 else 8 end)
        + (case when entity_status = 'ACTIVE' and entity_category <> 'BRANCH' then 0 else 2 end)
        + (case when registration_status = 'ISSUED' then 0 else 1 end) as distance
    from entities
),

wanted as (
    select
        c.client_name,
        c.bare_name,
        a.method,
        case
            when a.method = 'spacing ignored' then replace(c.bare_name, ' ', '')
            when a.method = 'UK or Group added' then c.bare_name || a.word
            when ends_with(c.bare_name, a.word) then left(c.bare_name, -length(a.word))
            else ''
        end as key
    from clients as c
    cross join (
        values
            ('spacing ignored', ''),
            ('UK or Group added', ' uk'),
            ('UK or Group added', ' gb'),
            ('UK or Group added', ' great britain'),
            ('UK or Group added', ' group'),
            ('UK or Group added', ' holdings'),
            ('UK or Group added', ' group holdings'),
            ('UK dropped', ' uk'),
            ('UK dropped', ' gb')
    ) as a (method, word)
    where
        not c.bracket_dropped
        and length(c.bare_name) > 1
        and not regexp_matches(c.name, ' (bv|nv|gmbh|spa|srl|sarl|ab|ag|se|sa|sas|asa|inc|llc)$')
        and c.bare_name not in (select w.name from misread_wider as w)
),

ultimate as (
    select child_lei, parent_lei
    from lake.data.gleif.golden_copy.lei_relationships
    where relationship_type = 'IS_ULTIMATELY_CONSOLIDATED_BY' and child_lei <> parent_lei
)

select w.client_name, w.method, k.lei, k.legal_name, k.distance, coalesce(u.parent_lei, k.lei) as group_lei
from wanted as w
inner join keys as k
    on case when w.method = 'spacing ignored' then replace(k.key, ' ', '') else k.key end = w.key
left join ultimate as u on k.lei = u.child_lei
where length(w.key) > 2 and (w.method <> 'spacing ignored' or (length(w.key) > 3 and k.key <> w.bare_name));

-- Why a candidate is likely enough, the best reason first. An entity in the United Kingdom comes before
-- any abroad, as the register is of lobbying its government. Abroad a name alone is weak: the legal form has to
-- agree too, or the group has to have an entity in the United Kingdom, or no unrelated entity may share
-- the name, and a name of one word then has to be a group's.
with judged as (
    select
        *,
        case
            when in_uk then 1
            when kind = 'legal' and form_agrees then 2
            when british > 0 then 3
            when
                count(distinct group_lei) over (partition by client_name, bracket_dropped) = 1
                and (several_words or members > 0) then 4
        end as reason
    from candidates
),

nearest as (
    select *
    from judged
    where reason is not null
    qualify rank() over (partition by client_name order by bracket_dropped, reason, distance) = 1
),

-- Several left: one group's are one answer, its head if it is among them; unrelated ones are none.
settled as (
    select *
    from nearest
    qualify
        count(distinct group_lei) over (partition by client_name) = 1
        and row_number() over (partition by client_name order by lei <> group_lei, lei, kind) = 1
),

matched as (
    select
        s.client_name,
        s.lei,
        e.legal_name,
        case
            when s.bracket_dropped then 'bracket dropped'
            when s.kind <> 'legal' then s.kind || ' name'
            when s.same_form then 'same name'
            else 'legal form ignored'
        end as method,
        case
            when
                s.kind = 'legal' and not s.bracket_dropped
                and (s.in_uk or s.form_agrees) and (s.same_form or s.several_words) then 'high'
            else 'medium'
        end as confidence
    from settled as s
    inner join lake.data.gleif.golden_copy.lei_entities as e on s.lei = e.lei
),

wider_nearest as (
    select *
    from wider
    where client_name not in (select m.client_name from matched as m)
    qualify rank() over (partition by client_name order by method = 'spacing ignored' desc, distance) = 1
)

select client_name, lei, legal_name, method, confidence from matched
union all
select client_name, lei, legal_name, method, 'medium' as confidence
from wider_nearest
qualify
    count(distinct group_lei) over (partition by client_name) = 1
    and row_number() over (partition by client_name order by lei <> group_lei, lei) = 1
order by client_name;
