# RCL: Register of Consultant Lobbyists (cache only)

Found through the [register search](https://orcl.my.site.com/CLR_Search) and its [index of bulk files](https://orcl.my.site.com/CLR_Annual_Returns_Downloads), linked from the [registrar's GOV.UK page](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists).

Raw lake target: `duckdata.raw.orcl.rcl`, no tables yet. `dd-scrape orcl rcl fetch` downloads into `.cache/raw/orcl/rcl/<run>/` ([Access](#access)); nothing is parsed or landed.

One record is a registrant's quarterly return: the clients it lobbied UK ministers or permanent secretaries for, or a nil statement. Consultant lobbyists file it under [Part 1 of the Lobbying Act 2014](https://www.legislation.gov.uk/ukpga/2014/4/part/1), in force since 1 April 2015. Each registrant also has a profile.

## Coverage and limitations

- **In:** VAT-registered businesses paid to communicate personally, orally or in writing, for someone else with a UK minister, permanent secretary or one of [eight equivalent posts](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1) about legislation, policy, contracts, grants, licences or any other government function, wherever either side is ([section 2](https://www.legislation.gov.uk/ukpga/2014/4/section/2)). Registrants each year: [below](#registrants-at-31-march).
- **Out:** employees lobbying for their employer, representative bodies lobbying incidentally for their members, staff of foreign governments and international organisations, lobbying incidental to a mainly non-lobbying business, and communications required by law ([Schedule 1](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1)). Contact with special advisers, private secretaries or departments, and anything the client sends, even if the lobbyist drafted it ([2015 guidance, 4.3](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf)). Devolved, local and EU government ([2015 joining guide](https://www.gov.uk/guidance/joining-the-register-of-consultant-lobbyists)).
- **Share of lobbying:** the Ethics and Integrity Commission [heard that the register covers 4-6% of lobbying](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/). It cites research finding 4% of the organisations in departmental disclosures on the register, and puts consultant lobbyists at about 20% of UK lobbyists (paragraph 17; the studies behind it not read).
- **Threshold:** registration for VAT, compulsory above [£82,000 in 2015-16, £83,000 in 2016-17, £85,000 from April 2017 and £90,000 from April 2024](https://www.gov.uk/government/publications/vat-notice-7001-should-i-be-registered-for-vat/vat-notice-7001-supplement--2). Smaller firms that have not registered voluntarily are out, and so in effect are non-UK lobbying firms ([EIC, paragraph 18](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/)).
- **Content:** a return names clients only ([section 5](https://www.legislation.gov.uk/ukpga/2014/4/section/5)): no count, date, subject, official lobbied or fee ([2015 guidance, 3.3](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf)). A client is listed for a quarter with lobbying or with payment, so one piece of work can appear in two quarters; a retainer alone does not count. The Registrar may withhold a client name in isolated cases (same, 5.2).
- **Nil returns:** a quarter without paid lobbying gets a nil statement ([section 5(5)](https://www.legislation.gov.uk/ukpga/2014/4/section/5)), and the Registrar lets firms register before any lobbying as a precaution ([accounts 2021-22](https://assets.publishing.service.gov.uk/media/63529cfe8fa8f554c876f7fa/CCS207_CCS0221089028-001_RoCL-Statement-of-Accounts-2021-22_Web-Accessible-2.pdf)). In January-March 2026, 180 consultancies named 1,107 distinct clients in the bulk CSV, against 247 registrants at 31 March (counted 2026-12-21).
- **Start:** the duty to register applies from 1 April 2015 ([section 1](https://www.legislation.gov.uk/ukpga/2014/4/section/1)) and the register opened on 25 March 2015 ([accounts 2014-15](https://assets.publishing.service.gov.uk/media/5a80bb95ed915d74e33fc18a/20150914_RoCL_Statement_of_Accounts_2014-15__Print_version___1_.pdf)). A first return covers the 3 months before the application ([section 4(3)-(4)](https://www.legislation.gov.uk/ukpga/2014/4/section/4)), which is why returns begin in January-March 2015 (inferred).
- **Growth:** registrants rose from 152 to 194 in 2021-22, which the Registrar puts down partly to awareness work and investigations, after July 2021 guidance clarified who must register and the incidental-lobbying exception ([accounts 2021-22](https://assets.publishing.service.gov.uk/media/63529cfe8fa8f554c876f7fa/CCS207_CCS0221089028-001_RoCL-Statement-of-Accounts-2021-22_Web-Accessible-2.pdf)).
- **Leavers:** the Registrar may mark an entry as no longer lobbying or remove it ([section 6(6)](https://www.legislation.gov.uk/ukpga/2014/4/section/6)), and need not publish former registrants ([section 7(2)](https://www.legislation.gov.uk/ukpga/2014/4/section/7)).
- **Quality:** entries are self-declared. The Registrar contacts registrants with more than two nil returns in a row, checks that clients are named consistently and reviews ministers' and permanent secretaries' meetings data against the register. It issued 4 notices of intent to impose a civil penalty in 2025-26 and 12 in 2024-25 ([accounts 2025-26](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2025-to-2026/office-of-the-registrar-of-consultant-lobbyists-statement-of-accounts-2025-26-html)). The 2015-16, 2018-19 and 2019-20 statements name each firm fined and the amount (£150 to £2,000); from 2020-21 they give totals only, and 2020-21 to 2023-24 say the details are on the Registrar's website, which returns 403. A firm may [appeal a penalty or an information notice](https://www.gov.uk/guidance/appeal-against-a-civil-penalty-notice-issued-by-the-registrar-of-consultant-lobbyists) to the First-tier Tribunal (General Regulatory Chamber).
- **Joins:** companies give their [registered number](https://www.legislation.gov.uk/ukpga/2014/4/section/4); profiles also showed a [VAT number in 2015](https://www.gov.uk/government/publications/register-of-consultant-lobbyists). In the CSVs, clients have a name and no identifier; only a client profile's URL carries a Salesforce Id. Departments publish [ministers' meetings](https://www.gov.uk/guidance/how-to-publish-ministerial-gifts-hospitality-travel-and-meetings) quarterly as CSV, naming the organisations met. The Registrar's office finds them hard to reconcile with the register: thin detail, differing organisation names, different scope, late releases ([EIC, paragraph 24](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/)).
- **Coming break:** on 16 December 2026 the government said it would [require subject matter and ultimate intended beneficiary by regulations](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html), review the posts equivalent to permanent secretary, and later replace the register with an activity-based one. No dates are given.

### Beyond the bulk CSVs

The bulk CSVs give client names by quarter, 2023 Q1 to 2026 Q1, and a name, type and `CreatedDate` per registrant. What else the publisher shows, checked live 2026-12-21:

| What | Official source | In the lake? |
|---|---|---|
| Entry details ([section 4](https://www.legislation.gov.uk/ukpga/2014/4/section/4)): registered since, address, company number, website, code-of-conduct answer, directors, partners or officers with roles, Notes; for leavers, the date they ceased lobbying | [Lobbyist profile](https://orcl.my.site.com/CLR_Public_Profile?id=0012400001Ph7WZAAZ), one GET per id, about 317 | Not yet: in the cache (`lobbyists/`), not parsed. In no CSV, and the company number is the only key to Companies House. `Registered since` is not `CreatedDate`: 21 October 2016 against 2017-11-28 for AA Access Partnership |
| Client lists, January-March 2015 to October-December 2022 | Lobbyist profiles, one postback per earlier quarter; or [client profiles](https://orcl.my.site.com/CLR_Client_Profile?Id=a082400000sXEFVAA4), every quarter of one client in one GET, about 6,400 | Not yet: in the cache (`quarters/`, `clients/`), not parsed. The only official source for these years that answers (the workbooks return 403). A client profile adds the client's Salesforce Id; it names lobbyists without ids |
| April-June and July-September 2026 | Lobbyist profiles: `Current client list (July to September 2026)`, with `April to June 2026` among the earlier lists | Not yet: in the cache, not parsed. The index links CSVs up to January-March 2026, so CSVs alone run two or more quarters behind the register |
| Leavers and the ids that reach profiles | [Register search](https://orcl.my.site.com/CLR_Search?tab=1): 317 lobbyists, against 256 rows in the current register CSV; leavers are marked deactivated | Not yet: in the cache (`search/`), not parsed. Ids cannot be counted through, as an unknown id returns the login page. A leaver's profile stays up: Aequitas International Limited, ceased 26 September 2025, is in none of the 17 CSVs |
| Registers and returns, 2015 to 2022: 8 yearly and 32 quarterly workbooks | [Previous versions of the register](https://orcl.my.site.com/CLR_Annual_Returns_Downloads), files on the main site | No: the main site returns 403, `robots.txt` included. Fields unverified |
| Registrants at 31 March, penalty notices, penalties in pounds (named firms in 2015-16, 2018-19 and 2019-20) | Statements of accounts | Not in the lake; the PDFs are in the cache (`accounts/`), and the counts copied into the table below |
| Who ministers met | Departments' [quarterly meetings CSVs](https://www.gov.uk/guidance/how-to-publish-ministerial-gifts-hospitality-travel-and-meetings) | No: many other publishers, so a dataset of its own, with no sourcing page yet. The Registrar reviews them against the register ([accounts 2025-26](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2025-to-2026/office-of-the-registrar-of-consultant-lobbyists-statement-of-accounts-2025-26-html)) |

### Registrants at 31 March

From the Registrar's statements of accounts on GOV.UK. A dash: the statement gives no count of notices of intention to impose a civil penalty. No 2016-17 statement was found on GOV.UK.

| 31 March | Registrants | Notices in the year | Statement |
|---|---|---|---|
| 2015 | 41 | – | [2014-15](https://www.gov.uk/government/publications/the-registrar-of-consultant-lobbyists-statement-of-accounts-2014-to-2015) |
| 2016 | 116 | – | [2015-16](https://www.gov.uk/government/publications/the-registrar-of-consultant-lobbyists-statement-of-accounts-2015-to-2016) |
| 2017 | 123, unverified | – | [2017-18](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2017-to-2018): "by the end of the following financial year", after the 2015 opening |
| 2018 | 132 | – | [2017-18](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2017-to-2018) |
| 2019 | 140 | – | [2018-19](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2018-to-2019) |
| 2020 | 143 | 10 | [2019-20](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2019-to-2020--2) |
| 2021 | 152 | 37 | [2020-21](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2020-to-2021) |
| 2022 | 194 | 9 | [2021-22](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2021-to-2022) |
| 2023 | 209 | 18 | [2022-23](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2022-to-2023) |
| 2024 | 213 | 19 | [2023-24](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2023-to-2024) |
| 2025 | 240 | 12 | [2024-25](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2024-to-2025); the [EIC](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/) gives 249 (chapter 2, paragraph 3) |
| 2026 | 247 | 4 | [2025-26](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2025-to-2026) |

Against the yearly CSVs: `2023 yearly report` has 213 rows, the 31 March 2024 count; `2025 yearly report` has 251, against 247, with its latest `CreatedDate` 2026-03-27.

## Links

| Link | Why |
|---|---|
| [Registrar's website](https://registrarofconsultantlobbyists.org.uk/) | Official landing page; 403 to curl on 2026-12-20, so not read |
| [Guidance, December 2025](https://registrarofconsultantlobbyists.org.uk/wp-content/uploads/2025/12/2025-12-17-Guidance-2025-300kb-.pdf) | Latest registration and returns guidance found; 403 to curl, not read |
| [Registrar's FAQ](https://registrarofconsultantlobbyists.org.uk/?p=396) | Questions on registering and returns; 403 to curl, not read |
| [GOV.UK organisation page](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists) | Annual accounts and the memorandum with the Cabinet Office |
| [Withdrawn GOV.UK register page](https://www.gov.uk/government/publications/register-of-consultant-lobbyists) | 2015 list of what a profile page shows; names the original register host |
| [Withdrawn GOV.UK joining guide](https://www.gov.uk/guidance/joining-the-register-of-consultant-lobbyists) | 2015 plain-language rules: quarter dates, nil returns, details to supply |
| [Guidance, November 2015](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf) | Superseded; registration fields, client naming rules, nil-return wording |
| [Lobbying Act 2014, Part 1](https://www.legislation.gov.uk/ukpga/2014/4/part/1) | Sections 2, 4, 5 and 7: who registers, entry fields, returns, publication |
| [Schedule 1](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1) | Exceptions, meaning of payment, posts equivalent to permanent secretary |
| [SI 2015/379](https://www.legislation.gov.uk/uksi/2015/379/made) | Registration Regulations: application fields, form of return, charges |
| [Accounts 2025-26](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2025-to-2026/office-of-the-registrar-of-consultant-lobbyists-statement-of-accounts-2025-26-html) | Registrant count and the checks made on returns and client names |
| [Statements of accounts, from 2014-15](https://www.gov.uk/search/all?organisations%5B%5D=office-of-the-registrar-of-consultant-lobbyists&order=updated-newest) | Registrants at 31 March each year, penalty notices, guidance changes |
| [VAT Notice 700/1 supplement](https://www.gov.uk/government/publications/vat-notice-7001-should-i-be-registered-for-vat/vat-notice-7001-supplement--2) | VAT registration threshold by year, which sets who must register |
| [Ethics and Integrity Commission report, July 2026](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/) | Official review: share of lobbying covered, exceptions, reconciling with meetings data |
| [Government response, December 2026](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html) | Planned new fields and replacement of the register |
| [How to publish ministers' meetings](https://www.gov.uk/guidance/how-to-publish-ministerial-gifts-hospitality-travel-and-meetings) | Departments' quarterly meetings CSVs, the nearest record of who was lobbied |

## Access

Scrape the register at [orcl.my.site.com](https://orcl.my.site.com/CLR_Search), a Salesforce site open to plain HTTP clients: its search links a profile for each listed lobbyist and client, and the profiles hold client lists per quarter from January-March 2015 to July-September 2026. The bulk files are easier but have gaps: CSVs for 2023 to 2026 Q1 download freely, four of them nearly empty, and the 2015-2022 workbooks sit on the main site, which returned 403. April-June 2023 is complete in neither: its CSV has 10 rows, and no profile lists the quarter.

`dd-scrape orcl rcl fetch` downloads into `.cache/raw/orcl/rcl/<run>/`, one request at a time 1 s apart, each file gzipped and stamped with `Last-Modified`, or `Date` where there is none:

- at the top, the index page, the current register CSV and the 16 bulk CSVs, named by the `Content-Disposition` file name (`Quarter One 2026`, `2025 yearly report`);
- `accounts/`: the statements of accounts, as GOV.UK's search listing, each statement's content item and its PDFs;
- `search/`: the search pages, 7 of lobbyists and 128 of clients;
- `lobbyists/` and `clients/`: every profile the search links, with the later pages of their cut tables in `postbacks/` and the client ids that redirect to the login page in `withheld/`;
- `quarters/`: each lobbyist's earlier client lists, one postback a quarter.

On 2026-12-21: 13,893 requests, all but 42 to the register host, over 5.3 hours (half of them the 6,716 quarter pages), no retries; 13,898 files, 575 MB gzipped, 1.0 GB unzipped. `--resume` continues a run that stopped, asking only for what it does not hold. Nothing is parsed or landed yet.

| Channel | Result | Notes |
|---|---|---|
| [Previous versions of the register](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | 200, HTML, 54 KB | Index of all bulk files: one register and four quarterly returns per year, 2015 to 2025, plus 2026 Q1. Served from Cloudflare's cache (`s-maxage=600`): `Last-Modified` is when the cached copy was made, up to 10 minutes old |
| Bulk CSV, 2023 to 2026 Q1, e.g. [2026 Q1](https://orcl.file.force.com/sfc/dist/version/download/?oid=00D24000000JWyS&ids=068P2000018EOGi&d=%2Fa%2FP200000Biupl%2FrEm114JF73d3F2jVntUzKDk1PShm7aag7Rbtgscis4I&asPdf=false) | 16 of 16 returned 200, 0.5 MB in all | Layout in [Format](#bulk-csvs). No `Last-Modified` or `ETag`; the period is only in the `Content-Disposition` file name, e.g. `Quarter%20One%202026.csv`. Take URLs from the index page |
| Bulk XLSX, 2015 to 2022: `registrarofconsultantlobbyists.org.uk/wp-content/uploads/...` | 403 | 40 files linked from the index page; not collected (see below) |
| [Current register CSV](https://orcl.my.site.com/bg_CurrentYearsRegister) | 200, 14 KB, 256 rows | `ORCL-CurrentRegister2026.csv`: `Name`, `Type`, `CreatedDate` (2015-03-25 to 2026-12-09); no clients or ids. Cached like the index page: `Last-Modified` is when the cached copy was made, up to 10 minutes before the request |
| [Register search](https://orcl.my.site.com/CLR_Search) | 200, HTML, 223 to 283 KB a page | Lobbyists (`tab=1`): 317 counted, 316 linked, 60 marked deactivated. Clients (`tab=2`): 6,400 counted, 6,237 linked; an APPG's row adds who funds it. 50 a page; later pages are postbacks. Filter by GET: `/CLR_Search?consultancy=ltd&tab=1`, `/CLR_Search?client=union&tab=2`. No export |
| Lobbyist profile, e.g. [AA Access Partnership](https://orcl.my.site.com/CLR_Public_Profile?id=0012400001Ph7WZAAZ) | 200, HTML, 63 to 224 KB | `/CLR_Public_Profile?id=<18-character id>`: registered since, address, company number (303 of 316), website, code of conduct, Notes, officers with roles (50 a page, up to 997 partners), the date a leaver ceased (60), and the latest client list (20 a page). Each earlier quarter is a postback; 13 officer lists and 11 client lists ran past one page |
| Client profile, e.g. [10:10](https://orcl.my.site.com/CLR_Client_Profile?Id=a082400000sXEFVAA4) | 200, HTML, 53 to 205 KB; 75 ids 302 | `/CLR_Client_Profile?Id=<18-character id>`: every quarter with its lobbyists in one GET. Lobbyists are named without ids or links. 75 linked ids redirect to `CLR_Login_Page`, 3 of them named `(old) ...` |
| [Statements of accounts](https://www.gov.uk/api/search.json?filter_organisations=office-of-the-registrar-of-consultant-lobbyists&filter_format=corporate_report&fields=link&fields=title) | 200, JSON; 12 PDFs, 0.4 to 3.2 MB | GOV.UK's search API lists 11 statements, 2014-15 to 2025-26, none for 2016-17; the content API (`/api/content/<path>`) gives each one's attachments, PDFs on `assets.publishing.service.gov.uk`. 2015-16 has a web and a print PDF |
| API | None found | Pages are server-rendered Visualforce; postbacks return XHTML, not JSON |
| [Main site](https://registrarofconsultantlobbyists.org.uk/) | 403, 118 bytes | Load balancer refusal for both `curl` and `data-research-bot/1.0`, `robots.txt` included (2026-12-21). Web search results suggest quarterly Excel files there up to 2026 Q2 (unverified) |
| Old register host: [registerofconsultantlobbyists.force.com](https://registerofconsultantlobbyists.force.com/CLR_Search) | 404 | Still linked from [GOV.UK](https://www.gov.uk/government/publications/register-of-consultant-lobbyists) |

### Policy

[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/): reuse allowed with attribution.

### Keys and accounts

None needed.

### Difficulties

- Four bulk CSVs are incomplete: 2023 Q2 (10 rows), 2023 Q3 (31), 2024 Q4 (24) and 2025 Q1 (43), against 749 to 1,330 in the others. 5654 & Company has no rows in 2024 Q4 or 2025 Q1; its profile lists 28 and 25 clients.
- April-June 2023 is in no profile: none of the 316 lobbyists lists the quarter, including two that are in that quarter's 10-row CSV, and no client profile shows it. No complete source for the quarter was found.
- Every table is paged (`Displaying 51-100 of 6400.`). A postback needs the session's cookie, the three `com.salesforce.visualforce.ViewState*` fields, `AJAXREQUEST=_viewRoot`, the form's id and its link's id; it answers with that table's panel only. Replaying them with a plain HTTP client worked.
- Ids are Salesforce ids: collect them from the search pages, not by counting. An unknown id returns 200 with the login page.
- The search counts rows its pages leave out: 317 lobbyists counted against 316 linked, 6,400 clients against 6,237. Client profiles miss clients the search does not link: 116 of the 1,341 names on the lobbyists' July-September 2026 lists have no client profile of that name, ignoring case (`Bupa` on Westminster Policy Partners' list; the search finds only `BUPA UK`). The lobbyists' own lists are the complete route.
- The lobbyist list holds 60 names absent from the current CSV, shown as deactivated, each with the date it ceased. Leavers whose entries were removed ([section 7(2)](https://www.legislation.gov.uk/ukpga/2014/4/section/7)) are not listed, so their ids are unknown (how many, unverified).
- A lobbyist's list and a client's profile can name the same client differently (`KEOGHS LLP`, `Keoghs LLP`). The CSVs join to profiles on name only. Some profiles list a quarter twice, and some CSVs repeat rows (14 in 2025 Q4).
- No rate limit or bot check met over 13,851 requests to the register host on 2026-12-21, one at a time, about 1.5 s apart.

### Not collected

- The 2015-2022 workbooks: the main site refuses every path with 403, `robots.txt` included. That is a restriction, recorded here and not worked around; the lobbyists' profiles cover those years.
- The client profiles that redirect to the login page: they are not public.
- The HTML versions of the statements of accounts, and the `.ods` "supporting CSV data" of 2018-19 and 2019-20: they repeat the PDFs' tables (the sheets are named by PDF page, e.g. `Income_(p36)`; read from copies fetched 2026-12-21).
- Named civil penalties after 2019-20: the statements point to the Registrar's website, which returns 403. Restriction recorded, not worked around.
- Tribunal decisions on appeals against the Registrar's penalties and information notices: the official record is The National Archives' [Find Case Law](https://caselaw.nationalarchives.gov.uk/), whose `robots.txt` disallows `ClaudeBot`, `anthropic-ai` and `Claude-Web` (rechecked 2026-12-21), so it was not queried. Whether any decision under the Lobbying Act 2014 exists is unverified; a person can search it by hand.
- The [Foreign Influence Registration Scheme public register](https://www.gov.uk/government/publications/foreign-influence-registration-scheme-registration-and-public-register) (Home Office, National Security Act 2023 Part 4): foreign-directed political influence, lobbying of ministers and officials among it, which this register leaves out. A separate dataset and publisher, with no sourcing page yet; where the register is hosted and in what format, unverified.
- The [Scottish Lobbying Register](https://lobbying.scot/) (Scottish Parliament, Lobbying (Scotland) Act 2016): lobbying of MSPs and Scottish ministers, which this register leaves out, with subject, date and who was lobbied. A separate dataset and publisher, with no sourcing page yet; its `robots.txt` allows all, and its content and exports were not looked at.
- Departments' CSVs of ministers' and permanent secretaries' meetings: each department publishes its own, so they are a separate dataset, with no sourcing page yet ([how they are published](https://www.gov.uk/guidance/how-to-publish-ministerial-gifts-hospitality-travel-and-meetings)).

Observed 2026-12-20; the bulk downloads, the profiles, the search and the main site's 403 rechecked 2026-12-21. At 07:10Z that day the index still linked the same 56 files, 2026 Q1 was byte-identical to the cache and the lobbyist search linked the same 316 ids.

## Format

Measured on the cache run `20261221T011751Z`, whose 17 CSVs are byte-identical to those of run `20261221T010549Z`. No documentation of the files or pages was found: names are the headers and headings as written.

### Bulk CSVs

| File | Columns | Rows | Order |
|---|---|---|---|
| `Quarter <One-Four> <YYYY>`: 13 files, 2023 Q1 to 2026 Q1 | `Consultancy Name`, `Client name` | 10 to 1,330; 9,976 in all | Consultancy name descending, ignoring case; a firm's rows are together |
| `<YYYY> yearly report`: 2023, 2024, 2025 | `Name`, `Type`, `CreatedDate` | 213, 243, 251 | `CreatedDate` descending |
| `ORCL-CurrentRegister2026` | `Name`, `Type`, `CreatedDate` | 256 | `CreatedDate` descending |
| Index page | HTML: 12 `<details>` blocks, `The 2015 Register` to `The 2026 Register`, each a `Whole year download` link then links such as `Quarter One (January-March 2023)` | 56 links: 16 to `orcl.file.force.com`, 40 `.xlsx` to the main site | Year ascending |

- **Text:** UTF-8 without BOM, comma-delimited, LF, no final newline. Every row has the header's width; no empty cells, no cell spans lines, no `""` escapes. Double quotes appear only around a `Client name` holding a comma (up to 19 per file); consultancy names hold none.
- **Current register header:** the file opens with an empty line, then `    Name,Type,CreatedDate` with four leading spaces. polars skips the empty line by default but names the column `    Name`; `skip_rows=1` drops the header instead.
- **Values:** `Type` is `Company`, `Partnership`, `Individual` or `Other`. `CreatedDate` is `YYYY-MM-DD HH:MM:SS`, parses strictly with `%Y-%m-%d %H:%M:%S`, and has no zone (UTC or UK time, unverified). No file has an id or a period column: the period comes from the file name, the id of a file version from the index link's `ids`.
- **Client names:** a cell can name a body and its members, up to 253 characters (`UK Cryptoasset Business Council - members: a16z crypto, Andersen, …`): don't split on commas. Two-letter names (`EY`, `BP`, `BT`, `QA`, `HP`, `F1`) are real; one client is `.` (2023 Q3, Riverside Advisory Ltd).
- **Stray characters, client names only:** 6 cells with a leading, trailing or inner U+00A0 (2024 Q1 to 2026 Q1), one leading U+2060 (2026 Q1), 2 with double spaces. Other non-ASCII is ordinary: accents, `’`, `–`. Folding case and whitespace adds no duplicates within a file.
- **Duplicate rows:** 18 exact repeats: 1 in 2023 Q1, 2 in 2023 Q4, 1 in 2025 Q3 and 14 in 2025 Q4, all of those from Political Lobbying & Media Relations Limited.
- **Joins on name:** 30 of the 278 consultancy names in the quarterly files are in none of the three yearly files, 22 also not in the current register. Some differ only by case or suffix: `FULLBROOK STRATEGIES LIMITED` and `Fullbrook Strategies Limited`; `Limited` and `Ltd` for Principle Affairs, Brunswick Group Advisory and Capital Public Relations. 32 current-register names are not in the 2025 yearly file, and 27 of its names are not in the current register.

### Register pages

Server-rendered Visualforce HTML in UTF-8. A GET returns a whole page (`<!DOCTYPE HTML>`); a postback returns an XHTML fragment (`<?xml version="1.0"?>`) holding only the panels it changed, named in its `Ajax-Update-Ids` meta. Fields carry no labels of their own: read them by heading text and by the few named element ids below, because generated ids (`j_id77`) shift between page types.

| Cache path | What it is | Holds | Files |
|---|---|---|---|
| `search/lobbyists_NNN`, `search/clients_NNN` | Search page NNN: 001 is the GET and shows both listings' first page; later pages are postbacks showing one | Per row a name cell and a `See Profile for <name>...` link with an 18-character id: `CLR_Public_Profile?id=001…`, `CLR_Client_Profile?Id=a08…` (`id`, `Id`) | 7 and 128; 316 and 6,237 rows, no id repeated |
| `lobbyists/<id>` | Lobbyist profile | Entry details, officers, the current client list, links to earlier lists | 316 |
| `quarters/<id>_000` | The same profile fetched again to post back from | Visible text identical to `lobbyists/<id>` in all 316 | 316 |
| `quarters/<id>_<NNN>_<PPP>` | Postback answer: earlier client list NNN, page PPP | One panel, `previousReturns:<NNN-1>:…:clients` | 6,716, 421 of them later pages |
| `postbacks/<id>_<T>_<PPP>` | Postback answer: page PPP (from 002) of the profile's T-th counted table, from 0 | Officers (`affiliateRecordCount`, 120) or current clients (`clientRecordCount`, 16). T is 0 for officers where the current list is nil: go by the counter id | 136 |
| `clients/<id>` | Client profile | Every quarter's lobbyists | 6,162 |
| `withheld/<id>` | A linked client id that redirects | The `Location` alone: `…/CLR_Login_Page?startURL=%2FCLR_Client_Profile%3FId%3D<id>` | 75 |

- **Lobbyist profile fields:** the name in `<h1 class="page-header">`, as it is now. For leavers, `Ceased the business of consultant lobbying on` and a date (60). Under `<h3>` headings: `Alternative trading names` (99, free text), `Registered since` (all), and `Address`, a `<p>` of 4 to 9 lines split by `<br>`, with the country twice on 5. `Company Number` is in `span#j_id0:j_id1:companyNumberOutput` (304), and `Website` in `span#j_id0:j_id1:websiteOutput` as a link (173). The code-of-conduct answer follows its `<h4>`: `Yes` (108) or `No`. After a `Yes`, where the code can be inspected: a link on 79, empty on 28, a name on 1. `Notes`: `.` on 289, free text on 25 (renames, leaving and rejoining), absent on 2. Dates read `%-d %B %Y` (`21 October 2016`), except inside Notes (`07/04/2022`, `2026-06-30`). A profile has no registrant type, VAT number or client id.
- **Company numbers:** 246 are 8 digits and 34 are two letters and 6 digits. Leading zeros are often dropped: 20 have 7 digits and 2 have 6. One has 10 digits and one has a hyphen after its third digit. Pad to 8 before joining Companies House (inferred).
- **Officers:** the heading gives the registrant type. `Directors` (285), `Partners` (25) and `Executives` (2) match the CSV `Type` (Company, Partnership, Other) for every profile named in a CSV, and the 4 blank headings, with no officer table, are Individuals (3 of them named in a CSV). Rows are `Person` and `Role`: 7,344 in all, up to 997 on one profile. Roles as typed: `Partner` 6,453, `Director` 644, `SeniorManagingDirector&Partner` 116, `Company Secretary` 49, `Managing Director` 47, `Managing Partner` 21, `Shadow Director` 7, `ManagingPartner` and `Parner` 1 each, and 5 blank. 22 person-role pairs repeat within a profile.
- **Lobbyist client lists:** `Current client list (<quarter>)` is July-September 2026 on 258 profiles and an earlier quarter, back to January-March 2025, on 46. 12 profiles say `There are currently no published returns`. Earlier lists are links, newest first, labelled `April to June 2026`: 0 to 46 a profile, 6,295 in all. An answer names only its index, `previousReturns:<n>`, which is NNN-1 in all 6,716 files, so its quarter is the label of the NNN-th link on `_000`. An answer holds a table of 20 clients a page, a nil return (`No clients listed. During this quarter, <name> made no communications…`, 1,883) or `No records to display` (12). Seven profiles list a quarter twice, five of them October-December 2015. In six the two lists differ, so they are separate returns: keep both. Lists run from January-March 2015 to July-September 2026, and none has April-June 2023.
- **Client profiles:** the name in `<h1>`, then `Consultant lobbyists engaged in <quarter>` for the client's latest quarter (in 2026 for 1,802 clients, 2015 for 198), then one `<details><summary>` per earlier quarter: 29,050 quarters and 29,904 lobbyist names, no table past one page. Lobbyists are plain `<span>` text with no id or link, so they join to profiles by name only. The client's id is only in the URL and the cache file name.
- **Tables:** each list is drawn as two half tables, `…TableLeft` and `…TableRight`. A page of n rows puts ceil(n/2) in Left on all 5,472 checked, so read Left, then Right. The counter `Displaying <a>-<b> of <n>.` gives the total. The search counters over-count: 1 lobbyist and 163 client rows are counted but not drawn, with no gap in the row indexes.
- **APPGs:** a client that is an all-party parliamentary group is drawn as `<details class="APPGDetails">`: the name in `<summary>`, then `Funded by` and the funders in `span.APPGDetailsText`. That covers 753 cells in earlier lists, 46 in current lists and 195 search rows. The CSVs have no funders.
- **Noise in cells:** strip `<script>` elements before reading text. Salesforce's `UserContext.initialize(…)` script sits inside every lobbyist profile's Address paragraph, the first lobbyist cell of every client profile and the first officer cell of 120 officer postbacks. Unescape entities (`&amp;`). Current-list cells carry a leading newline and indent; earlier-list cells do not (5 of 29,927 padded). Profile client names hold one U+00A0 and one U+2060.
- **Bytes change, content does not:** every page carries a fresh `ViewState` (23,000 to 106,000 characters of base64 on a lobbyist profile) and a `"today"` stamp, so two fetches of an unchanged page differ. Compare parsed content, not hashes: the two runs' index pages differ only in their ViewState.
- **Search listings:** sorted by name in the server's collation, not Python's (`2Excel` before `2 Sisters Food Group`; 398 such pairs among clients). One client name, `Association of Independent Multiple Pharmacies`, has two ids. The 60 rows wrapped in `<span class="deactivated-account">` are the 60 profiles with a ceased date.
- **Against the CSVs, 2023 Q1 to 2026 Q1:** profiles show the registrant's and the client's current names (inferred), so the same return can read differently. In 2026 Q1 both sides have 1,136 pairs, with 1,108 in common. 17 of the 28 CSV-only pairs belong to `Brunswick Group Advisory Ltd` and `Pagefield Communications Limited`, whose profiles now read `Brunswick Group Advisory Limited` and `Pagefield Group` and list the same clients. Others are renamed clients, such as `UK Cryptoasset Business Council`, which its lobbyist's profile now lists as `UK Cryptoasset Business Council (UKCBC)`. The near-empty CSVs are not subsets of the profiles: 38 of the 43 rows in 2025 Q1 are on no profile for that quarter, 29 of them SME4Labour Limited's (why, unverified).

### Statements of accounts

- `accounts/search`: GOV.UK search API JSON, `results[]` with `link` and `title`; 11 statements.
- `accounts/<slug>`: each statement's content item (JSON). `details.attachments[]` gives each attachment's `url`, `content_type` and `attachment_type` (`file` or `html`).
- `accounts/<asset id>`: the 12 PDFs, named by the asset id in their URL and stamped with their `Last-Modified` (2015-09-17 to 2026-07-16). They have 32 to 44 pages each, and all have a text layer that `pdftotext` reads.
- The figures are prose, worded differently each year ("by 31 March we had 41 registrants", "At 31 March 2026 the Register had 247 registrants"). So they were copied by hand into [Registrants at 31 March](#registrants-at-31-march), not parsed. The 2017-18 and 2018-19 statements say the register opened on 26 March 2015; the 2014-15 statement says 25 March.
- Not fetched: the `.ods` "supporting CSV data" attached to 2018-19 and 2019-20, which repeat the PDFs' financial tables ([Not collected](#not-collected)).

Not described here: the 2015-2022 workbooks, which return 403 and were never opened, and departments' meetings CSVs, a separate dataset (see [Not collected](#not-collected)).

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Returns are quarterly, due within two weeks of quarter end ([section 5](https://www.legislation.gov.uk/ukpga/2014/4/section/5)). The current register CSV is generated on request |
| Publication lag | The Registrar must add a return within 4 working days, or 8 if it was late ([section 6](https://www.legislation.gov.uk/ukpga/2014/4/section/6)). Profiles showed 2026 Q3; the bulk CSVs stopped at 2026 Q1 |
| Revised in place | Profiles show current details only, with no change dates. CSV links carry a file version id, so a replaced file should get a new URL (inferred) |
| Removed | The Registrar may mark or remove an entry once the person stops lobbying (section 6). Profiles opened for leavers remain, with "Ceased the business of consultant lobbying on" and a date |
| Vintages | One register file per year, 2015 to 2025. The 2023 and 2025 files include registrations from the following March, so they are not year-end snapshots. Client lists have no vintages |
