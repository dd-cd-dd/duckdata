# Senate gift rule travel: how the clean tables are derived

Why `duckdata.data.senate.gift_travel` has its shape, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](gift_travel_clean_data_dictionary.md). The DDL and comments are [V55](../../../../incubator/V55__data_senate_gift_travel.sql) and [V56](../../../../incubator/V56__data_senate_gift_travel_trip_documents.sql), the build is [`gift_travel.py`](../../../../packages/dd_clean/src/dd_clean/senate/gift_travel.py), the raw tables are in the [sourcing file](../../../sourcing/senate/GRT_gift_rule_travel_filings.md#raw-tables). Counts are of the index of 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | What it answers |
|---|---|
| `filings` | Who travelled, for which Senator, when, and when it was disclosed |
| `documents` | Whether the lake has the PDF, how large it is and whether it has text |
| `pages` | What a page says. All but 2 of the 43,700 pages are scans without text, so they are empty: there is no OCR |
| `trip_documents` | Whether the forms in the PDF could be read for sponsor, destination, purpose and cost. None could: [what can be read](coverage_and_quality.md#what-can-be-read-without-ocr) |

| Rule of `filings` | Why |
|---|---|
| A row for every filing that any landing of the index lists | The Senate drops a filing four years after receipt. A table of the current index would forget it, though the lake has its PDF |
| The row says what the last landing that lists the filing says | The Senate can correct a row. `index_version_count` is above 1 where it has, `in_index` false where it has dropped the filing |
| `filer_role` is read from `report_title` | The title is the only sign of a Member. On all 107 of their filings the office is their own |
| `senator_bioguide_id` stands beside `office_name` | Names are no key: `BUTLER, LAPHONZA` and `BUTLER., LAPHONZA` are one Senator. The build has the ID of each office, from the Senate's lists of [Senators](https://www.senate.gov/general/contact_information/senators_cfm.xml) and [former Senators](https://www.senate.gov/senators/Biographical/former_senators_alphabetical.htm), and Lindsey Graham's from GPO's [Congressional Directory](https://www.govinfo.gov/app/collection/cdir) |
| `trip_id` puts the filings of a trip together, `trip_filing_no` and `trip_filing_count` number them | The index has no word for a trip. Same filer and office, and dates that begin on one day or share more than a day, is the nearest it comes: 99 trips have several filings. On a shared day alone two trips meet, and [stay two](names_and_joins.md#trips-and-groups) |
| `opens_with_amendment_cover` is kept in code | The index does not mark amendments and the PDFs have no text, so the first page of every PDF of the landing of 2026-12-31 was looked at as a small image, where the cover sheet stands out by its layout: [the 172](../../../../packages/dd_clean/src/dd_clean/senate/_gift_travel_first_pages.py). Null for a PDF landed since, also for a new version of an old one, until someone looks at those and moves the date in that file |
| Of filings received on one day, cover sheets come last | An amendment follows what it amends. Else the order is that of `transaction_date`, then of `document_id`, which means nothing |
| Names, titles and dates are as sent | A correction would be a guess, for the PDF is a scan |

`trip_documents` has a row for every PDF in `documents`. Its `parse_status`:

| `parse_status` | Meaning | PDFs |
|---|---|---:|
| `unparsed_scan` | No form of the PDF has text, so the forms are images. `text_page_nos` has the pages of other papers that do | 1,992 |
| `unparsed_form` | The text of a page has the title of a form, in `form_page_nos`. Nothing reads it yet; the build logs a warning | 0 |
| `unparsed_text` | Page 1, which is a form, has text, but no page the title of one. The build warns likewise | 0 |
| `unparsed_file` | The file cannot be read as a PDF: `documents.text_status` is `unreadable` or `not_pdf` | 0 |

- **There is no table of trip details,** with sponsors or sums, since it would have no rows. None of the statuses says that a trip cost nothing or had no sponsor.
- **A form is known by its title,** as the Ethics Committee's blanks have it in their text: RE-1, RE-2, RE-3, the cover sheet, the sponsor's certification and a joint sponsor's signature page. The rule finds each of them on the present blanks, and has the titles of the forms of 2011 as seen on images. Guidance that quotes a title would match too. A title that a scanner's text has garbled does not match: `unparsed_text` catches it on page 1, `text_page_nos` elsewhere.

## Querying

- **Count trips with `trip_filing_no = 1`,** filings without it. 86 of the 1,889 trips are known by an amendment alone.
- **Leave amendments out** with `opens_with_amendment_cover is distinct from true`, which keeps the PDFs nobody has looked at. 17 more filings amend without a cover sheet: they have `trip_filing_no` above 1.
- **Group by `senator_bioguide_id`,** not by `office_name`.
- **That Senator signed as supervisor.** Staff of a committee are under one too, and the index does not tell them from the Senator's own ([the office](names_and_joins.md#the-office-is-a-senator)).
- **A later filing need not replace an earlier one.** Many are a cover sheet with the one page that was wrong, others the whole form again, and two of 8 May 2023 are the same papers stamped twice ([first](https://giftrule-disclosure.senate.gov/media/2023/sa9yNvU4UqtcJ89vc2GQ.pdf), [second](https://giftrule-disclosure.senate.gov/media/2023/YQsVOhihf0eeSSUSQ1HdQ.pdf)). Read both.
- **Some amendments stand alone,** 81 with `trip_filing_count` 1: the first filing came before 2023, or the Senate typed dates that do not overlap.
- **`trip_id` can change** when an earlier filing of the trip comes to light: use it within one build.
- **A filer is a name** ([the traveller](names_and_joins.md#the-traveller)).
- **Use a left join to `documents`.** A PDF can be missing at the Senate or not landed yet: `pdf_held` says so.
- **The bytes are in raw** ([how to put them together](../../../dev/extraction-patterns.md#documents)).

Whose offices took the most trips?

```sql
select senator_bioguide_id, any_value(office_name) as office, count(*) as trips
from duckdata.data.senate.gift_travel.filings
where trip_filing_no = 1 and senator_bioguide_id is not null
group by senator_bioguide_id
order by trips desc
limit 5;
```

On 2026-12-31: Bill Cassidy 82, Martin Heinrich 57, Mike Lee 54, Ted Cruz 53, Chris Coons 49.

Which filings of Senators are there, with the size of the PDF?

```sql
select f.filer_last_name, f.begin_travel_date, f.end_travel_date, f.date_received, d.page_count, d.bytes, f.pdf_url
from duckdata.data.senate.gift_travel.filings as f
left join duckdata.data.senate.gift_travel.documents as d on f.document_id = d.document_id
where f.filer_role = 'member'
order by f.date_received desc;
```

## How it is written

```sh
just scrape --if-changed senate gift_travel
just build senate gift_travel
```

A build first reads the PDFs that landed since the last one, a transaction per GiB of them, then builds `trip_documents` and `filings` whole. It can run while a crawl does: `pdf_held` is false for what has not landed. Killed, it goes on where it stopped. With two processes all 91 GB took 29 minutes on 2027-01-01, once; a build with no new PDF takes seconds.

`filings` reads every landing of the index at one snapshot of the lake, where other builds read the current landing alone.

## What a person does when a check refuses

The command logs the check with the first rows that fail it and exits 1. `filings` keeps its rows. PDFs read before it stay read.

| Check | Refuses | What to do |
|---|---|---|
| `offices_known` | An office that is neither a Senator's in `SENATORS` nor in `OTHER_OFFICES` | Expect this when a Senator takes office, or the Senate spells one in a new way. Add the name as sent, with the [Bioguide ID](https://www.senate.gov/general/contact_information/senators_cfm.xml), to `gift_travel.py` |
| `titles_known` | A `report_title` that is not one of the two | Look at a PDF to see who files it, and add it to `ROLES` |
| `members_in_their_own_office` | A Member's filing under the office of someone else | Look at the PDF. If the Senate does this now, `filer_role = 'member'` no longer means the Senator of `senator_bioguide_id` |
| `documents_listed` | A PDF without a filing | Raw lands the index first, so a landing of the index is missing: compare `raw.senate.gift_travel.documents` with `filings` |
| `unique_key` | A filing twice in one landing | Look at the landing in raw |
| `parts_whole` | A PDF with a part missing or twice in raw | Look at its rows in `raw.senate.gift_travel.documents` |
| `holds nothing: just scrape ...` | Raw without any index | Run the command it gives |

## Deliberately left out

- **What the index said earlier of a filing,** where `index_version_count` is above 1. None has yet. Raw has it: query `raw.senate.gift_travel.filings` by `document_id`.
- **Earlier versions of a PDF,** and all bytes. Raw has them.
- **When each index was landed.** A row has the last that lists it.
- **What is in the PDFs:** sponsor, destination, purpose, cost, committee. They are scans.
- **An ID of the filer.** The Senate gives none.
- **Party and state.** They are the Senator's, and party changes: join on `senator_bioguide_id`.

## Reference figures

Of the index of 2026-12-31. No check holds them.

| Figure | Value |
|---|---|
| Filings, and distinct `document_id` in all landings of raw | 1,992 |
| `filer_role`: `employee`, `member` | 1,885, 107 |
| Trips (`trip_filing_no = 1`) | 1,889 |
| Trips with 2 and 3 filings | 95, 4 |
| `opens_with_amendment_cover`: true, false, null | 172, 1,820, 0 |
| Filer names, `office_name`, `senator_bioguide_id` | 1,076, 119, 117 |
| Sum of `page_count` in `filings` | 43,700 |
| The same by year of `date_received`, 2023 to 2026 | 10,555, 10,082, 7,882, 15,181 |
| Filings whose `page_count` differs from that in `documents` | 0 |
| `documents`, and sum of `bytes` | 1,992, 90,792,965,952 |
| `trip_documents`, all `unparsed_scan` | 1,992 |
| `text_status`: `none`, `partial` | 1,991, 1 |
| `pages`, and those with text | 43,700, 2, both of `2023/KgTaIVKRp06skdkXdFxaew` |
