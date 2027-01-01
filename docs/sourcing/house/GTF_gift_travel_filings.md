# Gift Travel Filings

Found on the Clerk of the House's [Gift Travel Filings](https://disclosures-clerk.house.gov/GiftTravelFilings) page, one of those in its [public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure).

Raw lake tables: three in `duckdata.raw.house.gift_travel`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V50__raw_house_gift_travel.sql`). `just build house gift_travel` turns them into the tables of `duckdata.data.house.gift_travel` (`incubator/V51__data_house_gift_travel.sql`): [how they are derived](../../knowledge-base/house/gift_travel/clean_tables.md), [every column](../../knowledge-base/house/gift_travel/gift_travel_clean_data_dictionary.md).

**Modes:** `--if-changed` and `--from-scratch`, each resumable with `--resume`; a subset is filing years or `DocID`s, whose PDFs to land: `just scrape --if-changed house gift_travel [2020 500022692]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). The list is always read whole.

One record is one post-travel disclosure by a House Member, officer or employee, for a trip that a private sponsor paid for and the Committee on Ethics approved. What the records mean is in the [knowledge base](../../knowledge-base/house/gift_travel/README.md).

| Table | What | From | Rows |
|---|---|---|---:|
| `yearly_index` | The index: filer, Member, seat, places, dates, sponsor | Nine yearly ZIPs | 10,173 |
| `search_results` | The filings now online, each with the address of its PDF | The search, asked for everything | 10,004 |
| `documents` | The PDFs: costs, purpose, relatives, agenda | One request each | 10,004 PDFs listed, about 39 GB |

Measured 2026-12-31, unless dated otherwise.

## Coverage

- **Filing years 2020 to 2026** in effect. The 2018 and 2019 files hold a remnant of 95 filings, all of which are in a later file too.
- **Six years, then gone.** The Clerk [keeps filings online for six years](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewReport), so those of 2020 are now leaving. The scraper takes the oldest PDFs first. What has landed stays in the lake.
- **PDFs before 2020** answer 404: nine `DocID`s of 2012 to 2019 tried (2026-12-20).

Which trips are filed at all, and which go elsewhere: [coverage](../../knowledge-base/house/gift_travel/coverage_and_comparability.md).

## Links

| Link | Why |
|---|---|
| [Gift Travel Filings](https://disclosures-clerk.house.gov/GiftTravelFilings) | Landing page: overview, yearly downloads, search |
| [Overview panel](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewReport) | Fragment the landing page loads. Lists the ZIPs, 2018 to 2026 |
| [Search panel](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewSearch) | The form behind the search |
| [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) | Why the Clerk posts them, how soon, for how long |
| [House Rule XXV](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm) | Clause 5: what is disclosed |
| [Member list](https://clerk.house.gov/xml/lists/MemberData.xml), [guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) | Current Members with Bioguide ID and `statedistrict`, for a join. Not collected |
| [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) | A separate Clerk dataset: official foreign travel paid with public funds. Not collected |
| [Howard Center project](https://www.ire.org/2025/09/30/student-built-database-shows-lawmakers-skirting-travel-rules/), [its explorer](https://cnsmaryland.org/interactives/fall-2024/congressional_travel_explorer/trip/500017485.html) | 17,000 trips of 2012 to 2023, read from the PDFs by OCR. No bulk download found |
| [LegiStorm trips](https://www.legistorm.com/trip/about/section/about.html) | Commercial trip database; coverage unverified |
| [Archived 2012 index](http://web.archive.org/web/20200804193508id_/https://disclosures-clerk.house.gov/public_disc/gift-pdfs/2012Travel.ZIP) | The Internet Archive holds index ZIPs of removed years, 2007 to 2019: a crosscheck, not a source |

The Ethics Committee's rules, forms and reports are listed in the [knowledge base](../../knowledge-base/house/gift_travel/README.md#references).

The Senate's counterpart, a dataset of its own:

| Link | Why |
|---|---|
| [Senate travel page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) | Due 30 days after the trip, kept online up to four years. Needs the [US proxy](../../../infra/README.md) |
| [Senate ZIP](https://giftrule-disclosure.senate.gov/media/giftruledownloads/giftruledata.zip) | Answers directly: one XML of 1,992 filings, with date received and PDF address, without sponsor or destination |

## Access

| Channel | Result | Notes |
|---|---|---|
| Yearly ZIP, [`/public_disc/gift-pdfs/{year}Travel.zip`](https://disclosures-clerk.house.gov/public_disc/gift-pdfs/2026Travel.zip) | 200 for 2018 to 2026, 1 to 120 KB each; 404 for other years tried | The index only, despite the folder's name. The scraper takes the years the overview panel links |
| `POST /GiftTravelFilings/ViewSearchResult` | 200, HTML table | With no criteria it returns everything: 7.1 MB, one page, 34 to 38 s. A GET is a 405, a POST without a length a 411 |
| PDF, [`/gtimages/{ST or MT}/{year}/{DocID}.pdf`](https://disclosures-clerk.house.gov/gtimages/ST/2026/600009403.pdf) | 200 for what the search lists; 404 for the 34 filings only the index has, in either folder | Only the search says which folder, `ST` or `MT` |

- **No other route found:** no JSON, no export, no bulk file of the PDFs.
- **Pace:** 2.5 seconds between the starts of two requests, for all threads together. No limit is stated and none was met at one a second; the slower pace leaves room for the other datasets of the same host.
- **Time:** the index takes 21 requests, all PDFs about 7 hours.
- **Search fields,** all optional and not used: `MemberLastName`, `StaffLastName`, `TravelDateFrom`, `TravelDateTo` (`mm/dd/yyyy`), `Sponsor`, `Destination`. The dates test the departure only, so a search by date misses late filings and amendments.

### Policy

[Clerk website policy](https://clerk.house.gov/PrivacyPolicy): may be copied and distributed; use the citation information given on the page.

### Keys and accounts

None needed. The search form issues an anti-forgery token, but a POST without it works.

### Not collected

- **The TXT of each ZIP,** which says what the XML says. The scraper compares the two and refuses a ZIP where they differ.
- **34 PDFs that do not exist:** those of 31 blank index rows and of `500026847`, `500028741` and `600009879` ([what they are](../../knowledge-base/house/gift_travel/coverage_and_comparability.md#withdrawn-filings)).
- **Files attached inside a PDF:** they are in its bytes, not in tables of their own ([portfolios](../../knowledge-base/house/gift_travel/what_a_filing_contains.md#reading-the-pdfs)).
- **Filings on paper.** The [Legislative Resource Center](https://clerk.house.gov/about/viewLRCDetails), B81 Cannon House Office Building, (202) 226-5200, shows filings on weekdays. Whether it keeps any older than six years is unverified.

## Format

Each ZIP holds `{year}Travel.xml` and `{year}Travel.txt` (tab, header, CRLF, UTF-8). No data dictionary is published.

- **Byte order mark:** on the TXT from 2020 on, on the XML of 2018 and 2019.
- **Line feeds inside a cell:** `TravelSponsor` holds them unquoted, 806 in the 2022 file. Only CR LF ends a row of the TXT.
- **Rows per filing:** the 2018 and 2019 files have a row per destination, so `DocID` repeats. From 2020 there is one row per `DocID`, its destinations joined by commas, sorted.
- **Dates** are `M/D/YYYY` without zero padding in the files, `MM/DD/YYYY - MM/DD/YYYY` in the search.
- **The search result's order** changes from one request to the next. Raw is sorted by `doc_id`.
- **Relative links:** the search gives a PDF's path from the site's root, not from `/GiftTravelFilings/`.
- **PDF sizes:** the mean is 3.8 MB for 2020, 4.6 MB for 2021 and 4.1 MB for 2022. The largest seen, `600010195`, has 73,366,820 bytes for 19 pages.

## Raw tables

Text is as sent, untrimmed, and `''` where it is empty; no column is null. [Every column](../../knowledge-base/house/gift_travel/gift_travel_data_dictionary.md).

- **`yearly_index`:** the elements of the XML in snake case. `filename` is the ZIP, `row_no` the place in it.
- **`search_results`:** a row per filing. `(Amendment)` beside a name becomes `is_amendment`; destinations are a list.
- **`documents`:** a PDF in parts of at most 4 MiB. Join the `content` of a `document_id` by `part_no`.
- **An unknown shape is refused:** other fields in a ZIP, other markup in the search result, or one cut short.

The filings online now, with their seat from the index and whether the lake has the PDF:

```sql
with listed as (
    from duckdata.raw.house.gift_travel.search_results
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.gift_travel.search_results)
), indexed as (
    from duckdata.raw.house.gift_travel.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
select l.doc_id, l.filer_name, l.member_name, i.state, i.district, l.travel_dates, l.destinations, l.sponsor,
    l.doc_id in (select document_id from duckdata.raw.house.gift_travel.documents) as has_pdf
from listed as l
left join indexed as i on l.doc_id = i.doc_id and i.filename >= '2020Travel.zip'
order by l.doc_id desc
limit 10;
```

### Landing

- **One snapshot:** the files are made at night, the search is live. After the search the scraper asks again for the list of years and for each file if modified since. If one moved, it takes that file and the search anew, at most three times.
- **The index and the search land together,** in one transaction. The PDFs follow in batches.
- **Units:** in `yearly_index` a `filename`, in `search_results` the whole result, in `documents` a `document_id`. The [current](../../dev/ARCHITECTURE.md#landings) landing is the one with the greatest `dd_sourced_at`.
- **`--if-changed`** leaves out a file, or the search, whose rows equal the current landing's, and a PDF the lake holds. So most nights land a few rows' files and the new PDFs. It cannot see a PDF replaced at the same address.
- **`--from-scratch`** lands the index and the search whatever they say, and asks each PDF held for its `Last-Modified`. It downloads one whose date moved and lands it if its `sha256` changed. A request per PDF makes this as long as the first crawl.
- **`--resume`** goes on with a stopped run under its `dd_sourced_at`, and only with the arguments it began with.
- **Checks:** no count is published, so the two lists are checked against each other by year. More than 20 filings of one year in only one of them refuses the landing, blank rows aside. The oldest year may lack more in the search, and the newest more in the files, as the Clerk removes and adds.
- **A PDF that answers 404** is logged and left out; the next run asks again.
- **Joining the three:** use `doc_id`, never `dd_sourced_at`. A run whose lists were unchanged lands PDFs only.
- **What is online now** is `search_results`. `yearly_index` is not the measure: a file the Clerk stops offering stays current.

### Lineage columns

| Column | `yearly_index` | `search_results` | `documents` |
|---|---|---|---|
| `dd_effective_date` | The day the filing was due: return date plus 15 days, by [Rule XXV](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm). Not moved for weekends and holidays. A blank row has no return date and takes the file's as-at date | The same day | The same day |
| `dd_as_at_date` | `Last-Modified` of the ZIP | `Date` of the response, so after the run's start | `Last-Modified` of the PDF |
| `dd_sourced_at` | The run's start, whole UTC seconds, kept by `--resume` | The same | The same |

- **A nominal day:** it says when a filing was due, not when it came. On five rows of 2026-12-31 it was still ahead: trips that ended on 17 and 24 December.
- **A wrong return date gives a wrong day.** The date is taken as typed ([wrong dates](../../knowledge-base/house/gift_travel/coverage_and_comparability.md#dates-that-cannot-be-right)).
- **The PDF's `Last-Modified`** is the nearest thing to a date of filing that the source sends ([what else there is](../../knowledge-base/house/gift_travel/coverage_and_comparability.md#how-late-filings-are)). In 2020 to 2022 every one is a weekday of the filing year.
- **The ZIPs are restamped every night,** changed or not. Their date says nothing of a row.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Nightly (inferred): the 2020 to 2026 ZIPs were stamped 08:19 GMT on both 2026-12-20 and 2026-12-31. Those of 2018 and 2019 have not changed since 2026-07-21 |
| Publication lag | Median 17 days from the return date to the PDF's `Last-Modified` in 2020, 15 in 2021, 14 in 2022 (2,724 PDFs) |
| Amendments | A filing of its own, marked `Amendment`. No field names the filing it amends |
| Revised in place | Yes, in the index. Of 258 filings in both an August 2020 copy and the 2020 file of 2026-12-20, 202 had a changed `District` (often `3` to `03`) and 134 a changed `MemberName`. Whether PDFs are replaced is unverified |
| Removed | Yes, after six years. The 2019 file had 2,054 `DocID`s in August 2020 and has 90 now. The oldest PDF online is stamped 2020-01-06, so removal looks yearly (inferred) |
| Vintages | None at the source. The lake keeps every landing |
| Change detection | `--if-changed` compares the rows of the lists, and takes PDFs it lacks. The site answers `If-Modified-Since` with 304 for ZIPs and PDFs, and ignores `If-None-Match` |
| `dd_effective_date` | The return date plus 15 days ([Lineage columns](#lineage-columns)) |
