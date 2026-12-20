# Financial Disclosure Reports (not collected)

Found through the [House Clerk financial disclosure page](https://disclosures-clerk.house.gov/FinancialDisclosure). Not in the lake yet.

One record is one filing: an annual, new-filer, candidate, termination, amendment, extension or periodic transaction report (PTR). Members, candidates, officers and senior staff file with the House Clerk or the Secretary of the Senate. The law is the Ethics in Government Act of 1978; the STOCK Act added PTRs from July 2012.

## Coverage and limitations

- **Online, Members and candidates only.** A [2013 law](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) dropped web posting of staff reports. House staff reports need a [written application](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf).
- **Years.** House: filing years 2008 to 2026. Senate: 2012 onward, says the [eFD home page](https://web.archive.org/web/20261219023432/https://efdsearch.senate.gov/search/home/) (archived 2026-12-19).
- **Records expire.** [By law](https://www.law.cornell.edu/uscode/text/5/13107) reports are destroyed 6 years after a Member leaves, 6 years after receipt for others, and 1 year after a losing candidacy. The House index still lists 2008 filings.
- **Thresholds.** Staff file at 120% of GS-15 minimum pay: [$150,160 in 2025, $151,661 in 2026](https://ethics.house.gov/wp-content/uploads/2026/01/2026-Annual-Pay-Memo.pdf). House candidates file after raising or spending [over $5,000](https://ethics.house.gov/faqs-about-financial-disclosure-for-candidates/), and file no PTRs.
- **Amounts are ranges.** [Ten value bands](https://www.law.cornell.edu/uscode/text/5/13104) run from $15,000 or less to over $50 million; a spouse's or child's own assets stop at "over $1,000,000". PTRs cover trades over $1,000 and [leave out](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) mutual funds, ETFs and real property.
- **Quality.** Self-reported, and some are [handwritten](https://readsludge.com/2019/11/13/ethics-committee-republicans-defy-committees-own-financial-disclosure-recommendations/), which OCR often cannot read. In 2021 a watchdog [alleged](https://www.npr.org/2021/09/22/1039287987/outside-ethics-group-says-7-house-lawmakers-didnt-disclose-stock-trades) that seven House Members had not reported trades.
- **Identifiers.** The House form has name, state and district but no Bioguide ID. Assets are free text, and a ticker is optional.

## Links

| Link | Why |
|---|---|
| [House overview and downloads](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewReport) | One index ZIP per year, 2008 to 2026 |
| [House search](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) | Members by filing year, candidates by election year |
| [Senate eFD](https://efdsearch.senate.gov/search/home/) | Senate search; 403 to curl |
| [House Ethics: Financial Disclosure](https://ethics.house.gov/financial-disclosure/) | House rules, forms, FAQs and guidance notices |
| [Senate Ethics: Financial Disclosure](https://www.ethics.senate.gov/public/index.cfm/financialdisclosure) | Senate rules; 403 to curl, read in an [archived copy](https://web.archive.org/web/20261205021320/https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) (2026-12-05) |
| [Instruction guide, CY 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) | Every schedule and column, deadlines, late fees, what the Clerk must post |
| [Form A](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-A-1.pdf), [Form B](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-B-1.pdf), [PTR form](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-PTR-Form-1.pdf) | CY 2025 layouts: annual and termination; candidate and new employee; transactions |
| [Past forms](https://ethics.house.gov/past-financial-disclosures/) | House forms and guides, CY 2008 to 2022, for layout changes |
| [5 U.S.C. 13104](https://www.law.cornell.edu/uscode/text/5/13104) | Required contents, thresholds and value bands |
| [5 U.S.C. 13105](https://www.law.cornell.edu/uscode/text/5/13105) | PTR deadline: 30 days from notice, at most 45 from the trade |
| [5 U.S.C. 13107](https://www.law.cornell.edu/uscode/text/5/13107) | Public access and retention; see [Policy](#policy) for prohibited uses |
| [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm) | 2012 law: PTRs, web posting, Members' home mortgages |
| [CRS R42495](https://www.everycrsreport.com/files/20130412_R42495_dc9a274cf7a8d9f6533ec414abd17300248957a7.html) | April 2013 history: the July 2012 PTR start and the bill ending staff posting |
| [CRS R48641](https://www.everycrsreport.com/reports/R48641.html) | Bills in the 119th Congress to limit Members' financial activities |
| [Congressional Stock Trades](https://huggingface.co/datasets/austin-starks/congressional-stock-trades) | Third-party parse of PTRs, both chambers, with Bioguide IDs; checked 2026-12-19 |
| [congressional-disclosures](https://github.com/austin-starks/congressional-disclosures) | Its parser, MIT: decrypts House PDFs and OCRs scans |
| [senate-stock-watcher-data](https://github.com/timothycarambat/senate-stock-watcher-data) | Senate trades as JSON; last push 2021-03-16; scanned filings have no trades |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Names, terms and districts to Bioguide, LIS and FEC IDs |

## Access

House: easy. 19 yearly ZIPs (1.5 MB in all) index the filings, and each `DocID` maps to a PDF URL. **The ZIPs lack 978 PTRs from 2012 and 2013, which only the search lists.** Contents are only in the PDFs, about a third of them image scans. Senate: not collectable by script from here. Every request returned 403, and no bulk file or documented API was found.

| Channel | Result | Notes |
|---|---|---|
| House yearly index, [2008](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008FD.zip) to [2026](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2026FD.zip) | 200, ZIP, 20 to 127 KB each | `/public_disc/financial-pdfs/{year}FD.zip`; 2007 and 2027 return 404. Holds `{year}FD.txt` and `{year}FD.xml`, no PDFs or links. 42,320 rows in all: 576 (2008) to 3,636 (2019) a year, 1,938 in 2026 so far |
| Index format | TXT and XML, same row counts | TXT: tab-delimited, header, CRLF, UTF-8 without BOM. XML: UTF-8 with BOM, one `Member` element per filing. Fields: `Prefix`, `Last`, `First`, `Suffix`, `FilingType`, `StateDst`, `Year`, `FilingDate` (`M/D/YYYY`), `DocID` |
| House PTRs ([2024 e-filed](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/20024612.pdf)) | 200, PDF | `/public_disc/ptr-pdfs/{Year}/{DocID}.pdf`, for `FilingType` `P` |
| All other House filings ([2008 scan](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008/8135933.pdf), [2025 e-filed](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2025/10072224.pdf)) | 200, PDF | `/public_disc/financial-pdfs/{Year}/{DocID}.pdf` |
| House member search | 200, HTML table with PDF links | `POST /FinancialDisclosure/ViewMemberSearchResult`, `FilingYear={year}` and empty `LastName`, `State`, `District`: the whole year on one page (533 rows for 2026). No token needed |
| House candidate search | 200, same layout | `POST /FinancialDisclosure/ViewCandidateSearchResult`, `ElectionYear={year}`: 2,896 rows for 2026 |
| House [`robots.txt`](https://disclosures-clerk.house.gov/robots.txt) | 404 | See [Policy](#policy) |
| [Senate eFD home](https://efdsearch.senate.gov/search/home/), [search](https://efdsearch.senate.gov/search/), [`robots.txt`](https://efdsearch.senate.gov/robots.txt) | 403, Akamai "Access Denied" | Before the agreement page, so no count, date range or sample could be taken |
| Senate report list and reports | Not reached | From [published](https://raw.githubusercontent.com/neelsomani/senator-filings/master/main.py) [code](https://raw.githubusercontent.com/0jc1/carney/main/src/carney/sources/congress/senate/efd.py), unverified: `POST /search/report/data/` returns JSON, 100 rows a page; `/search/view/ptr/{id}/` is an HTML table, `/search/view/paper/{id}/` a scan |

`FilingType` codes, matched to the search labels: `O` original report, `A` amendment, `C` candidate or miscellaneous, `P` PTR, `X` extension, `D` FEC non-filer, `W` withdrawal, `T` termination, `H` new filer, `G` gift waiver, `E` termination exemption, `B` blind trust, `R` PTR waiver.

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| House ZIPs and PDFs, `disclosures-clerk.house.gov/public_disc/` | 404 | [5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107) limits use. [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) has the Clerk post Members' reports in a "searchable, sortable, and downloadable" format. Nothing on scripts | Use, with conditions |
| House search, same host, `/FinancialDisclosure/` | 404 | Same; the use limits are in a [notice](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) | Use, with conditions |
| Senate eFD, `efdsearch.senate.gov` | 403; [404 in the archive](https://web.archive.org/web/20260210013102/https://efdsearch.senate.gov/robots.txt) (2026-02-10) | Same law, in an [agreement](https://web.archive.org/web/20261219023432/https://efdsearch.senate.gov/search/home/) (archived 2026-12-19) | Not by script: 403 |
| Senate trades, [Hugging Face copy](https://huggingface.co/datasets/austin-starks/congressional-stock-trades) | [Allows](https://huggingface.co/robots.txt) | [Data use notice](https://huggingface.co/datasets/austin-starks/congressional-stock-trades/blob/main/LICENSE_DATA.md): same law, not an open licence | Use, with conditions |
| Senate trades to 2021, [GitHub copy](https://github.com/timothycarambat/senate-stock-watcher-data) | 404 on `raw.githubusercontent.com`; [`github.com`](https://github.com/robots.txt) disallows `/raw/`, `/tree/`, `/archive/` | No licence; same law; GitHub's [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) | Use, with conditions |
| Member IDs, [congress-legislators](https://github.com/unitedstates/congress-legislators) | Same | [CC0](https://raw.githubusercontent.com/unitedstates/congress-legislators/main/LICENSE), plus GitHub's policies | Use, with conditions |
| Old ZIPs, `web.archive.org` | 404 | [Terms](https://archive.org/about/terms) of 2014-12-31, still current ([text without JavaScript](https://archive.org/metadata/ia-page-terms)): "scholarship and research purposes only", and "not to collect or store personal data about anyone" | Not by script: the index names people |

Conditions:

- **Law:** do not "obtain or use" a report for an unlawful purpose, a commercial one (news media excepted), credit rating or soliciting money. The Attorney General can sue for a penalty of up to $10,000.
- **GitHub:** fetch from `raw.githubusercontent.com`; no "excessive automated bulk activity". Researchers may use "public, non-personal information" if they publish open access, archivists any public information. The Senate trades name people, so that copy is for archiving only.

The law's written application (name, occupation, address) does not apply to the official online databases (STOCK Act section 8(b)(2), in the same page's notes).

### Keys and accounts

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| House | None needed | Free | Nothing | Index, PDFs, search |
| Senate use agreement | [eFD home page](https://efdsearch.senate.gov/search/home/) | Free | One checkbox, no personal details ([archived page](https://web.archive.org/web/20261219023432/https://efdsearch.senate.gov/search/home/)) | Search and reports, per session (unverified) |

### Difficulties

- **Missing PTRs**: the index has no `P` rows for 2012 and 8 for 2013. The searches list 198 and 780 more, with 7-digit IDs; all 10 opened were scans. No other year had a search result missing from the index.
- **The search is not complete either**: 1,569 index rows are in no search result, 575 of them for 2008. Use both.
- **Scans**: 14,185 index rows (34%) have 7-digit IDs and need OCR. In two samples, 301 PDFs in all, every 7-digit ID was images only and every 4 or 8-digit ID had text. All filings to 2012 have 7 digits. For PTRs the share fell from 60% in 2014 to 13% in 2026.
- **E-filed PDFs**: text extracts with `pdftotext -layout`, but transactions are laid out, not tagged: asset names wrap over lines and small-caps labels lose letters (`Filing Status` reads `F S`).
- **Volume**: 42,297 distinct `DocID`s plus the 978, about 12 hours at one request a second and 5 to 6 GB, or 0.1 to 0.6 GB a year (estimated from the samples: 16 KB to 5.0 MB, means 124 and 143 KB).
- **Dead links**: some 4-digit `W` filings return 404: 9 of 132 tried, in 2018, 2019, 2024 and 2026. Longer IDs: none of 240.
- **Dirty fields**: 711 rows have no `FilingDate`, 659 of them type `W`; one 2013 row is dated 3013; 495 rows have no `StateDst`.
- **Keys**: `DocID` is not unique. 19 rows are exact duplicates, and 9110829 is listed under five years. `Year` is not when it was filed: the 2008 index has a row filed in 2017.

Observed 2026-12-20. The House host accepts curl's default agent and met no limit at one or two requests a second. Range requests work on the ZIPs; `If-Modified-Since` returned 304, `If-None-Match` 200.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | House: all 19 ZIPs are rebuilt together, last on Friday 2026-12-18 09:00 Eastern, so a new `Last-Modified` does not mean new rows. Weekday schedule inferred. Senate: unverified |
| Publication lag | Index: newest `FilingDate` was 2026-12-17, the day before the build. PDFs: e-filed 0 to 1 day after `FilingDate`, scans a median of 2 to 3 days and up to 43 (samples from 2014 on, by `Last-Modified`) |
| Late additions | Old years still grow: the 2025 index gained 977 rows between [2026-02-06](https://web.archive.org/web/20260206225039id_/https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2025FD.zip) and 2026-12-18 |
| Revised in place | Rarely in the index: one row (its `Prefix`) changed across five archived copies of the 2016, 2025 and 2026 files. Amendments get their own `DocID`. Whether a PDF is ever replaced under the same `DocID` is unverified |
| Removed | No `DocID` dropped out in those comparisons, the oldest from [2020-08-04](https://web.archive.org/web/20200804193447id_/https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2016FD.zip) |
| Vintages | None published. The Wayback Machine holds dated copies of the ZIPs, but see [Policy](#policy) |
