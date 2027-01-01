# Financial Disclosure Reports

Found through the House Clerk's [financial disclosure page](https://disclosures-clerk.house.gov/FinancialDisclosure): a [search](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) and [yearly downloads](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewReport).

Raw lake tables: six in `duckdata.raw.house.financial_disclosures`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V42__raw_house_financial_disclosures.sql`). `just build house financial_disclosures` turns them into `duckdata.data.house.financial_disclosures` (`incubator/V43__data_house_financial_disclosures.sql`; trades in V44, schedules and letters in V45): [how they are derived](../../knowledge-base/house/financial_disclosures/clean_tables.md), [every column](../../knowledge-base/house/financial_disclosures/financial_disclosures_clean_data_dictionary.md). What the filings mean: [knowledge base](../../knowledge-base/house/financial_disclosures/README.md).

**Modes:** `--from-scratch` and `--if-changed`, for all PDFs or those of a folder, a folder's year or one filing: `just scrape --if-changed house financial_disclosures [ptr-pdfs | financial-pdfs/2020 | ptr-pdfs/2024/20024612]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). `--resume` goes on with a run that stopped.

One record is one filing with the Clerk: an annual, new-filer, candidate, termination, amendment, extension or periodic transaction report (PTR), or a notice. The law is [title I of the Ethics in Government Act](https://www.law.cornell.edu/uscode/text/5/13103) of 1978; the [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm) added PTRs from July 2012. The Senate has a system of its own, researched [below](#senate-efd-not-collected) and not collected.

| Table | What | Source | Rows, 2026-12-31 |
|---|---|---|---:|
| `yearly_index` | The Clerk's index of filings, a file a year | 19 ZIPs | 42,343 |
| `member_search` | All filings the search for Members gives | One request | 24,544 |
| `candidate_search` | The same for candidates | One request | 18,232 |
| `asset_type_codes` | The codes e-filed PDFs print after an asset | One page | 48 |
| `documents` | The PDF of each filing, in parts of at most 4 MiB | One request each | 43,314 PDFs named |
| `documents_missing` | The PDFs named but not there | The same | Grows with the crawl |

## Coverage and limitations

- **Members, former Members and candidates.** A [2013 law](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) dropped web posting of staff reports; those are seen on a written application ([Keys and accounts](#keys-and-accounts)).
- **Filed 2008 to 2026,** PTRs from 2012.
- **No list is whole.** The index lacks 990 PDFs that a search names, 978 of them PTRs of 2012 and 2013; the searches lack 557 of the index. So all three are read ([how they differ](../../knowledge-base/house/financial_disclosures/coverage_and_gaps.md#three-lists-that-disagree)).
- **The contents are in the PDFs only,** a third of them scans without text ([how to read them](../../knowledge-base/house/financial_disclosures/reading_the_pdfs.md)). Amounts are [bands](../../knowledge-base/house/financial_disclosures/schedules_and_value_bands.md#value-bands).
- **PTRs leave trades out:** funds, ETFs, real property and more ([list](../../knowledge-base/house/financial_disclosures/periodic_transaction_reports.md#what-is-reported)). Candidates file none.
- **Records may go.** By [law](https://www.law.cornell.edu/uscode/text/5/13107) reports are destroyed 6 years after a Member leaves, 6 years after receipt for others, 1 year after a losing candidacy. The Clerk still lists and serves filings of 2008.
- **No identifier of a person,** only name, state and district ([joins](../../knowledge-base/house/financial_disclosures/identifiers_and_joins.md#people)).

## Links

| Link | Why |
|---|---|
| [Overview and downloads](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewReport) | Links one index ZIP per year, 2008 to 2026 |
| [Search](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) | Members by filing year, candidates by election year; every result links a PDF |
| [Asset codes](https://fd.house.gov/reference/asset-type-codes.aspx) | Key to the codes in brackets after assets in e-filed PDFs |
| [Guide, CY 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf), [forms](https://ethics.house.gov/financial-disclosure-forms-and-filing/), [past forms and guides](https://ethics.house.gov/past-financial-disclosures/) | What a filing must hold. All are in the [references](../../knowledge-base/house/financial_disclosures/README.md#references) of the knowledge base |
| [E-filing manual](https://fd.house.gov/Help/Financial%20Disclosure-toc.htm) | One topic per schedule; explains the fields of e-filed PDFs. No login |
| [Members, XML](https://clerk.house.gov/xml/lists/MemberData.xml) | Current Members with `bioguideID` and a `statedistrict` in the form of `state_dst` (`AL01`) |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Third party: past and current names, terms and districts to Bioguide, LIS and FEC IDs |
| [Printed reports, 1991](https://www.govinfo.gov/content/pkg/SERIALSET-14117_00_00-002-0366-0000/pdf/SERIALSET-14117_00_00-002-0366-0000.pdf) (535 MB) | One of eight Serial Set volumes ([Not collected](#not-collected)) |
| [CRS R42495](https://www.everycrsreport.com/files/20130412_R42495_dc9a274cf7a8d9f6533ec414abd17300248957a7.html), [CRS R48641](https://www.everycrsreport.com/reports/R48641.html) | History to April 2013; bills in the 119th Congress to limit Members' financial activities |
| [Congressional Stock Trades](https://huggingface.co/datasets/austin-starks/congressional-stock-trades), and its [parser](https://github.com/austin-starks/congressional-disclosures) | Third party: a parse of PTRs of both chambers with Bioguide IDs, which decrypts House PDFs and OCRs scans. For comparison, not a source |

## Access

| What | Address | Answer |
|---|---|---|
| Overview | `GET /FinancialDisclosure/ViewReport` | HTML that links the ZIPs |
| Yearly index, [2008](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008FD.zip) to [2026](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2026FD.zip) | `GET /public_disc/financial-pdfs/{year}FD.zip` | ZIP, 20 to 127 KB, 1.5 MB in all; 2007 and 2027 are 404 |
| Search for Members | `POST /FinancialDisclosure/ViewMemberSearchResult` with `LastName`, `FilingYear`, `State`, `District` | HTML table. All four blank gives every year at once, 11.7 MB |
| Search for candidates | `POST /FinancialDisclosure/ViewCandidateSearchResult` with `LastName`, `ElectionYear`, `State`, `District` | The same, 9.2 MB. 401 rows have election year 0, so searching year by year misses them |
| PTR ([example](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/20024612.pdf)) | `GET /public_disc/ptr-pdfs/{year}/{doc_id}.pdf` | PDF |
| Any other filing ([example](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2025/10072224.pdf)) | `GET /public_disc/financial-pdfs/{year}/{doc_id}.pdf` | PDF |

All on `disclosures-clerk.house.gov`; the asset codes are on `fd.house.gov`. No token, cookie or proxy.

- **The CDN's servers disagree.** Each keeps a ZIP for up to 12 hours, so after a rebuild one gives that day's and another the day before's. The scraper adds `?v=` and the time, which gets past them.
- **`Last-Modified`** is on the ZIPs and the PDFs, not on the searches or the codes. `If-Modified-Since` works (304), `If-None-Match` does not.
- **Take the folder of a PDF from the link** or from the index's `year`, never from the year searched.
- **Pace:** one request per 1.5 seconds, from one process at a time. No limit was met at one or two a second. A 401, 403 or 429 stops the run.
- **Cost:** 25 requests for the lists. All PDFs take about 18 hours and an estimated 6 GB, a day's new ones some minutes.

### Policy

[5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107): no commercial (news media excepted), credit-rating or fundraising use.

### Keys and accounts

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| Lists and PDFs | None needed | Free | Nothing | All that is collected |
| [Written application](https://www.law.cornell.edu/uscode/text/5/13107) for staff reports | Legislative Resource Center, B81 Cannon, (202) 226-5200 | Copies may carry a reproduction or mailing fee; no price found | Name, occupation, address, whom you act for, and that you know the prohibited uses. The application is public | Staff reports, kept 6 years. By mail or email: unverified |

`disclosures-clerk.house.gov` has no `robots.txt`. The Senate's use agreement is [below](#senate-keys).

### Not collected

- **Printed reports, 1983 to 1992:** eight Serial Set volumes on [govinfo](https://www.govinfo.gov/) (`collection:(SERIALSET) AND title:("financial disclosure")`), 535 to 811 MB each and not a full run. Text quality unverified.
- **Board members of the Office of Congressional Ethics:** they file with the Clerk each year by [House Rule 26, clause 3](https://clerk.house.gov/legislative/house-rules.pdf), on a form of their own. The Clerk has the reports printed, not put in this database, and they are neither Members nor candidates. On govinfo (`collection:(CDOC) AND title:("financial disclosure report")`) are those printed in [2009](https://www.govinfo.gov/content/pkg/CDOC-111hdoc76/pdf/CDOC-111hdoc76.pdf), [2019](https://www.govinfo.gov/content/pkg/CDOC-116hdoc49/pdf/CDOC-116hdoc49.pdf), [2024](https://www.govinfo.gov/content/pkg/CDOC-118hdoc154/pdf/CDOC-118hdoc154.pdf) and [2025](https://www.govinfo.gov/content/pkg/CDOC-119hdoc70/pdf/CDOC-119hdoc70.pdf), 2 to 4 MB each; no others were found.
- **Staff reports:** not online.
- **Blank forms, guides and memoranda** of the Committee on Ethics: linked in the knowledge base.
- **The overview page:** it only links the ZIPs. A run keeps it in its cache.
- **Text of the scans:** no OCR is run.

## Format

- **Index:** each ZIP holds `{year}FD.txt` and `{year}FD.xml`, the same rows twice. The TXT is tab-delimited with a header, CRLF, UTF-8 without a byte order mark; the XML is UTF-8 with one, a `Member` element per filing. The raw table has the TXT.
- **Fields:** `Prefix`, `Last`, `First`, `Suffix`, `FilingType`, `StateDst`, `Year`, `FilingDate` (`M/D/YYYY`), `DocID`. What each `FilingType` is: [filing types](../../knowledge-base/house/financial_disclosures/filing_types.md).
- **Searches:** a table of name with the link, office, year and filing type in words. No filing date.
- **`DocID`:** 7 digits is a scan of paper, 4 or 8 digits an e-filed PDF with text. 14,192 of the index rows (34%) are scans.
- **PDFs:** most e-filed ones are encrypted without a password.
- **Dirty rows:** no date on 711, no seat on 495, dates and years mistyped, 19 rows twice ([all of it](../../knowledge-base/house/financial_disclosures/coverage_and_gaps.md#blank-and-wrong-fields)).

## Raw tables

Every column is the text as sent, blank where the source is blank. [Every column](../../knowledge-base/house/financial_disclosures/financial_disclosures_data_dictionary.md).

- **`row_no`** is the row's place in its file or answer, from 1.
- **`document_id`** is folder, year and number: `ptr-pdfs/2024/20024612`. From a search it is `href` without `public_disc/` and `.pdf`; from the index, `ptr-pdfs` for type `P` and `financial-pdfs` for others, `year`, `doc_id`.
- **Other content is refused:** a new field, filing type or table layout, or a ZIP whose TXT and XML differ, stops the run before anything lands.

The PTRs filed last, from the [current landing](../../dev/ARCHITECTURE.md#landings) of each index file:

```sql
with idx as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
select last, first, state_dst, filing_date, 'ptr-pdfs/' || year || '/' || doc_id as document_id
from idx
where filing_type = 'P' and year = '2026'
order by dd_effective_date desc, doc_id desc
limit 20;
```

The current landing of the searches and codes is the table's greatest `dd_sourced_at`; of `documents` and `documents_missing`, that of each `document_id`.

### Landing

- **The lists are read as one.** A reading counts only if the ZIPs were built within 10 minutes of each other, the newest is unchanged after the searches, and the search for Members answers the same before and after that for candidates. If not, it is read again after 2 minutes; after three readings the run fails and nothing lands.
- **The four lists land in one transaction,** then the PDFs, the newest folder year first and its PTRs before the rest. Each folder's year is committed on its own, with what it lacked in `documents_missing`; a large one in several commits, of at most 5,000 PDFs or 512 MiB each.
- **One `dd_sourced_at` for the run,** kept by `--resume`. The run that began at 2026-12-31 22:23:30 UTC landed the lists first and has been adding PDFs since. A PDF in neither table has not been asked for yet.
- **`--if-changed`** lands an index file, a search or the codes only if its rows changed, whatever their order, and asks only for PDFs the lake does not hold, with those recorded as missing. It never sees a PDF the Clerk has replaced.
- **`--from-scratch financial-pdfs/2020`** asks for that year's PDFs again, at 40 a minute, and lands those whose bytes changed. The lists then land only if changed. Go through the folders and years in turn.

### Lineage columns

| Column | Index | Searches and asset codes | PDFs |
|---|---|---|---|
| `dd_effective_date` | `FilingDate` | The UTC day of the answer | The index's `FilingDate` |
| `dd_as_at_date` | The ZIP's `Last-Modified` | The answer's `Date`, after the run's start | The PDF's `Last-Modified`; for one not there, the `Date` of the 404 |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same | The same; of a resumed run, the first start |

Where no filing date is known (711 index rows, and the 990 PDFs only a search names) or it lies in the future, `dd_effective_date` is 31 December of the folder's year, or the day of the listing if that is earlier. That is an upper bound: such a PDF was often uploaded before it, and `dd_as_at_date` then says so. [ptr-pdfs/2013/2001355](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2013/2001355.pdf) is effective 2013-12-31 but was last modified 2013-03-20.

`dd_as_at_date` of the index is that of the ZIP, rebuilt daily, not of the row.

## Senate eFD (not collected)

Found through the [Senate eFD](https://efdsearch.senate.gov/search/home/). Not in the lake. Senators, candidates for the Senate, officers and senior staff file with the Secretary of the Senate, under the same law and the same [policy](#policy). Everything on the Senate in this file is in this section.

### Senate coverage

- **Online, Senators and candidates only,** by the same 2013 law. Received since 2012-01-01.
- **Records expire.** The [Senate](https://efdsearch.senate.gov/search/home/) says it applies the 6-year and 1-year limits online, so save its reports early.
- **Bands:** the Senate uses "None (or less than $1,001)" for the lowest.
- **PTRs leave trades out.** They cover trades over $1,000. The [Senate](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) (p. 43) excludes real property, certificates of deposit, trades inside the family, Treasury securities and money market funds.
- **Identifiers.** No Bioguide ID; search rows give only name and office. E-filed PTRs and annual reports have a `Ticker` column for transactions.

### Senate links

| Link | Why |
|---|---|
| [Senate eFD](https://efdsearch.senate.gov/search/home/) | Senate search, behind a one-checkbox agreement. Needs the [US proxy](../../../infra/README.md) |
| [Senate instructions, CY 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) | The counterpart of the House guide (March 2026): Parts 1 to 10 field by field, PTR rules, deadlines, amendments, public access. Needs the US proxy |
| [Senate Ethics](https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) | Rules, FAQs and guidance notices. Needs the US proxy |
| [Senate Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) | Holds the Senate reports, staff ones included: who files, phone and email. Needs the US proxy |
| [Senators, XML](https://www.senate.gov/general/contact_information/senators_cfm.xml) | Current Senators with name, state and `bioguide_id`. Answers directly |
| [senate-stock-watcher-data](https://github.com/timothycarambat/senate-stock-watcher-data) | Senate trades as JSON; last push 2021-03-16; scanned filings have no trades |

### Senate access

Workable through the [US proxy](../../../infra/README.md) once the use agreement is submitted. A JSON endpoint lists every report, and reports filed online open as HTML pages, not PDFs. There is no bulk file, and no API documentation was found.

| Channel | Result | Notes |
|---|---|---|
| [Senate eFD home](https://efdsearch.senate.gov/search/home/) | 200 via the US proxy | The agreement form: `POST` to the same address with `prohibition_agreement=1` and the page's `csrfmiddlewaretoken`. Without it, [search](https://efdsearch.senate.gov/search/) and report addresses redirect here |
| Senate report list | JSON, after the agreement | `POST /search/report/data/` with header `X-CSRFToken` (from the `csrftoken` cookie) and DataTables paging (`start`, `length`, `order[0][column]`; at most 100 rows whatever `length` asks). Filters: `report_types` and `filer_types` (lists such as `[11]`), `submitted_start_date`, `submitted_end_date`, `candidate_state`, `senator_state`, `first_name`, `last_name`. Rows: first name, last name, office, linked title, date. 5,745 reports on 2026-12-31, filed 2012-01-13 to 2026-12-30: 3,924 by Senators, 1,300 by former Senators, 521 by candidates. Paging can skip rows (see Difficulties). Working [code](https://raw.githubusercontent.com/0jc1/carney/main/src/carney/sources/congress/senate/efd.py) by a third party, not run here |
| Senate online reports | HTML, after the agreement | `/search/view/annual/{id}/` (2,035 rows: annual, candidate, new filer, termination): Parts 1 to 10 as headed tables. `/search/view/ptr/{id}/` (1,843): one table of trades with `Transaction Date`, `Owner`, `Ticker`, `Asset Name`, `Asset Type`, `Type`, `Amount`, `Comment`, the same in all 8 opened, 2014 to 2026. `/search/view/extension-notice/{regular or generic}/{id}/` (752). The first are from 2014 |
| Senate paper reports | GIF page images, after the agreement | `/search/view/paper/{id}/` (1,115 rows, all of those from 2012 and 2013), images on `efd-media-public.senate.gov`; needs OCR. 605 are PTRs. The one image tried opened without the proxy or a session (213 KB) |

Senate filter codes: `report_types` 7 annual, 11 PTR, 10 extension, 14 blind trust, 15 other; `filer_types` 1 Senator, 4 candidate, 5 former Senator.

- **Senate paging skips rows**: reports with the same date have no fixed order, so pages of 100 repeat some and drop as many. One pass by date returned 5,745 rows but only 5,729 reports; another by last name, in date windows, supplied the missing 16. Merge two sort orders on the report link until the distinct count equals `recordsTotal`.
- **Senate refusals**: one report page in about 100 requests through the proxy was refused, then opened on every retry. Retry before stopping.
- **Amendments** are in the titles: `(Amendment 1)`.

### Senate keys

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| Senate use agreement | [eFD home page](https://efdsearch.senate.gov/search/home/) | Free | One checkbox, no personal details. Accepted for this project on 2026-12-31 (commit `3d93a4f`) | Search and reports, per session: keep the `sessionid` cookie. One still worked after 30 minutes; the limit is unverified |
| [Written application](https://www.law.cornell.edu/uscode/text/5/13107) for staff reports | Office of Public Records, 144 Hart, (202) 224-0322 | As in the House | As in the House | Staff reports, kept 6 years |

### Senate updates

| Aspect | Detail |
|---|---|
| Update frequency | Newest report on 2026-12-31 was dated 2026-12-30; schedule unverified |
| Revised in place | An amendment is a new filing beside the original |
| Removed | Taken down 6 years after a Senator leaves, 1 year after a candidacy ends |
| Size | Unverified |

Observed 2026-12-31. The eFD has no `robots.txt`.

## Updates and revisions

House only; the Senate's are [above](#senate-updates).

| Aspect | Detail |
|---|---|
| Update frequency | All 19 ZIPs are rebuilt around 09:00 Eastern on weekdays (inferred), so a new `Last-Modified` does not mean new rows. The searches answer from the live database |
| When reports come | Annual reports are due May 15, with extensions of [at most 90 days](https://www.law.cornell.edu/uscode/text/5/13103), so into mid-August. PTRs come all year |
| Publication lag | Legal limit: 30 days from filing, or from May 15 for reports due then. Index: the newest `FilingDate` is the day before the build. The search can be ahead: on 2026-12-31 it had a PTR the index lacked. PDFs, by `Last-Modified`: of the PTRs of 2026, e-filed ones came 0 to 1 day after `FilingDate`, scans up to 17 days, half within 2; up to 43 in a sample from 2014 on |
| Late additions | Old years still grow: the 2025 index gained 977 rows between 2026-02-06 and 2026-12-18 |
| Revised in place | Rarely: one index row (its `Prefix`) changed across five dated copies of the 2016, 2025 and 2026 files. An amendment is a new filing beside the original. A PDF can be replaced under the same `DocID`, years later: [10040701](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2020/10040701.pdf), filed 2021-08-11, was made again on 2025-10-08 by its own metadata and its `Last-Modified` |
| Finding replaced PDFs | `just scrape --from-scratch house financial_disclosures financial-pdfs/2020`, a folder's year at a time ([Landing](#landing)) |
| Removed | No `DocID` dropped out in those comparisons, the oldest from 2020-08-04. PDFs of [36 listed filings](../../knowledge-base/house/financial_disclosures/coverage_and_gaps.md#filings-only-in-the-index) are gone |
| Vintages | None at the source. The lake keeps every version landed |
| `dd_effective_date` | The filing date, else an upper bound ([Lineage columns](#lineage-columns)) |

Lists measured on the landing of 2026-12-31; replaced PDFs and index vintages on 2026-12-20.
