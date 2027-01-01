# Senate gift rule travel (`senate/gift_travel`)

Trips of Senators and Senate staff that private sponsors paid for, as each traveller disclosed them after the trip: the Senate's index of the filings and the filings themselves, as PDFs. How they are fetched: [sourcing](../../../sourcing/senate/GRT_gift_rule_travel_filings.md). Counts are of the index of 2026-12-31.

| Aspect | Value |
|---|---|
| Unit | A filing: one traveller, one trip, or an amendment of it |
| Producer | The traveller files; the [Office of Public Records](https://www.senate.gov/legislative/opr.htm) of the Secretary of the Senate publishes, under [Senate Rule 35](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf) and [2 U.S.C. 4727](https://uscode.house.gov/us/usc/t2/s4727/) |
| Tables | Clean: `filings`, `documents`, `pages` and `trip_documents` in `duckdata.data.senate.gift_travel`; start with `filings`. Raw: `filings` and `documents` in `duckdata.raw.senate.gift_travel` |
| Time span | Received 2023-01-02 to 2026-12-23; trips from August 2021 on |
| Size | 1,992 filings by 1,076 names, 107 of them by 43 Senators; 43,700 pages, 91 GB |
| Frequency and lag | How often the index is remade is not stated; [not every night](../../../sourcing/senate/GRT_gift_rule_travel_filings.md#updates-and-revisions). A filing is due 30 days after the trip; half come within 26 days |
| Revised | By further filings, not marked as such. The Senate drops each at most four years after receipt; the lake keeps what it has landed |
| In the index | Traveller, supervising Senator, dates of the trip and of receipt, pages |
| **In the PDFs only** | **Sponsor, destination, purpose, cost,** committee, companion, invitees |
| Not in it | Trips paid by governments, campaigns or friends, or by the traveller; requests that were refused or not used |

## Quirks

1. **The index does not say who paid, where to or how much.** It is in the PDFs, which are scans, all but 2 pages without text, and need OCR, of handwriting too. [What a filing contains](what_a_filing_contains.md).
2. **A filing is not a trip.** Amendments are filings of their own, under the same title. The clean table tells them by `opens_with_amendment_cover` and puts the filings of a trip together by `trip_id`. [Amendments](coverage_and_quality.md#amendments).
3. **A trip of ten people is ten filings,** and nothing ties them together. [Trips and groups](names_and_joins.md#trips-and-groups).
4. **The office is the Senator who signed,** also for the staff of a committee. [The office](names_and_joins.md#the-office-is-a-senator).
5. **There are no identifiers** of people. A join to today's Senators by surname gives Lindsey Graham's filings to his successor. [From office to Senator](names_and_joins.md#from-office-to-senator).
6. **Some dates are wrong:** a two-day trip can last seven months in the index. [Wrong dates](coverage_and_quality.md#wrong-dates).
7. **Received late is not filed late.** Many late papers are amendments. [Late filings](coverage_and_quality.md#late-filings).
8. **The window moves.** What came in before 2023 is gone from the Senate's site, and each day may take more. [The window](coverage_and_quality.md#the-window).
9. **2025 is low, 2026 high.** 324 filings, then 611. [By year](coverage_and_quality.md#by-year).
10. **Some pages the Senate stamped are not on its site.** [What is missing](coverage_and_quality.md#the-page-stamps-count-what-is-missing).
11. **A long trip is not a breach.** The limits count days of 24 hours at the place, without the journey. [Limits](rules_and_deadlines.md#limits-on-a-trip).
12. **No filing is no proof of no trip.** [What is filed elsewhere](rules_and_deadlines.md#what-is-filed-elsewhere).

## Files in this directory

| File | Covers |
|---|---|
| [what_a_filing_contains.md](what_a_filing_contains.md) | The PDF page by page: forms, fields, stamps, amendments, versions of the forms, terms |
| [rules_and_deadlines.md](rules_and_deadlines.md) | Who must file and when, limits on a trip, what is filed elsewhere, publication, how the rules changed, against the House |
| [coverage_and_quality.md](coverage_and_quality.md) | The window, counts by year, missing pages, amendments, wrong dates, late filings |
| [names_and_joins.md](names_and_joins.md) | Travellers, offices, trips and sponsors, and what each joins to |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [gift_travel_clean_data_dictionary.md](gift_travel_clean_data_dictionary.md) | Every column of the clean tables |
| [gift_travel_data_dictionary.md](gift_travel_data_dictionary.md) | Every column of the raw tables |

## References

Pages of `senate.gov` open from the United States only.

| Document | Covers |
|---|---|
| [Gift Rule / Travel page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) | The search, the download, the date of the last index, contacts |
| [Office of Public Records](https://www.senate.gov/legislative/opr.htm) | What it receives and since when |
| [Standing Rules of the Senate, S. Doc. 117-9](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf) | Rule 35, paragraph 2 |
| [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf), sections 541 to 546 | The Act that made the present rules and the database |
| [2 U.S.C. 4726](https://uscode.house.gov/us/usc/t2/s4726/), [4727](https://uscode.house.gov/us/usc/t2/s4727/) | Guidelines of the Ethics Committee; the database and its retention |
| [Regulations and Guidelines for Privately Sponsored Travel, February 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf) | All details, with examples and a glossary; [as a page](https://www.ethics.senate.gov/publications-resources/regulations-and-guidelines-for-privately-sponsored-travel/) |
| [Quick reference guide](https://www.ethics.senate.gov/wp-content/uploads/2026/07/f5b0ceac-f18b-4a83-821d-ceb28a908763-travel-regulations-quick-reference-guide.pdf) | The same in short |
| [Travel page of the Ethics Committee](https://www.ethics.senate.gov/ethicsrules/travel/) | Every kind of travel, with questions and answers |
| [Travel forms](https://www.ethics.senate.gov/forms/travel-forms/) | RE-1, RE-2, RE-3, the sponsor's forms, extension, modification, amendment |
| Checklists for [staff](https://www.ethics.senate.gov/wp-content/uploads/2026/07/f36d36dd-1f71-4045-854f-08bcdbf1fde2-staffer-checklist.pdf), [Senators](https://www.ethics.senate.gov/wp-content/uploads/2026/07/83bdc595-4ecc-4811-8f6f-180c0e442075-member-checklist.pdf), [sponsors](https://www.ethics.senate.gov/wp-content/uploads/2026/07/363fe3ca-8751-41c7-b100-2e50d0ada07f-sponsor-checklist.pdf) | Which papers, when |
| [Guide to the travel portal](https://www.ethics.senate.gov/wp-content/uploads/2026/07/03109877-3eb0-4d61-a65f-5e1f05a5538f-privately-sponsored-travel-portal-traveler-user-guide.pdf) | How the package is made and handed in |
| [Annual reports of the Ethics Committee](https://www.ethics.senate.gov/news/annualreports/) | Letters on travel and gifts a year |
| [Senate Ethics Manual, 2003](https://www.ethics.senate.gov/wp-content/uploads/2026/07/f2eb14e3-1123-48eb-9334-8c4717102a6e-2003-senate-ethics-manual.pdf) | The rules before 2007 |
