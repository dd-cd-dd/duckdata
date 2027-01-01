# Scanned reports of the House's disbursements

Found in the [Congressional Serial Set](https://www.govinfo.gov/app/collection/serialset) and the [committee prints](https://www.govinfo.gov/app/collection/cprt) of GPO's govinfo.

Raw lake tables: four in `duckdata.raw.house.disbursement_scans`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V84__raw_house_disbursement_scans.sql`).

**Modes:** `--if-changed` and `--from-scratch`, each resumable with `--resume`; a subset is the package ids whose files to take: `just scrape --if-changed house disbursement_scans [CPRT-91HPRT32075]`, or `{id}/pdf` and `{id}/alto` for half of one ([Page texts](#page-texts)) ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). The list and the records are always read whole.

One package is the scan of one printed report: what the House paid, to whom and for what. Most are the annual or quarterly report of the Clerk. The [Statement of Disbursements](SOD_statement_of_disbursements.md) follows them from 2009. What the reports mean, and every one with its period: [knowledge base](../../knowledge-base/house/disbursement_scans/README.md).

| Table | What | From | Rows |
|---|---|---|---:|
| `listing` | The packages, as GPO's browse pages list them | The browse tree | 230 |
| `packages` | GPO's catalogue record of each, whole, with its main fields | `mods.xml` | 230 |
| `files` | Every file GPO serves of each, with size and SHA-256 | `premis.xml` | 215,952 |
| `documents` | The PDFs, and the text of each page. Not in the published lake: GPO serves it at `url` | The PDF and a zip | 230 PDFs and 109,623 texts listed, 70.8 GB |

Measured 2027-01-01, unless dated otherwise.

## Coverage

| Years | What | Packages |
|---|---|---:|
| Printed 1824 to 1931 | The Clerk's annual reports: the contingent fund, and later all receipts, disbursements and employees | 107 |
| Printed 1844 to 1919 | Lists of House employees with their pay, and letters on single payments and on stationery | 38 |
| Printed 1862, and 1891 to 1918 | The Sergeant at Arms' accounts, Members' pay above all | 22 |
| Fiscal 1962 to December 1969 | "Detailed statement of disbursements", committee prints by year, then by half year | 14 |
| January to June of 1971 and of 1972 | "Report of the Clerk of the House" | 2 |
| 1982 Q1 to 1994 Q3 | The same, by quarter: 47 of 51 | 47 |

- **Not found, 1982 to 1994:** the quarters 1984 Q1, 1987 Q4, 1988 Q1 and 1993 Q2. The whole list of House Documents of the 98th, 100th and 103rd Congresses has no such title.
- **Nothing found for 1932 to June 1961, 1970, July to December 1971, and July 1972 to 1981.**
- **Nothing for 1995 to 2009 Q2:** the House Documents of the 104th to the 111th Congress hold none.
- **Some older years are missing:** no annual report was found of the sessions that began in December of 1824, 1831, 1833, 1837, 1843, 1846, 1850, 1855, 1856, 1869 and 1873. For 1843, 1846 and 1873 there is a list of employees. One may be there under a title that does not say so.
- **Scans are still being added:** 71 of the packages were ingested in 2026 and 63 in 2025, so a missing one may appear.

**How a report is told:** by its title. The scraper keeps a title that names an officer of the House and what was paid or to whom, and leaves out estimates, deficiencies and inventories of property (`TITLE` in `packages/dd_scrape/src/dd_scrape/house/disbursement_scans.py`). The officers are the Clerk, the Sergeant at Arms, the Doorkeeper and the Postmaster.

## Links

| Link | Why |
|---|---|
| [Serial Set](https://www.govinfo.gov/app/collection/serialset), [about it](https://www.govinfo.gov/help/serial-set) | The collection: what a volume holds, how far the scanning is |
| [Congressional Documents](https://www.govinfo.gov/app/collection/cdoc) | The same House Documents by Congress and number |
| [A package's page](https://www.govinfo.gov/app/details/SERIALSET-12948_02_00-002-0155-0000) | January to June 1971: title, citation, links to its files |
| [Sitemaps](https://www.govinfo.gov/sitemap/SERIALSET_sitemap_index.xml) | One per year of publication, ids and dates without titles. Not used |
| [govinfo API](https://github.com/usgpo/api) | Search by title. Needs a key. Not used |
| [Boston Public Library guide](https://guides.bpl.org/Congress/Disbursements) | Internet Archive scans of July 1970 to March 2008: a crosscheck, not a source |

## Access

| Channel | Result | Notes |
|---|---|---|
| Browse tree, [`/wssearch/rb/cdoc/{path}?fetchChildrenOnly=1`](https://www.govinfo.gov/wssearch/rb/cdoc/092-1971-1972/hdoc?fetchChildrenOnly=1) | 200, JSON | What the site's own browse pages open. Each node has its `browsePathAlias` and its count of packages, `docCount`; the last have the packages, with titles. `cprt` is the tree of committee prints |
| [`/metadata/pkg/{id}/mods.xml`](https://www.govinfo.gov/metadata/pkg/CPRT-91HPRT32075/mods.xml) | 200, 8 to 11 KB | Honours `If-Modified-Since`. An unknown id gets a 200 and a web page |
| [`/metadata/pkg/{id}/premis.xml`](https://www.govinfo.gov/metadata/pkg/CPRT-91HPRT32075/premis.xml) | 200, up to 70 MB unpacked | The one place with a hash of each file. Honours `If-Modified-Since` |
| [`/content/pkg/{id}/pdf/{id}.pdf`](https://www.govinfo.gov/content/pkg/CPRT-91HPRT32075/pdf/CPRT-91HPRT32075.pdf) | 200, or 206 for a range | 0.8 to 3 MB/s, by the hour. One response was cut after eight minutes, so the scraper asks for 50 MiB at a time |
| `/content/pkg/{id}/alto/{file}.xml` | 200 | The text of one page |
| `/content/pkg/{id}.zip` | 503 with `Retry-After: 30` until it is built, then 200 | All files of a package. Asking for it starts GPO building it, which takes minutes, hours or for ever ([Page texts](#page-texts)). Ranges work once it is built, so the scraper reads only the texts out of it |

- **Pace:** 3 seconds between the starts of two requests, one at a time. No limit is stated.
- **Time:** the list takes some 1,000 requests and 50 minutes, the records 460 requests and 23 minutes. The PDFs are 61 GB, 6 to 20 hours at GPO's speed; a quarter of the 1980s takes 5 to 24 minutes. The texts add seconds to each whose zip is ready; the scraper waits for none. The newest reports come first.
- **`robots.txt`** closes `/app/search/` and `/search/`, which the scraper does not use.

### Policy

[govinfo policies](https://www.govinfo.gov/about/policies): public documents can generally be reprinted without legal restriction; packages may be downloaded and stored.

### Keys and accounts

None needed.

### Not collected

- **Committee prints outside the committees' branches.** The browse tree files House prints by committee and a few are in no branch: 2 of 59 of the 88th Congress, 3 of 149 of the 89th, one each of the 91st and 92nd, 8 of 395 of the 94th; many more since 1995, after the series. The log of a run counts them. None is a statement of disbursements by a search of GPO's API on 2027-01-01 for that title, which gave the 14 prints held here.
- **Thumbnails** of each page, GIF. They are in `files`.
- **The rest of `premis.xml`:** the events of GPO's archive and the files it keeps there, which it does not serve.
- **The packages of whole volumes** (`SERIALSET-12948_02_00`), which hold the same pages with a title page.
- **Other reports of House officers:** inventories of property, sales of waste paper, lists of appropriations and of reports due to Congress.
- **Other offices' reports:** the Architect of the Capitol's semiannual statements are among the House Documents to this day.

## Format

- **Package ids:** `SERIALSET-{volume}_{part}-{place}-{document number}-{part}`, `CPRT-{Congress}HPRT{number}`.
- **The PDF** holds a picture of each page and the text that OCR found under it. `pdftotext -layout` reads it in columns. Its words are those of the page texts: 99.7% of a page's, in the median of the 1971 sample.
- **A page's text** is [ALTO](https://www.loc.gov/standards/alto/): every word with its place on the page and `WC`, how sure the OCR was of it, 0 to 1. The texts are named in the order of the PDF's pages. Their numbers count the pages of the bound volume: they begin at 3 where a report fills it and further on where others stand before it.
- **Sizes** in the list are as GPO writes them, with a `D` before those of 200 MB and more: `D1.1 GB`.

Text quality, by sample:

| Package | Report | Pages | PDF | Words | Mean `WC` of a page, median | Worst tenth below | Malformed amounts |
|---|---|---:|---:|---:|---:|---:|---:|
| `CPRT-91HPRT32075` | January to June 1969 | 192 | 69 MB | 98,252 | 0.82 | 0.77 | 0.4% |
| `SERIALSET-12948_02_00-002-0155-0000` | January to June 1971 | 365 | 182 MB | 256,297 | 0.72 | 0.45 | 15.5% |
| `SERIALSET-13990_00_00-002-0153-0000` | October to December 1989 | 1,690 | 946 MB | 803,707 | 0.89 | 0.86 | 0.9% |
| `SERIALSET-14250_00_00-013-0337-0000` | July to September 1994 | 1,863 | 1,075 MB | about 870,000, counted in the PDF | Its texts are not landed | | 0.8% |

A malformed amount ends its line and is not a number with commas in their places: `49447.90` for 4,447.90.

- **The 1971 volume is a computer printout,** and OCR takes the comma in its amounts for a digit or a letter. Strip nothing blindly.
- **Well formed is not yet right,** and words go missing: on page 800 of the 1989 volume the amounts are mostly there, but many lines have lost their dates and part of the name. Check a figure against the page before using it.

## Raw tables

Text is as sent, and `''` where GPO gives none; no column is null.

- **`listing`:** `browse_path` is the branch of the tree and `row_no` the place in it.
- **`packages`:** `mods` is the whole XML. The other columns are the fields every record has.
- **`files`:** `file_name` is the `document_id` of `documents`.
- **`documents`:** a file in parts of at most 4 MiB. Join the `content` of a `document_id` by `part_no`.
- **An unknown shape is refused:** another form of the browse pages, a record without a field or of another package, a file of an unknown format.

The reports, largest first, with how much of each the lake has. This query and the [next](#page-texts) read `documents`, so they run on the lake that landed it; in the published one `is_pdf_landed` and `page_texts_landed` of [`volumes`](../../knowledge-base/house/disbursement_scans/clean_tables.md#shape) say it:

```sql
with reports as (
    from duckdata.raw.house.disbursement_scans.packages
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), served as (
    from duckdata.raw.house.disbursement_scans.files
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), held as (
    select distinct document_id, sha256 from duckdata.raw.house.disbursement_scans.documents
)
select r.package_id, r.date_issued, r.page_extent, r.title, sum(f.bytes) as bytes, count(h.document_id) as held,
    count(*) as files
from reports as r
inner join served as f on r.package_id = f.package_id and f.media_type <> 'image/gif'
left join held as h on f.file_name = h.document_id and f.sha256 = h.sha256
group by all
order by bytes desc
limit 10;
```

### Page texts

GPO has the page texts of a package in one zip, which it builds when first asked and drops again. Of ten asked for on 2027-01-01, six were built, most within 20 minutes, and four were not in 8 to 190 minutes of asking now and then. A built zip lasted from under 25 minutes to more than 6 hours; one that had been dropped was not built again in 29 asks over 56 minutes.

So no run waits for a zip:

- **The PDFs come first.** After each 50 MiB of one, a single zip is asked for. One that is not ready is asked for again after 10 minutes, then after 20, 40, 80 and so on.
- **After the last PDF** come up to four rounds of all zips still wanted, no zip twice in a minute, and the run ends.
- **What is left** is logged with its count. Repeat the same command with `--resume` every half hour until nothing is: it asks for the zips alone. `--if-changed` without it reads the list and the records again first, over an hour, and is for finding what GPO has added or changed.
- **A zip that is never built:** name the package as `{id}/alto`, and its texts are read one by one, 3 seconds each: 24 minutes for a package of average size, and some four days for all 124,219 texts of this dataset and the [disclosure volumes](FDP_printed_financial_disclosures.md). That is how a full collection ends: PDFs, zips, then what is left one by one. It can be stopped at any time: a page text read stays in the cache, and `--resume` goes on with the next.
- **Until then the PDF has the same words,** without the places and the `WC`.
- **All or none:** the texts of a package land in one transaction.

Which packages have their page texts, and which do not yet:

```sql
with served as (
    from duckdata.raw.house.disbursement_scans.files
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), held as (
    select distinct document_id, sha256 from duckdata.raw.house.disbursement_scans.documents
)
select f.package_id, count(h.document_id) filter (f.media_type = 'application/pdf') = 1 as has_pdf,
    count(h.document_id) filter (f.media_type = 'text/xml') = count(*) filter (f.media_type = 'text/xml') as has_texts,
    count(*) filter (f.media_type = 'text/xml') as pages
from served as f
left join held as h on f.file_name = h.document_id and f.sha256 = h.sha256
group by all
order by has_texts desc, has_pdf desc, package_id;
```

### Landing

- **The list is one state of the tree:** the lowest branches, which have the packages, must have as many as their count says. For a branch above them the count is not compared: GPO counts a few prints there that it puts in none of the branches below ([Not collected](#not-collected)). After the walk the top of the tree is read again, and where a count has moved the walk is repeated for the branches that changed, at most three times.
- **The list, the records and the files' hashes land together,** in one transaction. The documents follow: a PDF on its own, the texts of a package together, in this run or a later one ([Page texts](#page-texts)).
- **Units:** in `listing` the whole list, in `packages` and `files` a `package_id`, in `documents` a `document_id`. The [current](../../dev/ARCHITECTURE.md#landings) landing is the one with the greatest `dd_sourced_at`.
- **Every document is checked** against the size and SHA-256 in `files`. One that differs is left out, and the run fails once the others have landed: GPO has replaced the package since its record was read, and a new run reads both. Texts in a zip that differ are left for a later ask.
- **`--if-changed`** leaves out a list whose rows equal the current landing's, and a package neither of whose records was modified since.
- **`--from-scratch`** lands the list and the records whatever they say.
- **In either mode** a document is downloaded only if the lake lacks the hash its record states, so one GPO has not replaced costs no request.
- **`--resume`** goes on with a stopped run under its `dd_sourced_at`, in the middle of a PDF too. It may name other packages than it began with.
- **What a cache holds lands without a request** by `--from-scratch --resume --cache {cache}` with `{id}/pdf` for each PDF in the run's `documents/` and `{id}/alto` for each package whose texts are there. With no subset the run goes on to download the rest.
- **Joining:** use `package_id` and `file_name`, never `dd_sourced_at`.
- **A package no longer listed** stays current in `packages`; the run logs it. What is listed now is `listing`.

### Lineage columns

| Column | `listing` | `packages` | `files`, `documents` |
|---|---|---|---|
| `dd_effective_date` | The `publish_date`; for a committee print the day after its period | The issue date in `mods.xml`; the same | The same as the package |
| `dd_as_at_date` | `Date` of the page's response | `Last-Modified` of `mods.xml` | `Last-Modified` of `premis.xml` |
| `dd_sourced_at` | The run's start, whole UTC seconds, kept by `--resume` | The same | The same |

- **The issue date is GPO's:** the day a report was printed or referred, and January 1 where it knows the year alone, as of seven. One of them, H. Doc. 22-4 of January 1, 1832, is of December 1832, in the second session of the 22nd Congress.
- **A committee print** has the first day of its period as GPO's date, which `date_issued` and `publish_date` keep. Nobody could have read it then, so `dd_effective_date` is the day after the period its title states. When it was printed is not known.
- **Known to be early,** and with it `dd_effective_date`: nine reports have the last day of their period instead of a later day of printing: the annual ones of June 30 of 1896 to 1899, 1901 and 1903, the Sergeant at Arms' of December 1, 1906, 1987 Q2 (its title has September 9) and 1989 Q1. `SERIALSET-13686_00_00-002-0165-0000` has January 1, 1986 for a report of February.
- **The period a report covers** is in its title.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | None for the reports, which ended with 1994. GPO adds scans and corrects records at no fixed time |
| Publication lag | GPO dates a quarterly report 55 days after its quarter in the median and 98 at most, by the 44 of 47 whose day of issue is known. GPO ingested the scans between 2021-08-11 and 2026-08-13 |
| Revised in place | The records, yes: by `Last-Modified`, 14 of the packages were last changed in September 2026. Whether a scan is ever replaced is unverified |
| Removed | None seen |
| Vintages | None at the source. The lake keeps every landing |
| Change detection | `--if-changed` compares the rows of the list, asks for the records with `If-Modified-Since`, and the hashes say which files to take |
| `dd_effective_date` | The issue date, or the day after a committee print's period ([Lineage columns](#lineage-columns)) |
