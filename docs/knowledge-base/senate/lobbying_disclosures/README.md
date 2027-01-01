# Senate lobbying disclosures (`senate/lobbying_disclosures`)

Who lobbies the federal government, for which client, on what, and for how much, as lobbying firms and organisations with their own lobbyists declare under the Lobbying Disclosure Act; and what they and their lobbyists gave to politicians. From LDA.gov, the database of the Senate Office of Public Records, back to 1999. How it is fetched: [sourcing](../../../sourcing/senate/LDA_lobbying_disclosure.md).

Counts over all years are the API's of 2026-12-31. Counts of what filings hold are of those for 1999 and 2016, read from the lake on 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A filing: a registration (LD-1), a period's activity for one client (LD-2), or a half-year's contributions (LD-203) |
| Producer | Registrants and lobbyists declare; the [Office of Public Records](https://www.senate.gov/legislative/opr.htm) of the Secretary of the Senate publishes, under [2 USC 1601 to 1614](https://uscode.house.gov/us/usc/t2/s1602/) |
| Tables | Raw: 9 in `duckdata.raw.senate.lobbying_disclosures`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | LD-1 and LD-2: 1999 on. LD-203: 2008 on |
| Size | 142,952 registrations, 1,862,832 activity reports, 677,794 contribution reports; 17,622 registrants, 138,005 clients, 89,248 lobbyists |
| Frequency and lag | Quarterly, due 20 days after the quarter, half-yearly before 2008; LD-203 half-yearly, due after 30 |
| Revised | By amendments, which are filings of their own; late filings for years after |
| Not in it | Meetings and their dates, the officials met, bills as a field, who stopped lobbying, lobbying by public bodies and under the thresholds, state lobbying |

The House has the same filings: [its copy](../../house/lobbying_disclosures/README.md) is fuller in detail and nearly empty before late 2012. [Which to use](coverage_and_comparability.md#against-the-houses-copy).

## Quirks

1. **Amendments stand beside what they amend,** without naming it. Take the last by client and period, or one $2.6 million quarter counts as $36 million. [Amendments](amounts.md#amendments-stand-beside).
2. **Income and expenses overlap.** An organisation's expenses include the fees that its firms report as income. [What must not be added](amounts.md#what-must-not-be-added).
3. **A null amount is not zero.** It is under $5,000 ($10,000 to 2007), or no activity, or for filings of 2003 to 2007 perhaps an amount that nobody copied from the page. [A null amount](amounts.md#a-null-amount).
4. **An amount is per client and period,** never per issue or lobbyist. [What the figure is](amounts.md#what-the-figure-is).
5. **Registrant and client are as they stand today,** name included, in the oldest filing too. [Today's](identifiers_and_matching.md#the-registrant-and-client-are-todays).
6. **Agencies are of the filing, not of the issue,** in all that was posted before 2021-02-14, though they stand under each issue. [Agencies](reading_the_fields.md#agencies-are-of-the-filing).
7. **Old records are thin.** For 1999 there are no specific issues, positions or addresses. [Old filings](coverage_and_comparability.md#old-filings-are-thin).
8. **2008 doubles the filings,** since reports turned from half-yearly to quarterly. [Filings by year](coverage_and_comparability.md#filings-by-year).
9. **`client_id` is not a key,** `client.id` is, and the same client at two firms has two. [Two numbers](identifiers_and_matching.md#two-numbers-for-a-client).
10. **A lobbyist's `id` is a name at a registrant,** not a person. [Lobbyists](identifiers_and_matching.md#lobbyists).
11. **The API leaves out four lines of the LD-2:** lobbyists, issues, affiliates and foreign entities removed. [What is left out](law_and_forms.md#what-the-api-leaves-out).
12. **Foreign entities are on the registration,** seldom on a report. [Foreign entities](reading_the_fields.md#foreign-entities-and-affiliates).
13. **A last `Y` in `filing_type` is "no activity",** but `YY` is a year-end report. [Filing types](codes.md#filing-types).
14. **A null covered position proves nothing.** [Covered positions](reading_the_fields.md#covered-positions).
15. **One gift can stand in several reports.** [Contributions repeat](amounts.md#contributions-repeat).
16. **Amounts are as typed,** gifts of $5,000,000 included. [Impossible amounts](amounts.md#impossible-amounts).
17. **1.7% of the House's LD-1 and LD-2 filings are missing here,** for 2016, mostly filings with a client number the Senate does not know. [Against the House's copy](coverage_and_comparability.md#against-the-houses-copy).

## Files in this directory

| File | Covers |
|---|---|
| [law_and_forms.md](law_and_forms.md) | Who must file what and when, thresholds by year, every line of the three forms with its column, penalties, retention, history |
| [codes.md](codes.md) | Filing types, methods, the 79 issue areas, agencies, countries, contribution types |
| [amounts.md](amounts.md) | Rounding, nulls, amounts only in the document, amendments, double counting, contributions |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Filings by year, what old ones lack, late filings, breaks, the comparison with the House's copy |
| [identifiers_and_matching.md](identifiers_and_matching.md) | Registrant, client and lobbyist numbers, the match with the House, joins to other data |
| [reading_the_fields.md](reading_the_fields.md) | Nulls, JSON, dates, agencies, issues, positions, foreign entities, gifts, convictions |
| [lobbying_disclosures_data_dictionary.md](lobbying_disclosures_data_dictionary.md) | Every column of the 9 raw tables, and every key of the JSON |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [lobbying_disclosures_clean_data_dictionary.md](lobbying_disclosures_clean_data_dictionary.md) | Every column of the clean tables |

## Terms

The [LDA.gov terms of service](https://lda.gov/api/tos/), last changed 2019-08-22, ask that whoever uses the data cite the date it was accessed and state plainly:

> Senate Office of Public Records cannot vouch for the data or analyses derived from these data after the data have been retrieved from LDA.gov.

- **Date of access:** our first reading began on 2026-12-31. `dd_as_at_date` is the date for each record.
- **Content may not be changed** and still be cited as LDA.gov's. Raw is as sent; the clean tables are ours.
- **The Senate Seal** may not be used.

## References

| Document | What it covers |
|---|---|
| [Guidance to the Lobbying Disclosure Act](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), revised 2025-02-28 | The Secretary's and the Clerk's reading of the law, line by line, with examples |
| [2 USC 1602](https://uscode.house.gov/us/usc/t2/s1602/), [1603](https://uscode.house.gov/us/usc/t2/s1603/), [1604](https://uscode.house.gov/us/usc/t2/s1604/), [1605](https://uscode.house.gov/us/usc/t2/s1605/), [1606](https://uscode.house.gov/us/usc/t2/s1606/), [1607](https://uscode.house.gov/us/usc/t2/s1607/), [1614](https://uscode.house.gov/us/usc/t2/s1614/) | Definitions, registration, reports, the Secretary's duties, penalties, rules of construction, audits |
| [Public Law 104-65](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), [105-166](https://www.govinfo.gov/content/pkg/PLAW-105publ166/html/PLAW-105publ166.htm), [110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm), [115-418](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm) | The Act of 1995, the technical amendments of 1998, HLOGA of 2007, the JACK Act of 2019 |
| [LDA.gov API documentation](https://lda.gov/api/redoc/v1/) | Fields, codes, change log, caveats |
| [Senate page on lobbying disclosure](https://www.senate.gov/legislative/lobbyingdisc.htm), with its [FAQ](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm), [deadlines](https://www.senate.gov/legislative/Public_Disclosure/filing_deadlines.htm) and [thresholds](https://www.senate.gov/legislative/Public_Disclosure/new_thresholds.htm) | For filers: IDs, name changes, no activity, specific issues |
| [How to obtain a lobbyist ID](https://www.senate.gov/legislative/Public_Disclosure/ObtainLobbyistID.htm), [FAQ on contribution reports](https://lobbyingdisclosure.house.gov/FAQ_CR.html) | Accounts for the LD-203 |
| [Clerk's lobbying site](https://lobbyingdisclosure.house.gov/) | Notices since 2007, for filers with both chambers |
| [Thresholds of 2005](https://www.senate.gov/pagelayout/legislative/one_item_and_teasers/Registration_thresholds_page.htm), [CRS RL34377](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html), [CRS RS20725](https://www.everycrsreport.com/reports/RS20725.html) | How thresholds and guidance changed; what was online in 2008 |
| [GAO-26-108486](https://www.gao.gov/products/gao-26-108486), [GAO-25-107523](https://files.gao.gov/reports/GAO-25-107523/index.html) | Yearly audits, on samples of this database |
