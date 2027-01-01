# Financial disclosure reports (eFD)

Found through the Senate's [electronic financial disclosures search](https://efdsearch.senate.gov/search/home/). Raw tables: `duckdata.raw.senate.financial_disclosures`; clean tables: `duckdata.data.senate.financial_disclosures`. What the reports say, whom they leave out and how to count them: [knowledge base](../../knowledge-base/senate/financial_disclosures/README.md).

```
just scrape --from-scratch senate financial_disclosures                 # everything the lake lacks
just scrape --if-changed senate financial_disclosures                   # the same, and nothing at all if nothing is new
just scrape --from-scratch senate financial_disclosures list            # the report list alone
just scrape --from-scratch senate financial_disclosures REPORT_ID ...   # the list, and these reports
```

One record is one report by a Senator, a former Senator or a Senate candidate: an annual, new-filer, candidate, termination, blind trust or periodic transaction report (PTR), an amendment, or a notice that a due date was extended. The law is the Ethics in Government Act of 1978; the STOCK Act added PTRs from July 2012. The House's reports are a [dataset of their own](../house/FD_financial_disclosure_reports.md).

## Coverage

- **Filed since 2012-01-01**: 5,745 reports on 2026-12-31, filed 2012-01-13 to 2026-12-30: 3,924 by Senators, 1,300 by former Senators, 521 by candidates. By report type: 2,476 annual, 2,448 PTR, 793 extensions, 23 blind trusts, 5 other.
- **Online from 2014, on paper before**: all 478 reports of 2012 and 2013 are scans, and 637 since; the first filed online is of 2014-01-29. 1,115 reports are scans, 605 of them PTRs.
- **Senators and candidates only.** A [2013 law](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) dropped the web posting of staff reports. Those are seen at the [Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm), 144 Hart, (202) 224-0322, on a [written application](https://www.law.cornell.edu/uscode/text/5/13107).
- **Reports expire**: a Senator's are available for six years after leaving the Senate, a candidate's for one year after the candidacy ends, says the [home page](https://efdsearch.senate.gov/search/home/). An expired report may stay in the list, but its address leads back to the search: 190 of the 5,745, of which 173 are [candidates'](../../knowledge-base/senate/financial_disclosures/coverage_and_comparability.md#candidates). What is not landed in time is lost, and the Senators who left in January 2021 are [next](../../knowledge-base/senate/financial_disclosures/coverage_and_comparability.md#senators-who-have-left).
- **No bulk file and no documented API** were found. The search page's own JSON is what we read.

## Links

| Link | Why |
|---|---|
| [eFD](https://efdsearch.senate.gov/search/home/) | The search, behind a one-checkbox agreement |
| [Senate instructions, CY 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) | Parts 1 to 10 field by field, PTR rules, deadlines, amendments, public access. Needs the US proxy |
| [Senate Ethics](https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) | Rules, forms and notices. Needs the US proxy |
| [Senate Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) | Holds the reports, staff ones included. Needs the US proxy |
| [Senators, XML](https://www.senate.gov/general/contact_information/senators_cfm.xml) | Current Senators with name, state and `bioguide_id`; the eFD has no such id |
| [5 U.S.C. 13104](https://www.law.cornell.edu/uscode/text/5/13104), [13105](https://www.law.cornell.edu/uscode/text/5/13105), [13107](https://www.law.cornell.edu/uscode/text/5/13107) | Required contents and value bands; the PTR deadline; public access and retention |
| [senate-stock-watcher-data](https://github.com/timothycarambat/senate-stock-watcher-data), [carney](https://raw.githubusercontent.com/0jc1/carney/main/src/carney/sources/congress/senate/efd.py) | Third parties: trades as JSON to 2021, and code that reads the search. For understanding, never a source |

## Access

The site refuses networks outside the US with a 403, so its requests go through the [US proxy](../../../infra/README.md) (`US_PROXY` in `.env`). Images and attachments are on other hosts, which answer directly.

### Policy

No `robots.txt` on the site or the image host (404); the attachments' host answers 403 to anything without a signature. [5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107): no commercial (news media excepted), credit-rating or fundraising use.

### Keys and accounts

No account and no key. An account at `efd.senate.gov` is for those who file.

### Agreement

A session must tick "I understand the prohibitions on obtaining and use of financial disclosure reports" before any other address opens. It was agreed to for this project on 2026-12-31 (commit `3d93a4f`). The scraper compares the page's words with those agreed to and stops if they have changed.

### Requests

| Request | Answer |
|---|---|
| `GET /search/home/`, then `POST` it with `prohibition_agreement=1`, the form's `csrfmiddlewaretoken`, and `Referer` and `Origin` of the real host | 302 to `/search/`; cookies `sessionid` and `csrftoken` |
| `GET /search/` | The search form: the values of every filter |
| `POST /search/report/data/` with `X-CSRFToken` and DataTables fields (`draw`, `start`, `length`, `order[i][column]`, `order[i][dir]`) | JSON: `recordsTotal`, `recordsFiltered`, `data` of first name, last name, office, linked title and date. At most 100 rows |
| `GET /search/view/{annual, ptr, extension-notice/regular, extension-notice/generic}/{id}/` | The report as HTML |
| `GET /search/view/paper/{id}/` | A viewer whose `img` elements are the pages, GIFs on `efd-media-public.senate.gov`. `/search/print/paper/{id}/` shows the same images |
| An attachment's link in an annual report | A PDF on `electronic-financial-disclosure.s3.amazonaws.com`, by a signature that lasts an hour; without it, 403 |

Filters: `filer_types` 1 Senator, 4 candidate, 5 former Senator; `report_types` 7 annual, 11 PTR, 10 extension, 14 blind trust, 15 other; `senator_state` and `candidate_state`, which find the same whatever the filer type (compared for all 50 states); names and dates. Filer and report types split the list without rest or overlap. A state lists 5,517 reports, each in one state; 228 are in none, all by Senators or former Senators. A row does not say its state, so the filter is the only place it is found.

### Not collected

| What | Why |
|---|---|
| Staff reports | Not online; a written application names the applicant |
| Reports filed before 2012, and expired ones | Not in eFD |
| `/search/print/paper/{id}/` | The same images as the viewer |
| The parameter `office_id`, the filer types 2 and 3 and the report types 8, 9, 12 and 13 | Not tried. The form offers none of them: its script still sends `office_id`, empty, and has a field for the office of a *commission filer*. No listed report is missed by it: the search without a filter states 5,745, and the types offered add up to that |
| Text of scanned reports | An image holds none; it would need OCR |

### Difficulties

- **Refusals that pass**: the gateway (Akamai) answers some requests with a 403, and does so for some seconds on end: 12 of some 390 requests a second apart, 13 of some 780 two seconds apart. No limit is published. The scraper waits two seconds between requests and 20 or more after a 403, which cured all but one of the 13 at once, and that one at the second try.
- **A 200 that is not the report**: a session that has ended leads to `/search/home/`, a report that has expired to `/search/`. Only the final address tells.
- **Paging skips rows** where the sort leaves ties: a pass by date alone returned 5,745 rows but 5,729 reports. Sorted by all five columns, one pass held all of them.
- **The filer type is the filer's today, not the report's**: [filer type](../../knowledge-base/senate/financial_disclosures/coverage_and_comparability.md#filer-type-is-todays).
- **Viewer pages differ**: one of a single page writes its `img` attributes in another order.
- **A page changes under its address only by the signature** in an attachment's link; one without attachments was the same byte for byte when asked for twice.

## Format

HTML, UTF-8. `Content-Type` is `text/html` with no `Last-Modified` or `ETag`. An annual report has Parts 1 to 10 as headed tables, then attachments and comments. In Part 10 the `Source` cell has no closing tag. A PTR is one table of trades. Columns and values: [what a report contains](../../knowledge-base/senate/financial_disclosures/what_a_report_contains.md), [PTRs](../../knowledge-base/senate/financial_disclosures/periodic_transactions.md). Images are GIF89a, one per page, and need OCR; images and attachments have a `Last-Modified`.

## Raw tables

| Table | A row | Lands |
|---|---|---|
| `searches` | One search of a run (`facet`, `code`, `label`) and the reports the site says it has | With `reports` |
| `reports` | One report listed: its id, address, title, filer, office and date as sent, and the filer type, report type and state whose searches list it | The whole list, each run |
| `report_pages` | The page of one report, `html` as served. Not in the published lake, as some hold signed links: eFD serves it at `url` | Once per report |
| `reports_not_opened` | One report listed whose address does not open, and the answer | Once per report, when first met |
| `documents` | A part of a file a page shows: `paper/<report_id>/<page>` or `attachment/<report_id>/<file>` | Once per file |

Every column: [data dictionary](../../knowledge-base/senate/financial_disclosures/financial_disclosures_data_dictionary.md). Join them on `report_id`; of a document it is `split_part(document_id, '/', 2)`. A signed link inside `html` has expired: use `documents`. Where `report_pages` is at hand:

```sql
select r.last_name, r.title, r.date_filed, p.html
from duckdata.raw.senate.financial_disclosures.reports r
left join duckdata.raw.senate.financial_disclosures.report_pages p using (report_id)
where r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.financial_disclosures.reports)
```

## Landing

A run reads the list whole, then once by each value of each filter, then whole again. It lands only if every search holds as many distinct reports as the site states, the filer types and the report types each make up the list, and the two readings of the list agree; otherwise it reads all of it again, three times at most. `reports` and `searches` land in one transaction.

Pages follow, 500 to a transaction, candidates' and former Senators' first as theirs are taken down soonest; then images, then attachments. A page whose files are laid out in a way not known is named in an error at the end, once the files of all others have landed. What the lake holds is not asked for again. A run that is stopped goes on with `--resume`, from its cache and what it has landed.

`--if-changed` lands nothing where the list equals the one held and no page or file is missing. It leaves out reports known not to open; `--from-scratch` tries them again.

## Lineage columns

| Column | Value |
|---|---|
| `dd_effective_date` | The day the report was filed (online) or received (paper), for its files too; for `searches`, the day of the answer |
| `dd_as_at_date` | `Last-Modified` of an image or attachment; `Date` of the answer for everything else |
| `dd_sourced_at` | The run's start, the same in every table |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | As reports are filed; the newest on 2026-12-31 was of the day before. Schedule unverified |
| When reports come | Annual reports are due May 15, with extensions of [at most 90 days](https://www.law.cornell.edu/uscode/text/5/13103). PTRs come all year, within [45 days of the trade](https://www.law.cornell.edu/uscode/text/5/13105) |
| Revised in place | No: "reports cannot be edited once filed", says every report. An amendment is a report of its own, `(Amendment 1)` in its title |
| Removed | Six years after a Senator leaves, one year after a candidacy ends |
| Vintages | None published. A report taken off the list stays in earlier landings of `reports` |
