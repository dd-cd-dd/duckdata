# Scanned disbursement reports: how the clean tables are derived

Why `duckdata.data.house.disbursement_scans` has its shape, what the build adds to GPO's records, how to query it safely, and what a person does when a build refuses. Every column is in the [clean data dictionary](disbursement_scans_clean_data_dictionary.md). The DDL and comments are [V86](../../../../incubator/V86__data_house_disbursement_scans.sql), the build is [`disbursement_scans.py`](../../../../packages/dd_clean/src/dd_clean/house/disbursement_scans.py) with [`_govinfo_scans.py`](../../../../packages/dd_clean/src/dd_clean/_govinfo_scans.py), which the [printed financial disclosures](../printed_financial_disclosures/clean_tables.md) share. The raw tables are in the [sourcing file](../../../sourcing/house/SDS_disbursement_scans.md). On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

**The payments are not rows yet.** These tables say which reports there are and hold the text of their pages. Payees, purposes and amounts still stand in that text: [what reading them out would take](#what-line-items-would-take).

**Nor have all files landed.** Figures marked † are of 2027-01-02, when 28 of the 230 PDFs and 22,069 of the 109,623 page texts had. `volumes` says of each report what is there. The other figures do not change as files land.

**The published lake leaves the raw documents out.** It has every table here, but not `duckdata.raw.house.disbursement_scans.documents`, which holds the files themselves. GPO serves each file at the `url` of `documents`.

## Shape

| Table | What for | Rows |
|---|---|---:|
| **`volumes`** | **Which reports there are, what days each covers, and how well it was read. Start here** | 230 |
| `pages` | The text of each page of their PDFs | 46,693 † |
| `documents` | Every file landed, and whether its text could be read | 22,097 † |
| `scanned_pages` | The text of each page, as GPO's program read it | 22,069 † |
| `scanned_words` | Each word of those, with its place on the page and its confidence | 11,964,335 † |
| `scanned_layout` | The blocks, lines and rules of those pages | 4,998,765 † |
| `files` | Every file GPO has of the reports, with size and hash | 215,952 |
| `listing` | GPO's list of the reports, as its browse page words it | 230 |
| `catalogue_fields` | GPO's catalogue record of every report, value by value | 36,592 |

```mermaid
flowchart LR
  volumes -- "pdf_document_id = document_id" --> pages
  volumes -- "pdf_document_id = document_id" --> documents
  volumes -- package_id --> scanned_pages
  scanned_pages -- document_id --> scanned_words
  scanned_pages -- document_id --> scanned_layout
  volumes -- package_id --> files
  volumes -- package_id --> listing
  volumes -- package_id --> catalogue_fields
```

## Rules

| Rule | Why |
|---|---|
| A package is a report, and a report is one PDF | GPO scanned each report on its own, also where several are bound in one volume of the Serial Set |
| `citation` is no key: seven of them are of two or three reports, as H. Misc. Doc. 53-5 | The numbers began anew with each session: `citation` with `session` is one |
| The n-th page text of a package by number is page n of its PDF | The number in the file name is that of the image in the bound volume, and begins anywhere |
| A file `is_landed` if the lake has it with the hash GPO now records | A file GPO has changed since counts as not landed until the scrape fetches it again |
| A file GPO no longer records is not in `files`, and its rows leave the three `scanned_` tables | Raw keeps it |
| `is_listed` is false for a report GPO has taken off its list | Its record stays: the scan was there once. None so far |
| `issue_date_basis` is `year` where the record marks the day as not known, `period_start` or `period_end` where the date is the first or last day covered and the title does not give that day as the one on which the House took the report up, and `day` for the rest | All 14 committee prints are dated by the first day of their period, and nine reports by the last. Their day of printing is not known |
| `title_date` is the day in the title on which the report was referred, laid on the table or ordered printed; `issue_date` is left as GPO has it | The two differ on two reports: 1987 Q2, where the title is right (September 9, 1987, and not June 30), and 1985 Q4, where both are wrong: the title has February 18, 1985, for 1986, and GPO January 1, 1986 |
| `pdf_page_count` stands beside `page_count` | A PDF of more or fewer pages than GPO's record says is shown, and logged, not refused. None so far |
| `report_kind` is read from the title: [below](#kinds) | No field of the record says it |
| `committee_name` is GPO's standard name for the committee | Null on 141 of the 230 reports whose record names none; the title often does |

### Periods

`period_start` and `period_end` are the first and last day covered, as the title states them. `period_basis` says how.

| `period_basis` | Reports | Stated as | Read as |
|---|---:|---|---|
| `dates` | 93 | `from January 1, 1971, to June 30, 1971` | As stated. Of two periods in one title, from the first day to the last |
| `year_ending` | 29 | `for the year ending June 30, 1903` | **The first day is ours:** a year before the day after |
| `year` | 22 | `contingent fund of 1825` | **Both days are ours:** January 1 to December 31 |
| `fiscal_year` | 11 | `Fiscal year 1962` | July 1 to June 30. **For eight of 1921 to 1931 the year is GPO's,** and that it is the fiscal year is ours: see `catalogue` below |
| `to_a_day` | 4 | `receipts and disbursements of his office to December 1, 1894` | The last day alone; `period_start` is null |
| null | 71 | Nowhere | Null. Most are of 1844 to 1905 |

- **`period_source` is `catalogue` for eight reports** whose title has no period. The year is from GPO's contents list of the bound volume, `#251 Annual report of Clerk of House, 1921`. It is read as the year to June 30, as in the titles of the reports between them.
- **A missing period is not guessed.** By the pattern of their neighbours most annual reports before 1875 cover the year to early December before `issue_date`: [series and periods](series_and_periods.md#annual-accounts-1824-to-1931).
- **`period_end` can be after `issue_date`** where the basis is `year`: 13 reports, as that of 1825, dated December 13. They cannot hold all of the year they name.
- **The day of a title is taken as printed,** but for `June 31, 1989`, which is June 30.
- **H. Doc. 21-5 names two years,** 1830 at its head and "for the year 1831" below. It is dated December 1830, and 1830 is taken.

### Kinds

| `report_kind` | Reports | Pages | The title speaks of |
|---|---:|---:|---|
| `clerk` | 165 | 109,420 | The Clerk's accounts: the contingent fund, later all that the House paid, and the committee prints |
| `staff_list` | 27 | 78 | Names and pay of clerks and other staff, 1844 to 1874 |
| `sergeant_at_arms` | 21 | 38 | The Sergeant at Arms' accounts, Members' pay above all, 1891 to 1918 |
| `single_matter` | 17 | 87 | One payment or fund: stationery, select committees, a raise, a bill for advertising. Also the sums of 1823 to 1835 (H. Doc. 24-74), which hold the yearly accounts again, and any title without the words the rule looks for |

**Add up `clerk` only,** and mind [the years in two parts](series_and_periods.md#before-adding-years-up). The other kinds are in the Clerk's accounts again, or are of another officer's money.

## How well a volume was read

Nobody has corrected these texts. Three measures in `volumes` say what to expect of one:

| Column | What | Good | Bad |
|---|---|---:|---:|
| `text_page_share` | Share of the PDF's pages with any text | 1.00: the rest are blank | |
| `garbled_word_share` | Share of words that no one would write | 0.002, January to June 1969 | 0.043, January to June 1971 |
| `mean_confidence` | How sure the program was, where the page texts have landed | 0.81, the same; 0.88 and 0.89 in two quarters of 1989 and 1993 | 0.64, the same |

- **A garbled word** has five consonants in a row (`y` and `x` not counted), or the same vowel three times (four for `i`); a word is anything with two letters side by side. It counts lines of dots read as `cccesccsssccss` above all. Some names have it too (Armstrong), so 0 is no goal.
- **It does not see** a wrong digit, a wrong letter or a word left out. In the 1971 report about one amount in six is malformed; in that of 1969 under one in 200.
- **The worst are pages of columns.** In the 1971 report the pages of salaries have up to 20% of garbled words, and its median page 1.5%.
- **`mean_confidence` compares only within one program:** see `ocr_software` in `scanned_pages`.

## The two texts of a page

| | `pages` | `scanned_pages`, `scanned_words` |
|---|---|---|
| From | The text layer in the PDF, read by `pypdf` | GPO's [ALTO](https://www.loc.gov/standards/alto/) file for the page |
| There for | Every report whose PDF has landed | Those whose page texts have landed: GPO hands them out [later, or one by one](../../../sourcing/house/SDS_disbursement_scans.md#page-texts) |
| Places, confidence | No | For each word |

- **They come from the same reading:** the 1971 report has 179,203 words of two letters and more in either.
- **Neither keeps the columns of a table together.** Rebuild a row from `scanned_words`, as below.
- **A hyphen at the end of a line** is a `-` in `page_text`, and `has_hyphen` of the word. `whole_word` has the word put together, on both halves.
- **Pixels are of the picture GPO read,** `width_px` by `height_px` of `scanned_pages`. Scans differ in scale.

## How to query it safely

**Reports that can be searched,** with the period each covers:

```sql
select package_id, period_start, period_end, page_count, garbled_word_share
from duckdata.data.house.disbursement_scans.volumes
where report_kind = 'clerk' and is_pdf_landed and garbled_word_share < 0.01
order by period_start;
```

**A word in the text,** with the report and the page:

```sql
select v.period_start, v.citation, p.page_no, v.pdf_url, p.page_text
from duckdata.data.house.disbursement_scans.pages as p
inner join duckdata.data.house.disbursement_scans.volumes as v on p.document_id = v.pdf_document_id
where p.page_text ilike '%chesapeake%'
order by v.period_start, p.page_no
limit 10;
```

**The printed rows of a page,** from the places of its words:

```sql
select
    (w.top_px + w.height_px // 2) // 25 as row_no,
    string_agg(w.word, ' ' order by w.left_px) as printed_row,
    min(w.confidence) as least_confidence
from duckdata.data.house.disbursement_scans.scanned_words as w
where w.package_id = 'CPRT-91HPRT32075' and w.page_no = 20
group by row_no
order by row_no;
```

The 25 pixels are for this scan. With too many, two rows fall together, and with too few one falls apart: try out what suits a scan, and expect some of both where a page lies askew.

**What is still to land:**

```sql
select package_id, period_end, is_pdf_landed, page_count - page_texts_landed as texts_to_land
from duckdata.data.house.disbursement_scans.volumes
where not (is_pdf_landed and are_page_texts_landed)
order by period_end desc nulls last;
```

**A field of the catalogue,** such as the subjects:

```sql
select field_path, attribute, value, count(*) as records
from duckdata.data.house.disbursement_scans.catalogue_fields
where field_path like 'subject/%'
group by all
order by records desc
limit 10;
```

- **A search that finds nothing proves nothing** while `is_pdf_landed` is false, or where `garbled_word_share` is high.
- **Time series:** `period_end`, not `issue_date`. Exclude or look up the reports where it is null.
- **Check a figure against the page** before using it: `pdf_url` opens the PDF, and `#page=` with `page_no` goes to the page in most browsers.

## Joining

| To | On |
|---|---|
| [Statement of Disbursements](../../../sourcing/house/SOD_statement_of_disbursements.md), from 2009 | `period_start` and `period_end`: the same quarters. Nothing of 1995 to mid 2009 |
| The Senate's reports of its Secretary | The same: two quarters of the House make one half-year there. Its scans are in tables of these names, too |
| Members, offices, vendors | Not yet: names stand in the text. [What could be joined](related_datasets.md) |
| Other House Documents | `citation` with `session`, or `serial_set_no` |
| govinfo | `details_url`, `pdf_url`; `package_id` is the id of GPO's API too |

## What line items would take

No attempt is made here. It is a work of its own, and would need:

1. **The page texts of the report,** which alone have the places of words. The text in the PDF gives no columns.
2. **Rows and columns from those places,** page by page: deskewed, with column edges found anew for each [layout](reading_the_volumes.md#layouts). There are at least four, and those before 1961 have not been studied.
3. **The rules of the print:** payee and amount on different lines, `Do` for ditto, dates and numbers printed once for a run of lines, headings repeated with `Continued`, charges in parentheses, totals of an office to be told from payments.
4. **A new reading of the worst scans.** In the 1971 report one amount in six is malformed, most often where a comma was read as a digit (`29450.01` for 2,450.01). No rule can mend that for certain.
5. **A test against the printed totals** of each office and account, with rows that do not add up marked as such.

The quarters of 1982 to 1994 are the place to start: 47 of 51 quarters, ten-digit voucher numbers that hold a date, and one layout, by 1989 Q4 and 1994 Q3, the two read so far.

## How it is written

```sh
just scrape --if-changed house disbursement_scans   # or --from-scratch ... --resume, to go on with the files
just build house disbursement_scans
```

1. `documents` and `pages` take in the files landed since the last build. This is the slow part: some 500 pages a minute with two processes on a busy machine, so three to four hours for all 109,623 pages.
2. The three `scanned_` tables do the same, 2,000 page texts to a transaction: 3,556 took 12 seconds.
3. The other four are made from one snapshot of the lake, checked, and replaced together.

**Run it whenever files have landed.** It takes what is there, whole reports or not, and never refuses because something is missing. It may run while the scrape does, and a build that is stopped goes on where it was. With nothing new it takes three seconds.

## What a person does when a check refuses

Nothing of the four tables is replaced then. What steps 1 and 2 wrote stays, and is right.

| Message | Refuses | What to do |
|---|---|---|
| `is empty: just scrape ...` | Files that have never landed | Run the command it gives |
| `unique_key` | Two rows of one key | Read them in raw: GPO lists a report or a file twice |
| `known_files` | A file that is no PDF, page text or page thumbnail, or a page without a number | A new kind of file: give it a `file_kind` |
| `one_pdf` | A package without a PDF, or with one of another name | Read its `files` in raw |
| `has_record` | A package that is listed, or has files, and no catalogue record | A landing is broken: scrape that package again |
| `page_texts` | A report with more or fewer page texts than GPO's record gives it pages | `page_no` of the `scanned_` tables rests on their being the same. Compare the two |
| `page_text_whole` | A page text in several parts, or twice in one landing | It has outgrown 4 MiB, or a landing is broken |
| `parts_whole` | A document with a part missing | A landing is broken: scrape that package again |
| `is no kind or size that is known` | A record of a new kind of document, or a size not in pages | Extend `KIND_NAMES` or the pattern in `record` |
| `text between the elements` | A record with text where no column takes it | Read `packages.mods` |
| `not a page in ALTO and pixels` | A page text of another format | Extend `read_alto` |

Two warnings refuse nothing. `in no column` names the elements and attributes of page texts that the build does not know, and counts them. The other names a PDF with more or fewer pages than the record. None of either so far.

## Where each raw column went

| Raw | Clean |
|---|---|
| `listing.package_id`, `.title`, `.browse_line1`, `.browse_line2`, `.browse_path` | `listing`, as sent |
| `.row_no` | `listing.browse_row_no` |
| `.publish_date` | The same, as a date |
| `.pdf_file` | `listing.pdf_url` |
| `.pdf_size` | `listing.pdf_mib`, of KB, MB or GB of 1,024. The `D` before it stands exactly where the file has 200 MiB or more |
| `packages.package_id`, `.collection_code` | `volumes`, the same |
| `.doc_class` | `volumes.document_kind_code`, and in words `document_kind_name` |
| `.title` | `volumes.title`, with single spaces; `report_kind` and the period are read from it |
| `.date_issued` | `volumes.issue_date` |
| `.page_extent` | `volumes.page_count`: `365 p.` and `192 digital object pages` are both pages |
| `.date_ingested`, `.record_change_date` | `volumes.ingested_date`, `.record_changed_date` |
| `.mods` | `catalogue_fields`, every value below the outermost element; the chief ones in `volumes` too |
| `files.package_id`, `.media_type`, `.bytes`, `.sha256`, `.url` | `files`, the same |
| `.file_name` | `files.document_id`; `file_kind`, `page_no` and `volume_image_no` are read from it and the media type |
| `documents.document_id`, `.url`, `.media_type`, `.bytes`, `.sha256` | `documents` |
| `.content` | PDFs: `pages`. Page texts: the `scanned_` tables |
| The lineage columns | Every table. A report has those of its record, a file its own |

## Deliberately left out

- **Lines of payments and pay, and the printed totals:** [above](#what-line-items-would-take).
- **The bytes of the files,** `documents.content`, with `part_no` and `parts`. They stay in raw.
- **The pictures of the pages.** They are in the PDFs. Thumbnails were never collected; `files.url` opens one.
- **Of a page text:** the boxes of the spaces between words, which the places of the words tell; the program's ids of elements, for which `box_no`, `word_no` and `line_box_no` stand; the page's `PHYSICAL_IMG_NR` and the other attributes of the `Page` element but its size; the maker of the program (`softwareCreator`) and the list of `Styles`, which is empty in every file with one; the name of the schema.
- **Of a catalogue record:** the attributes of its outermost element, which are GPO's internal id and the version of the format.
- **Any repair** of a title, a name or a reading.
- **Earlier landings.** A file or record GPO replaces stays in raw under its `dd_sourced_at`.

## Reference figures

A scan GPO adds moves them; no check holds them.

| Figure | Value |
|---|---|
| Reports: listed, with a record, in `volumes` | 230, 230 and 230 |
| Files GPO records, raw and clean | 215,952 and 215,952: 230 PDFs, 109,623 page texts, 106,099 thumbnails |
| Their bytes, raw and clean | 60,598,021,328 of PDFs, 10,224,486,340 of page texts, 1,106,330,404 of thumbnails; the same |
| Pages by GPO's record, and page texts | 109,623 and 109,623, and the same for each report |
| Values of the 230 catalogue records, raw and clean | 36,592 and 36,592: 13,681 attributes and 22,911 texts |
| Date, title and link in GPO's list and in its records | The date and the PDF's link are the same for all 230. A listed title of the Serial Set has the volume after it, which that of a committee print has not |
| Size listed against bytes | 0.95 to 1.04 |
| Periods, against the [list of the series](series_and_periods.md) | The same for all 165 annual, committee, semiannual and quarterly reports there |
| Words in the page texts landed, raw and clean † | 11,964,335 and 11,964,335 |
| Blocks, lines and other boxes of them, raw and clean † | 4,998,765 and 4,998,765 |
| Pages of the PDFs landed, and of them with text † | 46,693 and 46,588 |
