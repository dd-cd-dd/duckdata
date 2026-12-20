# Gift Travel Filings (not collected)

Found through the [Clerk of the House public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure). Not in the lake yet.

One record is one post-travel disclosure by a House Member, officer or employee, for a trip a private sponsor paid for and the Committee on Ethics approved. House Rule XXV, clause 5 requires it within 15 days of the trip. [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) requires online posting of filings received since 2007-09-14, and keeping them online for six years.

Researched 2026-12-20; sizes, counts and status codes observed that day.

## Coverage and limitations

- **Window:** filing years 2020 to 2026 in effect: 9,993 filings in the search (8,153 in the staff folder, 1,840 in the Member folder). Older filings are gone from the live site; their index survives in the Internet Archive, whose terms [rule out collecting it](#policy).
- **Left out:** among others, travel paid for by governments, charities for their fundraisers, or political organizations for campaign events ([Travel Regulations](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf), section 103). Foreign-government trips under the [exchange act](https://ethics.house.gov/faqs-about-travel/) need no post-travel form. The Senate has its own site ([Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf), section 546).
- **Thresholds:** [clause 5(b)](https://www.govinfo.gov/content/pkg/HMAN-118/html/HMAN-118-pg1005.htm) states no minimum value. Trips are limited to four days in the US or seven abroad unless the Committee approves more; sponsors that employ lobbyists are limited to one-day events, universities excepted.
- **Breaks:** from March 2007 the filing deadline fell from 30 to 15 days and Committee pre-approval began ([rule history](https://www.govinfo.gov/content/pkg/HMAN-118/html/HMAN-118-pg1005.htm)). New regulations applied to trips from [April 2013](https://ethics.house.gov/wp-content/uploads/2012/12/travel-regs_0.pdf) and [April 2021](https://ethics.house.gov/travel-regulations/).
- **Only in the PDFs:** costs by category, relatives and itineraries.
- **Quality:** names are free text ("Cambridge, MD", "Cambridge. MD"). Costs may be estimates, [amended later](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) (section 603), and some filings [lack paperwork](https://ethics.house.gov/wp-content/uploads/2025/01/Summary-of-Activities-118th.pdf) (note 8).
- **Joins:** `DocID` identifies a filing. There is no Bioguide, sponsor or trip ID, so joins rest on names, state, district and dates.

## Links

| Link | Why |
|---|---|
| [Gift Travel Filings](https://disclosures-clerk.house.gov/GiftTravelFilings) | Official landing page: overview, yearly downloads, search |
| [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) | Posting duty, 45-day posting cycle, six-year retention |
| [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf) | Honest Leadership and Open Government Act of 2007; section 304 is the source of 4712 |
| [House Rule XXV](https://www.govinfo.gov/content/pkg/HMAN-118/html/HMAN-118-pg1005.htm) | Clause 5(b) to (d): what is disclosed, limits, amendment history (118th Congress) |
| [Travel Regulations, 2021](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) | Definitions, scope, required attachments, cost certification |
| [Travel Regulations, 2012](https://ethics.house.gov/wp-content/uploads/2012/12/travel-regs_0.pdf) | Rules for trips from April 2013, replaced in April 2021 |
| [Travel forms](https://ethics.house.gov/travel-forms/) | All current pre-approval and post-travel forms |
| [Member/Officer form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Member-Officer-Post-Travel-2023-new-logo.pdf) | Post-travel fields: traveler, relative, dates, cities, sponsors, events |
| [Employee form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Employee-Post-Travel-2023-new-logo.pdf) | Same fields plus the supervising Member |
| [Sponsor form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Sponsor-Post-Travel-2023-new-logo.pdf) | Transport, lodging, meal and other costs, for traveler and relative |
| [Primary Trip Sponsor Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Primary-Trip-Sponsor-Form-2023-new-logo.pdf) | Pre-trip sponsor statement, attached to each filing |
| [118th Congress activity report](https://ethics.house.gov/wp-content/uploads/2025/01/Summary-of-Activities-118th.pdf) | Approvals: more than 1,805 in 2023, over 2,500 in 2024 |
| [Ethics statement, 2014](https://ethics.house.gov/press-releases/statement-chairman-and-ranking-member-committee-ethics-regarding-disclosure-privately/) | How these filings overlap with annual financial disclosure reports |
| [CRS RS22566](https://www.everycrsreport.com/reports/RS22566.html) | Summary of the 2007 rule changes |
| [Howard Center project](https://www.ire.org/2025/09/30/student-built-database-shows-lawmakers-skirting-travel-rules/) | How 17,000 trips, 2012 to 2023, were OCRed with Textract and cleaned; no bulk download found |
| [Congressional Travel Explorer](https://cnsmaryland.org/interactives/fall-2024/congressional_travel_explorer/trip/500017485.html) | Howard Center web app for those trips; 403 to curl, contents unverified |
| [LegiStorm trips](https://www.legistorm.com/trip/about/section/about.html) | Commercial trip database; 403 to curl, coverage unverified |

## Access

Best route: take the nine yearly ZIPs for the index (easy: 590 KB in all), then fetch each PDF by `DocID`. The PDFs are about 39 GB, and many are scans.

| Channel | Result | Notes |
|---|---|---|
| [Overview panel](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewReport) | 200, HTML | Fragment loaded by the landing page. Lists the ZIPs, 2018 to 2026 |
| [Yearly ZIP](https://disclosures-clerk.house.gov/public_disc/gift-pdfs/2026Travel.zip), `/public_disc/gift-pdfs/{year}Travel.zip` | 200 for 2018 to 2026, 1 to 119 KB each; 404 for 2007, 2012, 2016, 2017 and 2027 | Index only, no PDFs, despite the folder name. Each holds `{year}Travel.txt` (tab, header, CRLF, UTF-8 with BOM) and `{year}Travel.xml`. 10,162 rows, 10,027 `DocID`s |
| [Search](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewSearch), `POST /GiftTravelFilings/ViewSearchResult` | 200, HTML table | With no criteria it returns everything: 9,993 rows, 7.1 MB, 34 to 38 s, no paging. Gives the PDF path and an `(Amendment)` mark; lacks state and district. No JSON or export found |
| [PDF](https://disclosures-clerk.house.gov/gtimages/ST/2026/600009403.pdf), `/gtimages/{ST or MT}/{Year}/{DocID}.pdf` | 200 for all 124 sampled from the search | `MT` is mostly Members' own trips, `ST` staff. The ZIP does not say which: use the search, or try both. Mean 3.9 MB, median 3.0 MB, largest 28 MB |
| PDFs before 2020 | 404 | Nine `DocID`s from 2012 to 2019 tried |
| Archived ZIPs [2007 to 2011](http://web.archive.org/web/20170701id_/http://clerk.house.gov/public_disc/gift-pdfs/2007Travel.ZIP), [2012 to 2019](http://web.archive.org/web/20200804193508id_/https://disclosures-clerk.house.gov/public_disc/gift-pdfs/2012Travel.ZIP) | 200, 35 to 133 KB each | Same 11 fields; change the year in the URL. 25,484 rows, 19,843 `DocID`s; 29,794 with the live files. 2012 to 2019 captured 2020-08-04 |
| [Archived PDFs](http://web.archive.org/web/20210528082743id_/https://disclosures-clerk.house.gov/gtimages/MT/2016/500015102.pdf) | 200 for the one tried | Patchy; total coverage unverified |
| [ProPublica mirror](https://projects.propublica.org/represent/privately-funded-travel) | 301 to `/represent/`, which returned 403 (Cloudflare) | Already a redirect in a 2025-05-08 capture. [Last good capture found](http://web.archive.org/web/20240710025637/https://projects.propublica.org/represent/privately-funded-travel), 2024-07-10, says records start in 2008 |

ZIP fields: `DocID`, `FilerName`, `MemberName`, `State`, `District`, `Year`, `Destination`, `FilingType`, `DepartureDate`, `ReturnDate`, `TravelSponsor`.

No rate limit or bot check met on the Clerk's site at about one request a second.

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Clerk: ZIPs, search, PDFs | [404](https://disclosures-clerk.house.gov/robots.txt) | [Clerk website policy](https://clerk.house.gov/PrivacyPolicy): content is public and "may be distributed or copied". Nothing on scripts. The disclosure site's own policy link returns 404, so coverage is unverified | Use, with conditions |
| Internet Archive: old ZIPs, PDFs | [404](https://web.archive.org/robots.txt) | [Terms](https://archive.org/about/terms) of 2014-12-31, still current ([text without JavaScript](https://archive.org/metadata/ia-page-terms)): "scholarship and research purposes only", and "not to collect or store personal data about anyone". [Bot rules](https://archive.org/developers/bots.html) | Not by script: the files name Members and staff. Only the Archive's written agreement would change this |
| ProPublica, Howard Center, LegiStorm | Not read | Not read. The sites return 403 to scripts | Not by script |

Conditions for the Clerk's site:

- Credit the Office of the Clerk: the policy asks for the citation given on each page, and the gift travel pages give none.

The use limits in [5 U.S.C. 13107(c)](https://uscode.house.gov/us/usc/t5/s13107/) (such as no commercial use) concern financial disclosure reports. These filings are made under House Rule XXV, and neither the rule's clause 5(b) nor 2 U.S.C. 4712 sets use limits.

### Keys and accounts

None needed. The search form issues an anti-forgery token, but a POST without it also works.

### Difficulties

- **PDF volume:** 9,993 files, about 39 GB (33 to 45 GB, estimated from 124 sizes). At one request a second, about 3 hours plus transfer time.
- **Scans:** of 17 PDFs from 2020 to 2026, 5 had no usable text, 3 had text on one or two pages only, and 9 had a fuller text layer. Text can hold the printed form but not the answers ([example](https://disclosures-clerk.house.gov/gtimages/MT/2024/500028218.pdf)), so costs need OCR, including handwriting.
- **Line breaks in the TXT:** `TravelSponsor` holds bare line feeds, unquoted: 806 in the 2022 file, which splits its 1,592 rows into 2,398. Use the XML, or split on CRLF only.
- **Rows per filing:** 2019 and earlier files have one row per destination, so `DocID` repeats. From 2020 there is one row per `DocID`, with destinations joined by commas.
- **Year:** 2019 and earlier files go by travel year, later ones by filing year. 95 `DocID`s are in both a 2018 or 2019 file and a later one. Build PDF paths from the `Year` field, not the file name.
- **Index gaps:** 31 rows have no filer, dates or sponsor. 34 `DocID`s are in the ZIPs but not the search, and their PDFs all return 404.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Nightly (inferred): the 2020 to 2026 ZIPs were stamped 2026-12-20 08:19 GMT. 2018 and 2019 have not changed since 2026-07-21 |
| Publication lag | Median about two weeks from the return date to the PDF's `Last-Modified` (two samples of 60 or more). The form is due within 15 days of the trip |
| Amendments | `FilingType` is `Original` or `Amendment`. No field links an amendment to its original |
| Revised in place | Yes, in the index. Of 258 filings in both the August 2020 and the current 2020 file, 202 had a changed `District` (often `3` to `03`) and 134 a changed `MemberName` |
| Removed | Yes. The 2019 file had 2,054 `DocID`s in August 2020 and has 90 now. The Clerk [describes a six-year window](https://disclosures-clerk.house.gov/GiftTravelFilings/ViewReport). The oldest PDFs served date from 2020-01-06, so removal looks yearly (inferred) |
| Vintages | None published. Old versions only in the Internet Archive |
| Change detection | `If-Modified-Since` on the ZIP returned 304; a matching `If-None-Match` returned 200 |
