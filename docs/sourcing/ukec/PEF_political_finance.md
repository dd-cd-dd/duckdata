# Electoral Commission political finance database (not collected)

Found through the [Electoral Commission search page](https://search.electoralcommission.org.uk/). Not in the lake yet.

One row per donation or loan reported to the Electoral Commission by UK political parties, regulated donees and campaigners under the [Political Parties, Elections and Referendums Act 2000](https://www.legislation.gov.uk/ukpga/2000/41/contents) (PPERA). Party accounts, campaign spending and registrations sit beside them. Key: `ECRef`.

Researched 2026-12-20; sizes, counts and status codes observed that day.

## Coverage and limitations

- **Who files**: parties [quarterly](https://www.legislation.gov.uk/ukpga/2000/41/section/62), and [weekly](https://www.legislation.gov.uk/ukpga/2000/41/section/63) before a general election. MPs' and MSPs' donations [arrive through their parliaments' registers](https://www.wired-gov.net/wg/news.nsf/print/Political+party+donations+and+loans+published+for+Q1+2021+03062021130500); other donees report directly.
- **Thresholds**: over £11,180 for a central party and £2,230 for an accounting unit [since 2024-01-01](https://www.legislation.gov.uk/uksi/2023/1235/made); £7,500 and £1,500 [from 2010-01-01](https://www.legislation.gov.uk/ukpga/2009/12/section/20); £5,000 and £1,000 before. One donor's gifts in a year are added up, so [smaller rows appear](https://www.wired-gov.net/wg/news.nsf/print/Political+parties+accept+almost+65m+in+donations+in+2025+05032026152500).
- **Left out**: smaller donations, which appear only as totals in party accounts; donations to losing candidates; [MPs' donations of £1,500 to £2,230](https://research.mysociety.org/html/leaky-pipes/).
- **Northern Ireland**: donations and loans from before 2017-07-01 are [withheld by law](https://www.legislation.gov.uk/ukpga/2000/41/section/71E), with narrow exceptions.
- **Double counting**: donations in weekly pre-poll reports [can appear again](https://github.com/willthong/donation-whistle) in the quarterly report. Public funds count as donations.
- **Donors**: `DonorId` does not identify a person. Christopher Harborne appears under more than ten IDs, and some low IDs are shared by unrelated donors. Names are [not standardised](https://scottw2.github.io/2022/09/04/political-donations). An individual's address is [never published](https://www.legislation.gov.uk/ukpga/2000/41/section/69).
- **Joins**: `CompanyRegistrationNumber` is filled on 95% of accepted company donations (56% in 2008). About half have lost their leading zeros: pad to eight characters.

## Links

| Link | Why |
|---|---|
| [Search page](https://search.electoralcommission.org.uk/) | Official database; 403 with a Cloudflare challenge to curl |
| [Commission website](https://www.electoralcommission.org.uk/political-registration-and-regulation) | Official guidance; same 403. Its policies were read in web archives: see [Policy](#policy) |
| [PPERA section 149](https://www.legislation.gov.uk/ukpga/2000/41/section/149) | The Commission must supply copies of its registers on request, for a reasonable fee |
| [PPERA section 69](https://www.legislation.gov.uk/ukpga/2000/41/section/69), [section 71V](https://www.legislation.gov.uk/ukpga/2000/41/section/71V) | Required contents of the donations and loans registers; loans from 2006 |
| [PPERA section 80](https://www.legislation.gov.uk/ukpga/2000/41/section/80), [section 45](https://www.legislation.gov.uk/ukpga/2000/41/section/45) | Campaign spending returns; filing deadlines for accounts |
| [PPERA Schedule 6](https://www.legislation.gov.uk/ukpga/2000/41/schedule/6) | What a donation report must say about the donor, amount and dates |
| [PPERA Schedule 7](https://www.legislation.gov.uk/ukpga/2000/41/schedule/7) | Regulated donees: who they are, their thresholds and reports |
| [PPERA Schedule 11](https://www.legislation.gov.uk/ukpga/2000/41/schedule/11) | Non-party campaigners: donations over £7,500, not raised in 2024 |
| [SI 2018/328 note](https://www.legislation.gov.uk/uksi/2018/328/note/made) | What is published for Northern Ireland, and from when |
| [2026 Bill summary](https://www.gov.uk/government/publications/representation-of-the-people-bill-policy-summaries/political-finance) | Pending donor rules; the Bill was at [Lords report stage](https://bills-api.parliament.uk/api/v1/Bills/4080) on 2026-12-20 |
| [Q4 2025 release](https://www.wired-gov.net/wg/news.nsf/print/Political+parties+accept+almost+65m+in+donations+in+2025+05032026152500) | Commission notes on what quarterly figures include |
| [CSPL review, 2021](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/999636/CSPL_Regulating_Election_Finance_Review_Final_Web.pdf) | Official review of election finance; chapter 10 covers spending returns |
| [Leaky Pipes, 2026](https://research.mysociety.org/html/leaky-pipes/) | mySociety on gaps between the Commission, Parliament and council records |
| [DICDUK](https://researchonline.lse.ac.uk/id/eprint/135904/) | CC0 copy for 2001-2021 with its own donor IDs; individuals and companies only |
| [donation-whistle](https://github.com/willthong/donation-whistle) | Python app that merges donor aliases and drops pre-poll duplicates; [parser](https://raw.githubusercontent.com/willthong/donation-whistle/master/app/db_import/tasks.py) |
| [Givers and Takers, 2025](https://autonomy.work/wp-content/uploads/2025/10/Givers-and-Takers.pdf) | Matches company donors to public contracts by name |

## Access

Collectable without a key through the CSV and JSON endpoints that the search site's own [export link and results table](https://webarchive.nationalarchives.gov.uk/ukgwa/20260203130723mp_/https://search.electoralcommission.org.uk/Scripts/Application/pefsearch.js) call; they have no published documentation. Loans, accounts and registrations export whole in one request each; donations and spending exceed a 125-second cutoff and have to be split.

| Channel | Result | Notes |
|---|---|---|
| [CSV, donations by year](https://search.electoralcommission.org.uk/api/csv/Donations?sort=AcceptedDate&order=asc&prePoll=true&postPoll=true&date=Accepted&from=2025-01-01&to=2025-12-31) | 200, 26 files, 22.5 MB | 2001 to 2026: 93,578 rows, 29 columns, accepted 2001-01-01 to 2026-12-01, 3 to 11 s each. `date` takes `Accepted`, `Received` or `Reported` |
| [JSON, donations](https://search.electoralcommission.org.uk/api/search/Donations?start=0&rows=50&sort=AcceptedDate&order=asc&prePoll=true&postPoll=true) | 200, 50 rows a page | `Total` 95,789. Needed for the 2,211 rows with no accepted date (returned, forfeited or unmarked): they sort first, 45 pages, and complete the yearly CSVs exactly |
| CSV, donations, unfiltered | 524 after 125 s | `/api/csv/Donations?sort=AcceptedDate&order=desc`; `rows` is ignored, so `rows=10` fails too |
| [CSV, loans](https://search.electoralcommission.org.uk/api/csv/Loans?sort=RegulatedEntityName&order=asc&prePoll=true&postPoll=true) | 200, 0.3 MB, 3 s | All 1,189 rows, 28 columns; start dates 1987-01-01 to 2026-09-25 |
| [CSV, accounts](https://search.electoralcommission.org.uk/api/csv/Accounts?sort=RegulatedEntityName&order=asc) | 200, 3.7 MB, 33 s | All 19,709 rows, 15 columns; year ends 2002 to March 2026 |
| [CSV, registrations](https://search.electoralcommission.org.uk/api/csv/Registrations?sort=RegulatedEntityName&order=asc) | 200, 0.4 MB, 13 s | All 2,326 rows, 19 columns |
| CSV, spending, split | 200, 21 columns | `/api/csv/Spending?sort=DateIncurred&order=asc` plus `&et=tp` (campaigners, 10,184 rows, 26 s), `&et=perpar` (referendums, 19,664 rows, 54 s) or `&et=pp&query=Liberal%20Democrats` (34,195 rows, 93 s) |
| CSV, spending, unfiltered | 524 after 125 s | 138,195 rows by the JSON `Total`. `et=pp` alone is 108,347, too many for one export (inferred) |
| JSON, other registers | 200 | `/api/search/{Loans,Spending,Accounts,Registrations}`, same parameters. Has fields the CSV lacks: `PublishedDate` (donations, loans, spending), loan `History`, itemised accounts |
| Accounts PDFs | 200, 93 KB sample | [`/Api/Accounts/Documents/{SOARedactedDocumentId}`](https://search.electoralcommission.org.uk/Api/Accounts/Documents/15673); 14,686 accounts have an ID |
| Spending invoice PDFs | 200, 245 KB sample | [`/Api/Spending/Invoices/{RedactedSupportingInvoiceId}`](https://search.electoralcommission.org.uk/Api/Spending/Invoices/64303); the ID is only in the JSON |
| Bulk file | None found | A [data.gov.uk search](https://data.gov.uk/api/3/action/package_search?q=%22electoral+commission%22&rows=20) returns no Commission dataset |

CSV: UTF-8 with a byte order mark, one header row, dates `DD/MM/YYYY`, money as quoted text (`"£31,037.54"`), line breaks inside some quoted cells. JSON dates are `/Date(milliseconds)/`.

### Policy

Checked 2026-12-20. Archive copies are labelled with their date.

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Search host, `/api/csv` and `/api/search` | [404](https://search.electoralcommission.org.uk/robots.txt) | No current one. The Commission's [2017 copyright page](https://webarchive.nationalarchives.gov.uk/ukgwa/20170803103000mp_/https://www.electoralcommission.org.uk/data-protection/copyright), since withdrawn, put "this website" under the [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/); whether that included the search host is unverified | Use, with conditions |
| Search host, `/Api/.../Documents` and `/Invoices` PDFs | 404 | Same | Use, with conditions |
| Search host, HTML pages | 404 | Same; bot challenge | Not by script |
| `www.electoralcommission.org.uk` | [Allows most pages](https://webarchive.nationalarchives.gov.uk/ukgwa/20260720111752mp_/https://www.electoralcommission.org.uk/robots.txt) (July 2026 copy) | Same; bot challenge | Not by script |

The [elections API licence](https://api.electoralcommission.org.uk/terms/) bars "screen scraping", but is for a different, registered service. It also says the Commission licenses information under the OGL "wherever possible". No terms or rate limit were found for the search host itself; some Internet Archive lookups for older terms pages failed.

Conditions (the first is a precaution, from the 2017 page and the OGL):

- Credit "Electoral Commission", the resource name and the access date; link the OGL. Do not imply endorsement.
- The OGL excludes personal data and third-party rights, and UK data protection law applies to donor names. The Commission says returns may hold [special category data](https://webarchive.nationalarchives.gov.uk/ukgwa/20260205101320mp_/https://www.electoralcommission.org.uk/privacy-policy/regulated-entities) (February 2026 copy), so names and PDFs need care before republishing.
- Stop if the API starts to challenge scripts.

### Keys and accounts

None needed.

### Difficulties

- `sort` and `order` are required: without them the JSON returns `Total: -1` and no rows.
- `prePoll` defaults to false: donations then total 95,208, 581 fewer, with no warning.
- Unknown parameters and values are ignored, not rejected: `date=Published` returned every donation.
- Spending ignores `from` and `to`; only `et` and `query` were seen to narrow it. `query` is a text search, so splits by party can overlap: deduplicate on `ECRef` and check against `Total`. A full split of `et=pp` was not tested.
- One request tops out near 45,000 spending rows (inferred from about 400 rows/s).
- JSON pages stop at 50 rows whatever `rows` says: 2,764 requests for all spending.
- Some spending dates are wrong at source, such as 1899, 1900, 2104 and 2121.
- The API answered curl's default User-Agent, with no rate limit met in about 300 sequential requests.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Party donations and loans quarterly; regulated donees [monthly](https://www.wired-gov.net/wg/news.nsf/print/Political+party+donations+and+loans+published+for+Q1+2021+03062021130500); [weekly before a UK general election](https://wired-gov.net/wg/news.nsf/articles/Over+3m+received+by+political+parties+and+campaigners+in+first+week+of+campaign+17062024110500) |
| Publication lag | About two months after the quarter ends: Q3 2026 on 2026-12-01, Q2 2026 on 2026-09-02. Accounts for calendar 2025 appeared from 2026-06-30, mostly in July |
| Late entries | Yes: donations accepted in January 2025 carry periods as late as Q3 2026 |
| Revised in place | Yes for names (`[De-registered 01/10/20]` is added to the party name) and loans (`History` lists repayments). Many Q1 and Q2 2002 donations carry `PublishedDate` 2026-11-20; what changed is unverified |
| Removed | Unverified. Returned and forfeited donations stay, marked in `DonationAction` |
| Change detection | No `Last-Modified` or `ETag`. JSON `sort=PublishedDate&order=desc` lists the newest first; it is empty on some old rows. Edits that leave the date alone need a full diff on `ECRef` |
| Vintages | None found |
