# US Senate

The Secretary of the Senate receives the reports that law and the Senate's rules ask of Senators, candidates, staff and lobbyists, and its [Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) publishes them. The [Select Committee on Ethics](https://www.ethics.senate.gov/) sets the forms of the ethics reports and reviews them. What they say is what the filers declare, not a measurement. Values are bands, names are typed without an identifier, and a correction is a further report beside the first, so count one version of each. What was filed on paper is a scan without text. The Senate takes reports down after some years, and the lake keeps what it has landed. How the data is fetched is in [sourcing](../../sourcing/senate/README.md); what the other chamber publishes is under [US House](../house/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Financial disclosure reports](#financial-disclosure-reports): assets, income, debts, posts and trades of Senators and candidates since 2012
- [Gift rule travel](#gift-rule-travel): trips that private sponsors paid for, received since 2023
- [Lobbying disclosures](#lobbying-disclosures): who lobbies for whom, on what and for how much since 1999, and what lobbyists gave to politicians since 2008
- [Members](#members): every Senator since 1789 and the seat held, and today's Senators and their committees
- [Post-employment reports](#post-employment-reports): who left the Senate since 2007, and until when they may not lobby it

The clean tables have the [Bioguide ID](../house/members/clean_tables.md#which-datasets-have-the-id) of the Senators they name, and where the House publishes the same thing its table has [the same columns and words](financial_disclosures/clean_tables.md#words-shared-with-the-house).

## Financial disclosure reports

What Senators, former Senators and candidates file about their assets, income, debts, posts and trades, `duckdata.data.senate.financial_disclosures`: 5,745 reports filed 2012-01-13 to 2026-12-30, on 2026-12-31, in twenty-one tables. Start with `reports`. Overview and quirks: [financial_disclosures/README.md](financial_disclosures/README.md); how the tables are derived and queried: [clean_tables.md](financial_disclosures/clean_tables.md); every column: [clean](financial_disclosures/financial_disclosures_clean_data_dictionary.md) and [raw](financial_disclosures/financial_disclosures_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `reports`, `extension_notices`, `search_filters` | Every report listed, with filer, kind, year and the version that stands; the days an extension gave; the filters of the search |
| `ptr_reports`, `ptr_transactions` | The reports of trades (PTRs) filed online, and a row per trade |
| `annual_reports`, `annual_report_parts` | Annual, candidate, new filer and termination reports, how each was read, and the answer of each Part |
| `honoraria`, `earned_income`, `assets`, `annual_transactions`, `gifts`, `travel`, `liabilities`, `positions`, `agreements`, `compensation` | A row per line of Parts 1 to 10 |
| `report_texts`, `report_files`, `documents`, `pages` | The text of each page; the scans and attachments, and where their bytes are |

### Key details
- **Amounts are bands,** and a spouse's or child's own assets stop at "over $1,000,000".
- **Count one version of each report:** `is_superseded is not true`. An amendment repeats the whole report.
- **Every fifth report is a scan** without text, and all of 2012 and 2013.
- **Senators who left by January 2019 are missing:** eFD takes reports down six years after a Senator leaves.
- **Trades are due within 45 days,** annual reports by 15 May or, with an extension, by 13 August.

### Usage
The latest trades, one version of each report:

```sql
select filer_name, transaction_date, owner, transaction_type, asset_name, ticker, amount, url
from duckdata.data.senate.financial_disclosures.ptr_transactions
where is_superseded is not true
order by report_date desc, transaction_date desc
limit 100;
```

The assets on the latest annual report of each Senator, with the bounds of their value:

```sql
with last_report as (
    select report_id
    from duckdata.data.senate.financial_disclosures.annual_reports
    where report_kind = 'annual' and parse_status in ('parsed', 'checks_failed') and is_superseded is not true
    qualify row_number() over (partition by bioguide_id order by report_year desc, filing_date desc) = 1
)

select filer_name, report_year, asset_name, value, value_low, value_high, income_types, url
from duckdata.data.senate.financial_disclosures.assets
inner join last_report using (report_id)
order by filer_name, line_no;
```

## Gift rule travel

Trips of Senators and Senate staff that private sponsors paid for, as disclosed under Senate Rule 35, `duckdata.data.senate.gift_travel`. Start with `filings`. Counts are of the index of 2026-12-31. Overview and quirks: [gift_travel/README.md](gift_travel/README.md); how the tables are derived and queried: [clean_tables.md](gift_travel/clean_tables.md); every column: [clean](gift_travel/gift_travel_clean_data_dictionary.md) and [raw](gift_travel/gift_travel_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `filings` | One row per filing, 1,992: who travelled, for which Senator, when |
| `documents`, `pages` | One row per PDF, 1,992: size, hash, pages, whether it has text; and one per page, 43,700, empty for a scan |
| `trip_documents` | One row per PDF: whether its forms can be read without OCR; none can |

### Key details
- **Received 2023-01-02 to 2026-12-23.** The Senate keeps a filing at most four years.
- **Sponsor, destination and cost are in the PDFs only,** which are scans.
- **Due 30 days after the trip.** Amendments are filings of their own: `opens_with_amendment_cover` marks 172.
- **No identifiers of people;** the clean table adds the Bioguide ID of the Senator and a `trip_id`.

### Usage
How many trips were disclosed each year? 503, 461, 319 and 606 for 2023 to 2026, by year of receipt.

```sql
select year(date_received) as received, count(*) as trips
from duckdata.data.senate.gift_travel.filings
where trip_filing_no = 1
group by received
order by received;
```

Whose offices took the most?

```sql
select member_bioguide_id, any_value(member_name) as office, count(*) as trips
from duckdata.data.senate.gift_travel.filings
where trip_filing_no = 1 and member_bioguide_id is not null
group by member_bioguide_id
order by trips desc
limit 10;
```

## Lobbying disclosures

Registrations, activity reports and contribution reports under the Lobbying Disclosure Act, as LDA.gov serves them, `duckdata.data.senate.lobbying_disclosures`. Start with `filings`, and ask `coverage` first which years are here. Overview and quirks: [lobbying_disclosures/README.md](lobbying_disclosures/README.md); how the tables are derived and queried: [clean_tables.md](lobbying_disclosures/clean_tables.md); every column: [clean](lobbying_disclosures/lobbying_disclosures_clean_data_dictionary.md) and [raw](lobbying_disclosures/lobbying_disclosures_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `filings` | One row per registration or activity report: who pays whom, and how much |
| `activities`, `activity_lobbyists`, `activity_government_entities` | The issue areas of a filing; the lobbyists on each; the bodies of government contacted |
| `foreign_entities`, `affiliated_organizations`, `convictions` | Who stands behind a client; a listed lobbyist's conviction |
| `contribution_reports`, `contributions` | The LD-203 reports, and the gifts on them |
| `registrants`, `clients`, `lobbyists`, `codes` | What a number or code stands for |
| `coverage` | One row per part of the crawl: is a year here, and whole |
| `documents`, `pages` | The filings as files: empty so far |

### Key details
- **Amendments stand beside what they amend.** Filter `is_latest`.
- **Income and expenses overlap,** and a null amount is not zero.
- **Registrant and client are as they stand today,** not as filed.
- **The [House's copy](../house/README.md#lobbying-disclosures) has the same filings,** nearly none from before late 2012.

### Usage
Which firms earned most from lobbying in the last quarter of 2016?

```sql
select registrant_name, sum(income_usd) as income_usd, count(distinct client_id) as clients
from duckdata.data.senate.lobbying_disclosures.filings
where is_latest and report_year = 2016 and report_period = 'Q4'
group by registrant_id, registrant_name
order by income_usd desc nulls last
limit 10;
```

Which years are here, and whole?

```sql
select part, is_complete, records_stated, records_here
from duckdata.data.senate.lobbying_disclosures.coverage
order by part;
```

## Members

Every Senator since 1789, with Bioguide ID, class of seat and days, and today's 100 with their committees, `duckdata.data.senate.members`. Start with `state_senators` for the past and `senators` for today. Counts are of 2027-01-01. Overview and quirks: [members/README.md](members/README.md); how the tables are derived and queried: [clean_tables.md](members/clean_tables.md); every column: [clean data dictionary](members/members_clean_data_dictionary.md) and [raw](members/members_data_dictionary.md). To find somebody by name, or both chambers at once, use the House's [`members`](../house/README.md#members).

| Tables | Hold |
|---|---|
| `senators` | One row per Senator of today, 100: Bioguide and LIS IDs, class, leader's post, offices, telephone |
| `committees`, `committee_assignments` | The 27 committees and 70 subcommittees of today, and 1,380 places on them |
| `state_senators`, `service_periods` | Every service since 1789, 2,192 by State and class, 2,197 in order of time |
| `appointments`, `deaths_in_office`, `former_senators`, `party_changes` | Senators appointed since 1913, 303 who died in office, former ones alive or dead since 2000, 22 who changed party |
| `documents`, `pages`, `passages` | The files as served and their text, booklets of committee places since 2006 among them |

### Key details
- **A seat is a State and a class,** and outlasts the person. The class says when the term ends.
- **Two Senators Graham of South Carolina served in 2026:** match by first name or day too.
- **Independents are `D` in `committee_assignments`:** it is the side they sit with.
- **The two lists of past Senators differ** in about 60 first days.

### Usage
Who has held the seats of a State since 1950, and how did each leave?

```sql
select senate_class, senator_name, party, start_date, end_date, comments
from duckdata.data.senate.members.state_senators
where state = 'OH' and (end_date > '1950-01-01' or is_serving)
order by senate_class, start_date;
```

Who chairs the committees, and who is the ranking member?

```sql
select committee_name, position, first_names, last_name, party, state
from duckdata.data.senate.members.committee_assignments
where kind = 'committee' and position in ('Chairman', 'Ranking')
order by committee_name, position;
```

## Post-employment reports

Who left the Senate since November 2007, and the period in which they may not lobby it, one year for senior staff and two for Senators, `duckdata.data.senate.post_employment`. Start with `notifications`, which has the columns of the [House's](../house/README.md#post-employment-notifications). Counts are of 2027-01-01. Overview and quirks: [post_employment/README.md](post_employment/README.md). Derivation: [clean_tables.md](post_employment/clean_tables.md). Columns: [clean](post_employment/post_employment_clean_data_dictionary.md), [raw](post_employment/post_employment_data_dictionary.md).

| Tables | Hold |
|---|---|
| `notifications` | One row per person, office and day of leaving, 4,282, however many reports list it |
| `report_entries` | Every line of every report, 5,072: the reports overlap |
| `reports`, `web_pages` | The links to the yearly reports, dead ones too; the text of their pages |

### Key details
- **Updated twice a month,** about two weeks behind. Dates are corrected without a mark.
- **Compare with the House by `restriction_start_date`:** `termination_date` is for staff the day after the last day here, and the last day there ([why](../house/post_employment/who_is_listed.md#comparing-with-the-senate)).
- **Committee names changed in spring 2019:** group by `committee_name` ([offices](post_employment/names_and_offices.md)).

### Usage
Which former Senators are still barred?

```sql
select person_name, office_name, restriction_start_date, eligibility_date
from duckdata.data.senate.post_employment.notifications
where person_kind = 'member' and eligibility_date > current_date
order by eligibility_date;
```

From which committees did staff leave, on which side?

```sql
select committee_name, office_party, count(*) as people
from duckdata.data.senate.post_employment.notifications
where office_kind = 'committee' and termination_date >= date '2019-05-02'
group by all
order by people desc;
```

Senior people leaving either chamber, by year of the first day barred:

```sql
select chamber, year(restriction_start_date) as barred_from, count(*) as notices
from (
    from duckdata.data.house.post_employment.notifications
    union all by name
    from duckdata.data.senate.post_employment.notifications
)
where person_kind <> 'test' and repeats_notification_id is null
group by all
order by barred_from, chamber;
```
