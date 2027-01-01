# Senate lobbying disclosures: how the clean tables are derived

Why `duckdata.data.senate.lobbying_disclosures` has its shape, how to query it safely, what a build checks and what a person does when it refuses. Every column, with the raw one it is from, is in the [clean data dictionary](lobbying_disclosures_clean_data_dictionary.md). The DDL and comments are [V67](../../../../incubator/V67__data_senate_lobbying_disclosures.sql), the build is [`_tables.py`](../../../../packages/dd_clean/src/dd_clean/senate/lobbying_disclosures/_tables.py), the raw tables are in the [sourcing file](../../../sourcing/senate/LDA_lobbying_disclosure.md#raw-tables). Counts are of a build on 2027-01-01 that had the filings for 1999 and 2016 and the contribution reports for 2016 alone. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

Raw has a row per filing, with JSON for who files, for whom and everything it lists. Here each list is a table with a row per item, and registrants, clients and lobbyists are directories.

| Question | Table |
|---|---|
| Who pays whom, and how much? | `filings` with `form = 'LD-2'` |
| On what? | `activities` |
| Which part of government? | `activity_government_entities` |
| By whom, and where did they work before? | `activity_lobbyists` |
| Who stands behind the client? | `affiliated_organizations`, `foreign_entities` |
| Who gave what to whom? | `contributions`, of `contribution_reports` |
| Was a lobbyist convicted? | `convictions` |
| Who is this number? | `registrants`, `clients`, `lobbyists`, `codes` |
| Is a year here, and whole? | `coverage` |
| What does the filing itself say? | `documents`, `pages`: [empty so far](#documents) |

| Rule | Why |
|---|---|
| Registrations and reports are one table, told apart by `form` | The API gives both the same fields. An amount is null on every registration |
| Every filing is a row, and `is_latest` marks the last | An amendment is a whole new filing that does not name the one it replaces ([amounts](amounts.md#amendments-stand-beside)). `version_no` and `replaced_by_filing_uuid` give the chain |
| An item carries the ids, names, period and `is_latest` of its filing | Most questions then need no join |
| `registrant_name`, `client_name` and `lobbyist_name` come from the directories | The API gives every filing [today's names](identifiers_and_matching.md#the-registrant-and-client-are-todays), but "today" is the day that filing landed. So one id has one name here |
| The directories take in who is named by a filing alone | A filing can land before the list that has its client. `is_in_list` tells |
| `report_period` is `Q1` to `Q4`, `H1`, `H2`, with `period_start` and `period_end` | Reports were half-yearly before 2008. `report_quarter` is null on them |
| A day that cannot be has its text beside it | `posted_at_text` and the like. The day is null, not guessed |
| Codes stand beside their names | `filing_type_code` is as sent: `3A`, `4T`, `Y@` |

Columns that the [House's tables](../../house/lobbying_disclosures/clean_tables.md) have under the same name mean the same there, and have the same codes and words. Registrations and reports are two tables there, and the key is `filing_id`, the House's own.

## Which filing counts

`is_latest` is true on the last posted, among those still listed at LDA.gov, of the filings that share:

| Form | The same |
|---|---|
| LD-1 | `registrant_id`, `client_id` |
| LD-2 | `registrant_id`, `client_id`, `report_year`, `report_period` |
| LD-203 | `filer_type_code`, `registrant_id`, `lobbyist_id`, `report_year`, `report_period` |

- **The amendment box is not asked for.** Of the 4,953 reports that a later one replaced, 971 were replaced by one without it. This is our reading; the Senate states no rule.
- **Filings of 1999 have a day and no time.** Of two on one day, an amendment counts as the later. What that leaves open goes by `filing_uuid`, which says nothing about time, and `is_version_order_known` is false: 158 of the latest reports for 1999, none for 2016.
- **Some of the replaced are no versions of each other,** and their money is lost to `is_latest`. Liz Robbins Associates filed ten reports for Final Analysis for the second half of 1999, mostly on one day, eight of them with an amount and no two alike. Only the last counts, of $0. Two filters find what to look at:
  - `not is_version_order_known`: posted on one day.
  - A report replaced by one that is not marked an amendment, in the query below. There are 300 for 1999, of $15.2 million, and 495 for 2016, of $12.2 million. Many of them only say the same again: 42 and 24 differ in amount from the one that counts.
- **A report filed a season later may be for another year,** its year mistyped (inference). 118 of the 300 for 1999 were replaced 150 days later or more, $8.2 million in all.
- **A filing posted on a day that cannot be** goes first, or last if it is an amendment, with `is_version_order_known` false.
- **It needs the whole year.** While `coverage.is_complete` is false for a year, a later filing can still turn up.

```sql
-- reports that a later one replaced without being marked an amendment: new versions, or matters of their own?
select
    a.registrant_name, a.client_name, a.report_period, a.filing_date,
    coalesce(a.income_usd, a.expenses_usd) as replaced_usd,
    b.filing_date as next_filing_date,
    coalesce(b.income_usd, b.expenses_usd) as next_usd
from duckdata.data.senate.lobbying_disclosures.filings as a
join duckdata.data.senate.lobbying_disclosures.filings as b on b.filing_uuid = a.replaced_by_filing_uuid
where a.form = 'LD-2' and a.report_year = 1999 and a.is_version_order_known and not b.is_amendment
order by replaced_usd desc nulls last;
```

## Querying safely

- **Filter `is_latest`,** in every table that has it. Without it the expenses of 2016 are $2,645 million, with it $2,345 million.
- **Filter `form`** when counting activities or lobbyists: a registration's stand beside those of the reports.
- **Do not add `income_usd` and `expenses_usd`:** an organisation's expenses include its firms' fees ([what must not be added](amounts.md#what-must-not-be-added)).
- **Do not join money to activities and sum.** An amount is per client and period; a report has several activities.
- **Null money is not 0.** It is [under $5,000, or unknown](amounts.md#a-null-amount): 8,344 of the latest reports for 2016 that do state activity.
- **Count bodies by filing, not by issue,** where `has_entities_by_issue` is false: each issue then repeats the [bodies of the whole filing](reading_the_fields.md#agencies-are-of-the-filing). For 2016 that is 537,670 rows for 172,130 contacts.
- **`lobbyist_id` is not a person,** and the same company at two firms is two `client_id` ([identifiers](identifiers_and_matching.md)).
- **Look at the top of a ranking.** Some [amounts](amounts.md#impossible-amounts) cannot be right, and stay as filed.
- **Ask `coverage` first** whether the years you want are whole. `is_complete` is false until a part was read to its end with none of the records LDA.gov counts missing; `records_missing` says how many were.

```sql
select part, is_complete, records_here, records_stated, posted_through_date
from duckdata.data.senate.lobbying_disclosures.coverage
where endpoint = 'filings'
order by report_year;
```

Which firms earned most in the last quarter of 2016?

```sql
select
    registrant_name,
    sum(income_usd) as income_usd,
    count(distinct client_id) as clients
from duckdata.data.senate.lobbying_disclosures.filings
where is_latest and report_year = 2016 and report_period = 'Q4'
group by registrant_id, registrant_name
order by income_usd desc nulls last
limit 10;
```

Which bodies were lobbied by the most clients?

```sql
select
    entity_name,
    count(distinct filing_uuid) as reports,
    count(distinct client_id) as clients
from duckdata.data.senate.lobbying_disclosures.activity_government_entities
where is_latest and form = 'LD-2' and report_year = 2016
group by all
order by reports desc
limit 10;
```

Which lobbyists gave most, and for how many clients did they work? The House's copy has no number to join these by.

```sql
select
    l.lobbyist_name,
    count(distinct l.client_id) as clients,
    any_value(g.usd) as given_usd
from duckdata.data.senate.lobbying_disclosures.activity_lobbyists as l
join (
    select lobbyist_id, sum(amount_usd) as usd
    from duckdata.data.senate.lobbying_disclosures.contributions
    where is_latest and report_year = 2016 and lobbyist_id is not null
    group by all
) as g
    using (lobbyist_id)
where l.is_latest and l.report_year = 2016
group by l.lobbyist_id, l.lobbyist_name
order by given_usd desc
limit 10;
```

### One gift, several reports

A PAC's gift is on its organisation's report and on those of the lobbyists who control the PAC ([contributions repeat](amounts.md#contributions-repeat)). To count each once, take distinct gifts. Two real gifts alike in all six columns then count as one. For 2016 this turns 169,484 rows and $413.9 million into 160,651 and $396.5 million.

```sql
select report_year, count(*) as gifts, sum(amount_usd) as usd
from (
    select distinct
        report_year,
        contribution_type_code,
        lower(contributor_name) as giver,
        lower(payee_name) as payee,
        lower(honoree_name) as honoree,
        amount_usd,
        contribution_date
    from duckdata.data.senate.lobbying_disclosures.contributions
    where is_latest
)
group by all
order by report_year;
```

### Documents

`documents.document_id` is the `filing_uuid` of a filing or a contribution report, and `pages.document_id` the same. No document is [collected yet](../../../sourcing/senate/LDA_lobbying_disclosure.md#not-collected), so both tables are empty. `document_url` on `filings` and `contribution_reports` leads to each at LDA.gov.

```sql
select f.registrant_name, f.client_name, p.page_no, p.page_text
from duckdata.data.senate.lobbying_disclosures.filings as f
join duckdata.data.senate.lobbying_disclosures.pages as p on p.document_id = f.filing_uuid
order by f.filing_uuid, p.page_no;
```

### Joining to other data

| To | By |
|---|---|
| A report's registration | `client_id`, with `form = 'LD-1'` |
| A registrant's or lobbyist's gifts | `registrant_id`, `lobbyist_id` |
| The same filing at the House | `registrant_id`, `filing_type_code` and the time: `posted_at` cut to the second is `signed_at` there from 2022-02-18 on; before, `posted_at` is later, mostly by under a minute, so compare `client_senate_id` too. [How they were matched](identifiers_and_matching.md#matching-the-houses-copy) |
| The same client there | `registrant_id` and `client_senate_id` |
| A registrant there | `registrant_house_id`, the same in both |
| Members, committees, companies | [Names only](identifiers_and_matching.md#to-other-house-and-senate-data) |

## From raw

Every raw table and column goes somewhere, but for those [left out](#deliberately-left-out). The dictionary names the raw column of each field; what is not a plain copy:

| Raw | Here |
|---|---|
| `filings`, `contributions` | `filings`, `contribution_reports`, and a table for each list |
| `filings.registrant`, `.client`, `contributions.registrant`, `.lobbyist` | The id, and the directories. Of each id the state last read counts: for registrants by LDA.gov's `dt_updated`, for clients and lobbyists by when it answered |
| `filing_type` | The code as sent, its name, `form`, `is_amendment`, `is_termination`, `is_no_activity` |
| `dt_posted`, `dt_updated` | New York time, which is the offset they are sent in. `posted_at` is null before 1996 or after the day it was read: one filing for 1999, of `1905-06-24` |
| `dt_posted` before the period it is for | Kept, with `is_posted_before_period`. Either the day or the year is wrong, or the client left and was reported ahead (inference) |
| `client.effective_date`, `termination_date`, `contribution_items[].date`, `conviction_disclosures[].date` | The day, and the text. Null before 1996 (convictions: 1950) or more than two years after it was read (gifts, convictions: after it was read). `1899-12-30` and `1950-12-30` stand for no date on 4,377 clients |
| `income`, `expenses`, `amount`, `contribution`, `ownership_percentage` | Numbers; the cents are kept |
| `expenses_method`, `expenses_method_display` | One letter, `A` to `C`, which old filings have in capitals and newer ones not; and a short name of ours |
| `registrant_country`, `registrant_ppb_country`, `registrant_state` | Sent as a name or a code alone; the other is looked up in `codes`. Canadian provinces are in no list, so their code is their name |
| `lobbying_activities[].foreign_entity_issues` | The text, and `is_foreign_interest_asked`, which tells a blank answer from a form that does not ask |
| `client.client_id` | `client_senate_id`. LDA.gov writes `New` for a client that has no number yet, which is null here |
| `constants` | `codes` |
| `listings` | `coverage`, a row per part. Parts that have not landed are in it. The codes are not: `constants` lands whole, or not at all, and has no row in `listings` |
| `unlisted` | `unlisted_date` on the record itself. It stays, and is not `is_latest` |
| `documents` | `documents`, and `pages` with the text of PDFs. A web page has the `text_status` `not_pdf` and no pages |
| Lineage | As in raw. In a directory that of the record that gave the state; of registrants, the effective day is that of `updated_at` |

## How it is written

`just build senate lobbying_disclosures` reads one snapshot of the lake, and of each record the current landing, and replaces the 14 tables in one transaction. It builds from whatever has landed: after a crawl that stopped half-way it is right for what is there, and a table that nothing feeds is empty. It took 10 s and 1.8 GB for the 103,691 filings here. With nothing but `constants` landed it builds too, and every other table is empty. With 15 times as many, near the number of all years, the same selects took 40 s and 4.1 GB; DuckDB spills to disk beyond.

```sh
just scrape --if-changed senate lobbying_disclosures
just build senate lobbying_disclosures
```

## What a person does when a check refuses

A build that is refused changes none of the 14 tables.

| Message | Refuses | What to do |
|---|---|---|
| `no period known` | A period that is new | Find out what it means, add it in `_tables.py` and to [codes.md](codes.md) |
| `rows_reconcile` | A table with more or fewer rows than raw has records or items | A join lost or doubled rows: most likely a code twice in `constants`, or an id that is null |
| `unique_key` | An id or item number twice | As above |
| `column_emptied` | A column that had values and now has none. `unlisted_date` may | LDA.gov has stopped sending it. If it is so, add the column to `sparse` of its table in `_tables.py` |
| `the migration has ..., the build ...` | A select whose types are not the table's | A change to one without the other |
| A not-null constraint | A record without what all others had | If it is real, allow the null in a new migration, and in the dictionary |

Days that cannot be refuse nothing: the build logs how many there are in each column. Two more things are only warned of:

- **A `url` that is not the API's address with the record's id.** The column says something after all: give it a column in a new migration.
- **A filing type whose letters do not say what its name does.** A new type: read [the list](codes.md#filing-types), then `_REPORT` and `filings` in `_tables.py`.

An expense method that is new has its letter for a name.

## Deliberately left out

- **`url`,** of filings, contribution reports, registrants and clients: `https://lda.gov/api/v1/`, the endpoint and the id. The build warns where it is not.
- **Whether a field was blank or null.** `''` is null here, as the API uses both for nothing: second address lines, contacts, `country` beside "* Undetermined". Where it means something it has a column, `is_foreign_interest_asked`.
- **The name as an older landing had it.** Raw keeps it.
- **The single listings,** with their requests. `coverage` has their sums.
- **Any repair of what people typed:** names, amounts out of all proportion, wrong years.
- **A person, or one client across firms.** There is no number for either, and a guessed one would look like a fact.
- **The House's copy.** It is [a dataset of its own](../../house/lobbying_disclosures/README.md).

## Reference figures

Of complete parts. Late filings move them a little; no check holds them.

| Figure | Value |
|---|---|
| Rows of each table | [data dictionary](lobbying_disclosures_clean_data_dictionary.md#tables) |
| Filings for 1999 and 2016, contribution reports for 2016, registrants: here and as LDA.gov counts them | 31,498, 72,193, 33,129, 17,622; none missing |
| `income_usd`, `expenses_usd`, all filings of both years | $2,350,872,702.92, $3,564,626,230.25 |
| The same of 1999, latest | $834.5 million, $845.5 million |
| The same of 2016, latest | $1,385.9 million, $2,344.8 million; the House's copy has [$1,388 and $2,348 million](../../house/lobbying_disclosures/amounts.md#amendments-replace) |
| Latest reports for 1999, 2016 | 25,078, 65,990 |
| Latest contribution reports for 2016, by organisations and lobbyists | 9,059, 22,675 |
| `amount_usd` for 2016, all items, and of the latest reports | $475,185,371.78, $413,904,801.98 |
| Lobbyists named on filings of both years | 26,571 |
| `contribution_usd` of foreign entities | $8,513,638.83 |
