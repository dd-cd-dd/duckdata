# Printed financial disclosure volumes: how the clean tables are derived

Why `duckdata.data.house.printed_financial_disclosures` has its shape, how to query it safely, and what a person does when a build refuses. Every column is in the [clean data dictionary](printed_financial_disclosures_clean_data_dictionary.md). The DDL and comments are [V87](../../../../incubator/V87__data_house_printed_financial_disclosures.sql), the build is [`printed_financial_disclosures.py`](../../../../packages/dd_clean/src/dd_clean/house/printed_financial_disclosures.py) with [`_govinfo_scans.py`](../../../../packages/dd_clean/src/dd_clean/house/_govinfo_scans.py). The tables are those of the [scanned disbursement reports](../disbursement_scans/clean_tables.md), made by the same code from the same kind of GPO package; what is said there of the text, the places of words and a refused check holds here and is not repeated. The raw tables are in the [sourcing file](../../../sourcing/house/FDP_printed_financial_disclosures.md). On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

**Members and holdings are not rows.** These tables say which volumes there are and hold the text of their pages. Whose report a page is of has to be read on it: [what reading them out would take](#what-rows-per-member-would-take).

**Nor have all files landed.** Figures marked † are of 2027-01-01, when all 8 PDFs and 1,741 of the 14,596 page texts had. `volumes` says of each volume what is there. The other figures do not change as files land.

**The published lake leaves the raw documents out.** It has every table here, but not `duckdata.raw.house.printed_financial_disclosures.documents`, which holds the files themselves. GPO serves each file at the `url` of `documents`.

## Shape

| Table | What for | Rows |
|---|---|---:|
| **`volumes`** | **Which volumes there are, of which year, and how well each was read. Start here** | 8 |
| `pages` | The text of each page of their PDFs | 14,596 |
| `documents` | Every file landed, and whether its text could be read | 1,749 † |
| `scanned_pages` | The text of each page, as GPO's program read it | 1,741 † |
| `scanned_words` | Each word of those, with its place on the page and its confidence | 442,953 † |
| `scanned_layout` | The blocks, lines and rules of those pages | 161,174 † |
| `files` | Every file GPO has of the volumes, with size and hash | 29,200 |
| `listing` | GPO's list of the volumes, as its browse page words it | 8 |
| `catalogue_fields` | GPO's catalogue record of every volume, value by value | 1,362 |

`volumes.pdf_document_id` is the `document_id` of `pages` and `documents`. `package_id` joins `volumes` to all others, and `document_id` joins `scanned_pages` to its words and boxes.

## Rules

| Rule | Why |
|---|---|
| A package is a bound volume, and a year can have several | `citation` is the same for both volumes of 1985: join on `package_id` |
| `period_start` and `period_end` are January 1 and December 31 of the year the reports are of | As the title states it. `issue_date` is in the year after |
| `period_source` is `catalogue` for 1984 | Its title names no year. GPO's contents list of the bound volume has `Jan. 1-Dec. 31, 1984` |
| `volume_no` and `volume_count` are as the title has them, null where it does not say | The titles of 1988 and 1989 number the volume and do not say of how many. The [printed covers](volumes_and_coverage.md#the-eight-volumes) say 2 |
| `issue_date_basis` is `year` for the volume of 1987, and `title_date` null | GPO marks the day as not known and has January 1, 1988. Of the other seven the two dates are the same day |
| `committee_name` is null for that volume | Its record names no committee |

The rules on files, landing and pages are [those of the disbursement reports](../disbursement_scans/clean_tables.md#rules).

## How well a volume was read

**The text is for finding pages, not for taking figures from.** Most forms are filled in by hand or by typewriter, and handwriting comes out as noise or not at all. Typed ticks often come out as `x`.

| Volume † | `text_page_share` | `garbled_word_share` | `mean_confidence` |
|---|---:|---:|---:|
| 1982 | 0.998 | 0.0009 | Not landed |
| 1984 | 0.998 | 0.0009 | Not landed |
| 1985, volume 1 | 0.998 | 0.0004 | Not landed |
| 1985, volume 2 | 0.999 | 0.0004 | Not landed |
| 1987, volume 1 | 0.998 | 0.0005 | Not landed |
| 1988, volume 1 | 0.998 | 0.0007 | Not landed |
| 1989, volume 2 | 0.999 | 0.0004 | Not landed |
| 1991, volume 3 | 0.998 | 0.0033 | 0.83 |

- **`garbled_word_share` looks better than these volumes are.** It sees `HEEEEEEEEE`, which is the empty boxes of the value bands (page 586 of the volume of 1991), but not a name misread, and most of what goes wrong in handwriting is short or missing. Account numbers struck out with `xxxxxx` in the original are not counted as garbled.
- **`mean_confidence` speaks only of the words found.**
- What the two measures are: [the disbursement reports](../disbursement_scans/clean_tables.md#how-well-a-volume-was-read).

## How to query it safely

**The volumes that can hold a Member's report,** by year:

```sql
select year(period_end) as reports_of, volume_no, volume_count, citation, page_count, is_pdf_landed, pdf_url
from duckdata.data.house.printed_financial_disclosures.volumes
order by period_end, volume_no;
```

**A name in the text,** with the page to open:

```sql
select year(v.period_end) as reports_of, v.volume_no, p.page_no, v.pdf_url || '#page=' || p.page_no as page_url
from duckdata.data.house.printed_financial_disclosures.pages as p
inner join duckdata.data.house.printed_financial_disclosures.volumes as v on p.document_id = v.pdf_document_id
where p.page_text ilike '%rostenkowski%'
order by reports_of, v.volume_no, p.page_no;
```

**Pages that had no or hardly any text,** to look at by eye:

```sql
select v.package_id, count(*) as pages, count(*) filter (length(p.page_text) < 100) as nearly_empty
from duckdata.data.house.printed_financial_disclosures.pages as p
inner join duckdata.data.house.printed_financial_disclosures.volumes as v on p.document_id = v.pdf_document_id
group by v.package_id
order by v.package_id;
```

- **A search that finds nothing proves nothing.** The volume may be missing, and the name misread. Members stand in order of last name, so go by the neighbours: [finding a Member](reading_the_volumes.md#finding-a-member).
- **Do not compare years over all filers.** Of 1987 to 1989 and of 1991 only one volume is here, each another part of the alphabet.
- **Rows of a table on a page** come from `scanned_words`, as in the [disbursement reports](../disbursement_scans/clean_tables.md#how-to-query-it-safely).

## Joining

| To | On |
|---|---|
| The Clerk's [financial disclosure reports](../../../sourcing/house/FD_financial_disclosure_reports.md), filed from 2008 | Name of the Member, once read from the page. No number is printed that both have |
| [Scanned disbursement reports](../disbursement_scans/clean_tables.md) | The same tables and columns but for `report_kind` and `jacket_no`, which are there alone, and `volume_no` and `volume_count`, which are here alone |
| Other House Documents | `citation`, or `serial_set_no` |
| govinfo | `details_url`, `pdf_url`; `package_id` is the id of GPO's API too |

[What else could be joined](related_datasets.md).

## What rows per Member would take

No attempt is made here. It would need:

1. **The first page of each report found,** by the words of the form and the order of names, and every page between two of them given to the first. A rule on the words alone misses [most of some stretches](reading_the_volumes.md#finding-a-member).
2. **A list of the Members of each Congress** to match the misread names against.
3. **Ticks put in their columns.** Values are bands, given by a tick under a letter. A typed tick is an `x` in `scanned_words`, and its `left_px` tells the band; the heading above is mostly misread, so the columns have to be known from the form.
4. **Handwriting read anew** from the page images.
5. **The form of each year:** [forms and value bands](forms_and_value_bands.md).

All but the handwriting is within reach of the texts that are here.

## How it is written

```sh
just scrape --if-changed house printed_financial_disclosures   # or --from-scratch ... --resume, to go on with the files
just build house printed_financial_disclosures
```

The steps, and [what to do when a check refuses](../disbursement_scans/clean_tables.md#what-a-person-does-when-a-check-refuses), are those of the disbursement reports. Reading all eight volumes, 14,596 pages, took 33 minutes on a busy machine. With nothing new a build takes three seconds.

## Where each raw column went

As in the [disbursement reports](../disbursement_scans/clean_tables.md#where-each-raw-column-went), but that `volume_no` and `volume_count`, not `report_kind`, are read from `packages.title`.

## Deliberately left out

- **Members, assets, income, gifts and debts:** [above](#what-rows-per-member-would-take).
- **The bytes of the files and the pictures of the pages,** the spaces between words, and the rest [named there](../disbursement_scans/clean_tables.md#deliberately-left-out).
- **Any repair** of a name or a reading, and any guess whose page it is.

## Reference figures

A scan GPO adds moves them; no check holds them.

| Figure | Value |
|---|---|
| Volumes: listed, with a record, in `volumes` | 8, 8 and 8 |
| Files GPO records, raw and clean | 29,200 and 29,200: 8 PDFs, 14,596 page texts, 14,596 thumbnails |
| Their bytes, raw and clean | 5,428,657,016 of PDFs, 984,757,442 of page texts, 135,852,630 of thumbnails; the same |
| Pages by GPO's record, and page texts | 14,596 and 14,596, and the same for each volume |
| Values of the 8 catalogue records, raw and clean | 1,362 and 1,362: 513 attributes and 849 texts |
| Date, title and link in GPO's list and in its records | The same for all 8, but that a listed title has the volume of the Serial Set after it |
| Size listed against bytes | 1.00 for each |
| Words in the page texts landed, raw and clean † | 442,953 and 442,953 |
| Blocks, lines and other boxes of them, raw and clean † | 161,174 and 161,174 |
| Pages of the eight PDFs, and of them with text | 14,596 and 14,573 |
