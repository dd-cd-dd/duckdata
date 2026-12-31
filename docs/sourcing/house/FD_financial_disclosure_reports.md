# Financial Disclosure Reports (not collected)

Found through the [House Clerk financial disclosure page](https://disclosures-clerk.house.gov/FinancialDisclosure) and the [Senate eFD](https://efdsearch.senate.gov/search/home/). Not in the lake yet.

One record is one filing: an annual, new-filer, candidate, termination, amendment, extension or periodic transaction report (PTR). Members, candidates, officers and senior staff file with the House Clerk or the Secretary of the Senate. The law is the Ethics in Government Act of 1978; the STOCK Act added PTRs from July 2012.

## Coverage and limitations

- **Online, Members and candidates only.** A [2013 law](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) dropped web posting of staff reports. Those are seen at each chamber's records office, on a written application (see [Keys and accounts](#keys-and-accounts)).
- **Years.** House: filed 2008 to 2026. Senate: received since 2012-01-01. Eight printed volumes of House Members' reports, published 1983 to 1992, are on govinfo (see Links).
- **Records expire.** [By law](https://www.law.cornell.edu/uscode/text/5/13107) reports are destroyed 6 years after a Member leaves, 6 years after receipt for others, and 1 year after a losing candidacy. The House still lists and serves 2008 filings. The [Senate](https://efdsearch.senate.gov/search/home/) says it applies the 6-year and 1-year limits online, so save its reports early.
- **Thresholds.** Staff file at 120% of GS-15 minimum pay: [$150,160 in 2025, $151,661 in 2026](https://ethics.house.gov/wp-content/uploads/2026/01/2026-Annual-Pay-Memo.pdf). House candidates file after raising or spending [over $5,000](https://ethics.house.gov/faqs-about-financial-disclosure-for-candidates/), and file no PTRs.
- **Amounts are ranges.** [By law](https://www.law.cornell.edu/uscode/text/5/13104) there are ten value bands, from $15,000 or less to over $50 million, and nine for unearned income. Parse against the forms, which differ: House Form A splits the lowest value band into None, $1-$1,000 and $1,001-$15,000, and the Senate uses "None (or less than $1,001)". A spouse's or child's own assets stop at "over $1,000,000".
- **PTRs leave trades out.** They cover trades over $1,000. Both chambers exclude real property, certificates of deposit and trades inside the family. The [House](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) also excludes mutual funds, ETFs, bond calls, Thrift Savings Plan trades and fully backed stablecoins; the [Senate](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) (p. 43) excludes Treasury securities and money market funds. Annual reports cover more.
- **Quality.** Self-reported, and some are [handwritten](https://readsludge.com/2019/11/13/ethics-committee-republicans-defy-committees-own-financial-disclosure-recommendations/), which OCR often cannot read. In 2021 a watchdog [alleged](https://campaignlegal.org/press-releases/breaking-campaign-legal-center-files-complaints-against-seven-members-congress) that seven House Members had not reported trades.
- **Identifiers.** No Bioguide ID in either chamber. The House gives name, state and district; Senate search rows give only name and office. House assets are free text with an optional ticker; e-filed ones add a two-letter [asset code](https://fd.house.gov/reference/asset-type-codes.aspx). Senate e-filed PTRs and annual reports have a `Ticker` column for transactions.

## Links

| Link | Why |
|---|---|
| [House overview and downloads](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewReport) | One index ZIP per year, 2008 to 2026 |
| [House search](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) | Members by filing year (2008 to 2026), candidates by election year (2011 to 2027); every result links a PDF |
| [Senate eFD](https://efdsearch.senate.gov/search/home/) | Senate search, behind a one-checkbox agreement. Needs the [US proxy](../../../infra/README.md) |
| [House asset codes](https://fd.house.gov/reference/asset-type-codes.aspx) | Key to the codes in brackets after assets in e-filed PDFs: `[ST]` stocks, `[OP]` options, `[CT]` cryptocurrency, `[GS]` government securities |
| [House guide, CY 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) | Every schedule and column, deadlines, late fees, what the Clerk must post |
| [Senate instructions, CY 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) | The Senate counterpart (March 2026): Parts 1 to 10 field by field, PTR rules, deadlines, amendments, public access. Needs the US proxy |
| [House e-filing manual](https://fd.house.gov/Help/Financial%20Disclosure-toc.htm) | One topic per schedule, PTRs and amendments; explains the fields of e-filed PDFs. No login |
| [House forms](https://ethics.house.gov/financial-disclosure-forms-and-filing/) | All current forms, including extension, withdrawal, waiver and exemption (types `X`, `W`, `G`, `E`) |
| [Form A](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-A-1.pdf), [Form B](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-B-1.pdf), [PTR form](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-PTR-Form-1.pdf) | House CY 2025 layouts: annual and termination; candidate and new employee; transactions |
| [Past House forms](https://ethics.house.gov/past-financial-disclosures/) | Forms and guides, CY 2008 to 2022, for layout changes. Later guides: [CY 2023](https://ethics.house.gov/wp-content/uploads/2024/11/FDInstructionGuide_current_2023.pdf), [CY 2024](https://ethics.house.gov/wp-content/uploads/2025/04/2024-Final-Instruction-Guide-4-15-2025.pdf) |
| [House Ethics](https://ethics.house.gov/financial-disclosure/), [Senate Ethics](https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) | Rules, FAQs and guidance notices of each chamber. The Senate page needs the US proxy |
| [Senate Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) | Holds the Senate reports, staff ones included: who files, phone and email. Needs the US proxy |
| [House Members, XML](https://clerk.house.gov/xml/lists/MemberData.xml) | Current Members with `bioguideID` and a `statedistrict` in the form of the index's `StateDst` (`AL01`) |
| [Senators, XML](https://www.senate.gov/general/contact_information/senators_cfm.xml) | Current Senators with name, state and `bioguide_id`. Answers directly |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Past and current names, terms and districts to Bioguide, LIS and FEC IDs |
| [Printed House reports, 1991](https://www.govinfo.gov/content/pkg/SERIALSET-14117_00_00-002-0366-0000/pdf/SERIALSET-14117_00_00-002-0366-0000.pdf) (535 MB) | One of eight Serial Set volumes, 535 to 811 MB each and not a full run. Search [govinfo](https://www.govinfo.gov/) for `collection:(SERIALSET) AND title:("financial disclosure")`. Text quality unverified |
| [5 U.S.C. 13104](https://www.law.cornell.edu/uscode/text/5/13104) | Required contents, thresholds and value bands |
| [5 U.S.C. 13105](https://www.law.cornell.edu/uscode/text/5/13105) | PTR deadline: 30 days from notice, at most 45 from the trade |
| [5 U.S.C. 13107](https://www.law.cornell.edu/uscode/text/5/13107) | Public access and retention |
| [2 U.S.C. 4712](https://www.law.cornell.edu/uscode/text/2/4712) | House web posting of Members' reports received since 2007-09-14. Members may leave out home address, account numbers and children's names |
| [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm) | 2012 law: PTRs, web posting, Members' home mortgages |
| [CRS R42495](https://www.everycrsreport.com/files/20130412_R42495_dc9a274cf7a8d9f6533ec414abd17300248957a7.html) | April 2013 history: the July 2012 PTR start and the bill ending staff posting |
| [CRS R48641](https://www.everycrsreport.com/reports/R48641.html) | Bills in the 119th Congress to limit Members' financial activities |
| [Congressional Stock Trades](https://huggingface.co/datasets/austin-starks/congressional-stock-trades) | Third-party parse of PTRs, both chambers, with Bioguide IDs; checked 2026-12-19 |
| [congressional-disclosures](https://github.com/austin-starks/congressional-disclosures) | Its parser: decrypts House PDFs and OCRs scans |
| [senate-stock-watcher-data](https://github.com/timothycarambat/senate-stock-watcher-data) | Senate trades as JSON; last push 2021-03-16; scanned filings have no trades |
| Wayback Machine | Crosscheck only, never a source: holds dated copies of the House ZIPs |

## Access

House: easy. 19 yearly ZIPs (1.5 MB in all) index the filings, and each `DocID` maps to a PDF URL. Two search requests with every field blank return the whole search, 42,776 rows with PDF links. The two overlap but do not match: **the ZIPs lack 978 PTRs from 2012 and 2013, which only the search lists**. Use both. Contents are only in the PDFs, about a third of them image scans.

Senate: workable through the [US proxy](../../../infra/README.md) once the use agreement is submitted. A JSON endpoint lists every report, and reports filed online open as HTML pages, not PDFs. There is no bulk file, and no API documentation was found.

| Channel | Result | Notes |
|---|---|---|
| House yearly index, [2008](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008FD.zip) to [2026](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2026FD.zip) | 200, ZIP, 20 to 127 KB each | `/public_disc/financial-pdfs/{year}FD.zip`; 2007 and 2027 return 404. Holds `{year}FD.txt` and `{year}FD.xml`, no PDFs or links. 42,342 rows in all: 576 (2008) to 3,636 (2019) a year, 1,956 in 2026 so far |
| Index format | TXT and XML, same row counts | TXT: tab-delimited, header, CRLF, UTF-8 without BOM. XML: UTF-8 with BOM, one `Member` element per filing. Fields: `Prefix`, `Last`, `First`, `Suffix`, `FilingType`, `StateDst`, `Year`, `FilingDate` (`M/D/YYYY`), `DocID` |
| House PTRs ([2024 e-filed](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/20024612.pdf)) | 200, PDF | `/public_disc/ptr-pdfs/{Year}/{DocID}.pdf`, for `FilingType` `P` |
| All other House filings ([2008 scan](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008/8135933.pdf), [2025 e-filed](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2025/10072224.pdf)) | 200, PDF | `/public_disc/financial-pdfs/{Year}/{DocID}.pdf` |
| House member search | 200, HTML table with PDF links | `POST /FinancialDisclosure/ViewMemberSearchResult` with `LastName`, `FilingYear`, `State`, `District`. All four blank returns every year at once: 24,544 rows, 11.7 MB. `FilingYear=2026` alone gives 545. No token or cookie |
| House candidate search | 200, same layout | `POST /FinancialDisclosure/ViewCandidateSearchResult` with `LastName`, `ElectionYear`, `State`, `District`. All blank: 18,232 rows, 9.2 MB; 2,899 are for 2026. 401 have election year 0, so searching year by year misses them |
| [Senate eFD home](https://efdsearch.senate.gov/search/home/) | 200 via the US proxy | The agreement form: `POST` to the same address with `prohibition_agreement=1` and the page's `csrfmiddlewaretoken`. Without it, [search](https://efdsearch.senate.gov/search/) and report addresses redirect here |
| Senate report list | JSON, after the agreement | `POST /search/report/data/` with header `X-CSRFToken` (from the `csrftoken` cookie) and DataTables paging (`start`, `length`, `order[0][column]`; at most 100 rows whatever `length` asks). Filters: `report_types` and `filer_types` (lists such as `[11]`), `submitted_start_date`, `submitted_end_date`, `candidate_state`, `senator_state`, `first_name`, `last_name`. Rows: first name, last name, office, linked title, date. 5,745 reports on 2026-12-31, filed 2012-01-13 to 2026-12-30: 3,924 by Senators, 1,300 by former Senators, 521 by candidates. Paging can skip rows (see Difficulties). Working [code](https://raw.githubusercontent.com/0jc1/carney/main/src/carney/sources/congress/senate/efd.py) by a third party, not run here |
| Senate online reports | HTML, after the agreement | `/search/view/annual/{id}/` (2,035 rows: annual, candidate, new filer, termination): Parts 1 to 10 as headed tables. `/search/view/ptr/{id}/` (1,843): one table of trades with `Transaction Date`, `Owner`, `Ticker`, `Asset Name`, `Asset Type`, `Type`, `Amount`, `Comment`, the same in all 8 opened, 2014 to 2026. `/search/view/extension-notice/{regular or generic}/{id}/` (752). The first are from 2014 |
| Senate paper reports | GIF page images, after the agreement | `/search/view/paper/{id}/` (1,115 rows, all of those from 2012 and 2013), images on `efd-media-public.senate.gov`; needs OCR. 605 are PTRs. The one image tried opened without the proxy or a session (213 KB) |

House `FilingType` codes, matched to the search labels: `O` original report, `A` amendment, `C` candidate or miscellaneous, `P` PTR, `X` extension, `D` FEC non-filer, `W` withdrawal, `T` termination, `H` new filer, `G` gift waiver, `E` termination exemption, `B` blind trust, `R` PTR waiver.

Senate filter codes: `report_types` 7 annual, 11 PTR, 10 extension, 14 blind trust, 15 other; `filer_types` 1 Senator, 4 candidate, 5 former Senator.

### House lineage columns

| Column | Index | Searches and asset codes | PDFs |
|---|---|---|---|
| `dd_effective_date` | `FilingDate` | The day of the answer | The index's `FilingDate` |
| `dd_as_at_date` | The ZIP's `Last-Modified` | The answer's `Date` | The PDF's `Last-Modified`; for one not there, the `Date` of the 404 |

Where no filing date is known (711 index rows, and the 990 PDFs only a search names) or it lies in the future, `dd_effective_date` is 31 December of the folder's year, or the day of the listing if that is earlier. That is an upper bound: such a PDF was often uploaded before it, and `dd_as_at_date` then says so. [ptr-pdfs/2013/2001355](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2013/2001355.pdf) is effective 2013-12-31 but was last modified 2013-03-20.

### Policy

[5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107), for House and Senate reports alike: no commercial (news media excepted), credit-rating or fundraising use.

### Keys and accounts

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| House | None needed | Free | Nothing | Index, PDFs, search |
| Senate use agreement | [eFD home page](https://efdsearch.senate.gov/search/home/) | Free | One checkbox, no personal details. Accepted for this project on 2026-12-31 (commit `3d93a4f`) | Search and reports, per session: keep the `sessionid` cookie. One still worked after 30 minutes; the limit is unverified |
| [Written application](https://www.law.cornell.edu/uscode/text/5/13107) for staff reports | House: Legislative Resource Center, B81 Cannon, (202) 226-5200. Senate: Office of Public Records, 144 Hart, (202) 224-0322 | Copies may carry a reproduction or mailing fee; no price found | Name, occupation, address, whom you act for, and that you know the prohibited uses. The application is public | Staff reports, kept 6 years. By mail or email: unverified |

### Difficulties

- **Missing PTRs**: the House index has no `P` rows for 2012 and 8 for 2013. The searches list 198 and 780 more, with 7-digit IDs; all 10 opened were scans. The search also has 12 old amendments the index lacks at that address, in folders 2003 to 2007 and a mistyped `2103`.
- **The House search is not complete either**: 557 index rows are in neither search even with all fields blank, 521 of them type `W`.
- **House years**: take the folder from the PDF link, never from the year searched. For filings to 2012 the member search mostly shows the year reported on, one less than the index `Year` and folder (3,816 rows); 509 more show a range such as `2012 - 2013`.
- **`Year` changes meaning**: to 2012 it is mostly the year of filing. From 2014, an annual report carries the year it covers and is filed the year after. 2013 holds both rounds, so it has 1,221 type `O` rows against 355 to 440 a year from 2014 to 2025. Most PTRs carry the year filed. Group by `FilingDate`.
- **`FilingType` changes too**: `C` starts in 2013 (15 rows). Earlier candidate reports are `O`, mixed with Members'.
- **House PTR amendments are hidden**: the index marks them `P`, and since 2014 the search says `PTR Original`. Only the PDF shows it, as `Amended` in a row's filing status ([example](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/20025035.pdf)) or as a [scanned letter](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/8221334.pdf). Ignoring it counts trades twice. Senate titles do say `(Amendment 1)`.
- **Senate paging skips rows**: reports with the same date have no fixed order, so pages of 100 repeat some and drop as many. One pass by date returned 5,745 rows but only 5,729 reports; another by last name, in date windows, supplied the missing 16. Merge two sort orders on the report link until the distinct count equals `recordsTotal`.
- **Senate refusals**: one report page in about 100 requests through the proxy was refused, then opened on every retry. Retry before stopping.
- **Rows are not always single trades**: House annual reports may combine regular repeat trades of one asset, and the owner label (`SP`, `DC`, `JT`) is optional, so a blank does not prove the filer owns it.
- **Scans**: 14,192 House index rows (34%) have 7-digit IDs and need OCR. In two samples, 301 PDFs in all, every 7-digit ID was images only and every 4 or 8-digit ID had text. All filings to 2012 have 7 digits. For PTRs the share fell from 60% in 2014 to 14% in 2026.
- **E-filed PDFs**: text extracts with `pdftotext -layout`, but transactions are laid out, not tagged: asset names wrap over lines and small-caps labels are garbled. `Filing Status` reads like `FILINg STATuS` in samples from 2015 to 2021 and `F S` from 2022 on.
- **Volume**: about 43,300 House PDFs, some 12 hours at one request a second and 5 to 6 GB, or 0.1 to 0.6 GB a year (estimated from the samples: 16 KB to 5.0 MB, means 124 and 143 KB). Senate size: unverified.
- **Dead links**: some 4-digit House `W` filings return 404: 9 of 132 tried, in 2018, 2019, 2024 and 2026. Longer IDs: two 8-digit ones that start with 5, of 2016 and 2017. Of the 557 House rows that only the index has, all 36 that are not type `W` (`X`, `D`, `C`, `G`) return 404, and 4 of 45 `W` tried.
- **Dirty fields**: 711 House rows have no `FilingDate`, 659 of them type `W`; one 2013 row is dated 3013; 495 rows have no `StateDst`.
- **Keys**: `DocID` is not unique. 19 rows are exact duplicates, and 9110829 is listed under five years. Join the index to the search on folder year and `DocID`. For 8-digit IDs the first digit follows the type: 1 reports and amendments, 2 PTRs, 3 extensions, 4 FEC non-filers (six `G` and `E` rows also start with 4 or 5).

Index and search figures observed 2026-12-31; PDF samples, dead links and volume 2026-12-20. The House host met no limit at one or two requests a second and has no `robots.txt`; nor does the eFD. Range requests work on the ZIPs; `If-Modified-Since` returned 304, `If-None-Match` 200.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | House: all 19 ZIPs are rebuilt around 09:00 Eastern on weekdays (inferred), so a new `Last-Modified` does not mean new rows. Copies can differ: after the 2026-12-31 build, one ZIP was that day's and 18 the day before's. Senate: newest report on 2026-12-31 was dated 2026-12-30; schedule unverified |
| When reports come | Annual reports are due May 15, with extensions of [at most 90 days](https://www.law.cornell.edu/uscode/text/5/13103), so into mid-August. PTRs come all year |
| Publication lag | Legal limit: 30 days from filing, or from May 15 for reports due then. House index: newest `FilingDate` is the day before the build. The search can be ahead: on 2026-12-31 it had a PTR the ZIP lacked, so poll it for new filings. House PDFs: e-filed 0 to 1 day after `FilingDate`, scans a median of 2 to 3 days and up to 43 (samples from 2014 on, by `Last-Modified`, 2026-12-20) |
| Late additions | Old House years still grow: the 2025 index gained 977 rows between 2026-02-06 and 2026-12-18 |
| Revised in place | Rarely in the House index: one row (its `Prefix`) changed across five dated copies of the 2016, 2025 and 2026 files. In both chambers an amendment is a new filing beside the original. A House PDF can be replaced under the same `DocID`, years later: [10040701](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2020/10040701.pdf), filed 2021-08-11, was made again on 2025-10-08 by its own metadata and its `Last-Modified` |
| Finding replaced House PDFs | `--if-changed` never asks again for a PDF the lake holds. `just scrape --from-scratch house financial_disclosures financial-pdfs/2020` asks again for a folder's year, at 40 PDFs a minute, and lands only PDFs whose bytes changed. Go through the folders and years in turn |
| Removed | House: no `DocID` dropped out in those comparisons, the oldest from 2020-08-04. Senate: taken down 6 years after a Senator leaves, 1 year after a candidacy ends |
| Vintages | None published |
