# Foreign Travel Reports

Found on the Clerk of the House's [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) page, one of those in its [public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure), and in the [Congressional Record](https://www.govinfo.gov/app/collection/crec) at the Government Publishing Office (GPO), which prints the reports.

Raw lake tables: five in `duckdata.raw.house.foreign_travel`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V76__raw_house_foreign_travel.sql`). What the reports mean, the law behind them and their traps: [knowledge base](../../knowledge-base/house/foreign_travel/README.md).

**Modes:** `--if-changed` and `--from-scratch`, each resumable with `--resume`; a subset is years or days of the Record, whose files to land: `just scrape --if-changed house foreign_travel [2025 2022-01-12]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). The lists are always read whole.

One report is a table of what a House committee, delegation or traveler spent on official foreign travel in a quarter: per traveler and country, the dates, per diem, transportation and other costs. [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/) requires it and its printing in the Record. A section of the Record holds 5 of them in the median and 54 at most, and both publishers offer them by day.

| Table | What | From | Rows |
|---|---|---|---:|
| `searches` | The years and quarters the Clerk's form offers, and how many days of reports each lists | One request each | 132 |
| `search_results` | The days listed, with the addresses of their files | The same | 473 |
| `record_sections` | The sections of the Record with such reports | One search of govinfo for each year and edition | 1,655 |
| `report_texts` | The texts of both publishers, one file to a row | One request each | 972 listed |
| `documents` | The PDFs of both publishers, and the scans of 267 days of the bound Record | One request each | 1,224 listed: 957 of 0.2 GB, the scans 8.5 GB |

Measured 2027-01-01, unless dated otherwise.

## Coverage

- **The Clerk, 1994 to today:** 473 days from 1994-02-10. Five quarters have none: 1994 Q4, 1996 Q4, 2002 Q1, 2006 Q3 and 2022 Q1. The quarter is that of printing, usually the one after the travel.
- **Days the Clerk lacks:** the daily Record has 499 sections on 496 days, 26 of them not at the Clerk's: three of 1994, 2019-01-04, 2019-04-30, four of 2020, six of 2021, six of 2022 (five of them in its first quarter), one each of 2023 and 2024 and three of 2026. So the scraper takes both.
- **Days only the Clerk has:** 1994-07-27 is the Record's 26 July, and 2020-11-20 was printed on 30 November. Of 1995-01-26 GPO's daily edition has no section, its sections of the House end at page H700: the report is only in the PDF of the whole issue, and the Clerk has both files.
- **1959 to 1993:** the [bound Record](https://www.govinfo.gov/app/collection/crecb), scanned, is the only copy at either publisher: 248 days of the House found by search, 48 of them before 1979. Each file is a whole day, 32 MB on average and 198 MB at most. Another 19 such days are of 1994 and 1995, where the Clerk or the daily Record lack a file of some.
- **How the years differ:** the first reports are of early 1959, for travel in 1958. To 1973 most of a year's stand on a few days between February and April, under "Report of expenditure of foreign currencies and appropriated funds". None was found between 1973-04-30 and 1977-03-22: a [law of October 1973](../../knowledge-base/house/foreign_travel/law_and_deadlines.md#how-the-law-changed) ended the printing, and one of July 1976 restored it. They come every quarter from 1979, by a law of September 1978.
- **Days without a report** are among those of the bound Record, as the search is loose: 1967-06-14, 1974-12-17, 1978-09-07 and 1979-05-24 only speak of such travel or of the law on it, and some of January and February, such as 1995-01-23, hold a committee's rules.
- **Days the search may miss:** it reads the text layer of the scans, which is poor. Of the 18 days of 1994 and 1995 that the daily edition or the Clerk has it finds every one, and other wordings tried on 1959 to 1978 (22 more days read) found no further report. Of 1951 to 1958, seven days with such words were read, and have none.
- **The Senate** prints its own reports, in its part of the Record. They are not searched for.

## Links

| Link | Why |
|---|---|
| [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel), [its panel](https://disclosures-clerk.house.gov/ForeignTravel/ViewReport) | Landing page, and the fragment with the form |
| [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/) | Who reports what, and by when |
| [govinfo search](https://www.govinfo.gov/app/search/home) | The page whose search is used |
| [A day's section](https://www.govinfo.gov/content/pkg/CREC-2022-01-12/html/CREC-2022-01-12-pt1-PgH75-5.htm) | The Record's text of a day that the Clerk lacks |

## Access

| Channel | Result | Notes |
|---|---|---|
| `POST /ForeignTravel/ViewSearchResult` with `Year` and `Quarter` (`q1` to `q4`) | 200, HTML table | A year or quarter not offered gives a table without rows; an offered quarter without reports says so in a row. A POST without a body is a 411 |
| The Clerk's files, [`/foreign-reports/2025q1jan15.txt`](https://disclosures-clerk.house.gov/foreign-reports/2025q1jan15.txt) and `.pdf` | 200, with `Last-Modified` | The links are relative to the site's root |
| `POST https://www.govinfo.gov/wssearch/search` | 200, JSON, at most 100 sections a page | The search behind govinfo's own pages, not documented; [robots.txt](https://www.govinfo.gov/robots.txt) does not exclude it. Of a year it finds 86 at most |
| `POST https://api.govinfo.gov/search` | 200, JSON; 429 after 10 searches a day without a key | The [documented twin](https://github.com/usgpo/api). Not used: it found the same 461 and 498 sections for two queries of the daily edition |
| The Record's files, `https://www.govinfo.gov/content/pkg/{package_id}/html/{granule_id}.htm` and `/pdf/{granule_id}.pdf` | 200, with `Last-Modified`; a 302 where there is no such PDF | `html_file` and `pdf_file` of a section say which exist |

- **Pace:** 8 seconds between the starts of two requests to the Clerk, 1 second to GPO. The Clerk states no limit; the pace leaves room for other datasets of the same host.
- **Time:** the lists take 212 requests, 20 minutes. The files of 1994 to today take 2 hours and a half, the scans as long again at the 0.5 to 1 MB a second that GPO sends.

### Policy

[Clerk website policy](https://clerk.house.gov/PrivacyPolicy): may be distributed and copied, using the citation information on the page.

### Keys and accounts

None.

### Not collected

- **The bound Record after 1995,** which prints the daily edition's reports again.
- **The bound Record's volumes and whole days,** which `record_sections` lists beside the days of the House cut from them.
- **A day's whole Record,** but for the [two days](#format) that have no other PDF. Only the sections with reports are taken; the daily edition's may hold other business of the day.

## Format

The Clerk's text is GPO's, saved by hand, and the two agree line by line on most days read. Lines end in CR LF at the Clerk's, in LF at GPO's, whose file is HTML around one `<pre>`.

- **Cut lines:** the Clerk's texts of 1998-03-11 and 1998-05-05 differ from GPO's in 46 and 52 lines, most of them cut short, amounts included. GPO's are whole. Prefer GPO's.
- **Another text:** the Clerk's of 2012-12-11 was copied out of the PDF, so its columns are lost and it is in Windows-1252.
- **Another day:** the Clerk's text of 1995-02-09 holds the 34 reports of 1995-01-11, that of 1995-12-13 the 7 of 1995-05-17, and that of 1997-04-23 the 27 of 1997-02-06. That of 2020-12-02 holds executive communications and no report. GPO has the right ones of all four days.
- **Tags:** 18 of the Clerk's texts have GPO's `<strong>` around a heading.
- **Byte order mark:** on the Clerk's text of 2005-04-06.
- **No PDF:** for the five days of 1994 the cell says `Not available`; the links of 2005-04-06 and 2008-09-22 are empty. GPO has the second as a section, and for 1994 only the scanned bound volumes. `2003q4nov10.pdf` is served with a 200 and no byte, which the scraper takes for a 404; GPO has the section.
- **Whole issues:** of 2005-04-06 and 2026-01-22 neither publisher offers the section as a PDF, so the scraper takes that of the day's whole Record, `/pdf/{package_id}.pdf`: `CREC-2005-04-06.pdf` has the reports on its pages 56 to 60, `CREC-2026-01-22.pdf` on 173 and 174. The days of 1994 have no such file: GPO redirects to an error page.
- **Header lines:** the Clerk's files of 1994 and 1995 read have none, later ones have GPO's, with volume, number, date and pages.
- **The table** is 192 characters wide: name, arrival, departure, country, then foreign currency and US dollars for per diem, transportation, other purposes and total. Some tables of six days are 232 wide, with the same columns: 1994-05-17, 2008-12-10, 2010-11-18, 2019-12-12, 2023-09-08 and 2025-06-26. Dots fill empty cells. Column positions differ a little between tables, those of 1994 and 1995 most. `[[Page H76]]` interrupts a table at a page's end.
- **A committee that spent nothing** prints a table whose only row is a note to tick a box.

## Raw tables

- **`searches`:** `message` is what the page says where it lists nothing. `quarter_name` is the form's.
- **`search_results`:** `pdf_href` and `txt_href` are null for `Not available` and `''` for an empty link.
- **`record_sections`:** a row per section, of the `daily` or the `bound` edition (`search`). The daily one is searched by heading and by content, as neither finds all. The bound one's hits are volumes, whole days, and days of the House, the Senate or the Extensions of Remarks. `pdf_size` is as the site states it, for a section of an old volume the volume's, with a stray `D` before it. The site's `teaser`, an excerpt that changes from one answer to the next, and its rank are not kept.
- **`report_texts`:** `content` encoded in `encoding` is the file byte for byte.
- **`documents`:** a PDF in parts of at most 4 MiB. Join the `content` of a `document_id` by `part_no`.
- **An unknown shape is refused:** other markup in a search result, one cut short, a year without reports before the newest, other fields in a section, or a count that is not the number of sections listed.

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
- **The three lists land together,** in one transaction. Then the texts and the PDFs of GPO's daily edition, those of the Clerk, and the scans, the newest day first in each: texts 100 to a transaction, PDFs up to 512 MB.
- **The two publishers are compared,** and a run logs the days that only one of them has.
- **Units:** in `report_texts` a `filename`, in `documents` a `document_id`, in the others the whole list. The [current](../../dev/ARCHITECTURE.md#landings) landing is the one with the greatest `dd_sourced_at`.
- **`--if-changed`** leaves out a list whose rows equal the current landing's, and a file the lake holds. It cannot see a file replaced at the same address.
- **`--from-scratch`** lands the lists whatever they say, and asks each file held for its `Last-Modified`. It downloads one whose date moved and lands it if its `sha256` changed.
- **`--resume`** goes on with a stopped run under its `dd_sourced_at`, and only with the arguments it began with.
- **A file that answers 404,** or 200 with nothing, is logged and left out; the next run asks again.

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
