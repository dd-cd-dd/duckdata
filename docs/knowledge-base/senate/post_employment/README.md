# Senate post-employment reports (`senate/post_employment`)

Who left the Senate since November 2007, from which office, and the period in which they may not lobby it: a year for senior staff, two for Senators. The Secretary of the Senate posts it as a report for each year. How it is fetched: [sourcing](../../../sourcing/senate/PEN_post_employment_reports.md). Counts are of the run of 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A separation: one person leaving one office, in one report. Reports overlap |
| Producer | The [Secretary of the Senate, Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/post-employment.htm), under [2 U.S.C. 4702](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap47-subchapI-sec4702.htm) |
| Tables | Clean: 4 in `duckdata.data.senate.post_employment`; start with `notifications`. Raw: `separations`, `reports` and `pages` in `duckdata.raw.senate.post_employment` |
| Time span | Periods that begin from 2007-11-20 to 2026-12-15 |
| Size | 22 reports with 5,072 rows, 4,283 of them distinct; 122 with the two-year bar |
| Frequency and lag | "Updated twice a month (every pay period)", the pages say. About two weeks |
| Revised | The running report is replaced and dates are corrected, without a mark |
| Not in it | Title, pay, next employer, whether the person lobbies, staff paid below the [threshold](restrictions_and_thresholds.md#who-is-on-the-list), any identifier |

The House's counterpart is [`house/post_employment`](../../house/post_employment/README.md).

## Quirks

1. **Rows repeat across reports.** `report2025.xml` has all of `2025/report2025.xml` and more. Count distinct separations, never rows. [Reports overlap](reports_and_coverage.md#reports-overlap).
2. **`begin_date` is the first day of the bar, not the last day of work.** Staff left the day before. [Dates](reports_and_coverage.md#dates).
3. **Two years means a Senator,** or a Vice President. Nothing else tells Senators from staff. Trent Lott is the one Senator with one year. [The length tells who](reports_and_coverage.md#the-length-tells-who).
4. **The bar is on the whole Senate.** Senior staff may not lobby any Senator or Senate employee, where the House's are mostly barred from their own office. [Restrictions](restrictions_and_thresholds.md#who-may-not-contact-whom).
5. **Most departing staff are not listed.** Below $130,500 another Senate rule bars them from their own office, and no list names them. [Who is on the list](restrictions_and_thresholds.md#who-is-on-the-list).
6. **Early March of odd years is a wave, not noise:** staff displaced by an election stay on the payroll for up to 60 days. [Displaced staff](reports_and_coverage.md#displaced-staff).
7. **`DISPLACED COMMITTEE` hides the office** of 109 people who left from 2008 to 2013. [The same section](reports_and_coverage.md#displaced-staff).
8. **`(D)` is two things.** After a committee it is the party; after a Senator a first initial or a state, never the party: `SENATOR JONES (D)` is Doug Jones. [Parentheses](names_and_offices.md#parentheses).
9. **Committee names changed in spring 2019,** when nearly all got a party suffix. A count by `office_name` breaks there. [Two eras](names_and_offices.md#committees-two-eras).
10. **Who died in office is not listed,** nor is their departure dated here. [Senators against the record](reports_and_coverage.md#senators-against-the-record).
11. **One end date is no day:** `02/29/2009`. A plain cast to a date fails on it. [Odd periods](reports_and_coverage.md#odd-periods).

## Files in this directory

| File | Covers |
|---|---|
| [restrictions_and_thresholds.md](restrictions_and_thresholds.md) | The statute and Senate Rule XXXVII: who is barred, who is on the list, exceptions, changes since 2007 |
| [reports_and_coverage.md](reports_and_coverage.md) | Overlaps and corrections, rows by year, lag, what the dates mean, Senators missing, displaced staff |
| [names_and_offices.md](names_and_offices.md) | How names and offices are written, the change of 2019, parentheses, joining other datasets |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [post_employment_clean_data_dictionary.md](post_employment_clean_data_dictionary.md) | Every column of the clean tables |
| [post_employment_data_dictionary.md](post_employment_data_dictionary.md) | Every column of the three raw tables |

## References

| Document | What it covers |
|---|---|
| [18 U.S.C. 207](https://www.govinfo.gov/content/pkg/USCODE-2024-title18/html/USCODE-2024-title18-partI-chap11-sec207.htm) | The criminal restrictions; (e)(1)(A) Senators, (e)(2) Senate staff |
| [2 U.S.C. 4702](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap47-subchapI-sec4702.htm) | The notices and their posting online |
| [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm) | The Honest Leadership and Open Government Act of 2007: sections 101, 103, 105, 531, 532, 535 |
| [Senate Code of Official Conduct, 2021](https://www.ethics.senate.gov/wp-content/uploads/2026/07/3507e6ae-2525-40ac-9ec8-7c6dbfe35933-2021-red-book-the-senate-code-of-official-conduct.pdf) | Rule XXXVII, paragraphs 8 to 10 and 14 |
| [Ethics Committee: conflicts of interest](https://www.ethics.senate.gov/ethicsrules/conflictsofinterest/) | The rules in short, and what the list is |
| [Quick guide on employment negotiations and post-employment, December 2026](https://www.ethics.senate.gov/wp-content/uploads/2026/12/Employment-Negotiations-and-Post-Employment.pdf) | Duties by pay, with the year's threshold |
| [Code of conduct training, July 2026](https://www.ethics.senate.gov/wp-content/uploads/2026/08/2365cbf6-bbe3-48ed-815c-817a2195108f-coc-june2026.pdf) | The three bans side by side |
| [Ethics Committee guidance on the contact ban, May 24, 2012](https://www.ethics.senate.gov/wp-content/uploads/2026/07/d13c73b9-2ae7-4fe0-b0d1-f35f56d0d847-guidance-on-the-post-employment-contact-ban.pdf) | Who is barred from what, with the Committee's reading: informational requests, aiding a violation. The reports' pages point to it, by a link that is dead |
| [Senate Manual, 118th Congress](https://www.govinfo.gov/content/pkg/SMAN-118/pdf/SMAN-118.pdf), sections 98 and 99 | Staff of a Senator who died or resigned, and displaced staff: pay for up to 60 days |
| [CRS RL31126](https://www.senate.gov/reference/resources/pdf/RL31126.pdf) | Lobbying Congress: the rules on lobbyists and on former Members and staff |
