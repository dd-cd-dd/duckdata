# Register of Consultant Lobbyists (not collected)

Found through the [registrar's GOV.UK page](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists). Not in the lake yet.

One record is a registrant's quarterly return: the clients it lobbied UK ministers or permanent secretaries for, or a nil statement. Consultant lobbyists file it under [Part 1 of the Lobbying Act 2014](https://www.legislation.gov.uk/ukpga/2014/4/part/1), in force since 1 April 2015. Each registrant also has a profile.

## Coverage and limitations

- **In:** [VAT-registered businesses paid to communicate personally](https://www.legislation.gov.uk/ukpga/2014/4/part/1) with a minister, permanent secretary or [listed equivalent](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1) for someone else. There were [247 registrants at 31 March 2026](https://www.gov.uk/government/publications/registrar-of-consultant-lobbyists-statement-of-accounts-2025-to-2026/office-of-the-registrar-of-consultant-lobbyists-statement-of-accounts-2025-26-html), 240 a year earlier and [143 in March 2020](https://assets.publishing.service.gov.uk/media/5f1703a2d3bf7f596d94f8e0/ORCL-2019-20-Annual-Report-Accounts-laid.pdf).
- **Out:** in-house lobbyists, contact with special advisers or other officials, and [lobbying incidental to a mainly non-lobbying business](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1). Transparency International UK puts coverage at [4% of lobbyists at most](https://www.transparency.org.uk/sites/default/files/2026-06/Lobbying%2C%20disclosure%20and%20access%20to%20government.pdf), and calls the analysis inconclusive.
- **Threshold:** the VAT turnover limit, [£85,000, then £90,000 from April 2024](https://www.brunel.ac.uk/about/brunel-public-policy/docs/Final-Report.pdf). Firms without UK VAT registration, including overseas ones, need not register.
- **Content:** returns give [client names only](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf): no count, date, subject, official lobbied or fee. A client paid for in one quarter and lobbied for in the next can appear in both.
- **Timing:** returns are due [within two weeks of quarter end](https://www.legislation.gov.uk/ukpga/2014/4/part/1). Publishing entries of former registrants is optional under section 7(2).
- **Joins:** the Act requires a [registered number for companies](https://www.legislation.gov.uk/ukpga/2014/4/part/1); the register was also described as showing a [VAT number in 2015](https://www.gov.uk/government/publications/register-of-consultant-lobbyists). Clients have a name and no identifier. In 2015, [29% of names in the register](https://link.springer.com/article/10.1057/s41309-019-00074-9) matched ministerial meetings data for the same 12 months.
- **Coming break:** in December 2026 the government said it would [add subject matter and ultimate beneficiary by regulations](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html), then replace the register with an activity-based one. No dates are given.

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
| [Government response, December 2026](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html) | Planned new fields and replacement of the register |
| [Commons committee report, HC 203](https://www.brunel.ac.uk/about/brunel-public-policy/docs/Final-Report.pdf) | May 2024 scrutiny of the Act, Brunel copy; Parliament's site gave curl 403 |
| [McKay and Wozniak, 2020](https://link.springer.com/article/10.1057/s41309-019-00074-9) | Peer-reviewed match of the register to 72,000 ministerial meetings |
| [Transparency International UK, 2026](https://www.transparency.org.uk/sites/default/files/2026-06/Lobbying%2C%20disclosure%20and%20access%20to%20government.pdf) | Steps needed to match the register to meetings data, and what stays unknown |
| [Spotlight on Corruption, 2026](https://www.spotlightcorruption.org/wp-content/uploads/2026/06/EIC-lobbying-review-Spotlight-on-Corruption-response-20-05-2026.pdf) | VAT and incidental exceptions, with investigation examples |

## Access

Scrape the register at [orcl.my.site.com](https://orcl.my.site.com/CLR_Search), a Salesforce site open to plain HTTP clients: registrant profiles hold client lists per quarter from January-March 2015 to July-September 2026. The bulk files are easier but have gaps: CSVs for 2023 to 2026 Q1 download freely, four of them nearly empty, and the 2015-2022 workbooks sit on the main site, which returned 403. April-June 2023 is missing from both.

| Channel | Result | Notes |
|---|---|---|
| [Previous versions of the register](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | 200, HTML, 54 KB | Index of all bulk files: one register and four quarterly returns per year, 2015 to 2025, plus 2026 Q1 |
| Bulk CSV, 2023 to 2026 Q1, e.g. [2026 Q1](https://orcl.file.force.com/sfc/dist/version/download/?oid=00D24000000JWyS&ids=068P2000018EOGi&d=%2Fa%2FP200000Biupl%2FrEm114JF73d3F2jVntUzKDk1PShm7aag7Rbtgscis4I&asPdf=false) | 16 of 16 returned 200, 0.5 MB in all | Comma-delimited UTF-8, LF, header on line 1. Quarterly: `Consultancy Name`, `Client name`; 1,136 rows in 2026 Q1. Yearly: `Name`, `Type`, `CreatedDate`; 251 rows in 2025. No ids, quarter column, `Last-Modified` or `ETag`. Take URLs from the index page |
| Bulk XLSX, 2015 to 2022: `registrarofconsultantlobbyists.org.uk/wp-content/uploads/...` | 403 | 40 files linked from the index page; one tried, none opened |
| [Current register CSV](https://orcl.my.site.com/bg_CurrentYearsRegister) | 200, 14 KB, 256 rows | `ORCL-CurrentRegister2026.csv`: `Name`, `Type`, `CreatedDate` (2015-03-25 to 2026-12-09). Blank first line, header indented four spaces. No clients or ids. `Last-Modified` is the request time |
| [Register search](https://orcl.my.site.com/CLR_Search) | 200, HTML, 283 KB | 317 lobbyists and 6,400 clients, 50 a page. Filter by GET: `/CLR_Search?consultancy=ltd&tab=1`, `/CLR_Search?client=union&tab=2`. Later pages need a postback. No export |
| Lobbyist profile, e.g. [AA Access Partnership](https://orcl.my.site.com/CLR_Public_Profile?id=0012400001Ph7WZAAZ) | 200, HTML, 68 to 145 KB | `/CLR_Public_Profile?id=<18-character id>`: address, company number, code of conduct, directors, latest client list. Each earlier quarter is a postback; clients come 20 a page |
| Client profile, e.g. [10:10](https://orcl.my.site.com/CLR_Client_Profile?Id=a082400000sXEFVAA4) | 200, HTML, 70 to 145 KB | `/CLR_Client_Profile?Id=<18-character id>`: every quarter with its lobbyists in one GET. Lobbyists are named without ids or links |
| API | None found | Pages are server-rendered Visualforce; postbacks return XHTML, not JSON |
| [Main site](https://registrarofconsultantlobbyists.org.uk/) | 403, 118 bytes | Load balancer refusal, `robots.txt` included, for both `curl` and `data-research-bot/1.0`. Web search results suggest quarterly Excel files there up to 2026 Q2 (unverified) |
| Old register host: [registerofconsultantlobbyists.force.com](https://registerofconsultantlobbyists.force.com/CLR_Search) | 404 | Still linked from [GOV.UK](https://www.gov.uk/government/publications/register-of-consultant-lobbyists) |
| [Wayback Machine index](https://web.archive.org/cdx/search/cdx?url=registrarofconsultantlobbyists.org.uk/wp-content/uploads/&matchType=prefix&collapse=urlkey&filter=original:.*(xlsx%7Ccsv%7Cxls).*&fl=timestamp,original,statuscode,mimetype,length&limit=1000) | 200 | Lists captures of all 40 XLSX files, and of main-site workbooks for 2024 Q2 to 2025 Q1. Copies not opened |

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Register pages and current CSV, `orcl.my.site.com` | [Allows](https://orcl.my.site.com/robots.txt) all but a password page | [Page footer](https://orcl.my.site.com/CLR_Search): [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), "except where otherwise stated" | Use, with conditions |
| Bulk CSVs, `orcl.file.force.com` | Redirects to [one that disallows](https://orcl.my.salesforce.com/robots.txt) all but Googlebot | Same footer on the [index page](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | Use, with conditions |
| 2015-2022 workbooks, main site | 403; [January 2026 copy](https://web.archive.org/web/20260103023637id_/https://registrarofconsultantlobbyists.org.uk/robots.txt) allows them | Same licence ([November 2025 copy](https://web.archive.org/web/20251124211549id_/https://registrarofconsultantlobbyists.org.uk/privacy/)) | Not by script: 403 |
| Wayback Machine, yearly register workbooks | [404](https://web.archive.org/robots.txt) | [Terms](https://archive.org/about/terms), dated 31 December 2014 ([text without JavaScript](https://archive.org/metadata/ia-page-terms)); [bot rules](https://archive.org/developers/bots.html) | Not by script: likely to name individuals |
| Wayback Machine, quarterly client workbooks | Same | Same | Unclear |

No policy on scripts or request rates was found for the register.

- **Register data:** state "Contains public sector information licensed under the Open Government Licence v3.0", link the licence, and imply no endorsement. The licence excludes personal data, and profiles name directors.
- **Wayback Machine:** the terms allow "scholarship and research purposes only" and say "not to collect or store personal data about anyone". One individual in the yearly CSVs has been registered since March 2021, so the 2021 and 2022 workbooks probably name them too (inferred). The quarterly workbooks can be used only if our use counts as research and they name no individuals; neither is settled. Scripts must send a User-Agent naming tool, version and any AI model, add delays, and honour 429s.

### Keys and accounts

None needed.

### Difficulties

- Four bulk CSVs are incomplete: 2023 Q2 (10 rows), 2023 Q3 (31), 2024 Q4 (24) and 2025 Q1 (43), against 749 to 1,330 in the others. 5654 & Company has no rows in 2024 Q4 or 2025 Q1; its profile lists 28 and 25 clients.
- April-June 2023 is missing from every lobbyist profile checked for it, including two lobbyists that are in that quarter's 10-row CSV. No complete source for the quarter was found.
- Postbacks need the cookie, the three `com.salesforce.visualforce.ViewState*` fields, `AJAXREQUEST=_viewRoot` and the link's own parameter. Replaying them with a plain HTTP client worked.
- Ids are Salesforce ids: collect them from the search pages, not by counting. An unknown id returns 200 with the login page.
- The list holds 60 names absent from the current CSV, shown as deactivated. Older leavers drop off it: 51 of 145 lobbyist ids in archived URLs were not listed, and the three opened still worked.
- The CSVs join to profiles on name only. Some profiles list a quarter twice, and some CSVs repeat rows (14 in 2025 Q4).
- A full pull is about 7,000 requests through lobbyist profiles or 6,500 through client profiles: roughly 4 hours either way at one request every 2 seconds (inferred). About 90 requests to the register host met no rate limit or bot check.

Observed 2026-12-20.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Returns are quarterly, due within two weeks of quarter end ([section 5](https://www.legislation.gov.uk/ukpga/2014/4/section/5)). The current register CSV is generated on request |
| Publication lag | The Registrar must add a return within 4 working days, or 8 if it was late ([section 6](https://www.legislation.gov.uk/ukpga/2014/4/section/6)). Profiles showed 2026 Q3; the bulk CSVs stopped at 2026 Q1 |
| Revised in place | Profiles show current details only, with no change dates. CSV links carry a file version id, so a replaced file should get a new URL (inferred) |
| Removed | The Registrar may mark or remove an entry once the person stops lobbying (section 6). Profiles opened for leavers remain, with "Ceased the business of consultant lobbying on" and a date |
| Vintages | One register file per year, 2015 to 2025. The 2023 and 2025 files include registrations from the following March, so they are not year-end snapshots. Client lists have no vintages |
