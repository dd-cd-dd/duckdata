# House Foreign Travel Reports: how the clean tables are derived

Why `duckdata.data.house.foreign_travel` is thirteen tables, the rules that turn raw into them, how to query them safely, what a build checks and what a refusal means. Every column is in the [clean data dictionary](foreign_travel_clean_data_dictionary.md); what a report means is in [what_a_report_says.md](what_a_report_says.md). The DDL is [V77](../../../../incubator/V77__data_house_foreign_travel.sql), the build [`dd_clean/house/foreign_travel`](../../../../packages/dd_clean/src/dd_clean/house/foreign_travel/), the raw tables are in the [sourcing file](../../../sourcing/house/FTR_foreign_travel_reports.md). Counts are of the build of 2027-01-01, on all 972 text files and the daily Record's 489 PDFs; the Clerk's PDFs and the scans of 1959 to 1995 were still being fetched. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## The tables

The reports are fixed-width tables in text files. The clean tables hold them three times over: as the files have them, as rows, and as PDFs.

| Table | Question | Rows |
|---|---|---:|
| **`travel_lines`** | **Who went where, when, and at what cost? Start here** | 82,172 |
| `reports` | What did a committee, delegation or person report for a period? | 4,048 |
| `report_totals` | What totals does a report print, and do its lines add up to them? | 3,331 |
| `report_notes` | What do the footnotes say? | 10,107 |
| `printings` | In which files is a report printed? | 8,031 |
| `text_files` | Which files are held? | 972 |
| `text_lines` | What exactly does a file say? | 366,317 |
| `documents`, `pages` | Which PDFs are held, and what is their text? | 489; 1,998 |
| `scanned_reports` | On which page of a scan does a report of 1959 to 1995 begin? | 0 so far |
| `record_sections` | Which sections of the Record were found? | 1,655 |
| `clerk_listings`, `quarters` | What does the Clerk's page list? | 473; 132 |

`report_id` joins everything about a report. It is the day it was printed and its place among the reports of that day: `2013-09-11-01`. It stays the same from build to build unless the Record's text of that day changes, or a day that only the Clerk had is found in the Record.

## Querying the tables

### Two filters for every sum

```sql
where is_current
  and (also_in_report_id is null or report_id < also_in_report_id)
```

- **`is_current`** leaves out what a later report prints again: 5,498 lines, $11.9 million.
- **`also_in_report_id`** marks a visit that two current reports have, such as a committee's and a delegation's, on both of them. The second condition keeps one: it takes off 389 lines, $0.6 million.

Sum `spent_usd`. Not `total_usd`: some committees print the whole trip's total on its last line, and others print none.

### What each committee spent in a fiscal year

```sql
select coalesce(r.committee_code, r.body_kind) as who,
    count(distinct r.report_id) as reports,
    round(sum(t.spent_usd)) as usd
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_current
    and (t.also_in_report_id is null or t.report_id < t.also_in_report_id)
    and r.period_end between '2024-10-01' and '2025-09-30'
group by who
order by usd desc;
```

| `who` | `reports` | `usd` |
|---|---:|---:|
| `delegation` | 37 | 1,869,972 |
| `FA00` | 4 | 1,734,141 |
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
where t.is_current and t.kind = 'visit' and t.traveler_name ilike '%Pelosi%'
order by t.arrival_date;
```

161 visits, 1993 to 2025. Names are typed by each office, so search a surname and look at what comes back.

### Visits to a country

```sql
select year(arrival_date) as year, count(*) as visits, count(distinct traveler_name) as travelers
from duckdata.data.house.foreign_travel.travel_lines
where is_current and kind = 'visit' and country ilike '%ukraine%'
    and (also_in_report_id is null or report_id < also_in_report_id)
group by year
order by year;
```

The Intelligence Committee [names regions](quality_and_traps.md#countries), so its visits are missing here.

### Reports whose printed total is not that of their lines

```sql
select r.report_id, r.body, t.label, t.printed_total_usd, t.summed_total_usd, r.text_url, t.source_line
from duckdata.data.house.foreign_travel.report_totals as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.status = 'differs'
order by abs(t.printed_total_usd - t.summed_total_usd) desc;
```

360 totals. The first, 7,202,000, is one of 7,202.00.

### The report as printed, and its PDF

```sql
select l.line_no, l.line_text
from duckdata.data.house.foreign_travel.reports as r
inner join duckdata.data.house.foreign_travel.text_lines as l
    on r.text_filename = l.text_filename and l.line_no between r.first_line and r.last_line
where r.report_id = '2013-09-11-01'
order by l.line_no;
```

`travel_lines.first_line` and `last_line` give the lines of one row, in the same file. The PDF is at `reports.pdf_url`; `document_id` joins `documents` and `pages`. A PDF holds the whole section of the day, not one report.

### The years before 1994

```sql
select p.document_id, p.page_no, d.url, p.page_text
from duckdata.data.house.foreign_travel.pages as p
inner join duckdata.data.house.foreign_travel.documents as d on p.document_id = d.document_id
where p.document_id like 'GPO-CRECB-%' and p.page_text ilike '%fountain pen%';
```

`scanned_reports` lists the headings that could be read on those pages, by committee and period. One that ends in `Continued` repeats that of an earlier page.

### Traps

| Query | Goes wrong because | Instead |
|---|---|---|
| `sum(total_usd)` | Some lines print the total of a trip, others none | `sum(spent_usd)` |
| Summing `kind = 'visit'` only | The airfare is often a line of its own, with the traveler but no country | Sum both kinds |
| `count(*)` as trips | A trip is a line per country, and one or more of cost | Count distinct `traveler_name`, `report_id` |
| `where is_current` on `reports` alone | A report that is added to keeps its place, but not every line | `travel_lines.is_current` |
| `printed_date` as the time of travel | It is months later | `arrival_date`, or `reports.period_end` |
| `country = 'South Korea'` | 1,055 spellings, with cities and lists | `ilike`, several of them |
| No amount read as no cost | A military flight has none, and 4,489 lines print nothing | `is_military_transport`, `notes` |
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

The Record's own text comes first, then the Clerk's copy of it. A Clerk's report is matched to the Record's of the same day with the same rows, or the same heading, or to one within a year with both. One that matches none becomes a report, read from the Clerk's file. `printings.agreement` says how each was matched: `kept` 4,048, `same` 3,925, `heading differs` 58.

So every report in the Clerk's files is in the Record too, but for one: 1995-01-26, whose section was not found there. Three of his files, `1995q1feb09.txt`, `1995q4dec13.txt` and `1997q2apr23.txt`, hold the section of January 11, May 17 and February 6 of the year instead of the day's own. His copies of spring 1998 cut long headings off.

### Reading a table

- **Columns** are found from the dots that fill empty cells, as their places move between years.
- **A row over several lines** is one line: names, countries and amounts that go on below are joined. `first_line` and `last_line` say which it was.
- **The traveler** is carried down to the lines that leave the name out. `visit` has the heading over a group: `Visit to Jordan, May 24-27, 2013`.
- **`kind`** is `visit` for a traveler in a country, else `cost`. Travelers listed under `Identical itinerary` without a country are costs.
- **Totals** are not lines but rows of `report_totals`: 88 of them have no label, and are known by adding up the lines above them.
- **Footnotes** are joined to the lines that have their mark. `is_military_transport` is true where a footnote, the cell or the cost says that the military flew.

### Amounts

- **Repaired:** `40,135,73` and `21.637.56`, whose last two digits can only be cents; `3 5,174.61`, whose 3 is a footnote's mark.
- **Left unread, in `unread_amounts`:** cells of figures that are no one amount, such as `1,484/00` or `4 273.36`. 30 lines.
- **As printed otherwise,** a misprint too. `7,202,000` stays.
- **`spent_usd`** is the sum of the three costs. Where no cost is printed it is `total_usd`. So it is on 36 lines where the total shows that a cost has a digit too many or has lost its point: 1,600,000 and 6,845.60 on a line that gives 8,445.60.
- **Nothing is converted.** Foreign amounts stand beside the dollars as printed, and `foreign_currency` has the currency where a cell names it.

### Dates

A line prints month and day. It gets the year that puts its arrival nearest to the report's period, and its departure nearest to the arrival, never after the day of printing. `22/11` is read as November 22. Misprints stay: 130 lines leave before they arrive.

### Later reports

A heading does not tell what a later report does to an earlier one: some headed `AMENDED` have only what is new, and some without the word are printed again whole. So the build compares visits: traveler, country and day of arrival, among reports of the same committee, or of delegations, within 1,000 days.

| `earlier_relation` | When | Effect | Reports |
|---|---|---|---:|
| `replaces` | It has half of the earlier one's dated visits or more | The earlier report and all its lines are not current | 170 |
| `adds to` | Same committee and period, but fewer of its visits | Only lines it prints again are not current | 144 |

Most replacements are of the same size as what they replace. 9 print less than nine tenths of its dollars, $322,991 less in all: whether the rest was withdrawn or only not repeated, the reports do not say. 33 reports headed as amended follow none that was found.

### Committees and names

`committee_code` is the code of the Clerk's [list of Members](https://clerk.house.gov/xml/lists/MemberData.xml) for the committee that does the work today: `FA00` for International Relations and for Foreign Affairs. Committees without a successor have none. `body` has the name as printed.

`traveler_name` is `traveler` without title, office and remarks, and with `Olson, Susan` turned round. Spellings are not merged, and nobody has an identifier: [names](quality_and_traps.md#names).

## What a build checks

`just build house foreign_travel` reads one snapshot, reads only the PDFs that are new, and replaces the other tables together. It takes under a minute. It can run while a crawl is under way: days that have not landed are missing, and the next build has them. A check that fails leaves the tables as they were.

| Check | Refuses | Look at |
|---|---|---|
| `unique_key`, `not_null` | A key twice, or a gap | The rows it names |
| `lines_rebuild_files` | A file that its lines do not make | `encoding` of that file |
| `one_kept_printing` | A report read from no file or from two | `_match` in `_write.py` |
| `headings_read` | More than 1 in 100 headings without a table | A new layout: `text_files.unread_headings` |
| `amounts_read` | More than 5 in 1,000 lines with an unread amount | `unread_amounts`: columns have moved |
| `stays_in_order`, `travel_before_print` | More than 1 in 100 stays that end before they begin, or arrivals after the printing or three years before it | How the days get their year |
| `totals_agree` | Fewer than 8 in 10 printed totals that are the sum of their lines | The same, or lines lost |
| `reports_add_up` | A report whose sum is not that of its lines | The build itself |

## How well it reconciles

**Against the files.** The figures in the text of each report were added up without reading its table, and compared with its rows in `travel_lines` and `report_totals`. They agree in 3,177 of 3,199 reports. Of the other 22, 13 have cells in `unread_amounts`, and 9 a stray digit beside a figure, for at most $195.

**Against the totals the reports print.**

| `status` | Means | Totals | Of those with a figure |
|---|---|---:|---:|
| `agrees` | Every dollar figure is the sum of its lines, to a dollar | 2,424 | 75.0% |
| `grand total agrees` | The grand total is, another column is not, or none is printed | 450 | 13.9% |
| `differs` | The grand total is not | 360 | 11.1% |
| `blank` | The row is empty | 97 |  |

`totals_status` has this for each report, and `report_totals` both sides. The widest differences were looked at, and the cause found was the Record's own: a misplaced point, or a sum that does not cover all the lines. Three misprinted totals make $12 million of them: 1996-09-11-06, 2012-05-09-05 and 2008-12-10-14. The rest were not read one by one.

**Against the Congressional Research Service,** which added up the reports by hand ([R41388](https://www.everycrsreport.com/reports/R41388.html)), in US dollars by fiscal year of `period_end`, with the two filters:

| Fiscal year | CRS | Here | Difference |
|---|---:|---:|---:|
| 1994 | 1,557,162 | 2,492,848 | +60% |
| 1995 | 2,038,917 | 1,552,873 | -24% |
| 1996 | 2,177,859 | 2,114,646 | -3% |
| 1997 | 2,964,574 | 2,613,355 | -12% |
| 1998 | 4,181,357 | 3,051,377 | -27% |
| 1999 | 3,288,477 | 3,127,751 | -5% |
| 2000 | 3,278,846 | 3,177,238 | -3% |
| 2001 | 3,564,003 | 3,551,885 | 0% |
| 2002 | 4,131,739 | 4,050,178 | -2% |
| 2003 | 5,047,614 | 4,782,874 | -5% |
| 2004 | 6,223,775 | 5,368,176 | -14% |
| 2005 | 4,021,449 | 6,487,843 | +61% |
| 2006 | 4,850,662 | 6,451,491 | +33% |
| 2007 | 6,915,386 | 6,606,866 | -4% |
| 2008 | 7,503,068 | 7,381,376 | -2% |
| 2009 | 9,449,316 | 8,086,449 | -14% |

In 1996, from 1999 to 2003, and in 2007 and 2008 the two are within 6%. For 2005 CRS [counted half as many reports](coverage_and_comparability.md#checks-against-the-congressional-research-service) as are held here. Why the other years are apart is unverified.

## Left out

- **The PDFs' bytes:** in `duckdata.raw.house.foreign_travel.documents`.
- **The tables of the scans.** Their text runs columns together, so what was spent before 1994 is on the page and nowhere else. `pages` has the text, `scanned_reports` where to look.
- **Earlier landings** of a page or file: in raw.
- **One spelling of a name or a country.** A judgement the reader could not undo.
- **Identifiers of Members.** The reports print none.
- **The cost of military aircraft.** The reports do not say.

## Reference figures

Of the build of 2027-01-01. Later reports move them.

| Figure | Value |
|---|---|
| `reports.parse_status` | `read` 3,219, `nothing spent` 828, `no lines` 1 |
| `reports.totals_status` | `agrees` 2,376, `none printed` 952, `grand total agrees` 370, `differs` 350 |
| `reports.body_kind` | `committee` 2,807, `delegation` 808, `other` 433 |
| `reports` with `is_amended`; `is_current` | 220; 3,878 |
| `travel_lines.kind` | `visit` 72,609, `cost` 9,563 |
| `travel_lines` that are current; flown by the military; with an amount in foreign currency | 76,674; 22,852; 1,741 |
| `traveler_name`, distinct | 7,118 |
| `spent_usd`: all lines; current; with both filters | 182,183,118.30; 170,269,351.31; 169,713,460.46 |
| Printed from; to | 1994-02-10; 2026-12-21 |
| Reports read from a file of the Clerk's | 1 |
