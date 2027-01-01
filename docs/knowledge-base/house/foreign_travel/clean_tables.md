# House Foreign Travel Reports: how the clean tables are derived

Why `duckdata.data.house.foreign_travel` is these tables, the rules that turn raw into them, how to query them safely, what a build checks and what a refusal means. Every column is in the [clean data dictionary](foreign_travel_clean_data_dictionary.md); what a report means is in [what_a_report_says.md](what_a_report_says.md). The DDL is [V77](../../../../incubator/V77__data_house_foreign_travel.sql), the build [`dd_clean/house/foreign_travel`](../../../../packages/dd_clean/src/dd_clean/house/foreign_travel/), the raw tables are in the [sourcing file](../../../sourcing/house/FTR_foreign_travel_reports.md). Counts are of the build of 2027-01-01, on all 972 text files, all 956 PDFs of 1994 to today and all 267 scans of 1959 to 1995. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## The tables

The reports are fixed-width tables in text files. The clean tables hold them three times over: as the files have them, as rows, and as PDFs.

| Table | Question | Rows |
|---|---|---:|
| **`travel_lines`** | **Who went where, when, and at what cost? Start here** | 82,178 |
| `reports` | What did a committee, delegation or person report for a period? | 4,048 |
| `report_totals` | What totals does a report print, and do its lines add up to them? | 3,333 |
| `report_notes` | What do the footnotes say? | 10,109 |
| `printings` | In which files is a report printed? | 8,031 |
| `text_files` | Which files are held? | 972 |
| `text_lines` | What exactly does a file say? | 366,317 |
| `documents`, `pages` | Which PDFs are held, and what is their text? | 1,223; 27,251 |
| `scanned_reports` | On which page of a scan does a report of 1959 to 1995 begin? | 3,033 on 240 of 267 scans |
| `record_sections` | Which sections of the Record were found? | 1,655 |
| `clerk_listings`, `quarters` | What does the Clerk's page list? | 473; 132 |

`report_id` joins everything about a report. It is the day it was printed and its place among the reports of that day: `2013-09-11-01`. It stays the same from build to build unless the Record's text of that day changes, or a day that only the Clerk had is found in the Record.

## Querying the tables

### One filter for every sum

```sql
select sum(spent_usd) from duckdata.data.house.foreign_travel.travel_lines where is_counted;
```

`is_counted` leaves out of 82,178 lines:

- **5,771 that a later report prints again or replaces,** of $12.6 million. They are those with `is_current` false.
- **428 that another current report has too,** such as a delegation's report of a trip that the committee's has as well, of $0.5 million. The report with the larger sum is counted. `also_in_report_id` and `also_in_usd` name the other one, on both sides.

Sum `spent_usd`. Not `total_usd`: some committees print the whole trip's total on its last line, and others print none.

### What each committee spent in a fiscal year

```sql
select coalesce(r.committee_code, r.body_kind) as who,
    count(distinct r.report_id) as reports,
    round(sum(t.spent_usd)) as usd
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_counted
    and r.period_end between '2024-10-01' and '2025-09-30'
group by who
order by usd desc;
```

| `who` | `reports` | `usd` |
|---|---:|---:|
| `delegation` | 37 | 1,871,946 |
| `FA00` | 4 | 1,742,268 |
| `IG00` | 4 | 1,118,530 |
| `AP00` | 4 | 688,533 |
| `committee` | 3 | 454,827 |

Five of 20 rows.

Military flights are in none of it: they [have no price](what_a_report_says.md#what-is-left-out).

### One person's trips

```sql
select t.arrival_date, t.departure_date, t.country, t.spent_usd, t.is_military_transport, r.body, r.text_url
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_counted and t.kind = 'visit' and t.bioguide_id = 'P000197'
order by t.arrival_date;
```

152 visits, 1993 to 2025. The ID is that of Nancy Pelosi in [`house.members`](../members/README.md). Staff have none, and their names are typed by each office: search a surname with `ilike` and look at what comes back.

### Visits to a country

```sql
select year(arrival_date) as year, count(*) as visits, count(distinct traveler_name) as travelers
from duckdata.data.house.foreign_travel.travel_lines
where is_counted and kind = 'visit' and country ilike '%ukraine%'
group by year
order by year;
```

The Intelligence Committee [names regions](quality_and_traps.md#countries), so its visits are missing here.

### Reports whose own total is not that of their lines

```sql
select report_id, body, spent_usd, printed_total_usd, spent_difference_usd, totals_status, text_url
from duckdata.data.house.foreign_travel.reports
where abs(spent_difference_usd) >= 1.01
order by abs(spent_difference_usd) desc;
```

409 of 3,053 reports with a total, 89 of them by less than $100. The first, 7,202,000, is one of 7,202.00. `totals_status` is stricter and looser at once: it compares each printed column with the lines as printed, so 52 reports have `agrees` whose costs add up to something else than their line totals.

### The report as printed, and its PDF

```sql
select l.line_no, l.line_text
from duckdata.data.house.foreign_travel.reports as r
inner join duckdata.data.house.foreign_travel.text_lines as l
    on r.text_filename = l.text_filename and l.line_no between r.first_line and r.last_line
where r.report_id = '2013-09-11-01'
order by l.line_no;
```

`travel_lines.first_line` and `last_line` give the lines of one row, in the same file. The PDF is at `reports.pdf_url`; `document_id` joins `documents` and `pages`. It holds the whole section of the day, not one report: the Record's, else the Clerk's copy, else the day's whole issue (2005-04-06 and 2026-01-22). For most reports of 1994 and a few of 1995 it is the scan of the day in the bound Record, null until that has landed.

### The years before 1994

```sql
select p.document_id, p.page_no, d.url, p.page_text
from duckdata.data.house.foreign_travel.pages as p
inner join duckdata.data.house.foreign_travel.documents as d on p.document_id = d.document_id
where p.document_id like 'GPO-CRECB-%' and p.page_text ilike '%fountain pen%';
```

`scanned_reports` lists the headings that could be read on those pages, by committee and period. One that ends in `Continued` repeats that of an earlier page. On 18 days of 1994 and 1995 it has 235 headings, continued ones among them, where the texts of the same days have 246 reports; on 2 days it has fewer than the texts (1995-02-09: 9 of 46). On 27 scans no heading was found, all 11 of 1959 and 1960 among them: read those days in `pages`.

### Traps

| Query | Goes wrong because | Instead |
|---|---|---|
| `sum(total_usd)` | Some lines print the total of a trip, others none | `sum(spent_usd)` |
| Summing `kind = 'visit'` only | The airfare is often a line of its own, with the traveler but no country | Sum both kinds |
| `count(*)` as trips | A trip is a line per country, and one or more of cost | Count distinct `traveler_name`, `report_id` |
| `where is_current` on `reports` alone | A report that is added to keeps its place, but not every line | `travel_lines.is_counted` |
| `sum(per_diem_usd)` of `reports` | It is of the lines as printed: misprints, dollars set as foreign and costs printed beside each traveler are not put right | `sum(spent_usd)` |
| `printed_date` as the time of travel | It is months later | `arrival_date`, or `reports.period_end` |
| `country = 'South Korea'` | 1,055 spellings, with cities and lists | `ilike`, several of them |
| No amount read as no cost | A military flight has none, and 4,464 lines print nothing | `is_military_transport`, `notes` |
| `committee_code is null` as no committee | Also null for committees that are gone, such as Merchant Marine | `body_kind`, `body` |

## Which raw column lands where

Each raw table is read at its [current landings](../../../dev/ARCHITECTURE.md#landings). Every row of them makes a row, and every column is carried but those named below.

| Raw table | Column | Clean |
|---|---|---|
| `searches` | `year`, `quarter`, `quarter_name`, `message` | `quarters`, the same; `quarter` as 1 to 4 for `q1` to `q4` |
| | `reports` | `quarters.days_listed`: it counts days |
| `search_results` | `year`, `quarter`, `row_no`, `report_date`, `pdf_href`, `txt_href` | `clerk_listings`, the same, with the day as `printed_date` and the file names as `document_id`, `text_filename` |
| `record_sections` | `search` | `record_sections.edition` |
| | `line1`, `line2` | `citation`, `issue` |
| | `year`, `title`, `package_id`, `granule_id`, `collection_code`, `url`, `pdf_file`, `pdf_size`, `html_file`, `html_size` | The same |
| `report_texts` | `filename` | `text_files.text_filename` |
| | `url`, `media_type`, `encoding`, `bytes`, `sha256` | `text_files`, the same |
| | `content` | `text_lines.line_text`, line by line; read into `reports`, `travel_lines`, `report_totals`, `report_notes`, `printings` |
| `documents` | `document_id`, `url`, `media_type`, `bytes`, `sha256` | `documents`, the same |
| | `content` | Its text in `pages`; the bytes stay in raw |
| | `part_no`, `parts` | Left in raw: how the bytes are cut up |
| All | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` | The same, of the landing that the row is from |

The lines of a file, joined by its `line_ending` and encoded, have the `sha256` of the file that was fetched. The build checks that for each, so nothing of a text is lost whatever the reading of its tables makes of it.

## Rules

### Which printing is read

The Record's own text comes first, then the Clerk's copy of it. A Clerk's report is matched to the Record's of the same day with the same rows, or the same heading, or to one within a year with both. One that matches none becomes a report, read from the Clerk's file. `printings.agreement` says how each was matched: `kept` 4,048, `same` 3,925, `heading_differs` 58.

So every report in the Clerk's files is in the Record too, but for one: 1995-01-26, whose section was not found there. Two of his files give no report: `2012q4dec11.txt`, which lost its columns, and `2020q4dec02.txt`, which holds executive communications. Three of his files, `1995q1feb09.txt`, `1995q4dec13.txt` and `1997q2apr23.txt`, hold the section of January 11, May 17 and February 6 of the year instead of the day's own. His copies of spring 1998 cut long headings off.

### Reading a table

- **Columns** are found from the dots that fill empty cells, as their places move between years.
- **A row over several lines** is one line: names, countries and amounts that go on below are joined. `first_line` and `last_line` say which it was.
- **The traveler** is carried down to the lines that leave the name out. `visit` has the heading over a group: `Visit to Jordan, May 24-27, 2013`.
- **`kind`** is `visit` for a traveler in a country, else `cost`. Travelers listed under `Identical itinerary` without a country are costs.
- **Totals** are not lines but rows of `report_totals`: 89 of them have no label, and are known by adding up the lines above them.
- **Footnotes** are joined to the lines that have their mark. `is_military_transport` is true where a footnote, the cell or the cost says that the military flew.

### Amounts

- **Repaired:** `40,135,73` and `21.637.56`, whose last two digits can only be cents; `3 5,174.61`, whose 3 is a footnote's mark.
- **Left unread, in `unread_amounts`:** cells of figures that are no one amount, such as `1,484/00` or `4 273.36`. 30 lines.
- **As printed otherwise,** a misprint too. `7,202,000` stays.
- **A minus sign or parentheses** make a refund: 87 lines have a negative `spent_usd`.
- **`spent_usd`** is what the line spent, and `spent_basis` says what that was taken from. The line's own total and those of the report decide:

| `spent_basis` | `spent_usd` is | Lines | US dollars |
|---|---|---:|---:|
| `costs` | The sum of the three costs | 77,033 | 179,685,538 |
| `costs_some_set_as_foreign` | The same, with dollars that stand in the column of foreign currency. No currency is named, and the line or the report adds up only with them: 2010-02-26-06 | 318 | 1,269,178 |
| `costs_less_a_shared_one` | The same, without a cost of the group that is printed beside each traveler. The first line keeps it: 41,060.28 in 2006-12-05-28 | 25 | 35,427 |
| `total` | `total_usd`, as no cost is printed | 188 | 271,178 |
| `total_not_costs` | `total_usd`, as it shows a cost with a digit too many or its point lost: 1,600,000 and 6,845.60 on a line that gives 8,445.60 | 150 | 496,216 |
| `nothing` | Null: no amount | 4,464 | |

- **Nothing is converted.** Foreign amounts stand beside the dollars as printed, and `foreign_currency` has the currency where a cell names it.

### Dates

A line prints month and day. It gets the year that puts its arrival nearest to the report's period, and its departure nearest to the arrival, never after the day of printing. `22/11` is read as November 22. Misprints stay: 130 lines leave before they arrive.

### Periods

`period_start` and `period_end` are the days in the heading, but for 10 reports whose year cannot be right, with `is_period_corrected`. A period that begins after the day of printing, or ends half a year or more after it, is of the year before. One of ten years ago is of the last year that had it (`1977` printed in 1997). An amended report that replaces one of the same days in another year has that one's year. `period_printed` keeps the words.

Left as printed: 2008-05-19-22, a report for 2006 of a committee founded in 2007, and the late reports of 2011.

### Later reports

A heading does not tell what a later report does to an earlier one: some headed `AMENDED` have only what is new, and some without the word are printed again whole. So the build compares the lines of reports of the same committee, or of delegations, printed within 1,000 days: their visits (traveler, country and day of arrival), and their amounts beside the same surname.

| `earlier_relation` | When | Effect | Reports |
|---|---|---|---:|
| `replaces` | It has half of the earlier one's dated visits or more, or half of its amounts. Or it is the same line for line under another committee's name | The earlier report and all its lines are not current | 177 |
| `adds_to` | Same committee and period, but less of it | Lines it prints again with as much or more are not current | 137 |

- **62 of the 178 reports that were replaced** were so by one that is not headed as amended.
- **9 replacements print less** than nine tenths of the dollars of what they replace, $317,790 less in all. Whether the rest was withdrawn or only not repeated, the reports do not say.
- **30 reports headed as amended** follow none that was found.
- **A limit:** a report that changes names, days and more than half of the amounts at once is not recognized, and both are counted.

### Trips in two reports

Current reports are compared once more, whatever body they are of. The same visit in two of them is counted in the one that gives more for it. And where a small report has half or more of its amounts beside the same surnames in another of the same time, those lines are not counted, though the two date or name the stops differently: the trips of single Members in 2007 and 2008 that the Appropriations Committee reported too.

### Committees and names

`committee_code` is the code of the Clerk's [list of Members](https://clerk.house.gov/xml/lists/MemberData.xml) for the committee that does the work today: `FA00` for International Relations and for Foreign Affairs. Committees without a successor have none. `body` has the name as printed.

`traveler_name` is `traveler` without title, office and remarks, and with `Olson, Susan` turned round. Spellings are not merged: [names](quality_and_traps.md#names).

**Members have an ID.** The reports print none, so `travel_lines.bioguide_id` is found by name for travelers with `Hon.`, and `reports.signer_bioguide_id` for who signed, [as in the other datasets](../members/clean_tables.md#which-datasets-have-the-id): one Member of that name sat on the day, or left at most 70 days before. 33,800 of 34,933 lines with `Hon.` have one, and 3,095 of 3,231 signatures with `Hon.` or a title. Without are mostly staff called `Hon.`, misspelled names, and Mike Rogers, of whom the House had two until 2015. Only a joint committee's reports are searched for Senators too. Of the 741 who signed without `Hon.` or a title, mostly staff, 272 have one: those whose first name is a Member's as well. A build never stops for a name: it logs how many it does not know.

## What a build checks

`just build house foreign_travel` reads one snapshot, reads only the PDFs that are new, and replaces the other tables in one transaction. It takes about a minute, and 23 with all PDFs to read. It can run while a crawl is under way: days that have not landed are missing, and the next build has them.

**Refused** is what would make the tables wrong. They stay as they were:

| Check | Refuses | Look at |
|---|---|---|
| `unique_key`, `not_null` | A key twice, or a gap | The rows it names |
| `lines_rebuild_files` | A file that its lines do not make | `encoding` of that file |
| `not_empty` | A table without rows, but for `scanned_reports` | Whether raw has landed |
| `one_kept_printing` | A report read from no file or from two | `_match` in `_write.py` |
| `reports_add_up` | A report whose sum is not that of its lines | The build itself |

**Warned of** is a report or a day that reads unlike the others. The tables are built, and the log has the count and five of the rows:

| Check | Warns of | Look at |
|---|---|---|
| `reports_found` | A file without a report, but for the two known ones | Its layout, or a day's file that holds something else |
| `rows_in_reports` | A row of a table that is in no report | A heading that `_texts.py` did not see |
| `a_report_each_year` | A year without reports between the first and the last | The same |
| `bodies_read` | A heading that names no one | `read_heading` in `_lines.py` |
| `headings_read` | More than 1 in 100 headings without a table | A new layout: `text_files.unread_headings` |
| `amounts_read` | More than 5 in 1,000 lines with an unread amount | `unread_amounts`: columns have moved |
| `stays_in_order`, `travel_before_print` | More than 1 in 100 stays that end before they begin, or arrivals after the printing or three years before it | How the days get their year |
| `totals_agree` | Fewer than 8 in 10 printed totals that are the sum of their lines | The same, or lines lost |

## How well it reconciles

**Against the files.** The figures in the text of each report were found without reading its table, and compared with those of its rows in `travel_lines` and `report_totals`. In 3,013 of 3,222 reports their sums agree at once. In all but 24 of the others the same figures are there, only printed over two lines or with a full stop for a comma. Of the 24, 20 have cells in `unread_amounts`, and 4 a stray digit beside a figure, for $75 at most.

**Against the totals the reports print.**

| `status` | Means | Totals | Of those with a figure |
|---|---|---:|---:|
| `agrees` | Every dollar figure is the sum of its lines, to a dollar | 2,446 | 75.6% |
| `grand_total_agrees` | The grand total is, another column is not, or none is printed | 454 | 14.0% |
| `differs` | The grand total is not | 336 | 10.4% |
| `blank` | The row is empty | 97 |  |

`totals_status` has this for each report, and `report_totals` both sides. The 20 widest differences were looked at, and the cause found was the Record's own: a misplaced point, or a sum that does not cover all the lines. Three misprinted totals make $12 million of them: 1996-09-11-06, 2012-05-09-05 and 2008-12-10-14. The rest were not read one by one.

**Against the Congressional Research Service,** which added up the reports by hand ([R41388](https://www.everycrsreport.com/reports/R41388.html)), in US dollars by fiscal year of `period_end`, of the lines that are counted:

| Fiscal year | CRS | Here | Difference |
|---|---:|---:|---:|
| 1994 | 1,557,162 | 2,493,407 | +60% |
| 1995 | 2,038,917 | 1,551,339 | -24% |
| 1996 | 2,177,859 | 2,111,398 | -3% |
| 1997 | 2,964,574 | 2,675,385 | -10% |
| 1998 | 4,181,357 | 3,133,787 | -25% |
| 1999 | 3,288,477 | 3,101,863 | -6% |
| 2000 | 3,278,846 | 3,173,254 | -3% |
| 2001 | 3,564,003 | 3,551,728 | 0% |
| 2002 | 4,131,739 | 3,517,316 | -15% |
| 2003 | 5,047,614 | 4,799,971 | -5% |
| 2004 | 6,223,775 | 5,406,610 | -13% |
| 2005 | 4,021,449 | 6,439,825 | +60% |
| 2006 | 4,850,662 | 5,777,070 | +19% |
| 2007 | 6,915,386 | 6,525,115 | -6% |
| 2008 | 7,503,068 | 7,344,699 | -2% |
| 2009 | 9,449,316 | 8,483,764 | -10% |

From 1999 to 2001, in 1996, 2003, 2007 and 2008 the two are within 6%. Where they part, some of the causes are known:

- **2002:** CRS has the report of 2004-01-23-01, whose heading gives the quarter as of 2002, beside the one of 2003 that it amends. Inferred from the sum: with it, 2002 comes to 3% less than CRS.
- **2005:** CRS [counted half as many reports](coverage_and_comparability.md#checks-against-the-congressional-research-service) as are held here.
- **1994, 1998, 2004, 2006 and 2009:** unverified.

**Against the Treasury's account.** The President's Budget gives the account that pays for the travel, `001-10-0488`, Congressional Use of Foreign Currency, House of Representatives, in millions of dollars. Outlays are paid in the year, the reports are of travel in it:

| Fiscal year | New budget authority | Outlays | Reported here | From the budget of |
|---|---:|---:|---:|---|
| 2018 | 18 | 8 | 7.6 | [2020](https://trumpwhitehouse.archives.gov/wp-content/uploads/2019/03/30-1-fy2020.pdf) |
| 2023 | 10 | 10 | 6.2 | [2025](https://bidenwhitehouse.archives.gov/wp-content/uploads/2024/03/26-1_fy2025.pdf) |
| 2025 | 22 | 13 | 8.0 | [2027](https://www.whitehouse.gov/wp-content/uploads/2026/04/ap_16-1_fy2027.pdf) |

As CRS found for 2004 to 2009, more is spent than reported. What the rest pays for is not published.

## Left out

- **The PDFs' bytes:** in `duckdata.raw.house.foreign_travel.documents`.
- **The tables of the scans.** Their text runs columns together, so what was spent before 1994 is on the page and nowhere else. `pages` has the text, `scanned_reports` where to look.
- **Earlier landings** of a page or file: in raw.
- **One spelling of a name or a country.** A judgement the reader could not undo.
- **The cost of military aircraft.** The reports do not say.

## Reference figures

Of the build of 2027-01-01. Later reports move them.

| Figure | Value |
|---|---|
| `reports.parse_status` | `parsed` 2,879, `parsed_with_gaps` 24, `checks_failed` 316, `nothing_spent` 828, `no_lines` 1 |
| `reports.totals_status` | `agrees` 2,398, `none_printed` 951, `grand_total_agrees` 373, `differs` 326 |
| `reports.body_kind` | `committee` 2,806, `delegation` 809, `other` 433 |
| `reports` with `is_amended`; `is_current`; `is_period_corrected` | 220; 3,870; 10 |
| `reports` whose `spent_usd` is their `printed_total_usd`, to a dollar | 2,644 of 3,053 |
| `travel_lines.kind` | `visit` 72,707, `cost` 9,471 |
| `travel_lines` that are current; counted | 76,407; 75,979 |
| `travel_lines` flown by the military; with an amount in foreign currency | 22,852; 1,741 |
| `traveler_name`, distinct | 7,115 |
| `spent_usd`: all lines; current; counted | 181,757,536.14; 169,146,535.26; 168,604,626.39 |
| Printed from; to | 1994-02-10; 2026-12-21 |
| Reports read from a file of the Clerk's | 1 |
