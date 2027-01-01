# US House of Representatives

The [Clerk of the House](https://clerk.house.gov/) keeps the records of the House of Representatives, and receives and [publishes](https://disclosures-clerk.house.gov/PublicDisclosure) what law and the House's rules have Members, candidates, staff and lobbyists disclose. The [Committee on Ethics](https://ethics.house.gov/) sets the forms of the ethics filings, approves the trips that private sponsors pay for, and reviews what is filed; lobbyists file under the [Lobbying Disclosure Act](https://lobbyingdisclosure.house.gov/), with the Senate as well. So the data is what filers declare, not a measurement, and it is typed by hand: names vary, amounts are mostly bands or rounded, and a mistake is put right by a further filing beside the first, so count one version of each. The [lists of Members](#members) are the Clerk's own and GPO's, and the [spending](#statement-of-disbursements) is that of the [Chief Administrative Officer](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements). A filing is a row here with the PDF or file it came from. How the data is fetched is in [sourcing](../../sourcing/house/README.md); what the other chamber publishes is under [US Senate](../senate/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Financial disclosures](#financial-disclosures): assets, income, debts, posts and trades of Members and candidates since 2008
- [Gift travel](#gift-travel): trips that private sponsors paid for, since 2020
- [Foreign travel reports](#foreign-travel-reports): official travel abroad, who went where, when and at what reported cost, since 1994; scans from 1959
- [Lobbying disclosures](#lobbying-disclosures): who lobbies the federal government, for whom, on what and for how much, and what lobbyists gave
- [Statement of Disbursements](#statement-of-disbursements): what the House spends on itself, line by line, since July 2009
- [Scanned disbursement reports](#scanned-disbursement-reports): what the House spent, as printed from 1824 to 1994, with gaps
- [Printed financial disclosures](#printed-financial-disclosures): Members' disclosure reports for seven years from 1982 to 1991, as printed
- [Members](#members): who sat in the House and the Senate since 1789, with the Bioguide ID that joins the other datasets
- [Post-employment notifications](#post-employment-notifications): who left the House since 2007, and until when they may not lobby it

The clean tables have the [Bioguide ID](members/clean_tables.md#which-datasets-have-the-id) of the Members they name, and where the Senate publishes the same thing its table has [the same columns and words](financial_disclosures/clean_tables.md#words-shared-with-the-senate).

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
select f.filing_date, t.printed_name, t.owner, t.transaction_type, t.transaction_date, t.amount, f.pdf_url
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

## Foreign travel reports

What House committees, delegations and travelers spent on official foreign travel, paid with public funds, as the Congressional Record prints it, `duckdata.data.house.foreign_travel`: 4,048 reports with 82,178 lines since 1994, and scans from 1959. Start with `travel_lines`. Counts are of 2027-01-01. Overview and quirks: [foreign_travel/README.md](foreign_travel/README.md); how the tables are derived and queried: [clean_tables.md](foreign_travel/clean_tables.md); every column: [clean](foreign_travel/foreign_travel_clean_data_dictionary.md) and [raw](foreign_travel/foreign_travel_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `travel_lines` | One row per traveler and country, or per cost under a traveler: who went where, when and at what cost |
| `reports` | One row per report: the committee, delegation or traveler, the period, the sum, and what a later report did to it |
| `report_totals`, `report_notes` | The totals as printed, compared with the lines above them, and the footnotes |
| `printings`, `text_files`, `text_lines` | Each report in the Clerk's and GPO's files, and their full text with what each line was read as |
| `documents`, `pages`, `scanned_reports` | The PDFs, their text by page, and the page on which each report of 1959 to 1995 begins |
| `record_sections`, `clerk_listings`, `quarters` | What the two publishers list |

### Key details
- **Not the full cost of a trip.** Military aircraft, embassy support and the trip's purpose [are not in the reports](foreign_travel/what_a_report_says.md).
- **Self-reported and late.** Half are printed within 50 days of the period's end, nine in ten within 132.
- **Count a dollar once with `is_counted`.** An amended report may replace the first or add to it, and a trip can stand in two reports ([rules](foreign_travel/clean_tables.md#later-reports)).
- **Before 1994** there are scans only: what was spent is on the page, not in a table.

### Usage
What did each committee spend in a fiscal year?

```sql
select
    year(r.period_end + interval 3 month) as fiscal_year,
    r.committee_code,
    any_value(r.body) as body,
    count(distinct t.traveler_name) as travelers,
    round(sum(t.spent_usd)) as usd
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_counted and r.body_kind = 'committee'
group by fiscal_year, r.committee_code
order by fiscal_year desc, usd desc;
```

Where did one person travel? Names are as printed, so search with `ilike`.

```sql
select t.arrival_date, t.departure_date, t.country, t.spent_usd, r.body, r.text_url
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_counted and t.kind = 'visit' and t.traveler_name ilike '%Pelosi%'
order by t.arrival_date;
```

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
where a.is_latest and a.report_year = 2026 and e.entity_code = '41' -- Treasury
group by all
order by clients desc
limit 10;
```

More: [lobbyists by issue](lobbying_disclosures/reading_the_fields.md#null-and-blank).

## Statement of Disbursements

What the House spends on itself, every payment of every Member's office, committee, leadership and officer's office, `duckdata.data.house.disbursements`: 7,412,465 lines, $24.7 billion, 2009 Q3 to 2026 Q3, and the 69 books (PDF) they are printed in. Start with `transactions`. Counts are of the files landed on 2026-12-31. Overview and quirks: [disbursements/README.md](disbursements/README.md); how the tables are derived and queried: [clean_tables.md](disbursements/clean_tables.md); every column: [clean](disbursements/disbursements_clean_data_dictionary.md) and [raw](disbursements/disbursements_data_dictionary.md) data dictionaries.

| Tables | Hold |
|---|---|
| `transactions` | One row per line of spending: who was paid, by which office, for what, from which appropriation |
| `offices`, `summary` | What an office spent in a quarter, in all and by category, and in the budget year so far |
| `allowances` | What each Member may spend in the year, and for which district |
| `mass_communications` | Mass mail and messages of each Member, with their cost |
| `accountability`, `appropriations`, `general_fund_receipts` | The House's balances, in all and by appropriation, and what Members gave back |
| `excluded_payees`, `employee_index` | Names withheld a quarter earlier; the pages an employee is on |
| `totals`, `parses`, `table_parses` | The totals the House printed, and whether each book was read whole and adds up |
| `files`, `documents`, `pages`, `office_pages` | The files the House offers, the books held, their text, and the pages of an office |

### Key details
- **Members' salaries are not in it.** A Member as payee is being reimbursed.
- **The card company is the payee** of 28% of lines since 2024; `card_merchant` has the shop where one is given.
- **`quarter` is when it was posted, `budget_year` what it is charged to.** Compare spending with the yearly `allowances` by `budget_year`.
- **`coded_district` is out of date for some Members until 2025 Q2:** use the `allowances` table for the district.
- **Interns have money of their own:** filter `program` for what a Member's allowance paid.

### Usage
What did the House spend its money on in a quarter?

```sql
select object_class, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where quarter = '2026Q3'
group by object_class
order by amount_usd desc;
```

Which Members' offices spent most of their 2025 allowance?

```sql
select office_name, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where budget_year = 2025
  and member_name is not null
  and program = 'OFFICIAL EXPENSES OF MEMBERS'
group by office_name
order by amount_usd desc
limit 10;
```

## Scanned disbursement reports

What the House spent, as printed from 1824 to 1994, with gaps, `duckdata.data.house.disbursement_scans`: 230 reports, 109,623 pages, scanned by GPO. The text of pages, not rows of payments. Start with `volumes`. Overview and quirks: [disbursement_scans/README.md](disbursement_scans/README.md); how the tables are derived and queried: [clean_tables.md](disbursement_scans/clean_tables.md); every column: [clean](disbursement_scans/disbursement_scans_clean_data_dictionary.md) and [raw](disbursement_scans/disbursement_scans_data_dictionary.md) data dictionaries.

### Key details
- **Nobody has corrected the text.** The quarters of 1982 to 1994 read best, the printout of 1971 worst.
- **Files land over time:** `is_pdf_landed` and `page_texts_landed` say what is there.
- **The files themselves are at GPO,** at the `url` of `documents`: the published lake [leaves their bytes out](disbursement_scans/clean_tables.md).

### Usage
How much is there of the Clerk's reports, by decade?

```sql
select year(period_end) // 10 * 10 as decade, count(*) as reports, sum(page_count) as pages
from duckdata.data.house.disbursement_scans.volumes
where report_kind = 'clerk' and period_end is not null
group by all
order by decade;
```

## Printed financial disclosures

Members' yearly financial disclosure reports on 1982, 1984, 1985, 1987 to 1989 and 1991, as printed, `duckdata.data.house.printed_financial_disclosures`: 8 volumes, 14,596 pages. The text of pages, not rows of holdings. Start with `volumes`. Overview and quirks: [printed_financial_disclosures/README.md](printed_financial_disclosures/README.md); how the tables are derived and queried: [clean_tables.md](printed_financial_disclosures/clean_tables.md); every column: [clean](printed_financial_disclosures/printed_financial_disclosures_clean_data_dictionary.md) and [raw](printed_financial_disclosures/printed_financial_disclosures_data_dictionary.md) data dictionaries.

### Key details
- **Not a full run:** of four of the seven years only some Members are there ([coverage](printed_financial_disclosures/volumes_and_coverage.md)).
- **Most forms are filled in by hand or typewriter,** and handwriting comes out as noise in the text.
- **The files themselves are at GPO,** at the `url` of `documents`: the published lake [leaves their bytes out](printed_financial_disclosures/clean_tables.md).

### Usage
Which volume has which Members' reports?

```sql
select year(period_end) as reports_of, volume_no, citation, page_count, is_pdf_landed, pdf_url
from duckdata.data.house.printed_financial_disclosures.volumes
order by period_end, volume_no;
```

## Members

Who sat in Congress, in either chamber, `duckdata.data.house.members`: 4,176 people with a Bioguide ID in 26,278 terms since 1789, and 12,184 printed biographies to 2005. Start with `name_keys` to find a person by name, and with `terms` to know who sat when. Counts are of 2027-01-01. Overview and quirks: [members/README.md](members/README.md); how the tables are derived and queried: [clean_tables.md](members/clean_tables.md); every column: [clean data dictionary](members/members_clean_data_dictionary.md) and [raw](members/members_data_dictionary.md).

| Tables | Hold |
|---|---|
| `persons`, `terms`, `name_keys` | One row per person, per Congress and chamber served, and per name to match in it |
| `biographies`, `biography_service`, `service_tenures` | Everybody in the Biographical Directory of 2005, with the days of each service; today's Members since when |
| `current_members`, `members_elect`, `member_lists` | The 441 seats of today, vacant ones too; who was elected to the 119th and 120th Congress |
| `committees`, `committee_assignments` | Committees and subcommittees of today, and who sits on them |
| `roll_calls`, `roll_call_votes` | One House roll call a month since 1990, with every vote |
| `directory_editions`, `directory_sections`, `directory_members` | The Congressional Directory since 1869, by Member from 1997 to 2022 |
| `hearings`, `hearing_committees`, `hearing_members`, `hearing_references` | GPO's records of hearings to 1994, nearly all of 1961 to 1981 |
| `record_issues`, `record_members`, `bill_histories`, `bill_history_members` | Who spoke or voted on a day a month since 1994; who sponsored bills in each year since 1983 |
| `documents`, `pages`, `passages` | The files as served and their text |

### Key details
- **Every Senator since 1789 has an ID, and nearly every Representative since 1973.** Of those who left the House before, few: [coverage](members/bioguide_ids.md#coverage-by-period). `biographies` has them by name.
- **A surname and a State are not a person.** Match with the day too, and accept one match only: [the query](members/clean_tables.md#matching-a-name).
- **441 seats, not 435:** five Delegates and the Resident Commissioner are in the list. A vacant seat is a row.
- **Take party and chamber from `terms`,** not from `hearing_members`, where they can be of a later career.
- **Roll calls are a sample,** one a month, to tell who sat. They are not a voting record.

### Usage
Who sat for a State on a day, in either chamber?

```sql
select t.chamber, t.district, p.name, t.party, t.bioguide_id
from duckdata.data.house.members.terms as t
inner join duckdata.data.house.members.persons as p using (bioguide_id)
inner join duckdata.data.house.members.name_keys as k using (bioguide_id, congress, chamber)
where t.state = 'OK' and date '2026-03-25' >= k.valid_from and date '2026-03-25' < k.valid_to
order by t.chamber, t.district;
```

Who chairs the House's committees?

```sql
select a.committee_name, m.official_name, m.seat, m.party
from duckdata.data.house.members.committee_assignments as a
inner join duckdata.data.house.members.current_members as m using (seat)
where a.kind = 'committee' and a.leadership_position ilike 'chair%'
order by a.committee_name;
```

## Post-employment notifications

Who left the House since November 2007, from which office, and the day from which they may lobby it again, `duckdata.data.house.post_employment`: one table, `notifications`, a row per person and office left, 5,291 on 2027-01-01, 681 of them Members' own. Overview and quirks: [post_employment/README.md](post_employment/README.md). Derivation: [clean_tables.md](post_employment/clean_tables.md). Columns: [clean](post_employment/post_employment_clean_data_dictionary.md), [raw](post_employment/post_employment_data_dictionary.md). Raw holds one list in two formats: never add them up.

### Key details
- **A notice, not a finding.** No title, pay or next employer, nor whether the person lobbies.
- **Senior staff only:** those paid $130,500 a year or more, in the House's support offices $197,200 in 2026 ([thresholds](post_employment/restrictions_and_thresholds.md#the-pay-threshold)).
- **Lag:** about two months for staff. Odd years are high, as terms end then.
- **Missing:** Members who died in office, and most who moved to the Senate ([coverage](post_employment/who_is_listed.md)).

### Usage
How many left, by year?

```sql
select termination_year, count(*) as notices, count(*) filter (person_kind = 'member') as members
from duckdata.data.house.post_employment.notifications
where person_kind <> 'test'
group by all
order by termination_year;
```

Which former committee staff are still barred?

```sql
select person_name, committee_name, termination_date, eligibility_date
from duckdata.data.house.post_employment.notifications
where eligibility_date > current_date and office_kind = 'committee'
order by eligibility_date;
```
