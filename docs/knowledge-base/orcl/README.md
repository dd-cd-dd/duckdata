# ORCL: Office of the Registrar of Consultant Lobbyists

The [Registrar of Consultant Lobbyists](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists) is an independent UK statutory officer. The office was set up by [Part 1 of the Lobbying Act 2014](https://www.legislation.gov.uk/ukpga/2014/4/part/1) to keep one public register: the firms that are paid to lobby UK ministers and permanent secretaries for someone else. A firm must be on it before it lobbies, and every quarter it files a return naming the clients it lobbied for, or was paid to lobby for, or says there was nothing to declare. The office charges the firms for this, checks their returns, investigates and can fine up to £7,500; its yearly statement of accounts reports on that. The register is small, 247 firms at 31 March 2026, and it is what the firms declare, not a measurement. It leaves out in-house lobbyists, who are the larger part of lobbying, and says nothing of who was met, when, how often or about what. How the data is fetched is in [sourcing](../../sourcing/orcl/README.md).

On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Register of Consultant Lobbyists](#register-of-consultant-lobbyists): firms, their quarterly returns and clients since 2015, and the Registrar's statements of accounts

## Register of Consultant Lobbyists

Thirteen clean tables, `duckdata.data.orcl.rcl`, one per thing the Registrar publishes. Start with `return_clients`. Counts are of the crawl of 2026-12-21. Overview and quirks: [rcl/README.md](rcl/README.md); how the tables are derived and queried: [clean_tables.md](rcl/clean_tables.md).

### Clean Data: `duckdata.data.orcl.rcl.return_clients`
Who lobbied for whom: one row per client named on a return, as the register shows it today. 31,275 rows, 266 firms, 6,776 client names, 2015 Q1 to 2026 Q3. [Knowledge Base](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclreturn_clients)

### Clean Data: `duckdata.data.orcl.rcl.returns`
Who filed: one row per return, with clients (4,604), nil (1,983) or blank (12). [Knowledge Base](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclreturns)

### Clean Data: `duckdata.data.orcl.rcl.registrants`
One row per register entry: status, dates, company number, address, code of conduct, the Registrar's notes. 256 current, 60 ceased, and 36 that only the bulk files name (one, `Test CMS`, is a test row). [Knowledge Base](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclregistrants)

### Clean Data: `duckdata.data.orcl.rcl.officers`
The directors or partners each firm lists now; not the people who lobby. 7,344 rows. [Knowledge Base](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclofficers)

### Clean Data: `duckdata.data.orcl.rcl.clients`, `client_page_registrants`
The 6,237 client records, and the firms each client's own page names by quarter (29,865 rows): the same declarations as `return_clients`, seen from the client. Knowledge Base: [clients](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclclients), [client_page_registrants](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclclient_page_registrants)

### Clean Data: `duckdata.data.orcl.rcl.quarterly_file_clients`, `register_editions`, `bulk_files`
The Registrar's bulk files: the returns of each quarter from 2023 Q1 as a file gave them, lost firms included (9,958 rows); who was on the register in each yearly file, under its name then (963); and which files exist (56). Knowledge Base: [quarterly_file_clients](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclquarterly_file_clients), [register_editions](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclregister_editions), [bulk_files](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclbulk_files)

### Clean Data: `duckdata.data.orcl.rcl.accounts_years`, `civil_penalties`, `accounts_documents`, `accounts_pages`
From the statements of accounts: registrants, notices, penalties, fees and costs for the 12 financial years from 2014-15; the 16 penalties that name a firm; the documents (18) and their text by page (418). Knowledge Base: [accounts_years](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclaccounts_years), [civil_penalties](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclcivil_penalties), [accounts_documents](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclaccounts_documents), [accounts_pages](rcl/rcl_clean_data_dictionary.md#duckdatadataorclrclaccounts_pages)

### Raw Data: `duckdata.raw.orcl.rcl`
Eighteen tables, one per kind of page or file, text as published. [Data dictionary](rcl/rcl_data_dictionary.md); [how they are fetched](../../sourcing/orcl/RCL_register_of_consultant_lobbyists.md)

### Key details
- **Declared, not measured.** A client row says the firm lobbied for this client or was paid to; not whom, when, how much or what it cost ([what a return says](rcl/what_a_return_says.md)).
- **Quarterly.** Returns are due within two weeks of the quarter's end. Every crawl takes the register's pages whole and raw keeps each one, so read a raw table's last `dd_sourced_at` ([landings](../../dev/ARCHITECTURE.md#landings)).
- **Rewritten in place.** The register shows returns as corrected and firms under today's name, without a date.
- **Early leavers are gone.** Profiles give 69 firms at 31 March 2016; the official count is 116. For the size of the register use `accounts_years` ([coverage](rcl/coverage_and_comparability.md)).
- **2023 Q2 is missing** from every profile.
- **One firm bends the totals.** Policy Connect began to list hundreds of clients in 2017 Q3: 46.9% of all client rows in 2018.
- **Never add the three client tables.** `return_clients`, `client_page_registrants` and `quarterly_file_clients` tell of the same declarations.

### Usage
Which firms declared Pfizer as a client in 2026 Q3? Hanover and Portland. Client names are free text, so search with `ilike` and read the spellings.

```sql
select registrant_name, client_name_as_listed
from duckdata.data.orcl.rcl.return_clients
where quarter_start = '2026-07-01' and client_name ilike '%pfizer%'
order by registrant_name;
```

How many firms filed in each quarter, and how many named clients? In 2026 Q3, 258 filed: 188 with clients, 70 nil. The early quarters are too low, because firms that left have no profile.

```sql
select quarter_start,
    count(distinct registrant_id) as firms,
    count(distinct registrant_id) filter (where outcome = 'clients') as with_clients,
    count(distinct registrant_id) filter (where outcome = 'nil') as nil
from duckdata.data.orcl.rcl.returns
group by quarter_start
order by quarter_start;
```

How has the register grown, by the official count? From 41 registrants at 31 March 2015 to 247 at 31 March 2026.

```sql
select year_end, registrants, notices_of_intention, penalties_collected_gbp
from duckdata.data.orcl.rcl.accounts_years
order by year_end;
```
