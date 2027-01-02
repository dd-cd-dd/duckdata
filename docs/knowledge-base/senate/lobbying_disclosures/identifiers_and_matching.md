# Identifiers and matching

Which number stands for whom, how far it can be trusted, and how to find the same filing in the House's copy. Counts are of the filings for 1999 and 2016, the registrants and the clients, read from the lake on 2027-01-01.

| Identifier | Stands for | Unique? |
|---|---|---|
| `filing_uuid` | A filing, LD-1, LD-2 or LD-203 | Yes. In its web address too |
| `registrant.id` | A registrant; the first half of the "Senate ID" on forms | Yes, though [one firm can have two](#registrants) |
| `registrant.house_registrant_id` | The same registrant at the House | Nearly |
| `client.id` | One registrant's client | Yes |
| `client.client_id` | The second half of the "Senate ID" | [Only with the registrant](#two-numbers-for-a-client) |
| `lobbyist.id` | One name at one registrant | Yes, but [not a person](#lobbyists) |

## The registrant and client are today's

Every filing repeats its registrant and client in full, **as they stand when the API is read, not when the filing was made**. In all 103,691 filings looked at, the registrant was the same as its entry in `registrants`, to the time of its last update.

- **An example:** a registration sent on 2016-10-18 has the client "OATH INC (FORMERLY KNOW AS YAHOO! INC)" here and `Yahoo! Inc` in the House's copy of it, as it was filed.
- **`client.effective_date`** is the client's too. It is later than the filing itself on 9,071 filings for 1999 and 3,057 for 2016, and `1899-12-30` is an empty date. Do not date a registration by it.
- **What is as filed:** `registrant_address_*`, `registrant_country`, `registrant_ppb_country` and `registrant_different_address`, [by the API's change log](https://lda.gov/api/redoc/v1/); and the issues, lobbyists, agencies and amounts.
- **For a name as filed** use the document or the [House's copy](../../house/lobbying_disclosures/README.md), from late 2012 on.
- **In the lake** a filing keeps the registrant as it was when that filing landed. `registrants` and `clients` have the later versions, so join on the id for the current name.

## Registrants

17,622 on 2026-12-31, with every registrant of the filings and contributions looked at among them.

- **`house_registrant_id`** is there for 10,676. 10,670 of the numbers are different, so six are shared by two entries: a registrant that the Senate has twice.
- **A name is not a key:** 42 names have more than one id.
- **Numbers** run from 11 to 40,049,385 for 8,942 registrants and from 400,262,200 to 401,111,562 for 8,680.
- **`dt_updated` begins with 2022-01-13,** when all entries were written anew (inference).
- **After a merger** the firm that is left files the other's last reports in its name, and registers anew if it is a new body; a mere change of name goes on an LD-2, as "J&K, formerly reported as J" ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 5). So a client can move to another `registrant.id`, or a registrant change its name, without any change in who lobbies.
- **An organisation and a firm are one kind.** Whether a registrant lobbies for itself is told by its filings: `expenses`, or `income`.

## Two numbers for a client

- **`client.id` is LDA.gov's own,** one for each pair of registrant and client: 14,169 pairs for 1999, 18,516 for 2016, and no two alike.
- **`client.client_id` is the number on the form.** The [Senate ID](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm) is `registrant-client`, such as `401103443-42725`. Alone it says nothing: `12` stands for a client of 13,620 registrants, and the 18,516 clients of 2016 have 1,848 numbers. With `registrant.id` it is unique.
- **New clients have the lower ids.** Those entered since mid-February 2022 count up from 44,400 and had reached 76,568 on 2027-01-01; the older ones have 100,000 to 213,852. So a high `client.id` is an old client.
- **For the new ones the two numbers are equal:** 24,517 of the 24,535 on 2027-01-01, and one client has `13`.
- **The other 17 have the text `New`** in place of `client_id`, which is why the raw column is text. 12 of them are the newest of all, and none was named by the filings read so far. They are probably clients whose registration is not done yet (inference). In the clean tables `client_senate_id` is then null.
- **The same client at two firms has two ids.** In 2016 Comcast was the client of 36 registrants.

## One client, several registrants

Nothing links them. Names are typed by each registrant, and for one drug maker alone there are six spellings in 2016. Of the 30,622 clients of both years:

- **"X on behalf of Y"** names two, the firm that pays the registrant and the one that pays it: 445 clients.
- **"(Formerly known as Z)"** keeps an old name, as the [Senate asks](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm): 741 clients.
- **An organisation that lobbies for itself** is its own client, often under a name typed otherwise: 2,062 of 10,907 reports for 2016.

```sql
-- who lobbied for one client, whatever its spelling
select
    client ->> 'name' as client,
    registrant ->> 'name' as registrant,
    (registrant ->> 'id')::bigint as registrant_id,
    count(*) as filings
from (
    from duckdata.raw.senate.lobbying_disclosures.filings
    where filing_year = 2016
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
)
where client ->> 'name' ilike '%comcast%'
group by all
order by filings desc;
```

## Lobbyists

`lobbyist.id` is ["this Lobbyist Name as reported by this Registrant"](https://lda.gov/api/redoc/v1/): of 26,571 ids none is at two registrants, and two names are at one registrant twice.

- **Who changes firm has an id at each.** So does one whose name is typed anew. Count people by name, and with care.
- **It is not the "Lobbyist ID" of the forms.** That one, for filing an LD-203, [stays with the person](https://lobbyingdisclosure.house.gov/FAQ_CR.html) from employer to employer. Neither chamber publishes it: the House [leaves it out](../../house/lobbying_disclosures/identifiers_and_matching.md#lobbyists-have-no-number).
- **The same id is on LD-203 reports,** so gifts join to lobbying by number here, which the House's copy cannot do. Of 12,168 lobbyists with a report for 2016, 11,128 are on a filing for 2016.

```sql
-- what a registrant's lobbyists gave in a year, beside the clients they worked for
with activity as (
    select registrant ->> 'name' as registrant, client ->> 'name' as client,
        unnest(from_json(lobbying_activities, '["json"]')) as issue
    from duckdata.raw.senate.lobbying_disclosures.filings
    where filing_year = 2016 and (registrant ->> 'id')::bigint = 401049961
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
),
people as (
    select registrant, client, unnest(from_json(issue -> 'lobbyists', '["json"]')) as person from activity
),
clients as (
    select (person -> 'lobbyist' ->> 'id')::bigint as lobbyist_id, count(distinct client) as clients
    from people
    group by all
),
reports as (
    select lobbyist, unnest(from_json(contribution_items, '["json"]')) as item
    from duckdata.raw.senate.lobbying_disclosures.contributions
    where filing_year = 2016 and filing_type in ('MM', 'YY')
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
)
select clients.lobbyist_id, clients, count(*) as gifts, sum((item ->> 'amount')::decimal(18, 2)) as usd
from clients
join reports on (reports.lobbyist ->> 'id')::bigint = clients.lobbyist_id
group by all
order by usd desc;
```

## Matching the House's copy

A filing goes to both chambers at once, and neither gives the other's number for it. What the two have in common:

| Here | [House](../../house/lobbying_disclosures/identifiers_and_matching.md) |
|---|---|
| `registrant.id` | `senate_id` before the `-`; `senate_reg_id` |
| `client.client_id` | `senate_id` after the `-`, as typed |
| `registrant.house_registrant_id` | First five digits of `house_id` |
| `filing_year`, `filing_type` | `report_year`; `report_type` with `no_lobbying`. An amended `MA` of an LD-203 is `MM` with `amendment` |
| `dt_posted` | `signed_date`, New York time |
| `income`, `expenses` | The same, blank for null |

**All filings for 2016 were matched** to the House's files of 27 December 2026: the same registrant, sent within three days, and the same client number or a like name, each filing once.

- **99.7% of the Senate's LD-1 and LD-2 are at the House** (71,971 of 72,193), and 99.9% of the LD-203 (33,103 of 33,129, by registrant, type and time). The other way, [1.7% of the House's are not here](coverage_and_comparability.md#against-the-houses-copy).
- **The amounts are equal in every pair,** and the type in all but two.
- **`dt_posted` is after `signed_date`** by 29 seconds in the middle case, by up to 64 in nine of ten, by up to 128 in 99 of 100 and by hours in a few. That was the old system. Since 2022-02-18 the two [are equal to the second](../../house/lobbying_disclosures/identifiers_and_matching.md#matching-the-senates-copy).
- **The client number** is equal in 69,391 pairs, another in 71 and not typed in 2,509, mostly on registrations: a new client [has none yet](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm).

## From a filing to others here

- **A report to its registration:** `client.id`, with `filing_type` `RR`. Older clients registered before 1999 or on paper, and have none.
- **A report to its contributions:** `registrant.id`, or `lobbyist.id`. 4,617 of 4,780 registrants with a contribution report for 2016 have a filing for 2016.

## To other House and Senate data

No other set shares a number with these. What can be tried is names, and each match is an inference:

| From | To | By |
|---|---|---|
| `contribution_items[].honoree_name` | [Senators](../members/README.md) and [Members of the House](../../house/members/README.md) | Name as typed, often several or a committee |
| `contribution_items[].payee_name`, `pacs` | FEC committees | Committee name; the FEC number is not asked for |
| `lobbyists[].lobbyist`, `covered_position` | The Senate's [post-employment reports](../post_employment/README.md) and the House's [statement of disbursements](../../house/disbursements/README.md): former staff | Name, and the office named |
| `registrant.name`, `client.name` | Sponsors of [Senate](../gift_travel/README.md) and [House](../../house/gift_travel/README.md) gift travel | Name. Who employs lobbyists may pay for little travel |
| `foreign_entities[].name` | [FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md) principals; a [LEI](../../gleif/README.md) | Name and country |
