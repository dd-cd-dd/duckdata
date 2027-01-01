# US House of Representatives

The [Clerk of the House](https://clerk.house.gov/) keeps the records of the House of Representatives, and receives and [publishes](https://disclosures-clerk.house.gov/PublicDisclosure) what law and the House's rules have Members, candidates, staff and lobbyists disclose. The [Committee on Ethics](https://ethics.house.gov/) sets the forms of the ethics filings, approves the trips that private sponsors pay for, and reviews what is filed; lobbyists file under the [Lobbying Disclosure Act](https://lobbyingdisclosure.house.gov/), with the Senate as well. So the data is what filers declare, not a measurement, and it is typed by hand: names vary, amounts are mostly bands or rounded, and a mistake is put right by a further filing beside the first, so count one version of each. A filing is a row here with the PDF or file it came from. How the data is fetched is in [sourcing](../../sourcing/house/README.md); what the other chamber publishes is under [US Senate](../senate/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Financial disclosures](#financial-disclosures): assets, income, debts, posts and trades of Members and candidates since 2008
- [Gift travel](#gift-travel): trips that private sponsors paid for, since 2020
- [Lobbying disclosures](#lobbying-disclosures): who lobbies the federal government, for whom, on what and for how much, and what lobbyists gave

## Financial disclosures

What Members, former Members and candidates file about their assets, income, debts and trades, `duckdata.data.house.financial_disclosures`: each of 43,314 filings since 2008 with its PDF, and the e-filed ones read into tables. Start with `filings`. Counts are of the lists of 2026-12-31. Overview and quirks: [financial_disclosures/README.md](financial_disclosures/README.md); how the tables are derived and queried: [clean_tables.md](financial_disclosures/clean_tables.md); every column: [clean](financial_disclosures/financial_disclosures_clean_data_dictionary.md) and [raw](financial_disclosures/financial_disclosures_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `filings` | One row per filing: who, seat, type, date, address of the PDF |
| `ptr_transactions`, `ptr_reports` | One row per trade of the e-filed trade reports (PTRs), and one per report |
| `schedule_reports`, and `schedule_a_assets` to `schedule_j_compensation` | The annual, candidate and like reports: assets, trades, income, debts, positions, agreements, gifts, trips |
| `investment_vehicles` | The accounts, trusts and companies that hold the assets and the shares traded, with their owners |
| `notices` | Extensions with the day a report is due, withdrawals and other letters |
| `documents`, `pages` | The PDFs held and their text, which is empty for scans |
| `asset_types` | The 48 codes printed after an asset, such as `[ST]` |

### Key details
- **Amounts are bands.** The lowest of a trade is $1,001 to $15,000.
- **A third of the PDFs are scans,** whose contents are in no table: no OCR is run.
- **Trades are due within 45 days,** annual reports on May 15 or, with an extension, by mid-August.
- **An amendment is a new filing** that mostly repeats the whole report, and does not name the one it amends.
- **Staff reports are not online,** so they are not here.

### Usage
Who reported most trades in 2026, in the reports that could be read?

```sql
select
    f.last_name,
    t.state_district,
    count(distinct t.document_id) as reports,
    count(*) as trades,
    sum(t.amount_low) as at_least
from duckdata.data.house.financial_disclosures.ptr_transactions as t
inner join duckdata.data.house.financial_disclosures.filings as f on t.document_id = f.document_id
where t.filing_status = 'New' and f.filing_date >= '2026-01-01'
group by all
order by trades desc
limit 20;
```

Who traded one share, here Nvidia's?

```sql
select f.filing_date, t.printed_name, t.owner_name, t.transaction_type_name, t.transaction_date, t.amount, f.pdf_url
from duckdata.data.house.financial_disclosures.ptr_transactions as t
inner join duckdata.data.house.financial_disclosures.filings as f on t.document_id = f.document_id
where t.ticker = 'NVDA'
order by f.filing_date desc;
```

## Gift travel

Trips that private sponsors paid for, taken by Members, officers and staff, `duckdata.data.house.gift_travel`: 10,004 filings of 2020 to 2026 online on 2026-12-31, each with its PDF. Start with `filings`. Overview and quirks: [gift_travel/README.md](gift_travel/README.md); how the tables are derived and queried: [clean_tables.md](gift_travel/clean_tables.md); every column: [clean](gift_travel/gift_travel_clean_data_dictionary.md) and [raw](gift_travel/gift_travel_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `filings` | One row per filing: who travelled, for which Member, when, and who paid |
| `destinations` | One row per place of a filing, with its country and US state |
| `trip_expenses` | What the sponsor paid, one row per amount |
| `trip_documents`, `traveler_forms`, `sponsor_forms`, `trip_approvals`, `form_entries` | How far the forms in each PDF could be read, and what they and the Committee's letters say |
| `documents`, `pages` | The PDFs held and their text, which is empty for scans |
| `index_entries` | What each yearly file of the Clerk says of a filing, word for word |

### Key details
- **Declared by the traveller and the sponsor,** and due 15 days after the trip.
- **Costs are in the PDFs only,** most of the early ones scans, so a sum over `trip_expenses` is never that of all trips.
- **Count trips with `trip_filing_no = 1`.** An amendment is a further filing.
- **The Clerk removes filings after six years;** the lake keeps what it has landed.

### Usage
Where does the Aspen Institute take people? The United States (105 trips), Italy (58) and Kenya (29) lead.

```sql
select d.country, count(distinct f.document_id) as trips
from duckdata.data.house.gift_travel.filings as f
inner join duckdata.data.house.gift_travel.destinations as d on f.document_id = d.document_id
where f.trip_filing_no = 1 and f.sponsor ilike '%aspen institute%'
group by all
order by trips desc
limit 3;
```

What did a trip cost? That takes some care: [the query](gift_travel/clean_tables.md#querying-safely).

## Lobbying disclosures

Who lobbies the federal government, for whom, on what and for how much, and what lobbyists gave, `duckdata.data.house.lobbying_disclosures`: 67,481 registrations, 1,130,892 activity reports and 664,654 contribution reports. Start with `reports`. Counts are of the crawl of 2026-12-31. Overview and quirks: [lobbying_disclosures/README.md](lobbying_disclosures/README.md); how the tables are derived and queried: [clean_tables.md](lobbying_disclosures/clean_tables.md); every column: [clean](lobbying_disclosures/lobbying_disclosures_clean_data_dictionary.md) and [raw](lobbying_disclosures/lobbying_disclosures_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `registrations`, `registration_lobbyists` | Who registered to lobby for whom (LD-1); the lobbyists named then, or taken off later |
| `reports` | One row per client and period (LD-2): income or expenses |
| `activities`, `activity_lobbyists`, `activity_government_entities` | What was lobbied on, by whom, and which chamber or agency |
| `affiliated_organizations`, `foreign_entities` | Who stands behind a client |
| `contribution_reports`, `contributions` | What registrants and lobbyists gave, to or for whom (LD-203) |
| `convictions` | Lobbyists' convictions, disclosed since 2019 |
| `source_files` | One row per ZIP of the House: what has landed |

### Key details
- **Filter `is_latest`.** Amendments stand beside what they amend.
- **Reports are useful from 2012 Q4,** registrations from 2013, contributions from 2008. 2025 Q2 is missing at the source.
- **Do not add income and expenses:** an organisation's expenses include the fees its firms report as income. [Dollars by quarter](lobbying_disclosures/amounts.md#amendments-replace).
- **Amounts are as typed.** Look at the top of a ranking: [some cannot be right](lobbying_disclosures/amounts.md#impossible-amounts).
- **Reports are due 20 days after the quarter,** contribution reports 30 days after the half-year.

### Usage
Which firms had the most lobbying income in 2025, which lacks its second quarter?

```sql
select
    registrant_name,
    sum(income_usd) as income_usd,
    count(distinct house_id) as clients
from duckdata.data.house.lobbying_disclosures.reports
where is_latest and report_year = 2025 and not is_self_lobbying
group by all
order by income_usd desc
limit 10;
```

What was the Treasury lobbied on in 2026, and by how many?

```sql
select
    a.issue_area_name,
    count(distinct a.house_id) as clients,
    count(distinct (a.registrant_name, l.lobbyist_name)) as lobbyists
from duckdata.data.house.lobbying_disclosures.activities as a
inner join duckdata.data.house.lobbying_disclosures.activity_government_entities as e
    using (filing_id, activity_no)
left join duckdata.data.house.lobbying_disclosures.activity_lobbyists as l
    using (filing_id, activity_no)
where a.is_latest and a.report_year = 2026 and e.entity_name like 'Treasury%'
group by all
order by clients desc
limit 10;
```

More: [lobbyists by issue](lobbying_disclosures/reading_the_fields.md#null-and-blank).
