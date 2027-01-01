# Report of the Secretary of the Senate: how the clean tables are derived

Why `duckdata.data.senate.disbursements` has its shape, how three publications of a report become one row, how to query it safely, and what a person does when a build refuses. Every column is in the [clean data dictionary](disbursements_clean_data_dictionary.md). The DDL and comments are [V91](../../../../incubator/V91__data_senate_disbursements.sql), the build is [`disbursements.py`](../../../../packages/dd_clean/src/dd_clean/senate/disbursements.py) with [`_disbursement_scans.py`](../../../../packages/dd_clean/src/dd_clean/senate/_disbursement_scans.py) for the text of the scans. The raw tables are in the [sourcing file](../../../sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md). On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

**The payments are not rows yet.** These tables say which reports there are and hold the text of their pages. Offices, payees and amounts still stand in that text.

**Nor have all files landed.** Figures marked † are of 2027-01-01, when 121 of the 296 PDFs and 10,178 of the 57,280 page texts had. `report_parts.is_landed` and `scan_pages_landed` say what is there. The other figures do not change as files land.

## Shape

| Table | What for | Rows |
|---|---|---:|
| **`reports`** | **Which reports there are, and what days each covers. Start here** | 221 |
| `report_parts` | The PDFs of each report, and which to count | 296 |
| `pages` | The text of each page of those PDFs | 176,041 † |
| `documents` | Every file landed, and whether its text could be read | 10,312 † |
| `scanned_pages` | The text of each page of a scan, as GPO's program read it | 10,178 † |
| `scanned_words` | Each word of those, with its place on the page and its confidence | 6,614,825 † |
| `scanned_layout` | The blocks, lines and rules of those pages | 1,869,441 † |
| `files` | Every file GPO has of the reports, with size and hash | 114,868 |
| `catalogue_fields` | GPO's catalogue record of every package, value by value | 39,994 |
| `senate_documents` | All numbered Senate documents on govinfo since 1817 | 26,158 |

```mermaid
flowchart LR
  reports -- report_id --> report_parts
  report_parts -- document_id --> pages
  report_parts -- document_id --> documents
  report_parts -- "document_id = pdf_document_id" --> scanned_pages
  scanned_pages -- document_id --> scanned_words
  scanned_pages -- document_id --> scanned_layout
  report_parts -- package_id --> files
  report_parts -- package_id --> catalogue_fields
  senate_documents -- report_id --> reports
```

## Rules

| Rule | Why |
|---|---|
| A report is a numbered document, not a package: 229 packages are 221 reports | [Seven reports](coverage_and_comparability.md#two-editions-of-seven-reports) have a second edition in the series of Congress, and one (S. Doc. 102-19) is bound in two volumes, each a package |
| `report_id` is the package to read: the signed report, the scan, or the first of two volumes | `citation` is no key: to 1905 at least the numbers began anew each session, and nine citations are two reports each, as S. Doc. 22-2 |
| `is_counted` is true for the whole PDF of a signed report and for every scan, false for the two halves of a signed report and for the second edition | So each page counts once |
| A file `is_landed` if the lake has it with the hash GPO now records | A file GPO has changed since counts as not landed until the scrape fetches it again |
| A file GPO no longer records is not in `files`, and its rows leave the three `scanned_` tables | Raw keeps it |
| The title of a report is that of the package to read, with single spaces | The second edition's own is `report_parts.package_title` |
| `report_kind` is read from the title: [below](#kinds) | No field of the record says it |
| `issue_date_basis` is `year` where the record marks the day as not known, `period end` where the date is the last day covered, and `day` for the rest | 14 scans have January 1 of a year that is all GPO knows; for others it puts the end of the half-year |
| **A scanned `Part 1` without a `Part 2` beside it is the whole report,** and is counted as such | Eight books, October 1983 to September 1986 and October 1990 to September 1991. GPO's records say `Issued in 2 pts.` of all eight. The title page of Part 2 was found inside five: S. Doc. 98-28 (page 977), 99-31 (833), 99-37 (865), 102-4 (969) and 102-10 (1113). S. Doc. 98-37, 99-5 and 99-18 had not landed and are taken to be the same |

### Periods

`period_start` and `period_end` are the first and last day covered, as the report's title states them, or for 25 reports the report itself. `period_source` says which, `period_basis` how.

| `period_basis` | Reports | Stated as | Read as |
|---|---:|---|---|
| `dates` | 129 | `from July 1, 1926, to June 30, 1927` | As stated |
| `day` | 41 | `in his possession on the 5th day of December, 1927` | That day, both first and last: all lists of property |
| `year ending` | 27 | `the year ending December 4, 1858` | **The first day is ours:** a year before the day after |
| `year` | 19 | `during the year 1848` | **Both days are ours:** January 1 to December 31 |
| `month` | 1 | `the month of June, 1919` | The whole month |
| null | 4 | Nowhere | Null. An index, two answers to a question of the Senate, and a table of printing by session |

- **25 periods are from a page,** because the title has none, or one that is wrong or short. They are listed in the build as `STATED`, each with the page and the words, and the build looks for those words on that page once it has landed. In three the title says something else:

  | Report | Title | Page |
  |---|---|---|
  | `SERIALSET-01278_00_00-055-0054-0000` | year ending 1865 | year ending December 3, 1866 |
  | `SERIALSET-09784_00_00-002-0083-0000` | July 1, 1932, to February 28, 1933, and March 1, 1933 | and March 1, 1933, to June 30, 1933 |
  | `SERIALSET-11028_00_00-002-0184-0000` | July 1, 1944, to January 29, 1945 | The letter: July 1, 1944, to June 30, 1945 |
- **Receipts and expenditures are of these days.** A list of property in the same report (`has_property`) is of a day of its own, which is not carried.
- **`period_end` can be after `issue_date`,** on 12 reports. Six, of 1825 to 1835, are of `the year` and dated early that December, so they cannot hold all of it. Two are of a year with no day known. Four lists of property have December 1 as their date and are of the 4th to the 6th.
- **Years of the contingent fund overlap or leave days out.** `year ending December 2, 1855` is followed by `year ending November 30, 1856`, so 1855-12-01 and 02 are in both as we count. The reports state the last day only.

### Kinds

| `report_kind` | Reports | The title speaks of |
|---|---:|---|
| `receipts and expenditures` | 131 | Receipts and expenditures, or just `Report of the Secretary of the Senate` |
| `property` | 41 | The property in the Secretary's possession, and nothing else |
| `contingent fund` | 31 | The contingent fund of the Senate, from which all but pay was paid |
| `staff` | 13 | The names, or the pay, of clerks and other staff |
| `other` | 4 | Payments for printing and books, a mileage claim, sums under one resolution |
| `index` | 1 | `General Index` to the reports, 1823 to January 1900 |

What these are: [the older reports](older_reports.md#what-the-series-is).

## The two texts of a scan

| | `pages` | `scanned_pages`, `scanned_words` |
|---|---|---|
| From | The text layer in the PDF, read by `pypdf` | GPO's [ALTO](https://www.loc.gov/standards/alto/) file for the page |
| For | All 296 PDFs | The 191 scans |
| Order | As in the PDF | Block by block, as the program saw them: margins first |
| Places, confidence | No | For each word |

- **They come from the same reading of the page as a rule,** yet differ in words here and there. Neither is always the better.
- **Neither keeps the columns of a table together.** In the scans, rebuild a row from `scanned_words`: words of one printed row have about the same `top_px`.
- **A hyphen at the end of a line** is a `-` in `page_text`, and `has_hyphen` of the word. `whole_word` has the word put together, on both halves.
- **Pixels are of the picture GPO read,** `width_px` by `height_px` of `scanned_pages`. Scans differ in scale, so compare shares of the page.
- **An empty `page_text`** is a blank page, or one the program took for a picture: see `Illustration` in `scanned_layout`.

## How to query it safely

**One text per page,** each report once:

```sql
select r.citation, r.period_start, r.period_end, p.page_no, p.page_text
from duckdata.data.senate.disbursements.reports as r
inner join duckdata.data.senate.disbursements.report_parts as f using (report_id)
inner join duckdata.data.senate.disbursements.pages as p using (document_id)
where f.is_counted and p.page_text ilike '%barber shop%'
order by r.period_start, f.part_no, p.page_no;
```

Without `f.is_counted` a page of a signed report comes back twice, and of a second edition three times.

**The printed rows of a scanned page,** from the places of its words:

```sql
select
    (w.top_px + w.height_px // 2) // 32 as row_no,
    string_agg(w.word, ' ' order by w.left_px) as printed_row,
    min(w.confidence) as least_confidence
from duckdata.data.senate.disbursements.scanned_words as w
where w.package_id = 'SERIALSET-14154_00_00-002-0016-0000' and w.page_no = 700
group by row_no
order by row_no;
```

The 32 pixels are for this scan. With too many, two rows fall together, and with too few one falls apart: try out what suits a scan, and expect some of both where a page lies askew.

**What is still to land:**

```sql
select
    r.report_id, r.citation, f.is_landed,
    f.scan_page_count - f.scan_pages_landed as texts_to_land
from duckdata.data.senate.disbursements.reports as r
inner join duckdata.data.senate.disbursements.report_parts as f using (report_id)
where f.is_counted and (not f.is_landed or f.scan_pages_landed < f.scan_page_count)
order by r.period_end;
```

**A field of the catalogue,** such as GPO's count of pages:

```sql
select package_id, value
from duckdata.data.senate.disbursements.catalogue_fields
where field_path = 'physicalDescription/extent' and attribute is null;
```

- **Full accounts only:** `report_kind = 'receipts and expenditures'`, since December 1869. Before, the contingent fund and the pay of the staff are reports of their own.
- **Time series:** `period_end`, not `issue_date`. GPO dates a report up to 11 months after its last day.
- **Count pages** with `reports.page_count`. It is null for a signed report whose PDF has not landed.

## Joining

| To | On |
|---|---|
| The House's statements of disbursements | `period_start` and `period_end`: two quarters of the House make one half-year here. [What compares](coverage_and_comparability.md#against-the-house) |
| Other Senate documents, by the sender | `senate_documents`, by `citation`, and before 1905 by date too |
| [Senators](offices_and_senators.md), committees and lobbyists | Not yet: names stand in the text of the pages |
| govinfo | `details_url`, `url`; `package_id` is the id of GPO's API too |

## How it is written

```sh
just scrape --if-changed senate disbursements   # or --from-scratch ... --resume, to go on with the files
just build senate disbursements
```

1. `documents` and `pages` take in the files landed since the last build: about 3,000 pages a minute with two processes.
2. The three `scanned_` tables do the same, 2,000 files to a transaction: some 10,000 pages a minute.
3. The other five are made from one snapshot of the lake, checked, and replaced together in two or three seconds.

A build may run while the scrape does, and a build that is stopped goes on where it was. With nothing new it takes three seconds.

## What a person does when a check refuses

Nothing of the five tables is replaced then. What steps 1 and 2 wrote stays, and is right.

| Message | Refuses | What to do |
|---|---|---|
| `is empty: just scrape ...` | Files that have never landed | Run the command it gives |
| `unique_key` | Two rows of one key | Read them in raw: GPO names a file twice, or lists one PDF in two places |
| `known_files` | A file that is no PDF, cover page, page text or thumbnail | A new kind of file: give it a `file_kind` |
| `senate_links` | A PDF on the Senate's page that is not in its package | The Senate links a new edition. Scrape again |
| `senate_periods` | A period on the Senate's page that is not the one in GPO's title | One of them is wrong: read the report's cover |
| `periods_quoted` | A period read from a page whose words are not on that page | GPO has read the page again. Look at it and correct `STATED` |
| `counted_once` | A report with no PDF to count, or two parts of one number | GPO has changed the files of a package: read `files` |
| `whole_is_its_parts` | A whole PDF with more pages than its two parts together, or over 25 fewer: most second parts repeat the 16 to 21 pages of title and contents | One of the three is of another edition |
| `scan_pages` | A scan whose PDF has other pages than it has page texts | The page numbers of `scanned_` tables rest on it. Compare the two |
| `page_text_whole` | A page text in several parts, or twice in one landing | It has outgrown 4 MiB, or a landing is broken |
| `list_read` | A row of GPO's list that cannot be read, or whose `document` says more than number, part and title | Read the row it prints: the list has a new form |
| `a record without ...` | A catalogue record with no title, citation or number | Read `packages.mods` |
| `text between the elements` | A record with text where no column takes it | The same |
| `not a page in ALTO and pixels` | A page text of another format | Extend `read_alto` |

One warning refuses nothing: `in no column`, with the names and number of elements and attributes of page texts that the build does not know. None so far.

## Where each raw column went

| Raw | Clean |
|---|---|
| `report_files.package_id` | `report_parts`, by `url` |
| `.period`, `.details_url` | `reports.senate_period`, `.senate_details_url` |
| `.file_label`, `.file_size` | `report_parts.senate_label`, `.senate_file_size` |
| `.url` | `report_parts.url` |
| `senate_documents.browse_path`, `.row_no` | The same and `browse_row_no`; `congress`, its two years and the kind are read from the path |
| `.package_id`, `.publish_date` | The same, the second as a date |
| `.title` | `title` and `serial_set_volume`. GPO's `:;` before a subtitle is a colon |
| `.document` | `citation` and `part`; the rest is the title again, cut at 200 characters, which the build checks |
| `.pdf_file` | `url` |
| `.pdf_size` | `pdf_mib`, of KB, MB or GB of 1,024. The `D` before it stands exactly where the size is 200 MB or more |
| `packages.package_id`, `.url` | `report_parts.package_id`, `.catalogue_url` |
| `.mods` | `catalogue_fields`, every value below the outermost element; the chief ones in `reports` and `report_parts` too |
| `package_files`, every column | `files`, under the same names but `document_id` (`file_name`), `format_code` (`format_key`), `format_name` (`format_note`), `gpo_object_id` (`object_id`) |
| `documents.document_id`, `.url`, `.media_type`, `.bytes`, `.sha256` | `documents` |
| `.content` | PDFs: `pages`. Page texts: the `scanned_` tables. Cover pages: `report_parts.cover_text`. The Senate's page: `reports`, `report_parts` |
| The lineage columns | Every table. A report has those of the package to read, a file its own |

## Deliberately left out

- **Lines of payments and pay, and the totals of the summaries.** They have to be read from the text, which is a work of its own.
- **The bytes of the files,** `documents.content`, with `part_no` and `parts`. They stay in raw.
- **Thumbnails** were never collected. `files.url` opens one.
- **Of a page text:** the boxes of the spaces between words, which the places of the words tell; the program's ids of elements, for which `box_no`, `word_no` and `line_box_no` stand; the page's `PHYSICAL_IMG_NR` and the other attributes of the `Page` element but its size; the name of the schema.
- **Of a catalogue record:** the attributes of its outermost element, which are GPO's internal id (also an `identifier`) and the version of the format.
- **Of the Senate's page:** its prose and navigation.
- **Any repair** of a name, title or reading. GPO's `SETPEMBER` stays.
- **Earlier landings.** A file GPO replaces stays in raw under its `dd_sourced_at`.

## Reference figures

A later report moves them; no check holds them.

| Figure | Value |
|---|---|
| Reports, packages, PDFs | 221, 229 and 296 |
| Files GPO records, raw and clean; their bytes | 114,868 and 114,868; 31,564,930,017 and the same |
| PDFs and links on the Senate's page | 93 links, 31 reports, each in `report_parts` |
| Periods of the 31 reports since 2011 | The same in GPO's title and on the Senate's page. Each begins the day after the one before, April 2011 to September 2026 |
| Pages of a scan by GPO's record (`extent`) and page texts | The same for each of 191: 57,280 |
| Pages of a recent PDF by GPO's record and as read | The same for all 13 packages whose record says: 6 signed reports, 7 of the congressional series |
| Pages of the 31 whole reports, and of them in neither part | 72,736, and 24: covers, which say `Part I` or `Part II` in a part |
| Values of the 229 catalogue records, raw and clean | 39,994 and 39,994: 16,539 attributes and 23,455 texts |
| Senate documents listed, raw and clean | 26,158 and 26,158, of 26,102 packages; 2,012 without a number |
| Reports in that list | 196, in 202 rows. The signed reports are not, nor is `SERIALSET-00145_00_00-002-0002-0000` |
| Size listed against bytes, 202 PDFs | 0.97 to 1.04 |
| Words in the page texts landed, raw and clean † | 6,614,825 and 6,614,825 |
| Blocks, lines and other boxes of them, raw and clean † | 1,869,441 and 1,869,441 |
