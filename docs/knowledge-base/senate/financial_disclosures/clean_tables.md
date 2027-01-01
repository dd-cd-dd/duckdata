# Senate financial disclosure reports: how the clean tables are derived

Why `duckdata.data.senate.financial_disclosures` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](financial_disclosures_clean_data_dictionary.md). The DDL and comments are [V47](../../../../incubator/V47__data_senate_financial_disclosures.sql) and, for the two tables of trades, [V48](../../../../incubator/V48__data_senate_ptr_transactions.sql), the build is [`dd_clean/senate/financial_disclosures`](../../../../packages/dd_clean/src/dd_clean/senate/financial_disclosures/), the raw tables and the source are in the [sourcing file](../../../sourcing/senate/EFD_financial_disclosure_reports.md). Counts are of the list read on 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | Question |
|---|---|
| **`reports`** | **Who filed what, when, and which version stands? Start here** |
| `ptr_transactions` | Who bought and sold what, when, and in which band? |
| `ptr_reports` | Of which trade reports could the trades be read? |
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
| `report_date` is the page's day before the list's | The list turns the time of filing into UTC: on 26 of the 583 online PTRs read, filed in the evening, its day is one later than on the page |
| `filed_at` has no time zone | The page names none. The shift above fits Washington time |
| A table's row is one line of `report_text`, tabs between its cells | The words of a report can be searched, and nothing on the page is lost. The site's menus, buttons and help texts are left out |
| A value the source does not give is null | Nothing is filled in: not the 228 missing states either, which [the name would give](names_and_joins.md#state_code) |

### Versions of a report

The list numbers amendments but does not say of which report. The build looks for it among the reports of the same filer, kind and period: the day in the title of a PTR, the `report_year` of others, and for an extension its number.

| Case | `amends_report_id`, `amended_by_report_id` | `is_superseded` |
|---|---|---|
| One report at each number: original, 1, 2 | Joined, each to the next | True on all but the last |
| Two or three PTRs filed on one day, of which not all are amended | Null | Null on those that may be the amended one |
| Several candidate reports of which a year is not known yet, as a page is not held | Null | Null on each that has a later number beside it |
| The report before is not listed | Null | False on the last |
| On paper, where amendments have no number | Null | Null if the filer has an amendment of that kind, filed the same day or later; else false |

- The number is the list's. On one report the page has another: Heinrich's of 2016-04-28 is `(Amendment 1)` in the list and `(Amendment 2)` on its page. A build logs such a case and goes on.
- Null means unclear, so `is_superseded is not true` keeps a report rather than lose it.
- All 386 annual amendments filed online are joined, and 176 of 191 of PTRs. Of candidate reports more are with each page that lands.

### Trades

`ptr_transactions` has a row per line of a periodic transaction report (PTR) filed online. Its page is one table of nine columns, the same on all 890 pages read, which were filed from 2014 to 2026.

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

`ptr_reports` has a row for **every** PTR listed and says in `parse_status` how the reading went:

| `parse_status` | Means | Rows in `ptr_transactions` |
|---|---|---|
| `parsed` | Every line was read, and they are as many as the totals on the page say, in all and by owner | All |
| `totals_differ` | Every line was read, but the page says that it has others. `parse_error` has both counts | All |
| `failed` | Something in the table is not as known: another column, band, owner or type. `parse_error` has the line | None |
| `unparsed_scan` | Filed on paper: images only | None |
| `not_opened`, `not_fetched` | The page is not held, as in `reports` | None |

A page is read whole or not at all, and one that is `failed` or `totals_differ` does not stop the build: it is logged as a warning.

An amendment is marked in both tables, and `amends_report_id` leads to the version before it by the rule [above](#versions-of-a-report): the page states the day of the first filing and the number of the amendment, no more. Of the 191 amendments online 176 are joined. For 11 the filer has two or three PTRs of that day, 9 of them Boozman's, and for 4 none is listed. `is_superseded` is null on the reports that may be the one amended.

### People

eFD has no id of a person. `bioguide_id` comes from a list of 181 names in [`_reports.py`](../../../../packages/dd_clean/src/dd_clean/senate/financial_disclosures/_reports.py), each spelling with its person, made from the Senate's lists of Senators and former Senators, the Congressional Directory and the Clerk's list. It covers all 139 Senators and former Senators in the list, and 12 candidates who sit or sat in Congress. A spelling that is not in it stops the build if the filer is a Senator or former Senator. A candidate's stays null without a word, so a new candidate from the House has to be added by hand.

## Querying the tables

- **Keep one version: `is_superseded is not true`.** An amendment online repeats the whole report.
- **Group people by `bioguide_id`,** and candidates without one by `filer_name` and `state_code`. Names vary: `MCCONNELL, MITCH` and `McConnell, Jr., A. Mitchell`.
- **Do not read the office held from `filer_type_code`.** It is today's. Use `date_filed`, or the words in `office`.
- **Mind `page_status` in every count that uses a column of the page.** A null `filing_omitted_assets` is no answer, not a "no".
- **Do not expect the reports of losing candidates.** The list still names them, but of the 208 candidate reports under `Candidate` asked for by 2027-01-01 01:06 UTC, 163 did not open. Those have no year, and their versions stay unclear.
- **Look at `ptr_reports` before you count trades.** 605 of the 2,448 PTRs are on paper, and [some filers use nothing else](periodic_transactions.md#who-files-on-paper).
- **Add up bounds, not bands.** `sum(amount_low)` and `sum(amount_high)` say between which figures the trades lie. Take out rows whose `amount_high` is null, or say so.
- **Count paper beside text.** A report on paper is in no row of `report_texts`. All are on paper to 2013.
- **Compare years only from 2019 on.** Before, [Senators who have left are missing](coverage_and_comparability.md#senators-who-have-left).
- **Left join `documents`.** `report_files.is_held` says whether the file is there.

Trade reports a year, one version of each:

```sql
select
    year(date_filed) as filed_in,
    count(*) as reports,
    count(distinct bioguide_id) as filers,
    count_if(is_paper) as on_paper
from duckdata.data.senate.financial_disclosures.reports
where report_kind = 'ptr' and is_superseded is not true and is_listed and date_filed < '2027-01-01'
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
select title, date_filed, amendment_no, is_superseded, url
from duckdata.data.senate.financial_disclosures.reports
where bioguide_id = 'T000461' and report_kind = 'annual' and report_year = 2015
order by amendment_no nulls first;
```

It has an original and three amendments; the third stands.

The trades in one share, one version of each report:

```sql
select filer_name, transaction_date, owner, transaction_type, amount, date_filed - transaction_date as days, url
from duckdata.data.senate.financial_disclosures.ptr_transactions
where ticker = 'NVDA' and is_superseded is not true
order by transaction_date desc;
```

How much of each year's trading can be read at all?

```sql
select year(date_filed) as filed_in, parse_status, count(*) as reports, sum(transaction_count) as trades
from duckdata.data.senate.financial_disclosures.ptr_reports
where is_superseded is not true
group by all
order by all;
```

Which reports that stand mention a company?

```sql
select r.date_filed, r.filer_name, r.title, r.url
from duckdata.data.senate.financial_disclosures.report_texts as t
inner join duckdata.data.senate.financial_disclosures.reports as r on t.report_id = r.report_id
where t.report_text ilike '%nvidia%' and r.is_superseded is not true
order by r.date_filed desc;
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

Who filed after the extended day? Take the latest day a filer was given for a report.

```sql
with due as (
    select bioguide_id, extended_report_kind, report_year, max(new_due_date) as due
    from duckdata.data.senate.financial_disclosures.extension_notices
    where bioguide_id is not null
    group by all
)

select r.filer_name, r.title, due.due, r.date_filed
from due
inner join duckdata.data.senate.financial_disclosures.reports as r
    on due.bioguide_id = r.bioguide_id and due.extended_report_kind = r.report_kind and due.report_year = r.report_year
where not r.is_amendment and r.date_filed > due.due
order by r.date_filed desc;
```

## How it is written

```sh
just build senate financial_disclosures
```

A build first reads the files that are new in raw or replaced there into `documents` and `pages`. Then it reads the page of every report held, and builds the other seven tables anew from one lake snapshot, and replaces them together. A thousand pages take about 3 seconds. It can run while a crawl is landing: a page not asked for yet is `not_fetched`, a file not landed has `is_held` false, and a later build takes them up.

## What a person does when a check refuses

The command logs the check with the first rows that fail it and exits 1. The seven tables keep their rows; files already read stay read.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A list that has never landed | Run the command it gives |
| `parts_whole` | A file in raw with a part missing or twice | Look at the landing in raw: it is broken |
| `pages_read` | A page laid out otherwise than known, such as an extension notice in other words | Look at it in `report_pages`, and teach `_pages.py` |
| `titles_known` | A title of a new kind, or one that the site files under another type than before | Find out what it is, and add it to `KINDS` |
| `labels_found` | A code in the list that the search form does not name | Compare `searches` and `reports` of that landing |
| `senators_known` | A Senator or former Senator whose name has no Bioguide ID yet | Add the name to `MEMBERS`, with the id from the [Senate's list](https://www.senate.gov/general/contact_information/senators_cfm.xml) |
| `pages_agree` | A page whose kind, year or day of filing is not the list's, or only one of them is an amendment | Open the report. Either the page is of another one, or the site has changed |
| `pages_listed` | A page of a report that no landing of the list names | The list and the pages in raw do not belong together |
| `documents_shown` | A file that no page held shows | The file is of a page that has changed, or has not landed |
| `counts_reconcile` | A filter under which not as many reports are listed as the site says | The list in raw is not whole: scrape `list` again |
| `ptr_transactions: nothing to write` | A build in which no PTR at all could be read | The site has changed the table, or no PTR has landed: look at the warnings above it, and teach `_ptrs.py` |
| `unique_key`, `nulls_where_documented` | A repeated key, or a null where the dictionary says "Always" | An error in the build, or a source that has changed |

## Deliberately left out

- **The HTML itself**: markup, scripts, menus, help texts, and the addresses behind links such as a ticker's. It stays in `duckdata.raw.senate.financial_disclosures.report_pages`.
- **The parts of annual reports as columns**: assets, income, debts, and the trades of Parts 4a and 4b. They are in `report_text`, one line for each row of a table.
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
| Annual reports joined to the one they amend; PTRs | 386; 176 |
| Distinct `bioguide_id` | 151 |
| `ptr_reports`; of them `unparsed_scan` | 2,448; 605 |
| `ptr_transactions`, with 890 of 1,843 PTRs online held on 2027-01-01 at 02:07 UTC, all `parsed` | 9,698, of which 7,504 are `is_superseded is not true` |
| `search_filters` | 59 |
