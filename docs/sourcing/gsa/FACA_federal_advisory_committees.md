# FACA Database (not collected)

Found through the [GSA FACA database page](https://www.gsa.gov/policy-regulations/policy/faca-overview/faca-database). Not in the lake yet.

One record is a federal advisory committee in one fiscal year, with linked members, meetings, costs, reports and subcommittees. Agency staff enter it, and GSA reviews it each year under the [Federal Advisory Committee Act](https://www.law.cornell.edu/uscode/text/5/part-I/chapter-10) of 1972.

Researched 2026-12-20; sizes, counts and status codes observed that day.

## Coverage and limitations

- **In**: every committee under the Act that existed [during any part of a fiscal year](https://www.law.cornell.edu/cfr/text/41/102-3.175). FY2025 has 1,025 committees from 53 agencies; 743 have status Chartered, 195 Terminated, 86 Administratively Inactive.
- **Out**: the [CIA and the Federal Reserve](https://www.law.cornell.edu/uscode/text/5/1003), [all-federal-employee and National Academy of Sciences committees](https://www.law.cornell.edu/uscode/text/5/1001) and [other exempt groups](https://www.law.cornell.edu/cfr/text/41/102-3.40). No size or cost threshold was found.
- **Time**: agencies reported [on paper from 1972 and online from 1997](https://www.everycrsreport.com/reports/R44248.html). The current year is [draft until verified](https://webarchive.library.unt.edu/web/20130215155630id_/https://www.fido.gov/facadatabase/Documentation/PublicSystem.pdf).
- **Members**: anyone who served part of the year is listed, so counts exceed seats. `Member Designation` has five values: in FY2025, peer review consultant (50,156 of 91,133 rows), special government employee (28,590), representative (9,911), regular government employee (1,563) and ex officio (913). It was [first collected in FY2005](https://webarchive.library.unt.edu/web/20130215155703id_/https://www.fido.gov/facadatabase/Documentation/DFOSystem.pdf), and its [definitions date from FY2006](https://www.everycrsreport.com/reports/R44248.html). `Appointment Type` is who appointed the member.
- **Costs**: GAO found [about 29% of cost entries](https://docs.house.gov/meetings/GO/GO00/20210503/112523/HHRG-117-GO00-20210503-SD011.pdf) inconsistent with agency records, for 11 selected committees in FY2017-2018.
- **Optional fields**: [subcommittee detail is voluntary](https://www.everycrsreport.com/reports/R44248.html). Data entered for both parent and subcommittee is [counted twice](https://webarchive.library.unt.edu/web/20130215155703id_/https://www.fido.gov/facadatabase/Documentation/DFOSystem.pdf).
- **Joins**: use `Committee Number` across years. `Committee System ID` joins tables within a year but is reissued each year (3 IDs shared by FY2019 and FY2025, none between any other two years compared). No ID for a person: the FY2025 `Member id` is unique to each row.

## Links

| Link | Why |
|---|---|
| [FACA Database](https://www.facadatabase.gov/FACA/s/) | The site: a Salesforce JavaScript app; curl gets the same empty shell for every page |
| [Annual Comprehensive Review](https://www.gsa.gov/policy-regulations/policy/faca-overview/advice-and-guidance/faca-annual-comprehensive-review) | Who reports, when a year closes, which datasets GSA then posts |
| [FACA Help Page](https://www.facadatabase.gov/FACA/s/FACAHelpPage) | Terms and acronyms, according to UCS; needs JavaScript, content not read |
| [FACA dashboard](https://d2d.gsa.gov/report/federal-advisory-committee-act-faca-data) | Embedded Tableau of verified years; leaves out the current year. Export not tried |
| [ACR reports dashboard](https://d2d.gsa.gov/report/annual-comprehensive-review-acr-reports) | Cost and committee reports from FY2018; points to the site for FY1999-2017 |
| [Annual reports 1972-1998](https://www.facadatabase.gov/FACA/s/1972-1998-the-annual-reports) | The President's reports to Congress, as PDFs on the Salesforce share host; not opened |
| [data.gov entry](https://catalog.data.gov/dataset/federal-advisory-committee-act-faca-database-complete-raw) | CC0; last updated 2016-05-10; no file, links only to the site |
| [41 CFR part 102-3](https://www.law.cornell.edu/cfr/text/41/part-102-3) | GSA's rule; section 102-3.175 requires agencies to report to the database |
| [GSA cost bulletin, September 2022](https://www.gsa.gov/system/files/Cost_Bulletin_September_2022-Final.pdf) | Cost figures must match agency records; final updates by December 1 |
| [Committee officer manual, archived 2013](https://webarchive.library.unt.edu/web/20130215155703id_/https://www.fido.gov/facadatabase/Documentation/DFOSystem.pdf) | Field by field: committee, member, meeting, cost and subcommittee entry |
| [Public access manual, archived 2013](https://webarchive.library.unt.edu/web/20130215155630id_/https://www.fido.gov/facadatabase/Documentation/PublicSystem.pdf) | History of the system and the old download tables |
| [GAO-20-575](https://docs.house.gov/meetings/GO/GO00/20210503/112523/HHRG-117-GO00-20210503-SD011.pdf) | Cost accuracy and transparency review, 2020; House copy |
| [CRS R44248](https://www.everycrsreport.com/reports/R44248.html) | 2016: data limits, member designation definitions, FY2015 figures |
| [CRS R47984](https://www.everycrsreport.com/reports/R47984.html) | 2024: what the Act covers; 1,021 committees in FY2023 (the current file has 1,019) |
| [Bloomberg Law, 2025](https://news.bloomberglaw.com/daily-labor-report/trump-axes-expert-panels-at-historic-clip-defying-agency-advice-53) | About 160 committees eliminated in 2025, from preliminary data |
| [UCS guide](https://www.ucs.org/resources/using-faca-database) | October 2025 walkthrough of the site's search, report and dataset pages |

## Access

Yearly bulk files exist for FY1997-FY2025. FY2018-FY2025 download directly (15 files, 163 MB). FY1997-FY2017 sit behind Salesforce share links; no file has been fetched through them.

| Channel | Result | Notes |
|---|---|---|
| [FACA Datasets page](https://www.facadatabase.gov/FACA/s/FACADatasets) | 200, 61 KB HTML shell | No links in the plain HTML. The app's own calls list 60 files: 15 on this host, 45 on `gsa-geo.my.salesforce.com` |
| Yearly zips, FY2018-FY2025 | 200, 1.6 to 11.0 MB each | `https://www.facadatabase.gov/FACA/cms/delivery/media/<content key>`: [2018](https://www.facadatabase.gov/FACA/cms/delivery/media/MCKMDUNA5OURCBDK3ISET4MLCYHI), [2019](https://www.facadatabase.gov/FACA/cms/delivery/media/MCISIL2CTBSNATDJ74UGFH3QD7AI), [2020](https://www.facadatabase.gov/FACA/cms/delivery/media/MCG2YVBGAGY5G7PC2DH7ASLGQKHM), [2021](https://www.facadatabase.gov/FACA/cms/delivery/media/MCUR4RD5GDXVDL3AKQSPHK2VDSRU), [2022](https://www.facadatabase.gov/FACA/cms/delivery/media/MC5IDRUU23LNGIHGFPDM5LE6BSXA), [2023](https://www.facadatabase.gov/FACA/cms/delivery/media/MCGTZ5Q2MREJHIPEGVSF6NDWBACA), [2024](https://www.facadatabase.gov/FACA/cms/delivery/media/MC26WBG4KRWBHJLONR737TH5BLWM), [2025](https://www.facadatabase.gov/FACA/cms/delivery/media/MCD2XWW7Y4GNAH5JG2IG36BGNSDU). 11 tables: agencies, committees, meetings, members, reports, interest areas, subcommittees. FY2025: 6,777 meetings, 88,459 committee members, 2,674 subcommittee members |
| Member lists, FY2019-FY2025 | 200, 7.6 to 21.7 MB each | Same URL pattern: [2019](https://www.facadatabase.gov/FACA/cms/delivery/media/MCLY6DCUFOVRDYFHHZJKTVCHCMYI), [2020](https://www.facadatabase.gov/FACA/cms/delivery/media/MCFQZ7ETAIQ5D43LFYLKKKVBNOD4), [2021](https://www.facadatabase.gov/FACA/cms/delivery/media/MCTABPL2EZJVBYPJZD4IZEZXIYTM), [2022](https://www.facadatabase.gov/FACA/cms/delivery/media/MCTCDP7JKHPJBPBK5RT3TCUKOX6Q), [2023](https://www.facadatabase.gov/FACA/cms/delivery/media/MC6A6F6MH2QJAM7F3N2QZTTM6MXU), [2024](https://www.facadatabase.gov/FACA/cms/delivery/media/MCXSTPUMS3GRDL7HXI5ZEOQGFN2E), [2025](https://www.facadatabase.gov/FACA/cms/delivery/media/MCEDYODT4J4ZFGJLRIWWIL4I5US4). Committee and subcommittee members in one table: 91,133 rows, 22 columns in FY2025 |
| Older files: FY1997-FY2017, all-years FY1997-FY2017, and the FY2018 member list | Listed; download unverified | `https://gsa-geo.my.salesforce.com/sfc/p/#<org>/a/<id>/<token>`. The FY2017 zip's share page returned 200 to curl (a GET, then the form POST its script makes), with no login, CAPTCHA or terms in the HTML. The viewer app it loads, called directly, returned 401 (`no session`), so we stopped there. No file fetched |
| [Internet Archive index](https://web.archive.org/cdx/search/cdx?url=facadatabase.gov/datasets/&matchType=prefix&filter=statuscode:200&collapse=urlkey&fl=timestamp,original,mimetype,statuscode,length&limit=300) | 200 | Zips and member CSVs for every year FY1997-FY2016, plus a 102 MB all-years zip. Opened [FACAData1997.zip](https://web.archive.org/web/20170726124918id_/https://www.facadatabase.gov/datasets/FACAData1997.zip) (3.6 MB, one Access `.mdb`) and [FACAMemberList1997.csv](https://web.archive.org/web/20161203103430id_/http://facadatabase.gov/datasets/FACAMemberList1997.csv) (12.3 MB, 36,586 rows). No FY2017 |
| [Public search](https://www.facadatabase.gov/FACA/apex/FACALightningSearch) | 200, form postback | Committees, one request per year, 90 columns: 963 rows for FY1997, 853 for FY2026, 4 so far for FY2027. Members come at most 2,000 rows a page |
| API | None documented | The app's JSON endpoint, `/FACA/s/sfsites/aura`, works without a login |

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| `www.facadatabase.gov`: files, search, app endpoint | [Allows](https://www.facadatabase.gov/robots.txt) | [CC0](https://catalog.data.gov/dataset/federal-advisory-committee-act-faca-database-complete-raw) on GSA's data.gov entry (2016). Nothing on scripts | Use |
| `gsa-geo.my.salesforce.com`: share links | [Disallows](https://gsa-geo.my.salesforce.com/robots.txt) all but Googlebot | Same CC0 entry, which names only the main site. No access policy: [Salesforce's site terms](https://www.salesforce.com/company/legal/sfdc-website-terms-of-service/) cover sites that link to them, and the share page does not | Use |
| `web.archive.org`: copies to FY2016 | [404](https://web.archive.org/robots.txt) | [Terms of Use](https://archive.org/about/terms): research only, and "not to collect or store personal data about anyone" | Not by script: the files name committee members |

Nothing has to be followed on the two GSA routes. [GSA's website policies](https://www.gsa.gov/website-information/website-policies) say a citation and link back are "much appreciated". The Archive also asks [automated clients](https://archive.org/developers/bots.html) to name their tool, version and AI model, and to honour 429 responses.

### Keys and accounts

None needed.

### Difficulties

- File extensions lie; detect by content. In the FY2021 and FY2022 zips most `.csv` files are Excel workbooks; FY2024 and FY2025 zips are all `.xlsx`; the item titled `FACAMemberList2025.csv` is `.xlsx`. The FY2024 member list is pipe-delimited with bare carriage returns as line ends.
- Real CSVs are ASCII or Windows-1252 with `M/D/YYYY` dates. Workbooks store dates as Excel serial numbers, and several FY2025 sheets are padded with blank rows.
- In the FY2025 committee workbook the table starts at column AC, after 28 empty columns.
- File and column names change between years. The committee table has 120 named columns in FY2018, 125 in FY2023 and 121 in FY2025.
- In the member lists the committee number is blank on most subcommittee rows (2,340 of 2,674 in FY2025). The zip tables carry `Committee System ID` on every row instead.
- `Committee Detail No` is unique within each meeting, member and report file.
- The FY2019 zip has 9 tables and no members; use the FY2019 member list.
- Finding a new year's content key takes about 5 of the app's internal calls, which carry build identifiers that will change with releases (inferred).
- FY1997-FY2017 depend on the share links. Their viewer is JavaScript and refuses calls made outside a page session, so expect to need a browser. The direct file URL is unverified.

On `www.facadatabase.gov` no bot check or rate limit was met in about 100 requests. Files send `Last-Modified` and no `ETag`; `If-Modified-Since` returned 304; range requests are ignored.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Bulk files yearly, after the [annual review](https://www.gsa.gov/policy-regulations/policy/faca-overview/advice-and-guidance/faca-annual-comprehensive-review). Search is live: FY2026 rows were updated in December 2026 |
| Publication lag | GSA says data closes each spring for the prior fiscal year. Current zips are dated 2025-04-07 (FY2023), 2026-05-12 (FY2024) and 2026-09-02 (FY2025), 11 to 19 months after year end |
| Revised in place | Yes. The FY2022 zip was [9.3 MB, dated 2024-04-08](https://web.archive.org/web/20240824143435id_/https://www.facadatabase.gov/FACA/cms/delivery/media/MC5IDRUU23LNGIHGFPDM5LE6BSXA) and is now 4.2 MB, dated 2024-12-02, at the same URL |
| Removed | Terminated committees stay in the year's file with a status. Removal of rows is unverified |
| Vintages | None published; one file per fiscal year, overwritten |
