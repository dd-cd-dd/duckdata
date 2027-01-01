# Reading the fields

What the values look like and how to turn them into facts. Counts are of the filings for 1999 and 2016, read from the lake on 2027-01-01.

## Null, blank and empty

- **Null: nothing stated,** by the API's own [account](https://lda.gov/api/redoc/v1/): "Blank fields are included as null". For old filings it also means "not transcribed" ([coverage](coverage_and_comparability.md#old-filings-are-thin)).
- **Blank (`''`)** occurs all the same, where nothing was given: `foreign_entity_issues`, a registrant's `contact_name` and `contact_telephone`, `address_2` and `address_3`, and `country` where it is undetermined. Use `nullif(x, '')`.
- **Lists are empty, never null,** and hold no blank items, unlike the [House's](../../house/lobbying_disclosures/reading_the_fields.md#null-and-blank).

## Opening the JSON

Objects and lists are `json` columns. `->>` takes a text, `->` an object, `from_json(x, '["json"]')` with `unnest` the items of a list.

```sql
-- registrants by number of lobbyists on one issue
with issues as (
    select filing_uuid, registrant ->> 'name' as registrant,
        unnest(from_json(lobbying_activities, '["json"]')) as issue
    from duckdata.raw.senate.lobbying_disclosures.filings
    where filing_year = 2016 and filing_period = 'fourth_quarter' and length(filing_type) = 2
        and filing_type not in ('RR', 'RA')
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
),
people as (
    select registrant, unnest(from_json(issue -> 'lobbyists', '["json"]')) as person
    from issues
    where issue ->> 'general_issue_code' = 'TEC'
)
select registrant, count(distinct person -> 'lobbyist' ->> 'id') as lobbyists
from people
group by all
order by lobbyists desc
limit 10;
```

## Dates

| Column | Looks like | Note |
|---|---|---|
| `dt_posted` | `2016-04-20T12:05:59.117000-04:00` | A time with its offset. Midnight for old filings: the day alone. Fractions of a second to mid-February 2022 |
| `termination_date` | `2016-06-30` | Within the quarter on all terminations for 2016. 3,368 reports have one, eight of them without being a termination |
| `client.effective_date` | `2014-01-01` | The client's, [today's](identifiers_and_matching.md#the-registrant-and-client-are-todays) |
| `contribution_items[].date` | `2016-09-28` | Of the gift. 169 items for 2016 have another year, 248 are of the other half of 2016 |

## Agencies are of the filing

The form asks on each issue's page which houses and agencies were contacted. For filings posted before 2021-02-14 the API has only [the list for the filing as a whole](https://lda.gov/api/redoc/v1/), since they come from an older system, and **repeats it on every issue**. In all 30,757 filings for 2016 with several issues the lists are the same on each, and so in all 9,476 for 1999.

- **Do not say "contacted the FDA on taxes"** from such a filing.
- **Count agencies by filing,** not by issue, or a filing with ten issues counts ten times.
- **The House's copy has them per issue** for its years: 56% of its reports of before then with several issues [name different agencies on different issues](../../house/lobbying_disclosures/reading_the_fields.md#federal_agencies).
- **Late filings for old years do not help much:** the 44 for 2016 posted since 2021-02-14 with several issues also have one list each.
- **The expense method matters.** Filers by [method B or C](codes.md#expense-methods) count fewer officials of the executive branch, and may list fewer agencies and lobbyists for the same work.
- **Empty** on 1,762 of 135,136 issues of reports for 2016: nobody was contacted. Registrations never have any.

## Specific issues

`lobbying_activities[].description` has one text per issue area, for 2016 of a middle length of 109 characters and at most 24,654. On a registration the one text of line 12 is repeated on every issue.

- **Bills are in the text only.** `H.R. 1`, `HR1`, `S. 1234, the ... Act`. A pattern for such numbers finds one in 35% of the texts for 2016.
- **Numbers start again with each Congress.** Take the Congress from `filing_year`; early in an odd year a report can still name the old one.
- **For 1999 there is none:** 4 of 51,930 issues have a text.

## Lobbyists on a filing

`lobbying_activities[].lobbyists[]` has the `lobbyist`, a `covered_position` and `new`.

- **By issue:** of 29,416 reports for 2016 with several issues, 6,685 name different lobbyists on different ones. Registrations have one list for all. Count distinct `lobbyist.id` for a filing.
- **`new`** is true where the filer ticks the lobbyist as new for the client, and on all of a registration. It is null on reports for 1999.
- **Who has left** [is not in the API](law_and_forms.md#what-the-api-leaves-out).
- **Outside firms' lobbyists** are on the firms' own reports.

## Covered positions

A filer states a lobbyist's past posts in government on their first listing for a client. Later reports may repeat them or not.

- **A null is no evidence** that there was none. GAO estimates that [22% of reports leave one out](law_and_forms.md#checks-penalties-retention).
- **Look at all of a lobbyist's rows:** on reports for 2016, 2,602 of 11,915 lobbyists have one somewhere.
- **Noise:** `See prior filing` (1,221 rows), `N/A` (924) and posts in the firm (`Legislative Consultant`, 761). For 1999 nearly every row is `N/A`.
- **Free text,** several posts in one, with years (`Chief of Staff, Office of the Senate Republican Whip 07-09`), and covers 20 years before, two before 2008.

## Foreign entities and affiliates

- **Mostly on registrations.** For 2016, 216 of 3,059 registrations and 114 of 69,134 reports have a foreign entity. A report lists only what was added (lines 25 and 27), so **look up the registration**, not the report.
- **Removals are not in the API.**
- **`contribution`** is `0.00` where none is stated: above zero on 75 of 497 for 2016. `ownership_percentage` is above zero on 397.
- **`affiliated_organizations[].url`** is the web page that lists the members in place of the form: on 129 of 826 for 2016.

## Who gave to whom

| Key of `contribution_items[]` | Is |
|---|---|
| `contributor_name` | The filer, by name (the House has `Self`), or a PAC the filer controls |
| `payee_name` | Who got the money: a campaign committee, a foundation, a caterer |
| `honoree_name` | The official or candidate meant. `N/A` or `none` on 3,261 of 182,253, the committee again on others, and a Member in many spellings |

On an organisation's report `contributor_name` is mostly its PAC. `pacs` is a list of names alone. `comments` (2,801 reports for 2016) often says that the filer sits on a PAC's board.

## Convictions

`conviction_disclosures[]` has the `lobbyist`, the `date` and a `description` in the filer's words, unchecked. Asked since [2019](https://lobbyingdisclosure.house.gov/Notice_re_JACK_Act.pdf), so empty for 1999 and 2016. The offences are [bribery, extortion, embezzlement, an illegal kickback, tax evasion, fraud, a conflict of interest, a false statement, perjury and money laundering](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm). One stands on every later filing that lists the lobbyist, so rows are not people. The record does not tell "no" from "not answered".

## Names and contacts of people

Filings name lobbyists, signers (`posted_by_name`, often a compliance officer), contacts with telephone numbers and, on contribution reports, the filer's address. The law has them [published](https://uscode.house.gov/us/usc/t2/s1605/). The House leaves contacts out of its files; the Senate does not.
