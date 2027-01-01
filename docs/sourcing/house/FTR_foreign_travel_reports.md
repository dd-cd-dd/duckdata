# Foreign Travel Reports

Found on the Clerk of the House's [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) page, one of those in its [public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure), and in the [Congressional Record](https://www.govinfo.gov/app/collection/crec) at the Government Publishing Office (GPO), which prints the reports.

Raw lake tables: five in `duckdata.raw.house.foreign_travel`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V76__raw_house_foreign_travel.sql`).

**Modes:** `--if-changed` and `--from-scratch`, each resumable with `--resume`; a subset is years or days of the Record, whose files to land: `just scrape --if-changed house foreign_travel [2025 2022-01-12]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). The lists are always read whole.

One report is a table of what a House committee, delegation or traveler spent on official foreign travel in a quarter: per traveler and country, the dates, per diem, transportation and other costs. [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/) requires it and its printing in the Record. A day's Record holds from 1 to 27 of them in the days read, and both publishers offer them by day.

| Table | What | From | Rows |
|---|---|---|---:|
| `searches` | The years and quarters the Clerk's form offers, and how many days of reports each lists | One request each | 132 |
| `search_results` | The days listed, with the addresses of their files | The same | 473 |
| `record_sections` | The sections of the Record with such reports | Three searches of govinfo | 1,548 |
| `report_texts` | The texts of both publishers, one file to a row | One request each | 972 listed |
| `documents` | The PDFs of both publishers | One request each | 955 listed, about 0.2 GB; before 1994 another 168, 5.2 GB |

Measured 2027-01-01, unless dated otherwise.

## Coverage

- **The Clerk, 1994 to today:** 473 days from 1994-02-10. Five quarters have none: 1994 Q4, 1996 Q4, 2002 Q1, 2006 Q3 and 2022 Q1. The quarter is that of printing, usually the one after the travel.
- **Days the Clerk lacks:** the daily Record has 499 sections on 496 days, 26 of them not at the Clerk's: three of 1994, 2019-01-04, 2019-04-30, four of 2020, six of 2021, six of 2022 (five of them in its first quarter), one each of 2023 and 2024 and three of 2026. So the scraper takes both.
- **Days only the Clerk has:** 1994-07-27 is the Record's 26 July, and 2020-11-20 was printed on 30 November. The search does not find the daily edition's text of 1995-01-26.
- **Before 1994:** the [bound Record](https://www.govinfo.gov/app/collection/crecb), scanned, has reports on 168 days found by search, 164 of them from 1979 on. Each file is a whole day of the House, 31 MB on average and 198 MB at most, and the text layer of the tables is poor in the one read (1979-02-13). They land only for a year or day asked for.
- **Earlier reports under another wording** would not be found by these searches. Unverified.
- **The Senate** prints its own reports. They are not searched for.

## Links

| Link | Why |
|---|---|
| [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel), [its panel](https://disclosures-clerk.house.gov/ForeignTravel/ViewReport) | Landing page, and the fragment with the form |
| [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/) | Who reports what, and by when |
| [govinfo search API](https://github.com/usgpo/api) | How the Record is searched |
| [A day's section](https://www.govinfo.gov/content/pkg/CREC-2022-01-12/html/CREC-2022-01-12-pt1-PgH75-5.htm) | The Record's text of a day that the Clerk lacks |

## Access

| Channel | Result | Notes |
|---|---|---|
| `POST /ForeignTravel/ViewSearchResult` with `Year` and `Quarter` (`q1` to `q4`) | 200, HTML table | A year or quarter not offered gives a table without rows; an offered quarter without reports says so in a row. A POST without a body is a 411 |
| The Clerk's files, [`/foreign-reports/2025q1jan15.txt`](https://disclosures-clerk.house.gov/foreign-reports/2025q1jan15.txt) and `.pdf` | 200, with `Last-Modified` | The links are relative to the site's root |
| `POST https://api.govinfo.gov/search` | 200, JSON | 498 sections at most fit one page of 1,000 |
| The Record's files, `https://www.govinfo.gov/content/pkg/{package_id}/html/{granule_id}.htm` and `/pdf/{granule_id}.pdf` | 200, with `Last-Modified`; a 302 where there is no such PDF | `txt_link` and `pdf_link` of a section say which exist |

- **Pace:** 8 seconds between the starts of two requests to the Clerk, 1 second to GPO. The Clerk states no limit; the pace leaves room for other datasets of the same host.
- **Time:** the lists take 145 requests, 20 minutes; all files 2 hours and a half.

### Policy

[Clerk website policy](https://clerk.house.gov/PrivacyPolicy): may be distributed and copied, using the citation information on the page.

### Keys and accounts

None for the Clerk or for GPO's files. The search takes an [api.data.gov key](https://www.govinfo.gov/api-signup) from `GOVINFO_API_KEY`, or `DEMO_KEY` where that is not set: 10 searches a day for an address, of which a run needs 3. Where they are used up, a run goes on with the sections the lake holds, and says so; the first run stops.

### Not collected

- **The bound Record after 1995,** which prints the daily edition's reports again.
- **A day's whole Record.** Only the sections with reports are taken; the daily edition's may hold other business of the day.

## Format

The Clerk's text is GPO's, saved by hand, and the two agree line by line on most days read. Lines end in CR LF at the Clerk's, in LF at GPO's, whose file is HTML around one `<pre>`.

- **Cut lines:** the Clerk's text of 1998-03-11 loses the end of 46 of its 769 lines, amounts included. GPO's is whole. Prefer GPO's.
- **Another text:** the Clerk's of 2012-12-11 was copied out of the PDF, so its columns are lost and it is in Windows-1252.
- **Byte order mark:** on the Clerk's text of 2005-04-06.
- **No PDF:** for the five days of 1994 the cell says `Not available`; the links of 2005-04-06 and 2008-09-22 are empty. GPO has the second, and for 1994 only the scanned bound volumes.
- **Header lines:** the Clerk's files of 1994 and 1995 read have none, later ones have GPO's, with volume, number, date and pages.
- **The table** is 192 characters wide in every year read: name, arrival, departure, country, then foreign currency and US dollars for per diem, transportation, other purposes and total. Dots fill empty cells. Column positions differ a little between tables, those of 1994 and 1995 most. `[[Page H76]]` interrupts a table at a page's end.
- **A committee that spent nothing** prints a table whose only row is a note to tick a box.

## Raw tables

- **`searches`:** `message` is what the page says where it lists nothing. `quarter_name` is the form's.
- **`search_results`:** `pdf_href` and `txt_href` are null for `Not available` and `''` for an empty link.
- **`record_sections`:** a row per section and `search`. `title` and `text` search the daily edition by heading and by content, as neither finds all; `bound` searches both editions to 1995 by content, and finds volumes and days as well as sections.
- **`report_texts`:** `content` encoded in `encoding` is the file byte for byte.
- **`documents`:** a PDF in parts of at most 4 MiB. Join the `content` of a `document_id` by `part_no`.
- **An unknown shape is refused:** other markup in a search result, one cut short, a year without reports before the newest, other fields in a section, or a count that is not the number of sections.

The days with a text, the Record's own where there is one:

```sql
select dd_effective_date as printed, arg_max(filename, filename like 'CREC-%') as filename
from (
    from duckdata.raw.house.foreign_travel.report_texts
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
group by printed
order by printed desc
limit 10;
```

### Landing

- **One snapshot:** the Clerk's quarters are read oldest first. Then the form and the quarters of its two newest years are asked for again, until they read as before, at most three times. A day added to an older quarter meanwhile is found by the next run.
- **The three lists land together,** in one transaction; then the texts, in one; then the PDFs, in batches.
- **The two publishers are compared,** and a run logs the days that only one of them has.
- **Units:** in `report_texts` a `filename`, in `documents` a `document_id`, in the others the whole list. The [current](../../dev/ARCHITECTURE.md#landings) landing is the one with the greatest `dd_sourced_at`.
- **`--if-changed`** leaves out a list whose rows equal the current landing's, and a file the lake holds. It cannot see a file replaced at the same address.
- **`--from-scratch`** lands the lists whatever they say, and asks each file held for its `Last-Modified`. It downloads one whose date moved and lands it if its `sha256` changed.
- **`--resume`** goes on with a stopped run under its `dd_sourced_at`, and only with the arguments it began with.
- **A file that answers 404** is logged and left out; the next run asks again.

### Lineage columns

| Column | `searches` | `search_results`, `record_sections` | `report_texts`, `documents` |
|---|---|---|---|
| `dd_effective_date` | The day of the response | The day of the Record: as the Clerk lists it, or the section's issue. A day of the bound Record is dated by its title, a volume by its last day | The same |
| `dd_as_at_date` | `Date` of the response | `Date` of the response | `Last-Modified` of the file |
| `dd_sourced_at` | The run's start, whole UTC seconds, kept by `--resume` | The same | The same |

GPO made its files of 1994 anew in 2020, and most later ones in 2025, so their `dd_as_at_date` says little of when the report was published.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | No schedule: 11 to 25 days of reports a year at the Clerk's since 2007 |
| Publication lag | The Record's files are online within days; the Clerk's followed on 2026-12-23 for 2026-12-21 |
| Amendments | Printed as a report of their own, headed `AMENDED REPORT` |
| Revised in place | Files are restamped at both publishers (the Clerk's of 2005-04-06 in 2013). Whether a report's words change is unverified |
| Removed | None seen |
| Vintages | None at the source. The lake keeps every version landed |
| Change detection | `--if-changed` compares the rows of the lists and takes files it lacks; `--from-scratch` also compares `Last-Modified` |
| `dd_effective_date` | The day of the Record ([Lineage columns](#lineage-columns)) |
