# Gift Rule / Outside Paid Travel filings

Found through the Senate's [Gift Rule / Travel page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) (needs the [US proxy](../../../infra/README.md)), under "Download the Database".

Raw lake tables: `filings`, the index, and `documents`, the PDFs, in `duckdata.raw.senate.gift_travel`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V54__raw_senate_gift_travel.sql`). What the data means, the clean tables and every column: [knowledge base](../../knowledge-base/senate/gift_travel/README.md).

**Modes:** `--from-scratch` and `--if-changed`, both with `--resume`: `just scrape --if-changed senate gift_travel [DOCUMENT_ID...]` ([what each does here](#landing)).

One record is one filing by a Senator or a Senate employee, for a trip that a private source paid for under [Senate Rule 35](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf). It is due within 30 days of the trip. [2 U.S.C. 4727](https://uscode.house.gov/us/usc/t2/s4727/) has the Secretary of the Senate publish them, and keep each online for no more than four years after receipt. The index says who travelled, for which office and when. Sponsor, destination, purpose and cost are in the PDFs only, which are scans. The House's counterpart is [Gift Travel Filings](../house/GTF_gift_travel_filings.md).

Measured 2026-12-31.

| Received in | Filings | PDFs, GB | Pages |
|---|---:|---:|---:|
| 2023, from 2023-01-02 | 578 | 30.7 | 10,555 |
| 2024 | 479 | 25.4 | 10,082 |
| 2025 | 324 | 10.3 | 7,882 |
| 2026, to 2026-12-23 | 611 | 24.4 | 15,181 |
| All | 1,992 | 90.8 | 43,700 |

1,885 are `Employee Reimbursed Travel` and 107 `Member Reimbursed Travel`; the index has no other kind.

## Links

| Link | Why |
|---|---|
| [Gift Rule / Travel page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) | Landing page: the search, the ZIP, its date, contacts |
| [Office of Public Records](https://www.senate.gov/legislative/opr.htm) | The publisher, and what else it receives |
| [Travel forms](https://www.ethics.senate.gov/forms/travel-forms/) | The blank forms the PDFs are made of |
| [Regulations of February 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf) | What must be filed, when, with what attached |
| [Former travel page](https://www.senate.gov/legislative/Public_Disclosure/Rule_35_Travel.htm) | Still up. Its search and ZIP are on `soprweb.senate.gov`, a host that is gone |

`www.senate.gov` and `www.ethics.senate.gov` need the US proxy. More documents: [references](../../knowledge-base/senate/gift_travel/README.md#references).

## Access

| What | Address | Result |
|---|---|---|
| Index | [giftruledata.zip](https://giftrule-disclosure.senate.gov/media/giftruledownloads/giftruledata.zip) | 200, 95 KB: a ZIP of one file, `giftrule.xml` (822 KB). `Last-Modified` and `ETag` |
| PDF | `https://giftrule-disclosure.senate.gov/media/{year}/{token}.pdf`, from the index | 200 for all 1,992, by `HEAD`, each with its length and `Last-Modified` |
| [Search page](https://giftrule-disclosure.senate.gov/) | The host's root | 403 from its firewall, directly and through the proxy. Not used |
| [Landing page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) | `www.senate.gov` | 403 directly, 200 through the proxy. Links the search and the ZIP and states the ZIP's date, nothing else. A comment in its HTML has the ZIP's version and time. Not read by the scraper |

The host of the ZIP and the PDFs answers without the proxy.

- **Nothing older:** no other file, year or report type is linked from the landing page or the [Office of Public Records' page](https://www.senate.gov/legislative/opr.htm). What was received before 2023 is gone from the site. What the search page shows beyond the ZIP, if anything, is unverified.
- **Large files:** the mean PDF is 45.6 MB and the median 37.1. 1,338 pass 25 MiB, 112 pass 100 MB, and one of 24 pages has 1,224 MB (`2026/IQ39ktA6cE2tH7OMaJNbQg`), its pages scanned at 1,200 dots per inch where the others looked at have 400.
- **Pace:** one request a second and two downloads at a time. No limit was met. Seven PDFs of 294 MB came in under 20 seconds.

### Policy

The host has no `robots.txt` (404), nor has `www.senate.gov`. The [senate.gov privacy policy](https://www.senate.gov/general/privacy.htm): "Information presented on this site is considered public information and may be distributed or copied unless otherwise specified", with credit requested.

### Keys and accounts

None needed.

### Not collected

| What | Why |
|---|---|
| Search page of the database | Refuses scripts ([Access](#access)) |
| Filings received before 2023 | No longer on the site, and nothing like them among the [collections of GPO's govinfo](https://www.govinfo.gov/browse/a-z). The [Office of Public Records](https://www.senate.gov/legislative/opr.htm) "maintains for public inspection" what it receives: 144 Hart Senate Office Building, `OPRGeneral@sec.senate.gov`, (202) 224-0322. Whether it keeps these longer than the site is unverified. The National Archives' [web harvests](https://webharvest.gov/) of past Congresses may hold some (unverified); their [robots.txt](https://webharvest.gov/robots.txt) closes the archived pages to scripts |
| What bears the 1,162 [page numbers of no listed filing](../../knowledge-base/senate/gift_travel/coverage_and_quality.md#the-page-stamps-count-what-is-missing) | Not in the index, so there is no address to ask for. The same office is the one to ask |
| Text of the PDFs | They are scans. Reading them takes OCR, which has not been run |
| Blank forms, regulations | Linked from the knowledge base; they change seldom |
| Reimbursed travel in financial disclosures | Another system, [eFD](../house/FD_financial_disclosure_reports.md) |

## Format

UTF-8 with a byte order mark. Everything is an attribute, and there is no text between the elements:

```xml
<GiftRule>
  <dbo.filer LastName="ABBOTT" FirstName="STEVEN">
    <dbo.Office OfficeName="COLLINS, SUSAN">
      <dbo.Document ReportingYear="2023" BeginTravelDate="04/27/2023" EndTravelDate="04/29/2023" DateReceived="05/16/2023" TransactionDate="05/16/2023" Pages="21">
        <dbo.Reports ReportTitle="Employee Reimbursed Travel" DocURL="https://giftrule-disclosure.senate.gov/media/2023/Gu8ctTadEEawDvmk4PqQUQ.pdf" />
```

- **No id but the address.** The token of a PDF, 17 to 22 characters, is the only key of a filing. Neither filers nor offices have one.
- **A filer is a name:** no name has two `dbo.filer` elements, so two people of one name would be one filer. 49 filers have more than one office. One has two `dbo.Office` elements for the same one, which `filings` does not show.
- **Every value is always there,** and dates are always `MM/DD/YYYY`.
- **Amendments are not marked.** They are filings of their own, with a cover sheet as first page ([one](https://giftrule-disclosure.senate.gov/media/2023/c47K9ikWrUeuqPlRpr8Dnw.pdf)). The clean table knows the 172 that open with it, and the 99 trips with more than one filing ([more](../../knowledge-base/senate/gift_travel/coverage_and_quality.md#amendments)).
- **`ReportingYear`** is the year of `TransactionDate`, and the year in the PDF's address. Two filings of 2024 were received in 2023.
- **`TransactionDate`** is the day of receipt for 1,283 filings and up to 392 days later for the others. The PDF is put up on that day: its `Last-Modified` is of that date or, by UTC, the next for 1,991 of them, and three weeks later for one (`2023/KgTaIVKRp06skdkXdFxaew`).
- **The PDFs have no text.** All are page images, so reading them takes OCR, of handwriting too; one (`2023/KgTaIVKRp06skdkXdFxaew`) has text on 2 of its 24 pages. Each has as many pages as the index says.

## Raw tables

- **`filings`:** a row per PDF, with the attributes of the four elements around it in snake case, dates as `date` and `pages` and `reporting_year` as `integer`. `document_id` is `{year}/{token}` out of `doc_url`.
- **`documents`:** the PDFs as served, a row per part of at most 4 MiB ([shape](../../dev/extraction-patterns.md#documents)).
- **Another shape is refused:** a ZIP of other files, an element or attribute not above or one missing, a value that is no such date or number, a PDF on another host, an address listed twice, or no filing at all. Nothing lands then.

```sql
select f.last_name, f.first_name, f.office_name, f.begin_travel_date, d.bytes, d.sha256
from duckdata.raw.senate.gift_travel.filings as f
join duckdata.raw.senate.gift_travel.documents as d on d.document_id = f.document_id and d.part_no = 1
    and d.dd_sourced_at = (
        select max(v.dd_sourced_at) from duckdata.raw.senate.gift_travel.documents as v where v.document_id = d.document_id
    )
where f.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.gift_travel.filings)
order by f.date_received;
```

### Landing

- **The index first, whole,** in one transaction. A landing is the Senate's index as it was at one time: a filing that an earlier landing lists and a later one does not has been dropped by the Senate, so the landings together are the only history there is.
- **Then the PDFs,** oldest receipt first, as those are the next to go. Each lands once, and stays when its filing is dropped.
- **`--if-changed`** downloads the index and compares its rows with those last landed. It lands if they differ, or if a PDF that the lake lacks is there to read. It then reads the PDFs not held. Of those held it asks for the date where the filing has changed or has a `TransactionDate` after the file held, and reads again those with another date.
- **`--from-scratch`** lands the index in any case. It also asks for the date of every PDF held, a request each, and reads again those with another date: about 35 minutes for all.
- **`--resume`** goes on with the index, the dates and the PDFs that the run has in its cache. To replay a run's cache into another lake, resume it in the mode it was run in: an `--if-changed` run that had nothing to land then lands nothing.
- **Ids limit a run to those PDFs.** The index lands whole all the same.
- **The index may be rebuilt while a long run reads its PDFs,** though it was not during the first. The run stays with the one it began with. It asks for the date of the index again at the end, and warns if there is a later one: `--if-changed` lands that.
- **A PDF that is not there (404) is logged** and ends no run. If the lake holds it, it stays. If not, its row in `filings` has no document, and each later run asks for it again without landing the index for it.

The source states no totals to check against. The [page numbers stamped on the PDFs](../../knowledge-base/senate/gift_travel/coverage_and_quality.md#the-page-stamps-count-what-is-missing) run on from filing to filing, and 97.5% of them are in the filings listed.

The first landing, of 2026-12-31, took about 80 minutes: 1,992 filings and all their PDFs, 90.8 GB in 22,625 parts.

### Lineage columns

| Column | `filings` | `documents` |
|---|---|---|
| `dd_effective_date` | `date_received`: [Rule 35](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf), paragraph 2(g), makes filings public "as soon as possible after they are received" | The same |
| `dd_as_at_date` | `Last-Modified` of the ZIP | `Last-Modified` of the PDF |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Not stated, and not every night. The ZIP is stamped 2026-12-31 00:01:06 GMT, 19:01 on Wednesday 30 December in Washington, and was still the same 25 hours later. Perhaps it is made on working days, or when something changes (unverified). The landing page shows the date, and the comment in its HTML the version: `giftrule_download.xml Version: 1.1558 was generated at: Wednesday, December 30, 2026: 7:01 PM EST` |
| Lag | Half of the filings are received within 26 days of the end of the trip, 576 more than 30 days after it. On the site mostly the same day or the next |
| Revised in place | Not seen to happen, but one PDF was put up three weeks after its `TransactionDate`. `--from-scratch` finds such a change, `--if-changed` does not |
| Removed | Yes, four years after receipt at the latest. The oldest filing was received on 2023-01-02, which fits removal by the day and by the year alike |
| Change detection | The rows of the index; `TransactionDate` and `Last-Modified` for a PDF |
| Vintages | None at the source. The lake keeps every index landed |
