# House lobbying disclosures (`house/lobbying_disclosures`)

Who lobbies the federal government, for which client, on what, and for how much, as lobbying firms and organisations with their own lobbyists declare under the Lobbying Disclosure Act; and what they and their lobbyists gave to politicians. From the files of the Clerk of the House. How it is fetched: [sourcing](../../../sourcing/house/LD_lobbying_disclosures.md). Counts are of the crawl of 2026-12-31.

| Aspect | Value |
|---|---|
| Unit | A filing: a registration (LD-1), a quarter's activity for one client (LD-2), or a half-year's contributions (LD-203) |
| Producer | Registrants and lobbyists declare; the [Clerk of the House](https://lobbyingdisclosure.house.gov/) publishes, under [2 USC 1601 to 1614](https://uscode.house.gov/us/usc/t2/s1602/) |
| Tables | Raw: 6 in `duckdata.raw.house.lobbying_disclosures`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | LD-2 and LD-1: useful from 2012 Q4 and 2013, strays from 2002. LD-203: 2008 on. Without 2025 Q2 |
| Size | 67,481 registrations, 1,130,873 activity reports, 664,654 contribution reports with 3,126,024 contributions |
| Frequency and lag | Quarterly, due 20 days after the quarter; LD-203 half-yearly, due after 30 |
| Revised | By amendments, which are filings of their own; late filings for years after |
| Not in it | Meetings and their dates, the officials met, bills as a field, lobbying by public bodies and under the thresholds, state lobbying |

## Quirks

1. **LD-2 starts in earnest with 2012 Q4, LD-1 with 2013.** Earlier years hold strays. [Filings by year](coverage_and_comparability.md#filings-by-year).
2. **2025 Q2 is missing** from the House's own offer. [The gap](coverage_and_comparability.md#the-second-quarter-of-2025-is-missing).
3. **Amendments stand beside what they amend,** without naming it. Take the last by `house_id` and period, or a $640,000 quarter counts as $130 million more. [Amendments replace](amounts.md#amendments-replace).
4. **Income and expenses overlap.** An organisation's expenses include the fees that its firms report as income. [What must not be added](amounts.md#what-must-not-be-added).
5. **A blank amount is not zero.** It is under $5,000, or no activity. [A blank amount](amounts.md#a-blank-amount).
6. **An amount is per client and quarter,** never per issue or lobbyist. [What the figure is](amounts.md#what-the-figure-is).
7. **Expenses by methods B and C take in state and grass-roots lobbying.** [Methods](codes.md#expense-methods).
8. **Lists hold the form's blank lines.** 73% of lobbyist items are blank. [Null and blank](reading_the_fields.md#null-and-blank).
9. **In raw, a null contact means there is one.** The House leaves out what the filer filled in, lobbyist IDs too; blank is none. The clean tables have null for both, and name the left out in `absent_fields`. [Withheld](reading_the_fields.md#contact-details-are-withheld).
10. **Lobbyists and clients have names, not numbers.** `house_id` is a registrant and its client; the same client at two firms has two. [Identifiers](identifiers_and_matching.md).
11. **The Senate's number for a client changes** where the House's stays. [`senate_id`](identifiers_and_matching.md#senate_id).
12. **The same filing is at LDA.gov,** found by the Senate registrant and the time it was sent: the same second since 2022-02-18, up to a minute apart before. [Matching](identifiers_and_matching.md#matching-the-senates-copy).
13. **A blank covered position proves nothing.** [Covered positions](reading_the_fields.md#covered-positions).
14. **One gift can stand in several reports,** and `FECA` is not all campaign money. [Contributions repeat](amounts.md#contributions-repeat).
15. **Test filings are in the data,** from 2012 and 2019. [Test filings](coverage_and_comparability.md#test-filings).
16. **Country codes are Olympic, not ISO.** [Countries](codes.md#countries).
17. **Amounts are as typed,** up to $999,999,999, and an amendment can bring the error in. [Impossible amounts](amounts.md#impossible-amounts).

## Files in this directory

| File | Covers |
|---|---|
| [law_and_forms.md](law_and_forms.md) | Who must file what and when, thresholds by year, every line of the three forms with its column, penalties, retention, history |
| [codes.md](codes.md) | Report and registration types, methods, the 79 issue areas, contribution types, agencies, countries |
| [amounts.md](amounts.md) | Rounding, blanks, amendments, double counting, contributions |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Filings by year, the missing quarter, breaks, late filings, test filings |
| [identifiers_and_matching.md](identifiers_and_matching.md) | House and Senate IDs, the match with LDA.gov, joins between forms and to other data |
| [reading_the_fields.md](reading_the_fields.md) | Withheld fields, dates, amounts, agencies, positions, names, convictions, unreadable files |
| [lobbying_disclosures_data_dictionary.md](lobbying_disclosures_data_dictionary.md) | Every column of the 6 raw tables |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [lobbying_disclosures_clean_data_dictionary.md](lobbying_disclosures_clean_data_dictionary.md) | Every column of the clean tables |

The filing system's own help and manuals, at `lda.congress.gov`, answer 403 to scripts and were not read.

## References

| Document | What it covers |
|---|---|
| [Guidance to the Lobbying Disclosure Act](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), revised 2025-02-28 | The Clerk's and the Secretary's reading of the law, line by line, with examples |
| [2 USC 1602](https://uscode.house.gov/us/usc/t2/s1602/), [1603](https://uscode.house.gov/us/usc/t2/s1603/), [1604](https://uscode.house.gov/us/usc/t2/s1604/), [1605](https://uscode.house.gov/us/usc/t2/s1605/), [1606](https://uscode.house.gov/us/usc/t2/s1606/), [1610](https://uscode.house.gov/us/usc/t2/s1610/), [1614](https://uscode.house.gov/us/usc/t2/s1614/) | Definitions, registration, reports, the Clerk's duties, penalties, tax-law estimates, audits |
| [Public Law 104-65](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), [105-166](https://www.govinfo.gov/content/pkg/PLAW-105publ166/html/PLAW-105publ166.htm), [110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm), [115-418](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm) | The Act of 1995, the technical amendments of 1998, HLOGA of 2007, the JACK Act of 2019 |
| [Clerk's lobbying site](https://lobbyingdisclosure.house.gov/) | Notices since 2007: forms, thresholds, deadlines |
| [FAQ on contribution reports](https://lobbyingdisclosure.house.gov/FAQ_CR.html) | Who files an LD-203, accounts, self-employed lobbyists |
| [Notice on terminations](https://lobbyingdisclosure.house.gov/0609_Notice_Lobbyist_Terminations_Final.pdf) and its [clarification](https://lobbyingdisclosure.house.gov/0615_Notice_Lobbyist_Clarification.pdf), [`TAR`](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf), [JACK Act](https://lobbyingdisclosure.house.gov/Notice_re_JACK_Act.pdf) | Line 23, the 79th issue code, convictions |
| [LDA.gov API](https://lda.gov/api/redoc/v1/) | The Senate's copy: codes, field definitions, limits |
| [CRS report RL34377](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html) | How the guidance and thresholds changed from 2008 to 2021 |
| [GAO-26-108486](https://www.gao.gov/products/gao-26-108486), [GAO-25-107523](https://files.gao.gov/reports/GAO-25-107523/index.html) | Yearly audits: how far filings are documented and complete |
