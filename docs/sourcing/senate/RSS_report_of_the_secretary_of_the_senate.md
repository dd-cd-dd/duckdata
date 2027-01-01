# Report of the Secretary of the Senate

Found through the Secretary's [page of the reports](https://www.senate.gov/legislative/common/generic/report_secsen.htm) (needs the [US proxy](../../../infra/README.md)), which links PDFs on GPO's [govinfo](https://www.govinfo.gov/). Older reports are scans, in govinfo's list of [Congressional Documents](https://www.govinfo.gov/app/collection/cdoc).

Raw lake tables: `report_files`, `senate_documents`, `packages`, `package_files` and `documents` in `duckdata.raw.senate.disbursements`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V90__raw_senate_disbursements.sql`; every column in the [data dictionary](../../knowledge-base/senate/disbursements/disbursements_data_dictionary.md)). Cleaned tables: [clean_tables.md](../../knowledge-base/senate/disbursements/clean_tables.md). What the reports mean: [knowledge base](../../knowledge-base/senate/disbursements/README.md).

**Modes:** `--from-scratch` and `--if-changed`, both with `--resume`: `just scrape --if-changed senate disbursements [PACKAGE_ID...]` ([what each does here](#landing)).

One report covers April to September or October to March: what each Senator's office, committee and officer of the Senate was given and spent, with a line per payment and per employee, the receipts, and the mail allocations. It is the Senate's counterpart of the House's [Statement of Disbursements](../house/SOD_statement_of_disbursements.md). It is published as PDF only; of a scan GPO also has the text of each page, read by machine, with the place and the confidence of each word.

Measured 2027-01-01.

| Issued | Packages | Pages | PDFs, GB | What |
|---|---:|---:|---:|---|
| 1823 to 1860 | 34 | 1,056 | 0.4 | Scans. Yearly: contingent fund; names and pay of the Secretary's staff |
| 1861 to 1900 | 60 | 4,827 | 2.1 | Scans. Receipts and expenditures from 1870. 19 are lists of the property in the Secretary's hands, which other years have inside the report. An index of the reports 1823 to 1900 |
| 1901 to 1946 | 70 | 21,755 | 9.5 | Scans. Yearly, every fiscal year but 1906. 22 lists of property, the last of December 1927 |
| 1951 and 1952 | 2 | 1,563 | 0.8 | Scans. Fiscal 1950 and 1951 |
| 1965 to 1972 | 11 | 5,898 | 2.5 | Scans. Half-yearly, July 1964 to June 1972, without five halves |
| 1984 to 1994 | 14 | 22,181 | 9.3 | Scans. Half-yearly, 13 of the 22 halves from October 1983 to September 1994 |
| 2011 on | 38 | | 0.9 | The 31 reports from April 2011 to September 2026, none missing. 7 packages are [second ones](#the-packages) of the same document |
| All | 229 | | 25.6 | 296 PDFs. The 191 scans have 57,280 pages, each with its text as a file, 5.4 GB in all. A report since 2011 has 1,528 to 3,142: [each one](../../knowledge-base/senate/disbursements/coverage_and_comparability.md#the-31-reports-since-2011) |

## Links

| Link | Why |
|---|---|
| [Report of the Secretary of the Senate](https://www.senate.gov/legislative/common/generic/report_secsen.htm) | Landing page: every report since April 2011, whole and in its two parts |
| [Latest report](https://www.govinfo.gov/app/details/GPO-CDOC-119sdoc8) | S. Doc. 119-8, April to September 2026, with its details on govinfo |
| [Congressional Documents](https://www.govinfo.gov/app/collection/cdoc) | All Senate documents by Congress, kind and number, scans of the Serial Set since 1817 included |
| [Congressional Serial Set](https://www.govinfo.gov/app/collection/serialset) | The same scans by bound volume; GPO is still adding some. As XML without titles: its [sitemaps](https://www.govinfo.gov/sitemap/SERIALSET_sitemap_index.xml), one per year |
| [General Index, 1823 to 1900](https://www.govinfo.gov/app/details/SERIALSET-03843_00_00-003-0290-0000) | The Secretary's own list of the reports to January 31, 1900 |
| [MODS](https://www.loc.gov/standards/mods/), [PREMIS](https://www.loc.gov/standards/premis/), [ALTO](https://www.loc.gov/standards/alto/) | The formats of GPO's two records, and of the text of a scanned page |

## Access

| What | Address | Result |
|---|---|---|
| List since 2011 | [report_secsen.htm](https://www.senate.gov/legislative/common/generic/report_secsen.htm) | 403 directly, 200 through the proxy, 37 KB. Now and then a 403 there too, and a 200 when asked again. No `Last-Modified`. A page that is not there is a 200 too, after a redirect |
| List of Senate documents | [`https://www.govinfo.gov/wssearch/rb/cdoc`](https://www.govinfo.gov/wssearch/rb/cdoc?fetchChildrenOnly=0)`/{Congress}/{kind}/{numbers}?fetchChildrenOnly=1` | 200, JSON: what govinfo's browse pages open. Each level names the next with its count; up to 360 packages to a page, some 500 requests in all. Now and then a 520 |
| MODS of a package | `https://www.govinfo.gov/metadata/pkg/{package_id}/mods.xml` | 200, 4 to 19 KB. `Last-Modified`, and 304 to `If-Modified-Since` |
| PREMIS of a package | `https://www.govinfo.gov/metadata/pkg/{package_id}/premis.xml` | The same. Up to 87 MB for a scan, 4 MB of it sent with gzip |
| PDF, or one text | `https://www.govinfo.gov/content/pkg/{package_id}/pdf/{file_name}`, from PREMIS; `alto` for a text | 200, or 206 to a range |
| All files of a package | `https://www.govinfo.gov/content/pkg/{package_id}.zip` | 503 until GPO has built it, which the first request for the whole starts. That took 8 to 40 minutes at night, and later the same day more than 100: none of seven came, and once a 500. Then 200, or 206 to a range. One was gone again an hour later |

- **A package that is not there** answers 302 to an error page, which is a 200.
- **Large files:** a scan has 0.4 to 913 MB, half of them over 46, and comes at 0.8 MB a second. They are read in pieces of 50 MiB, as GPO has cut longer responses.
- **Texts of scans:** out of the zip, by range: its directory, then the part with the texts, 7.5 MB for 376 pages. The zip's order is PDF, texts, thumbnails.
- **All files:** the PDFs take about nine hours. The texts take minutes a scan where GPO builds the zips; one by one, all 57,280 would take two days.
- **Pace:** one request in three seconds, one download at a time. No limit was met.

### Policy

govinfo's [robots.txt](https://www.govinfo.gov/robots.txt) closes its search and administration pages only; the addresses above are open. Of www.senate.gov only the one page is read, which links to them; it has no robots.txt.

### Keys and accounts

None needed. GPO's [API](https://api.govinfo.gov/docs/) takes a key, and is not used.

### Not collected

| What | Why |
|---|---|
| Reports of 1995 to March 2011 | On neither site. The Senate's page starts at April 2011. Of those years the Congressional Record has the tables of mass mail, each quarter, by [2 U.S.C. 504](https://uscode.house.gov/us/usc/t2/s504/); they have not been looked for |
| Older reports that GPO has not scanned | 24 of the 78 in the General Index, and those for fiscal 1906, 1946 to 1949, 1952 to June 1964, most halves from July 1967 to September 1983, and October 1986 to September 1990 and October 1992 to March 1993. No Senate document on govinfo is one of them |
| What else the Secretary sent the Senate | His reports on printing contracts, appropriations, private claims and the fixing of salaries are no accounts of his. They are in `senate_documents` by title |
| A scan's thumbnails (a GIF per page) | The page is in the PDF. `package_files` has the address, size and hash of each |
| PREMIS events | GPO's own handling of each file, the most of that record. What it says of the files is in `package_files` |

## The packages

| `package_id` | Number | What |
|---|---:|---|
| `GPO-CDOC-{congress}sdoc{number}` | 31 | The reports the Senate's page lists. Three PDFs: whole, `-1` and `-2` |
| `CDOC-{congress}sdoc{number}` | 7 | The same Senate document in the series of Congress, in other PDFs, with other dates and page counts: 2,523 pages for S. Doc. 119-6, where the other has 2,506. Of S. Doc. 118-13 only Part 1, of 119-8 only the covers. The HTML files say `TEXT NOT AVAILABLE REFER TO PDF` |
| `SERIALSET-{volume}-{place}-{number}-{part}` | 191 | A report out of a bound volume. One PDF |

- **The scans are found by title** in `senate_documents`, GPO's list of 26,102 Senate documents, which each run reads: see `REPORT` in the scraper. On 2027-01-01 the titles it leaves out that speak of the Secretary, of a disbursing officer or of pay in the Senate were read, and none is a report of his accounts. A scan that GPO adds is found by the next run, if its title is of the forms known.
- **Titles vary:** `Annual report for the fiscal year ended June 30, 1903`, `The Vice-President presented the following letter from the Secretary`, `Letter from R.B. Nixon, financial clerk of the Senate`.
- **One report is listed elsewhere:** that for 1826, bound with the committees' reports, is named in the scraper (`UNLISTED`).
- **`Part 1` of a scan may be both parts.** `SERIALSET-13548_00_00-002-0028-0001` has Part 2 from its page 977. So have the seven other volumes of 1984 to 1991 of which GPO's contents line says `2 pts.`: [which](../../knowledge-base/senate/disbursements/clean_tables.md#rules).
- **The MODS of `CDOC-118sdoc13` names no files,** the only one. Its PREMIS does.

## Layouts

All 31 reports since 2011 were read, and of each scan the text of its first and middle pages. What the sections and columns mean: [reading the report](../../knowledge-base/senate/disbursements/reading_the_report.md), [older reports](../../knowledge-base/senate/disbursements/older_reports.md).

- **Not every page has text.** Of the reports since 2011, Section A, the summary by appropriation, is pictures in S. Doc. 114-13, 114-17, 115-2, 116-10 and 117-8, in a wrong font in 115-5, and machine-read with spaces inside numbers in 115-6, 115-9 and 117-5. The Secretary's letter is a scanned page in all. Section B, the lines, has text throughout but for page 352 of 118-8, whose letters are drawn as shapes. The cleaned layer has these pages [typed by a person](../../knowledge-base/senate/disbursements/clean_tables.md#pages-typed-by-hand).
- **The page number is set sideways** and can turn up inside a line of the text.
- **A long payee or description breaks over lines,** above or below its figures. Read words by their place on the page.

| Report | Text | Layout |
|---|---|---|
| [April to September 2026](https://www.govinfo.gov/app/details/GPO-CDOC-119sdoc8) | Typeset | A: summary by appropriation. B: per office and funding year a balance sheet by kind of expense, then lines of document number, date posted, payee, service dates, description, amount; payroll lines have name, title and amount only. C and D at the end, D the mail allocations |
| [April to September 2011](https://www.govinfo.gov/app/details/GPO-CDOC-112sdoc4) | Typeset | The same columns |
| [April to September 1993](https://www.govinfo.gov/app/details/SERIALSET-14154_00_00-002-0016-0000) | OCR, fair; the mass mail tables unusable | Across the page: by appropriation number, fiscal year, office and voucher, a line each, with [codes](../../knowledge-base/senate/disbursements/older_reports.md#the-books-of-1992-to-1994) for travel; index of payees |
| [October 1983 to March 1984](https://www.govinfo.gov/app/details/SERIALSET-13548_00_00-002-0028-0001) | OCR, poor: rows broken, marks misread | Date, voucher number, payee, and under it what for, with amount and total |
| [Fiscal 1923](https://www.govinfo.gov/app/details/SERIALSET-08233_00_00-002-0001-0000) | OCR, good | Payrolls with salary and amount; contingent fund by date, voucher number, payee and object, amount and total |
| [Year to December 3, 1866](https://www.govinfo.gov/app/details/SERIALSET-01278_00_00-055-0054-0000) | OCR, good | Contingent fund in the same columns |
| [1822](https://www.govinfo.gov/app/details/SERIALSET-00089_00_00-005-0004-0000) | OCR, good | 6 pages: staff, messengers, the fund by kind of expense |

## Raw tables

- **`report_files`:** a row per PDF on the Senate's page, its text as written. The page itself is in `documents`.
- **`senate_documents`:** a row per PDF of every Senate document on govinfo, the Secretary's or not, as GPO's browse pages list them. Kept whole, so that a report under another title can be looked for.
- **`packages`:** a row per package, `mods` its MODS record as sent: title with the period, document number, dates, pages.
- **`package_files`:** a row per file of a package, out of PREMIS, with its size and SHA-256.
- **`documents`:** the PDFs, the HTML files and the text of each scanned page (ALTO XML) as served, a row per part of at most 4 MiB ([shape](../../dev/extraction-patterns.md#documents)). `document_id` is a `file_name` of `package_files`. The texts of a package in the order of their names are the pages of its PDF; the numbers in the names are those of the volume's images, so they seldom start at 1.
- **Another shape is refused,** and nothing lands: a link on the page not in the form of the others, a half-year left out between two reports, a PDF on the page that GPO's records lack, a branch or a package in GPO's list without its fields, a list that moved during each of three readings, a record of another package or without a date, a file without size or hash, or a MODS and a PREMIS that name other files.

The files of one report with their sizes, and how many of their parts the lake has, current landing only:

```sql
select f.file_name, f.media_type, f.bytes, count(d.part_no) as parts_held
from duckdata.raw.senate.disbursements.package_files as f
left join duckdata.raw.senate.disbursements.documents as d
  on d.document_id = f.file_name and d.sha256 = f.sha256 and d.dd_sourced_at = (
    select max(dd_sourced_at) from duckdata.raw.senate.disbursements.documents
    where document_id = f.file_name
  )
where f.package_id = 'GPO-CDOC-119sdoc8'
  and f.dd_sourced_at = (select max(dd_sourced_at)
                         from duckdata.raw.senate.disbursements.package_files
                         where package_id = 'GPO-CDOC-119sdoc8')
group by all
order by f.bytes desc;
```

The bytes of a file are its `content`, put together in the order of `part_no`.

### Landing

- **The two lists and the records first,** in one transaction, read over about an hour. GPO's list is read again where its counts have moved by the end.
- **Then the files** whose SHA-256 the lake lacks, newest first, those of the reports since 2011 before the scans. The texts of a scan land when GPO has built its zip, before or after its PDF. Once all PDFs are read, those of the scans still waiting are read one by one meanwhile.
- **Only a file with the hash of its record lands.** Where GPO has replaced a package since the run read its records, its files are left out, the run lands all others, and then fails with the ids of those packages: `--if-changed` lands them with their new records.
- **`--if-changed`** reads GPO's list only below the counts that have changed, asks for each record with `If-Modified-Since`, and lands the packages whose records differ from those held, and either list if that differs. Some 600 requests, half an hour, with nothing new. A title corrected by GPO, the counts unchanged, is found only by `--from-scratch`.
- **`--from-scratch`** lands both lists and all records again, but a file only if new.
- **A run is resumed in the mode it began in,** whichever is given, and asks for nothing twice.
- **Package ids limit a run to the files of those packages.** The records land whole all the same.
- **The page is read again at the end** of a run that downloaded files. If it has changed, the run says so: `--if-changed` lands that.

### Lineage columns

| Column | `packages`, `package_files` and their `documents` | `report_files` | `senate_documents` |
|---|---|---|---|
| `dd_effective_date` | `dateIssued` of the MODS record. For a scan without a known day GPO puts January 1, or the end of the period | The same, of its package | `publish_date` |
| `dd_as_at_date` | `Last-Modified` of the record. For a file that of the PREMIS record, whose hash it has | `Date` of the response: the page has no other. So too in `documents`, both dates | `Date` of the response |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same | The same |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Twice a year: the report to March 31 and that to September 30, some weeks after. That to September 30, 2026 was issued on November 24 |
| Revised in place | GPO replaces packages without notice: the files of the one of November 2011 are dated 2026-12-18. Scans are still being added |
| Removed | Not seen |
| Change detection | The counts in GPO's list for a new report; `Last-Modified` of MODS and PREMIS; the SHA-256 in PREMIS for a file |
| Vintages | None at the source. The lake keeps every record and file landed |
