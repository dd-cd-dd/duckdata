# US Senate

The Secretary of the Senate receives the reports that law and the Senate's rules ask of Senators, candidates, staff and lobbyists, and its [Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) publishes them. The [Select Committee on Ethics](https://www.ethics.senate.gov/) sets the forms of the ethics reports and reviews them. What they say is what the filers declare, not a measurement. Values are bands, names are typed without an identifier, and a correction is a further report beside the first, so count one version of each. What was filed on paper is a scan without text. The Senate takes reports down after some years, and the lake keeps what it has landed. How the data is fetched is in [sourcing](../../sourcing/senate/README.md); what the other chamber publishes is under [US House](../house/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Financial disclosure reports](#financial-disclosure-reports): assets, income, debts, posts and trades of Senators and candidates since 2012
- [Gift rule travel](#gift-rule-travel): trips that private sponsors paid for, received since 2023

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
    where report_kind = 'annual' and parse_status in ('parsed', 'inconsistent') and is_superseded is not true
    qualify row_number() over (partition by bioguide_id order by report_year desc, date_filed desc) = 1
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
select senator_bioguide_id, any_value(office_name) as office, count(*) as trips
from duckdata.data.senate.gift_travel.filings
where trip_filing_no = 1 and senator_bioguide_id is not null
group by senator_bioguide_id
order by trips desc
limit 10;
```
