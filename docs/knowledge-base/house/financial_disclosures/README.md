# House financial disclosures (`house/financial_disclosures`)

What Members of the US House, former Members and candidates for it file about their money: assets, income, debts, trades, gifts, positions. The Clerk of the House lists each filing since 2008 and serves it as a PDF. How it is fetched: [sourcing](../../../sourcing/house/FD_financial_disclosure_reports.md). Counts are of the landing of 2026-12-31, unless dated otherwise.

| Aspect | Value |
|---|---|
| Unit | A filing: one report, amendment, trade report or notice of one person, with one PDF |
| Producer | The filers declare; the [Clerk of the House](https://disclosures-clerk.house.gov/FinancialDisclosure) receives and publishes; the [Committee on Ethics](https://ethics.house.gov/financial-disclosure/) sets the forms and reviews them, under [title I of the Ethics in Government Act](https://www.law.cornell.edu/uscode/text/5/13104) |
| Tables | Clean, in `duckdata.data.house.financial_disclosures`: `filings`, `ptr_transactions`, `ptr_reports`, `schedule_reports`, a table for each schedule from `schedule_a_assets` to `schedule_j_compensation`, `investment_vehicles`, `notices`, `documents`, `pages`, `asset_types`; start with `filings`, for trades with `ptr_transactions`, or for wealth with `schedule_a_assets`. Raw: six in `duckdata.raw.house.financial_disclosures` |
| Time span | Filings the Clerk files under 2008 to 2026, trade reports from 2012. The first report is of calendar year 2007 |
| Size | 43,314 filings: 42,343 rows in the yearly index, 42,776 in the two searches. About 9,500 trade reports |
| Frequency and lag | The index is rebuilt on weekdays. Annual reports are due May 15, or by mid-August with an extension; trades within 45 days |
| Revised | By a new filing beside the old one. The PDF of a filing is rarely replaced |
| Not in it | Reports of staff, exact amounts, any identifier of a person or a company, the contents of the scans as data |

## Quirks

1. **The lists hold no money.** Name, seat, type and date are data; assets, trades and amounts are in the PDFs. Those filed online are read into tables: trade reports into [`ptr_transactions`](clean_tables.md#how-the-trades-are-read), annual, candidate and like reports into [one for each schedule](clean_tables.md#how-the-schedules-are-read). For all else, [how to read them](reading_the_pdfs.md).
2. **A third of the PDFs are scans** without text, all of those filed to 2012 among them. A 7-digit `doc_id` is a scan, a 4 or 8-digit one has text. [Scans](reading_the_pdfs.md#scans-and-text).
3. **Amounts are bands.** The lowest band of a trade, $1,001 to $15,000, holds five in six trades of 2026. For a spouse's or child's own assets the top band is "over $1,000,000". [Bands](schedules_and_value_bands.md#value-bands).
4. **`year` changes meaning.** To 2012 it is the year of filing; from 2014 an annual report carries the year it covers. 2013 holds both rounds, so twice the reports. [The year](coverage_and_gaps.md#what-year-means).
5. **No single list is whole.** The index lacks 978 trade reports of 2012 and 2013; the searches lack 557 filings of the index. [The three lists](coverage_and_gaps.md#three-lists-that-disagree).
6. **An amended trade report looks like an original.** Since 2014 no list marks it; only the PDF says `Amended` or `Deleted` beside a trade, and after it `ptr_reports.is_amendment` and `ptr_transactions.filing_status`. Adding filings up counts trades twice. [Amendments](periodic_transaction_reports.md#amendments).
7. **Trades are reported twice by law:** on a trade report within 45 days, and again in Schedule B of the annual report. [Which to use](periodic_transaction_reports.md#trades-are-in-two-reports).
8. **No trade report does not mean no trades.** Funds, ETFs, real estate and Treasury redemptions are not on them, and candidates file none. [What is left out](periodic_transaction_reports.md#what-is-reported).
9. **One filing can be thousands of trades.** 20035402 of 2026 lists 3,013, back to 2019: 41% of the trades on that year's e-filed trade reports. Count trades by trade date, not by filing. [Late and bulk filings](periodic_transaction_reports.md#when-trades-reach-the-list).
10. **The owner may be blank.** `SP`, `DC` and `JT` are optional, so blank does not prove that the filer owns it: 40% of the trades of 2026. The owner of the account, in `investment_vehicles`, settles a few. [Owner labels](schedules_and_value_bands.md#owner-labels).
11. **Names are typed, and there is no id.** Joining on seat and last name matches 113 of the 117 people with a trade report in 2026. Seats are renumbered and mistyped. [Joining people](identifiers_and_joins.md#people).
12. **A missing PDF is not a missing filing.** The Clerk lists some filings whose PDF answers 404, and the first crawl of the PDFs, begun on 2026-12-31, may still be adding others. [Missing PDFs](coverage_and_gaps.md#listed-but-not-served).
13. **A third of the index is of candidates:** 10,467 reports `C` and 3,552 notices `D` and `W`, beside their extensions and amendments. Filter on the type, or on the office in the searches, before counting Members. [Types](filing_types.md).
14. **The August peak is an extension.** In 2020 and 2021 everybody had until August 13. [Deadlines](law_and_deadlines.md#deadlines).

## Files in this directory

| File | Covers |
|---|---|
| [filing_types.md](filing_types.md) | The 13 type codes: what each filing is, who files it, when, what its PDF holds, how many |
| [law_and_deadlines.md](law_and_deadlines.md) | Who must file, deadlines, extensions, late fees, public access, retention, permitted use |
| [schedules_and_value_bands.md](schedules_and_value_bands.md) | Schedules A to J, every value and income band, owner labels, asset codes, thresholds by year |
| [periodic_transaction_reports.md](periodic_transaction_reports.md) | Trade reports: what is on them, amendments, timing, counting trades |
| [reading_the_pdfs.md](reading_the_pdfs.md) | Layout of each kind of PDF, scans, lost letters, how to get text out |
| [coverage_and_gaps.md](coverage_and_gaps.md) | What `year` means, the three lists compared, missing PDFs, blank and wrong fields |
| [forms_and_system_history.md](forms_and_system_history.md) | How law, forms, guidance and the filing system changed, 1978 to 2026, and what each change does to a time series |
| [identifiers_and_joins.md](identifiers_and_joins.md) | `doc_id`, people, seats, assets; how to join Members, the Senate, gift travel, disbursements, elections |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [financial_disclosures_clean_data_dictionary.md](financial_disclosures_clean_data_dictionary.md) | Every column of the clean tables |
| [financial_disclosures_data_dictionary.md](financial_disclosures_data_dictionary.md) | Every column of the six raw tables |

## References

| Document | What it covers |
|---|---|
| [5 U.S.C. 13101 to 13111](https://www.law.cornell.edu/uscode/text/5/13101) | Title I of the Ethics in Government Act: [who files and when](https://www.law.cornell.edu/uscode/text/5/13103), [contents](https://www.law.cornell.edu/uscode/text/5/13104), [trade reports](https://www.law.cornell.edu/uscode/text/5/13105), [penalties](https://www.law.cornell.edu/uscode/text/5/13106), [access and retention](https://www.law.cornell.edu/uscode/text/5/13107) |
| [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm), [Pub. L. 113-7](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) | Trade reports and online access, 2012; online access limited to Members and candidates, 2013 |
| [2 U.S.C. 4712](https://www.law.cornell.edu/uscode/text/2/4712) | The House's own duty to post Members' reports, since 2008 |
| [House Rule 26](https://clerk.house.gov/legislative/house-rules.pdf) | Makes the Act a rule of the House |
| [Instruction guide, calendar year 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) | The authority on every schedule, column, band and deadline. [Older guides and forms](https://ethics.house.gov/past-financial-disclosures/) |
| [Form A](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-A-1.pdf), [Form B](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-B-1.pdf), [trade report form](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-PTR-Form-1.pdf) | The forms for calendar year 2025; [all other forms](https://ethics.house.gov/financial-disclosure-forms-and-filing/) |
| FAQs for [Members and staff](https://ethics.house.gov/faqs-about-financial-disclosure/) and [candidates](https://ethics.house.gov/faqs-about-financial-disclosure-for-candidates/); [common mistakes](https://ethics.house.gov/common-financial-disclosure-mistakes/) | The Committee's short answers |
| [Pink sheets](https://ethics.house.gov/category/financial-disclosure-pink-sheets/) | The Committee's memoranda on disclosure, 2011 to 2026: each change of rule as announced |
| [E-filing manual](https://fd.house.gov/Help/Financial%20Disclosure-toc.htm), [asset codes](https://fd.house.gov/reference/asset-type-codes.aspx) | The filing system's own help, by schedule; the codes in brackets after an asset |
| [Summaries of activities](https://ethics.house.gov/summary-of-activities/) of the Committee on Ethics | How many reports were filed each year, staff included: [compared](coverage_and_gaps.md#against-the-committees-own-counts) |
| [Clerk's search](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch), [yearly index](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewReport) | The lists themselves |
