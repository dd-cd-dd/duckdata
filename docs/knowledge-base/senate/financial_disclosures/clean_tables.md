# Senate financial disclosure reports: how the clean tables are derived

Why `duckdata.data.senate.financial_disclosures` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](financial_disclosures_clean_data_dictionary.md). The DDL and comments are [V47](../../../../incubator/V47__data_senate_financial_disclosures.sql), [V48](../../../../incubator/V48__data_senate_ptr_transactions.sql) for the two tables of trades, and [V49](../../../../incubator/V49__data_senate_annual_report_parts.sql) for the twelve of annual reports. The build is [`dd_clean/senate/financial_disclosures`](../../../../packages/dd_clean/src/dd_clean/senate/financial_disclosures/), the raw tables and the source are in the [sourcing file](../../../sourcing/senate/EFD_financial_disclosure_reports.md). Counts are of the list read on 2026-12-31, those from inside reports of the 3,910 pages held on 2027-01-01 at 02:48 UTC, with 1,645 reports still to be asked for. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | Question |
|---|---|
| **`reports`** | **Who filed what, when, and which version stands? Start here** |
| `ptr_transactions` | Who bought and sold what, when, and in which band? |
| `ptr_reports` | Of which trade reports could the trades be read? |
| `assets` | What did a filer own, in which band, and what did it yield? Part 3 |
| `liabilities` | What did a filer owe, to whom and at what rate? Part 7 |
| `earned_income`, `honoraria`, `compensation` | Who paid the filer or the spouse, and for what? Parts 2, 1, 10 |
| `positions`, `agreements` | Which posts and contracts outside the Senate? Parts 8, 9 |
| `gifts`, `travel` | What was given or paid for? Parts 5, 6 |
| `annual_transactions` | Which trades does the annual report list? Parts 4a, 4b |
| `annual_reports` | Of which annual reports could the Parts be read? |
| `annual_report_parts` | Did the filer answer yes, no, or was it not asked? |
| `extension_notices` | Who got more time, and until when? |
| `report_files` | Which images or attachments make up a report, in which order? |
| `report_texts` | What does a report filed online say? |
| `search_filters` | What do the codes mean, and how many reports does the site count? |
| `documents` | Is a file held, how large is it, and has it text? |
| `pages` | What does an attached PDF say? |

```
reports --report_id--> report_texts          filed online
        --report_id--> extension_notices     kind extension, online
        --report_id--> ptr_reports           kind ptr
                       --report_id--> ptr_transactions   kind ptr, online
        --report_id--> annual_reports        kinds annual, candidate, new_filer, termination
                       --report_id--> annual_report_parts, assets, liabilities, ...   of them, online
        --report_id--> report_files --document_id--> documents --document_id--> pages
```

`reports` has everything that is true of a report as a whole, also what raw has in four tables: the list, the filters, the page and the answer of a page that did not open. So one table answers most questions.

## Rules from raw

| Rule | Why |
|---|---|
| A report that any landing of the list names has a row, as last listed. `is_listed` says whether the last list still has it | eFD takes a Senator's reports down six years after they leave. Every other table takes only what raw holds now |
| `report_kind` comes from the title | The site's type `7`, Annual, also holds reports of candidates, new filers and those who left |
| Runs of spaces become one, outer ones go, and HTML entities become characters | 1,156 rows of the list have extra spaces, one has an entity |
| `last_name` ends at the first comma. What follows is `name_suffix`, unless it is empty or a number | `Hagerty, IV`, `Perdue , Jr`, `Duckworth, 2242854`. `listed_name` keeps it all |
| `report_year` is the year in the title, else that in the page's window title | `Candidate Report` has no year in the list, but its page is titled `Annual Report for 2018` |
| `report_date` of a PTR filed online is the day of its first filing in Washington: the day on the page, which is `filing_date` on every first version | The day in the list's title is in UTC on 77 of the 1,843, all filed in the evening, and so one later. In `title` it stays as listed |
| `filed_at` has no time zone | The page names none. The shift above fits Washington time |
| A table's row is one line of `report_text`, tabs between its cells | The words of a report can be searched, and nothing on the page is lost. The site's menus, buttons and help texts are left out |
| `filing_date` is `date_filed` in raw | One name for the day of filing in both chambers |
| A value the source does not give is null | Nothing is filled in: not the 228 missing states either, which [the name would give](names_and_joins.md#state_code) |

### Words shared with the House

Where the [House's reports](../../house/financial_disclosures/clean_tables.md#words-shared-with-the-senate) state the same fact, the column has the same name there, and the same words in it. What the page shows stays beside it, in the column that ends in `_as_published`. The House's page has a query over the trades of both, and what the two do not share.

| Column | Word: what the Senate's page shows |
|---|---|
| `owner` | `self`: `Self`. `spouse`: `Spouse`. `joint`: `Joint`. `dependent_child`: `Child`, `Dependent Child` in the totals of a PTR |
| `transaction_type` | `purchase`: `Purchase`. `sale_full`: `Sale (Full)`. `sale_partial`: `Sale (Partial)`. `exchange`: `Exchange` |
| `report_kind` | By [title](financial_disclosures_clean_data_dictionary.md#report-kinds). Shared: `annual`, `candidate`, `new_filer`, `termination`, `ptr`, `extension`, `blind_trust`. `miscellaneous` is the Senate's alone |
| `asset_type` | By type, and where a type is not in the table below by its `asset_category`, as `IRA` by `Retirement Plans` |

| `asset_type` | `asset_type_as_published`, or `asset_category` |
|---|---|
| `stock` | `Stock`, `American Depository Receipt` |
| `private_stock` | `Non-Public Stock` |
| `option` | `Stock Option` |
| `corporate_bond` | `Corporate Bond`, `Foreign Bond`, `Foreign Bonds` |
| `government_security` | `Municipal Security`, `US Treasury/Agency Security`, `Government Securities` |
| `structured_note` | `Equity Index-Linked Note` |
| `mutual_fund` | `Mutual Fund`, `Stable Value Fund`, `Common Trust Fund of a Bank` |
| `exchange_traded_product` | `Exchange Traded Fund/Note` |
| `private_fund` | `Investment Fund` |
| `reit` | `REIT` |
| `cryptocurrency` | `Cryptocurrency` |
| `commodity_or_currency` | `Commodities/Futures Contract` |
| `bank_deposit` | `Bank Deposit` |
| `brokerage_account` | `Brokerage/Managed Account` |
| `retirement_account` | `Retirement Plans` |
| `deferred_compensation` | `Deferred Compensation` |
| `education_savings` | `Education Savings Plans` |
| `custodial_account` | `UGMA/UTMA` |
| `insurance` | `Life Insurance` |
| `annuity` | `Annuity` |
| `real_estate` | `Residential`, `Commercial`, `Unimproved Land` |
| `farm` | `Farm/Ranch` |
| `mineral_rights` | `Mineral Rights` |
| `business` | `Business Entity` |
| `trust` | `Trust` |
| `intellectual_property` | `Intellectual Property` |
| `personal_property` | `Personal Property` |
| `receivable` | `Accounts Receivable` |
| `other` | `Other` |

The House alone has `stock_award`, `asset_backed_security`. A type that is in no list is null and logged by the build.

### Versions of a report

The list numbers amendments but does not say of which report. The build looks for it among the reports of the same filer, kind and period: the `report_date` of a PTR, the `report_year` of others, and for an extension its number.

| Case | `amends_report_id`, `amended_by_report_id` | `is_superseded` |
|---|---|---|
| One report at each number: original, 1, 2 | Joined, each to the next | True on all but the last |
| Two or three PTRs filed on one day, of which not all are amended | Null | Null on those that may be the amended one |
| Several candidate reports of which a year is not known yet, as a page is not held | Null | Null on each that has a later number beside it |
| The report before is not listed | Null | False on the last |
| On paper, where amendments have no number | Null | Null if the filer has an amendment of that kind, filed the same day or later; else false |
| Online, with a later correction on paper | Null | False: such a letter adds to a report and does not restate it |

- The number is the list's. On 4 reports the page has one higher: Martin Heinrich 1 (for 2014), Ron L Wyden 3 (for 2014). eFD then seems to lack an amendment, so a version may be missing between the two. A build logs each and goes on.
- The number of an extension is the page's: the list has Alsobrooks' notices for 2024 as 1, 2, 2 and 4, their pages 1 to 4. A build logs that too.
- Null means unclear, so `is_superseded is not true` keeps a report rather than lose it.
- **A report filed online can have been corrected on paper, and no column says so.** 64 online annual reports that stand, and 19 PTRs, have a paper amendment of the same kind by the same filer within a year after them. It may be of that report or of another: a letter of Baldwin's of 2017 adds a pension to her reports for 2012 to 2015, one of Blunt's of 2018 corrects the rate of a mortgage. [The query](#querying-the-tables) below lists them; the images have to be read.
- All 386 annual amendments filed online are joined, and 179 of 191 of PTRs. Of candidates' 77 of 152 are: where a page does not open, its year stays unknown.

### Trades

`ptr_transactions` has a row per line of a periodic transaction report (PTR) filed online. Its page is one table of nine columns, the same on all 1,269 pages read, filed from 2014 to 2026.

| Rule | Why |
|---|---|
| The key is `report_id` and `line_no`, the place on the page | `transaction_no`, the `#` of the page, stands twice in a few reports |
| `--` and an empty cell are null | The site writes `--` for nothing |
| `amount` is the band as written; `amount_low` and `amount_high` are its bounds | `Over $50,000,000` has the low bound 50,000,000, which the trade is above, and no high one |
| An exchange has the asset given in `ticker` and `asset_name`, the one received in `received_ticker` and `received_asset_name` | The page writes both into one cell, `(Exchanged)` and `(Received)`. Some exchanges name one asset only, and it is not said which: it is in `asset_name` |
| What stands in grey under the name of an asset has columns of its own: bond, option, company, platform | The form asks for it by type of asset. In an exchange it stands below the asset received |
| `bond_maturity` and `option_expiry` are kept as typed, and read as a day beside it | Two digits of a year are 20xx: nothing traded since 2012 ended before 2000. What is no day is null |
| `bond_coupon_percent` is null if the filer left out the sign | `3.25` is most likely percent, but the page does not say so |
| A ticker that stands only in the name is left there | `ENB-Enbridge Inc.` has no `ticker` |
| The filer, the day of filing and the version are those of the report in `reports` | So most questions need no join |

`ptr_reports` has a row for **every** PTR listed and says in `parse_status` how the reading went, in the [words of all datasets](../../../dev/clean-table-patterns.md#parse_status):

| `parse_status` | Means | Rows in `ptr_transactions` |
|---|---|---|
| `parsed` | Every line was read, and they are as many as the totals on the page say, in all and by owner | All |
| `checks_failed` | Every line was read, but the page says that it has others. `parse_problems` has both counts | All |
| `unparsed_layout` | Something in the table is not as known: another column, band, owner or type. `parse_problems` has the line | None |
| `unparsed_scan` | Filed on paper: images only | None |
| `not_opened`, `not_fetched` | The page is not held, as in `reports` | None |

A page is read whole or not at all, and one that is `unparsed_layout` or `checks_failed` does not stop the build: it is logged as a warning.

An amendment is marked in both tables, and `amends_report_id` leads to the version before it by the rule [above](#versions-of-a-report): the page states the day of the first filing and the number of the amendment, no more. Of the 191 amendments online 179 are joined. For 11 the filer has two or three PTRs of that day, 8 of them Boozman's, and for 1 none is listed. `is_superseded` is null on the reports that may be the one amended.

### Parts of annual reports

An annual, new filer, candidate or termination report filed online is one page of twelve sections: Parts 1 to 3, 4a, 4b, 5 to 10, then attachments and comments. The sections, their columns and the markup of each cell are the same on all 1,209 pages read, filed from 2014 to 2026. There is one layout, and it is the one parsed.

| Rule | Why |
|---|---|
| Each Part has a table, and 4a and 4b share one. A line of the page is a row | Their columns differ, but for the two lists of trades. Attachments are in `report_files`, comments in `filer_comments` |
| The key is `report_id` and `line_no`, the place on the page, in `annual_transactions` with `part` | The page's own number, `item_no` or `asset_no`, is repeated on some pages |
| `--`, `n/a` in the page's own grey and an empty cell are null | The site writes them for nothing. `NA` typed by a filer stays |
| A band is kept as written, with its bounds beside it. `None (or less than $1,001)` is 0 to 1,000 | `Over $1,000,000 and held independently by spouse or dependent child` has the low bound 1,000,000 and no high one. `Unascertainable` has none |
| An exact amount is a number. In `earned_income` it is both bounds | A spouse's `> $1,000` has the low bound 1,000 only |
| `income_other_amount` stands apart from `income_low` and `income_high` | The page gives an exact amount for income of a type `Other (...)`, beside the band or alone. It does not say whether the band includes it: of 341 lines with both, the amount is within the band on 173, below it on 92 and above it on 76 |
| `parent_asset_no` and `has_holdings` come from the numbers: `2.1` is held in `2` | An account and what is in it are lines of their own |
| `ticker` is the linked symbol before the name of an asset, and `asset_name` what follows | Only assets picked from the form's list have one |
| `asset_location` is the last text in parentheses, for the types of asset whose form asks for a place | `Undeveloped land (Block Island, RI)`. For other types parentheses are left in `asset_description` |
| `rate_percent` is null unless the rate is one number | `Prime+2.75%`, `1.7-12%` |
| A month is its first day: `Jul 2009` is 2009-07-01 | The page names no day |
| Who owes a debt is in `owner` of `liabilities`, which the page calls the debtor | It is the same choice as the owner of an asset |
| Trades are read as those of a PTR, without `asset_type` | The Parts do not show the type |
| Dates and numbers are the filer's, slips included | A trade of the year 217, a payment in 2106 |

`annual_reports` has a row for **every** such report and says in `parse_status` how the reading went; `annual_report_parts` says it for each Part of a page read.

| `parse_status` | Means | Rows |
|---|---|---|
| `parsed` | Every line was read, and the numbers the page gives its lines have no gap and no repeat | All |
| `checks_failed` | Every line was read, but the page's numbers skip or repeat. `parse_problems` has each place: `5 follows 3` | All the page has |
| `parsed_with_gaps` (a report only) | At least one Part is `unparsed_layout` | Those of its other Parts |
| `unparsed_layout` | Of a Part: another column, band or date, or an answer that does not fit its lines. `parse_problems` has the line. Of a report: other sections | None |
| `unparsed_scan`, `not_opened`, `not_fetched` (a report only) | On paper, or no page held, as in `reports` | None |

The page prints no totals. Three things on it check a reading: a Part has lines if and only if its answer is `Yes`; its lines are numbered; and Part 4a is a copy of the filer's PTRs, which are read apart from it. Of the filers whose online PTRs are all held, 10,847 of 10,847 lines of 4a equal a row of `ptr_transactions` in day, owner, type, asset and band.

A `parsed_with_gaps` or `unparsed_layout` report does not stop the build: it is logged as a warning. There are none. Annual reports by year of filing:

| Filed in | Reports | On paper | Not opened | Not fetched yet | `parsed` | `checks_failed` | `parsed_with_gaps`, `unparsed_layout` |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2012 | 96 | 96 | 0 | 0 | 0 | 0 | 0 |
| 2013 | 115 | 115 | 0 | 0 | 0 | 0 | 0 |
| 2014 | 118 | 41 | 2 | 0 | 74 | 1 | 0 |
| 2015 | 138 | 25 | 2 | 0 | 101 | 10 | 0 |
| 2016 | 139 | 16 | 3 | 0 | 110 | 10 | 0 |
| 2017 | 132 | 14 | 2 | 0 | 108 | 8 | 0 |
| 2018 | 161 | 21 | 1 | 0 | 124 | 15 | 0 |
| 2019 | 151 | 18 | 2 | 0 | 127 | 4 | 0 |
| 2020 | 162 | 19 | 2 | 0 | 133 | 8 | 0 |
| 2021 | 170 | 14 | 5 | 93 | 48 | 10 | 0 |
| 2022 | 147 | 10 | 11 | 96 | 27 | 3 | 0 |
| 2023 | 221 | 17 | 49 | 123 | 28 | 4 | 0 |
| 2024 | 263 | 14 | 99 | 114 | 33 | 3 | 0 |
| 2025 | 203 | 10 | 0 | 111 | 80 | 2 | 0 |
| 2026 | 260 | 11 | 0 | 111 | 138 | 0 | 0 |
| All | 2,476 | 441 | 178 | 648 | 1,131 | 78 | 0 |

A `checks_failed` report mostly repeats a number: two lines `17.1`, each another asset. In others a number is missing, such as 4 between 3 and 5, or the line that holds `21.1.1`. Whether a line is missing with it, or the filer deleted it, the page does not say.

### People

eFD has no id of a person. The build finds `bioguide_id` by name in `house.members.name_keys`, [as all datasets do](../../house/members/clean_tables.md#which-datasets-have-the-id):

| Filer | Who counts | Found |
|---|---|---|
| Senators and former Senators | Who sat in the Senate for the State up to 3,000 days before the day of filing, or came up to 1,500 days after it | All 5,224 reports. None differs from the list kept by hand before |
| Candidates | Who sat in either chamber, up to 12,000 days before or 1,500 after. The first name has to be one of theirs, not just alike | 47 of 521 reports, of 12 people. Scott Brown by the State he sat for, Massachusetts, as he ran in New Hampshire |

A candidate who never sat has none. A Senator who is in no list has none until `house members` is scraped and built again: the build logs the name and goes on.

## Querying the tables

- **Keep one version: `is_superseded is not true`.** An amendment online repeats the whole report.
- **Group people by `bioguide_id`,** and candidates without one by `filer_name` and `state_code`. Names vary: `MCCONNELL, MITCH` and `McConnell, Jr., A. Mitchell`.
- **Count delays to `report_date`, not to `filing_date`.** The trades on amendments that stand are a median of 381 days old by the second, 22 by the first.
- **Do not read the office held from `filer_type_code`.** It is today's. Use `filing_date`, or the words in `office`.
- **Mind `page_status` in every count that uses a column of the page.** A null `filing_omitted_assets` is no answer, not a "no".
- **Do not expect the reports of losing candidates.** The list still names them, but [173 of the 521 reports under *candidate* do not open](coverage_and_comparability.md#candidates), most of them of 2023 and 2024. Those have no year, and their versions stay unclear.
- **Look at `ptr_reports` before you count trades.** 605 of the 2,448 PTRs are on paper, and [some filers use nothing else](periodic_transactions.md#who-files-on-paper).
- **Look at `annual_reports` before you count assets or debts.** 441 are on paper. `annual_report_parts` tells a filer who has nothing (`No`) from one who was not asked (`Not required`).
- **Add up assets where `not has_holdings`.** The line of an account may repeat what the lines below it have.
- **Never add Part 4a to `ptr_transactions`.** It is a copy. `part = '4b'` has the other trades.
- **Do not compare a candidate's income with a Senator's.** It covers [more than a year](what_a_report_contains.md#which-report-holds-which-part): `report_kind`.
- **Add up bounds, not bands.** `sum(amount_low)` and `sum(amount_high)` say between which figures the trades lie. Take out rows whose `amount_high` is null, or say so.
- **Count paper beside text.** A report on paper is in no row of `report_texts`. All are on paper to 2013.
- **Compare years only from 2019 on.** Before, [Senators who have left are missing](coverage_and_comparability.md#senators-who-have-left).
- **Left join `documents`.** `report_files.is_held` says whether the file is there.

Trade reports a year, one version of each:

```sql
select
    year(filing_date) as filed_in,
    count(*) as reports,
    count(distinct bioguide_id) as filers,
    count_if(is_paper) as on_paper
from duckdata.data.senate.financial_disclosures.reports
where report_kind = 'ptr' and is_superseded is not true and is_listed and filing_date < '2027-01-01'
group by filed_in
order by filed_in desc
limit 3;
```

| filed_in | reports | filers | on_paper |
|---:|---:|---:|---:|
| 2026 | 157 | 32 | 9 |
| 2025 | 162 | 30 | 21 |
| 2024 | 116 | 24 | 14 |

The versions of one report:

```sql
select title, filing_date, amendment_no, is_superseded, url
from duckdata.data.senate.financial_disclosures.reports
where bioguide_id = 'T000461' and report_kind = 'annual' and report_year = 2015
order by amendment_no nulls first;
```

It has an original and three amendments; the third stands.

The trades in one share, one version of each report. `days` runs to the first filing: an amendment has the `filing_date` of its own, often a year later, and no delay can be counted from it.

```sql
select filer_name, transaction_date, owner, transaction_type, amount, report_date - transaction_date as days, url
from duckdata.data.senate.financial_disclosures.ptr_transactions
where ticker = 'NVDA' and is_superseded is not true
order by transaction_date desc;
```

The corrections on paper that a report filed online may have had:

```sql
select o.filer_name, o.title, o.filing_date, p.filing_date as amended_on_paper, p.url
from duckdata.data.senate.financial_disclosures.reports as o
inner join duckdata.data.senate.financial_disclosures.reports as p
    on o.bioguide_id = p.bioguide_id and o.report_kind = p.report_kind and p.filing_date >= o.filing_date
where not o.is_paper and o.is_superseded is not true and p.is_paper and p.is_amendment
order by o.filer_name, o.filing_date, p.filing_date;
```

How much of each year's trading can be read at all?

```sql
select year(filing_date) as filed_in, parse_status, count(*) as reports, sum(transaction_count) as trades
from duckdata.data.senate.financial_disclosures.ptr_reports
where is_superseded is not true
group by all
order by all;
```

Between which figures do the assets and debts of each Senator lie, in the last annual report that stands?

```sql
with last_report as (
    select report_id, filer_name, report_year
    from duckdata.data.senate.financial_disclosures.annual_reports
    where report_kind = 'annual' and is_superseded is not true and parse_status in ('parsed', 'checks_failed')
    qualify row_number() over (partition by bioguide_id order by report_year desc, filing_date desc) = 1
),

owned as (
    select
        report_id,
        sum(value_low) as assets_from,
        if(bool_or(value_high is null), null, sum(value_high)) as assets_to
    from duckdata.data.senate.financial_disclosures.assets
    where not has_holdings
    group by report_id
),

owed as (
    select
        report_id,
        sum(amount_low) as debts_from,
        if(bool_or(amount_high is null), null, sum(amount_high)) as debts_to
    from duckdata.data.senate.financial_disclosures.liabilities
    group by report_id
)

select
    r.filer_name,
    r.report_year,
    owned.assets_from,
    owned.assets_to,
    owed.debts_from,
    owed.debts_to
from last_report as r
left join owned on r.report_id = owned.report_id
left join owed on r.report_id = owed.report_id
order by owned.assets_from desc nulls last;
```

`assets_to` and `debts_to` are null if a line has no upper bound: one band is open, or the filer gives no value.

Who has a contract with a publisher?

```sql
select filer_name, report_year, party_name, terms, url
from duckdata.data.senate.financial_disclosures.agreements
where agreement_type = 'Royalty Agreement' and is_superseded is not true
order by report_year desc, filer_name;
```

Which reports that stand mention a company?

```sql
select r.filing_date, r.filer_name, r.title, r.url
from duckdata.data.senate.financial_disclosures.report_texts as t
inner join duckdata.data.senate.financial_disclosures.reports as r on t.report_id = r.report_id
where t.report_text ilike '%nvidia%' and r.is_superseded is not true
order by r.filing_date desc;
```

The pages of a report on paper, in order:

```sql
select f.file_no, f.url, d.bytes
from duckdata.data.senate.financial_disclosures.report_files as f
left join duckdata.data.senate.financial_disclosures.documents as d on f.document_id = d.document_id
where f.report_id = (
    select report_id from duckdata.data.senate.financial_disclosures.reports
    where is_paper and page_status = 'held'
    order by page_image_count desc, report_id
    limit 1
)
order by f.file_no;
```

Who may have filed after the extended day? Take the latest day a filer was given for a report, and leave out whoever has a notice for that year that cannot be read: on paper, or its page not held.

```sql
with due as (
    select bioguide_id, extended_report_kind, report_year, max(new_due_date) as due
    from duckdata.data.senate.financial_disclosures.extension_notices
    where bioguide_id is not null
    group by all
),

unread as (
    select distinct bioguide_id, year(filing_date) as filed_in
    from duckdata.data.senate.financial_disclosures.reports
    where report_kind = 'extension' and (is_paper or page_status <> 'held')
)

select r.filer_name, r.title, due.due, r.filing_date
from due
inner join duckdata.data.senate.financial_disclosures.reports as r
    on due.bioguide_id = r.bioguide_id and due.extended_report_kind = r.report_kind and due.report_year = r.report_year
left join unread on r.bioguide_id = unread.bioguide_id and year(r.filing_date) = unread.filed_in
where not r.is_amendment and unread.filed_in is null and r.filing_date > due.due
order by r.filing_date desc;
```

**A row is a lead to check, not proof of a late report.** A day that falls on a weekend or holiday moves to the next business day, and a waiver is not published.

## How it is written

```sh
just build senate financial_disclosures
```

A build first reads the files that are new in raw or replaced there into `documents` and `pages`. Then it reads the page of every report held, and builds the other nineteen tables anew from one lake snapshot, and replaces them together. A build with 2,500 pages takes about 15 seconds and 1.1 GB of memory. It can run while a crawl is landing: a page not asked for yet is `not_fetched`, a file not landed has `is_held` false, and a later build takes them up.

## What a person does when a check refuses

The command logs the check with the first rows that fail it and exits 1. The nineteen tables keep their rows; files already read stay read.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A list that has never landed | Run the command it gives |
| `parts_whole` | A file in raw with a part missing or twice | Look at the landing in raw: it is broken |
| `pages_read` | A page laid out otherwise than known, such as an extension notice in other words | Look at it in `report_pages`, and teach `_pages.py` |
| `titles_known` | A title of a new kind, or one that the site files under another type than before | Find out what it is, and add it to `KINDS` |
| `labels_found` | A code in the list that the search form does not name | Compare `searches` and `reports` of that landing |
| A warning `reports: ... have no Bioguide ID` | Nothing: the reports are there, `bioguide_id` is null | If it names a new Senator, scrape and build `senate members` and `house members`, then this again |
| A warning that no list has a type of asset | Nothing: `asset_type` is null | Add the type to `SENATE_ASSET_TYPES` in `_financial_disclosures.py` |
| `pages_agree` | A page whose kind, year or day of filing is not the list's, or only one of them is an amendment | Open the report. Either the page is of another one, or the site has changed |
| `pages_listed` | A page of a report that no landing of the list names | The list and the pages in raw do not belong together |
| `documents_shown` | A file that no page held shows | The file is of a page that has changed, or has not landed |
| `counts_reconcile` | A filter under which not as many reports are listed as the site says | The list in raw is not whole: scrape `list` again |
| `ptr_transactions: nothing to write` | A build in which no PTR at all could be read | The site has changed the table, or no PTR has landed: look at the warnings above it, and teach `_ptrs.py` |
| `annual_report_parts: nothing to write` | A build in which no annual report at all could be read | As for trades, and teach `_annuals.py`. The table of a single Part may be empty |
| `unique_key`, `nulls_where_documented` | A repeated key, or a null where the dictionary says "Always" | An error in the build, or a source that has changed |

## Deliberately left out

- **The HTML itself**: markup, scripts, menus, help texts, and the addresses behind links such as a ticker's. It stays in `duckdata.raw.senate.financial_disclosures.report_pages`, which the published lake leaves out: eFD serves the page at `reports.url`.
- **The lines of the 441 annual reports on paper.** They are in images. `annual_reports` names them, `unparsed_scan`.
- **The questions of the Parts.** They are [today's wording on every report](what_a_report_contains.md#how-the-page-answers), and in `report_text`.
- **What an attached PDF adds to a Part.** Its text is in `pages`; nothing ties it to a line.
- **The trades of the 605 PTRs on paper.** They are in images. `ptr_reports` names them, `unparsed_scan`.
- **Which trade of an amendment is new or changed.** The page does not say. Compare it with the version in `amends_report_id`.
- **The signature in an attachment's address.** It expires within the hour.
- **The bytes of the files**, which stay in raw, in parts of at most 4 MiB.
- **When a report did not open.** The answer is in `not_opened_answer`, its time in raw.
- **The state of 228 reports, and the amendment an unnumbered paper report is of.** The source does not say.
- **OCR.** An image has `text_status` `not_pdf`.

## Reference figures

Of the list as read on 2026-12-31. A later landing moves them; only the first two are held by a check.

| Figure | Value |
|---|---|
| `reports` listed | 5,745, as the site says |
| By filer type `1`, `4`, `5`; by report type `7`, `10`, `11`, `14`, `15` | 3,924, 521, 1,300; 2,476, 793, 2,448, 23, 5 |
| Under a state; under none | 5,517; 228 |
| On paper | 1,115 |
| Amendments; of them on paper | 974; 228 |
| Annual reports joined to the one they amend; PTRs | 386; 179 |
| Distinct `bioguide_id` | 151 |
| `ptr_reports`; of them `unparsed_scan` | 2,448; 605 |
| `ptr_transactions`, with 1,269 of 1,843 PTRs online held, all `parsed` | 11,772, of which 9,406 are `is_superseded is not true` |
| `annual_reports`; of them `unparsed_scan` | 2,476; 441 |
| With 1,209 annual pages held: `parsed`, `checks_failed`, `parsed_with_gaps`, `unparsed_layout` | 1,131, 78, 0, 0 |
| Lines of Parts 1, 2, 3, 4a, 4b, 5, 6, 7, 8, 9, 10 | 1,731, 2,671, 86,333, 14,098, 19,677, 63, 216, 2,372, 2,775, 1,335, 1,402 |
| `search_filters` | 59 |
