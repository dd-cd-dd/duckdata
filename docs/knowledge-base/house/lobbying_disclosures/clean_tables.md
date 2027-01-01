# House lobbying disclosures: how the clean tables are derived

Why `duckdata.data.house.lobbying_disclosures` has its shape, how to query it safely, what a build checks and what a person does when it refuses. Every column, with the raw one it is from, is in the [clean data dictionary](lobbying_disclosures_clean_data_dictionary.md). The DDL and comments are [V63](../../../../incubator/V63__data_house_lobbying_disclosures.sql), the build is [`_tables.py`](../../../../packages/dd_clean/src/dd_clean/house/lobbying_disclosures/_tables.py), the raw tables are in the [sourcing file](../../../sourcing/house/LD_lobbying_disclosures.md#raw-tables). Counts are of the crawl of 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

Raw has a row per filing, with what the filing lists inside it. Here each form is a table with a row per filing, and each of its lists a table with a row per item.

| Question | Table |
|---|---|
| Who pays whom, and how much? | `reports` |
| On what? | `activities`; before the first report, `registrations` |
| Which part of government? | `activity_government_entities` |
| By whom, and where did they work before? | `activity_lobbyists`; at registration and removal, `registration_lobbyists` |
| Who stands behind the client? | `affiliated_organizations`, `foreign_entities` |
| Who gave what to whom? | `contributions`, of `contribution_reports` |
| Was a lobbyist convicted? | `convictions` |
| Is a period here at all? | `source_files` |

| Rule | Why |
|---|---|
| `filing_id` is the ZIP's period and the House's number: `2013_4thQuarter/300622704` | The number alone is no key: 20 are on two filings ([`member_name`](identifiers_and_matching.md#member_name)). It is in `house_document_id` |
| Every filing is a row, and `is_latest` marks the last | An amendment is a whole new filing that does not name the one it replaces ([amounts](amounts.md#amendments-replace)). `version_no` and `replaced_by_filing_id` give the chain |
| An item carries `house_id`, both names, the period and `is_latest` of its filing | Most questions then need no join |
| LD-1 and LD-2 share the tables of organisations, entities, lobbyists and convictions | An LD-2 changes the registration. `change` says `registered`, `added` or `removed`, `form` which form |
| `report_period` is `Q1` to `Q4`, `H1`, `H2`, with `period_start` and `period_end` | 38 reports are for half-years of before 2008. `report_quarter` is null on them |
| A column that [LDA.gov's copy](../../senate/lobbying_disclosures/clean_tables.md) has too has its name there, and its words | So one query reads either chamber's. What the House writes otherwise stays beside it: `filing_type_as_published`, `filer_type_as_published`, `contribution_type_as_published`, `entity_name_as_published` |
| Codes stand beside their names | `filing_type_code` is LDA.gov's: `3A`, `4T`, `Y@`, and `Q1Y` for a quarter without activity |
| A number or day typed by hand has its text beside it | `amount_text` and the like. What does not read is null, not guessed |

## Which filing counts

`is_latest` is true on the filing with the highest House number among those of:

| Form | The same |
|---|---|
| LD-1 | `house_id` |
| LD-2 | `house_id`, `report_year`, `report_period` |
| LD-203 | `filer_type_code`, `registrant_house_id`, `lobbyist_name` in lower case, `report_year`, `report_period` |

- **Why the number and not `filing_date`:** 124,770 filings of up to early 2015 state the day alone. Within these groups the two never disagree where both have a time. Of 86,752 pairs of neighbours, two are signed a day backwards, and there the files were written in the order of the numbers.
- **The amendment box is not asked for.** Many second filings lack it, and a report with a later termination for the same quarter is one period too: the later counts. This is our reading.
- **Where a registration's `house_id` has no client part** (314), the client's name in lower case stands in for it. If the same client is later registered with one, the two are not seen as versions.
- **Two clients under one `house_id`.** A few registrants report two clients with one House number, and the later report then counts alone. In 33 pairs for the same period neither report is an amendment and both the client's name and its Senate number differ. In about two thirds the clients are different ones, such as Caesars Entertainment and Crest Investment Company for the first quarter of 2013; the rest are one client renamed or corrected. It moves no year's total by as much as 0.1%. To see them:

```sql
select a.filing_id, a.client_name, b.filing_id as replaced_by, b.client_name as by_client
from duckdata.data.house.lobbying_disclosures.reports as a
join duckdata.data.house.lobbying_disclosures.reports as b
    on a.replaced_by_filing_id = b.filing_id
where not a.is_amendment and not b.is_amendment
    and lower(regexp_replace(a.client_name, '[^A-Za-z0-9]', '', 'g'))
    <> lower(regexp_replace(b.client_name, '[^A-Za-z0-9]', '', 'g'))
    and a.client_senate_id is distinct from b.client_senate_id;
```

- **A lobbyist who changes the spelling of their name** between a report and its amendment has two latest ones.

## Querying safely

- **Filter `is_latest`,** in every table that has it. Without it the income of 2013 is $1,607 million, with it $1,394 million.
- **Do not add `income_usd` and `expenses_usd`:** an organisation's expenses include its firms' fees ([what must not be added](amounts.md#what-must-not-be-added)).
- **Do not join money to activities and sum.** An amount is per client and period; a report has several activities.
- **Null money is not 0.** With `is_no_activity` false it is under $5,000: 124,020 of the latest reports.
- **2025 lacks its second quarter,** and LD-2 is complete from the fourth quarter of 2012 only ([coverage](coverage_and_comparability.md)).
- **Look at the top of a ranking.** Some [amounts](amounts.md#impossible-amounts) cannot be right, and stay as filed. `is_latest` does not always help: an amendment brought one of $11.5 million in. Compare with the client's other quarters.
- **Null is blank or missing.** `absent_fields` lists the null fields that the filing's file has no element for. Of a contact, signer or address it means that the House [left out what was given](reading_the_fields.md#contact-details-are-withheld); `has_convictions` in it means that the form did not ask yet. Null and not in it is a blank: on `has_convictions`, a report of no activity.
- **[Test filings](coverage_and_comparability.md#test-filings) are in,** 9 reports and 8 registrations. None replaces a real filing. Leave out `registrant_name in ('LC System Test', 'LCS Load Test')` and `registrant_house_id = '40511'`.

Which firms earned most in the third quarter of 2026?

```sql
select
    any_value(registrant_name) as registrant,
    sum(income_usd) as income_usd,
    count(*) as clients
from duckdata.data.house.lobbying_disclosures.reports
where is_latest and report_year = 2026 and report_period = 'Q3'
group by registrant_house_id
order by income_usd desc nulls last
limit 10;
```

What was the Treasury lobbied on, and by whom?

```sql
select
    a.issue_area_name,
    count(distinct a.house_id) as clients,
    count(distinct (a.registrant_name, l.lobbyist_name)) as lobbyists
from duckdata.data.house.lobbying_disclosures.activities as a
join duckdata.data.house.lobbying_disclosures.activity_government_entities as e
    using (filing_id, activity_no)
left join duckdata.data.house.lobbying_disclosures.activity_lobbyists as l
    using (filing_id, activity_no)
where a.is_latest and a.report_year = 2026 and e.entity_code = '41' -- Treasury
group by all
order by clients desc
limit 10;
```

Who lobbies for a client at the end of a period is best read from that period's `activity_lobbyists`. `registration_lobbyists` has the LD-1 and the removals; those added in between are the rows of `activity_lobbyists` with `is_new`.

### One gift, several reports

A PAC's gift is on its organisation's report and on those of the lobbyists who control the PAC ([contributions repeat](amounts.md#contributions-repeat)). To count each once, take distinct gifts. Two real gifts alike in all six columns then count as one.

```sql
select report_year, count(*) as gifts, sum(amount_usd) as usd
from (
    select distinct
        report_year,
        contribution_type_code,
        if(lower(contributor_name) = 'self', filing_id, lower(contributor_name)) as giver,
        lower(payee_name) as payee,
        lower(honoree_name) as honoree,
        amount_usd,
        contribution_date
    from duckdata.data.house.lobbying_disclosures.contributions
    where is_latest
)
group by all
order by report_year;
```

### Joining to other data

| To | By |
|---|---|
| The same filing at LDA.gov | `registrant_id`, `filing_type_code` and the time: `signed_at` here is `posted_at` in [the Senate's tables](../../senate/lobbying_disclosures/clean_tables.md), from 2022-02-18 on; before, `posted_at` is up to two minutes later, so compare `client_senate_id` too. [The rules, and how they were tested](identifiers_and_matching.md#matching-the-senates-copy) |
| The same client there | `registrant_id` and `client_senate_id`. Not stable: [`senate_id`](identifiers_and_matching.md#senate_id) |
| The bodies contacted there | `entity_code` |
| Between the forms | `house_id` for LD-1 to LD-2, `registrant_house_id` for LD-203 |
| Members, committees, companies | [Names only](identifiers_and_matching.md#to-other-house-and-senate-data) |

## From raw

Every raw table and column goes somewhere. The dictionary names the raw column of each field; what is not a plain copy:

| Raw | Here |
|---|---|
| `registrations`, `reports`, `contribution_reports` | The tables of the same names, and one for each list |
| `unreadable` | 19 reports, read without the forbidden character reference (`&#x2;`) that made the file no XML; `xml_error` keeps why. The last, `2014_YearEnd/700739441`, is only zero bytes: `source_files.lost_filing_ids` |
| `archives`, `listings` | `source_files`, one row per ZIP |
| `filename`, `member_name` | `source_file`, `filing_id`, `house_document_id` |
| `house_id`, `senate_id` | Both as filed, and their parts as `registrant_house_id`, `registrant_id`, `client_senate_id` |
| `report_type` | `filing_type_code` with the `Y` of `no_lobbying` and, on an LD-203, the `A` of `amendment`; `filing_type_as_published` is without them. `report_period`, `is_amendment`, `is_termination` |
| `signed_date` | `filing_date`, and `signed_at` where a time is stated |
| Typed dates | Month first, whatever stands between; two-digit years from 51 are 19xx; `2020-02-10` too. 10 do not read, such as `02/31/2008`, `March 15`, `03312015` |
| Typed amounts | Without `$`, commas and blanks. One of 3,126,024 does not read, `95,158.05a` |
| Boxes | `Y`, `Yes`, `true`, `on` are true; `N`, `No`, `false`, `off` are false; blank is null, but false for `is_no_activity`, which only a tick says |
| `alis[].specific_issues` | `specific_issues` is one text, a blank line between where an activity has several; `specific_issues_texts` has those several one by one, on 26,283 activities |
| An element that is not in the file | Null, as a blank is, and its column is named in `absent_fields` |
| `alis[].federal_agencies` and its parts `_house`, `_senate`, `_other` | A row per body. The text is split at its commas, `Energy, Dept of` being read as `Energy - Dept of`. A ticked house is `U.S. HOUSE OF REPRESENTATIVES` or `U.S. SENATE`; `_other` stays one text, with `is_free_text` (21 rows). `entity_code` and `entity_name` are LDA.gov's for the body, by a list in [`_codes.py`](../../../../packages/dd_clean/src/dd_clean/house/lobbying_disclosures/_codes.py): of the filings for 2016 that both chambers have, each body named here is the one named there. Five names on 11 activities, such as `Senate Finance`, are not on its list, and they and the free texts have no code |
| `error_elements` | `misnamed_elements` |
| Lineage | As in raw. Of a repaired file, the effective day is the day signed, as for the others |

## How it is written

`just build house lobbying_disclosures` reads one snapshot of the lake, and of each ZIP the current landing, and replaces all 12 tables in one transaction. It took 80 s and 4.4 GB, and 3:38 on a busy machine. It builds from whatever ZIPs have landed, if only those of `LD` or `LC`: after a crawl that stopped half-way it is right for those, `source_files` names the others, and a table that nothing feeds is empty.

```sh
just scrape --if-changed house lobbying_disclosures
just build house lobbying_disclosures
```

A filing the House takes out of a ZIP leaves these tables with the next build. Raw keeps every landing.

## What a person does when a check refuses

A build that is refused changes no table.

| Message | Refuses | What to do |
|---|---|---|
| `landings_whole` | A ZIP with fewer or more filings in raw than files | The landing is not whole: scrape the ZIP again |
| `filings cannot be read` | A file of `unreadable` that is no XML for another reason than a forbidden character reference | Look at its `content` in raw. Teach `_repaired` the fault, or `lost` if nothing is there |
| `unique_key` | A `filing_id` twice, or an item number twice in a filing | Two files of one number in a ZIP: see what the House did |
| `submit_url_blank` | A `submit_url` that says something; all are blank | Give it a column in a new migration |
| `no report type known`, `no filer type known` | A code that gives no period, or no filer | Find out what it means, add it to `_tables.py` and to [codes.md](codes.md) |
| `neither yes nor no`, `no number` | A box or an amount filled by the filing system with another text | Read the rows in raw, extend `ticked` or `number` |
| `Could not convert string` ... `to INT64` | A Senate registrant number on an LD-203 that is no number; all 664,654 are, or blank | Read it in `senate_reg_id` of raw. Teach `registrant_id` in `_tables.py` the form, and keep the text in a column of its own |
| `column_emptied` | A column that had values and now has none. `xml_error`, the contacts, `signer_email`, `lobbyist_house_id` and the addresses on LD-203 may: a few filings have them, and the House can take them out | The House has stopped sending it, or renamed it. Compare with the landing before. If it is so, add the column to `sparse` of its table in `_tables.py` |
| `the migration has ..., the build ...` | A select whose columns or types are not the table's | A change to one without the other |
| A not-null constraint | A filing without a name or year | If it is real, allow the null in a new migration, and in the dictionary |

A warning only is logged where more than 100 dates or amounts of a column do not read: a new way to type them, for the macros `day` or `money`. An issue area, a method or a kind of gift that the lists in `_tables.py` and `_codes.py` lack has its code for a name.

## Deliberately left out

- **`submit_url`:** blank in every file.
- **Blank lines of the form.** An item that states nothing is no row; the numbers keep its place. Neither is one with nothing but a `0` of ownership (6), an amount of `.00` (3) or a tick for a new lobbyist (138).
- **The forbidden characters** of the 19 repaired files. Raw has the files.
- **Any repair of what people typed:** names, amounts out of all proportion, years such as 2046.
- **A person or client number.** There is [none to be had](identifiers_and_matching.md#lobbyists-have-no-number); a guessed one would look like a fact.
- **The Senate's copy.** It is a dataset of its own.

## Reference figures

A later crawl moves them; no check holds them.

| Figure | Value |
|---|---|
| Rows of each table | [data dictionary](lobbying_disclosures_clean_data_dictionary.md#tables) |
| Filings, and files in the 150 ZIPs | 1,863,027 of 1,863,028 |
| Latest: LD-1, LD-2, LD-203 | 60,368, 1,077,348, 638,527 |
| `income_usd`, `expenses_usd`, all filings, without the 19 repaired | $27,001,178,446.86, $42,346,362,227.06 |
| The same of 2024, latest | $2,257 million, $3,043 million |
| `amount_usd`, all items, and of the latest reports | $7,495,424,949.25, $6,895,205,774 |
| Activities, and the reports that have any | 2,179,895, 972,662 |
| Latest reports of no activity; and with an amount all the same | 151,233; 22,628 |
| `affiliated_organizations` registered, added, removed | 7,056, 7,845, 761 |
| `foreign_entities` registered, added, removed | 7,345, 3,456, 395 |
| `registration_lobbyists` registered, removed | 165,842, 85,794 |
| Names in `convictions` | 36, on 1,570 rows |
