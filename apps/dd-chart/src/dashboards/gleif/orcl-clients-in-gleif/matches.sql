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

select
    client_name,
    bracket_dropped,
    spelt(name) as name,
    bare(spelt(name)) as bare_name,
    regexp_matches(spelt(name), ' (bv|nv|gmbh|spa|srl|sarl|ab|ag|se|sa|sas|asa|inc|llc)$') as foreign_form
from written;

-- Every name of every entity that may be matched, with the size of the entity's group.
create or replace temp table named as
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
    e.lei,
    e.legal_name,
    n.kind,
    spelt(n.name) as name,
    bare(spelt(n.name)) as bare_name,
    e.legal_jurisdiction_country = 'GB' as in_uk,
    coalesce(u.parent_lei, e.lei) as group_lei,
    coalesce(g.members, 0) as members,
    coalesce(g.british, 0) as british,
    -- The better name first (today's legal name), then the better entity (live, no branch, a current LEI).
    (case when n.kind = 'legal' then 0 else 8 end)
    + (case when e.entity_status = 'ACTIVE' and e.entity_category <> 'BRANCH' then 0 else 2 end)
    + (case when e.registration_status = 'ISSUED' then 0 else 1 end) as distance
from names as n
inner join lake.data.gleif.golden_copy.lei_entities as e on n.lei = e.lei
left join ultimate as u on e.lei = u.child_lei
left join groups as g on coalesce(u.parent_lei, e.lei) = g.parent_lei
where
    -- People in business, and funds, are not what a firm lobbies for under a bare name.
    e.entity_category not in ('SOLE_PROPRIETOR', 'FUND')
    and e.registration_status not in ('DUPLICATE', 'ANNULLED')
    -- Folding keeps Latin letters only, so a name with others in it would be compared by half.
    and not regexp_matches(n.name, '[^\p{Latin}\P{L}]');

-- Why a candidate is likely enough, the best reason first. An entity in the United Kingdom comes before
-- any abroad, as the register is of lobbying its government. Abroad a name alone is weak: the legal form has to
-- agree too, or the group has to have an entity in the United Kingdom, or no unrelated entity may share
-- the name, and a name of one word then has to be a group's.
create or replace temp table matched as
with judged as (
    select
        c.client_name,
        c.bracket_dropped,
        n.*,
        c.name = n.name as same_form,
        c.name = n.name and c.name <> c.bare_name as form_agrees,
        contains(c.bare_name, ' ') as several_words,
        case
            when n.in_uk then 1
            when n.kind = 'legal' and form_agrees then 2
            when n.british > 0 then 3
            when
                count(distinct n.group_lei) over (partition by c.client_name, c.bracket_dropped) = 1
                and (several_words or n.members > 0) then 4
        end as reason
    from clients as c
    inner join named as n on c.bare_name = n.bare_name
    where
        length(c.bare_name) > 1
        and (not c.bracket_dropped or contains(c.bare_name, ' '))
        and c.bare_name not in (select m.name from misread as m)
        -- "Liberty Global B.V." is not under UK law, whatever a UK entity of the name.
        and not (n.in_uk and c.foreign_form)
),

nearest as (
    select *
    from judged
    where reason is not null
    qualify
        rank() over (
            partition by client_name
            order by bracket_dropped, reason, distance + (case when same_form then 0 else 4 end)
        ) = 1
)

-- Several left: one group's are one answer, its head if it is among them; unrelated ones are none.
select
    client_name,
    lei,
    legal_name,
    case
        when bracket_dropped then 'bracket dropped'
        when kind <> 'legal' then kind || ' name'
        when same_form then 'same name'
        else 'legal form ignored'
    end as method,
    case
        when
            kind = 'legal' and not bracket_dropped
            and (in_uk or form_agrees) and (same_form or several_words) then 'high'
        else 'medium'
    end as confidence
from nearest
qualify
    count(distinct group_lei) over (partition by client_name) = 1
    and row_number() over (partition by client_name order by lei <> group_lei, lei, kind) = 1;

-- The wider comparison, for the names no entity bears as they are.
with wanted as (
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
        and not c.foreign_form
        and length(c.bare_name) > 1
        and c.bare_name not in (select w.name from misread_wider as w)
        and c.client_name not in (select m.client_name from matched as m)
),

nearest as (
    select w.client_name, w.method, n.lei, n.legal_name, n.group_lei
    from wanted as w
    inner join named as n
        on case when w.method = 'spacing ignored' then replace(n.bare_name, ' ', '') else n.bare_name end = w.key
    where
        n.in_uk
        and length(w.key) > 2
        and (w.method <> 'spacing ignored' or (length(w.key) > 3 and n.bare_name <> w.bare_name))
    qualify rank() over (partition by w.client_name order by w.method = 'spacing ignored' desc, n.distance) = 1
)

select client_name, lei, legal_name, method, confidence from matched
union all
select client_name, lei, legal_name, method, 'medium' as confidence
from nearest
qualify
    count(distinct group_lei) over (partition by client_name) = 1
    and row_number() over (partition by client_name order by lei <> group_lei, lei) = 1
order by client_name;
