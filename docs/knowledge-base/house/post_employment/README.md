# House post-employment notifications (`house/post_employment`)

Who left the House of Representatives since November 2007, from which office, and the day from which they may lobby it again. The Clerk posts it as one list of Members, officers and senior staff. How it is fetched: [sourcing](../../../sourcing/house/PEN_post_employment_notifications.md). Counts are of the list last changed 2026-12-31, read on 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A notification: one person leaving one office. A person who leaves two offices has two |
| Producer | The [Clerk of the House](https://disclosures-clerk.house.gov/PostEmploymentNotification), under [2 U.S.C. 4702](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap47-subchapI-sec4702.htm) |
| Tables | Clean: `duckdata.data.house.post_employment.notifications`. Raw: `notifications_txt` and `notifications_xml` in `duckdata.raw.house.post_employment`, one list in two formats |
| Time span | Left from 2007-11-26 to 2026-12-03 |
| Size | 5,291 rows, 5,249 names as typed. About 680 rows are Members |
| Frequency and lag | No stated schedule. Staff appear about two months after they leave, by the one list seen |
| Revised | In place, without a mark |
| Not in it | Title, pay, next employer, whether the person lobbies, staff paid below the [threshold](restrictions_and_thresholds.md#the-pay-threshold), any identifier |

The Senate's counterpart is [`senate/post_employment`](../../senate/post_employment/README.md). Its dates [mean something else](who_is_listed.md#comparing-with-the-senate).

## Quirks

1. **A row is a notice, not a finding.** It says the Clerk told a person that a restriction applies, not that the person lobbies, wants to, or broke a rule. [What a row states](restrictions_and_thresholds.md#what-a-row-states).
2. **The bar depends on the office, and the list does not say so.** A former Member may not lobby either chamber; former personal staff are barred only from that Member and the Member's staff. [Who may not contact whom](restrictions_and_thresholds.md#who-may-not-contact-whom).
3. **No column tells Members from staff.** `The Honorable` marks Members from 2017 on. Before that only an office of the person's own name does. [Finding the Members](names_and_offices.md#finding-the-members).
4. **Rows are not people.** Shared staff have a row for each office, one of them 17, and two Members are entered twice. [One person, several rows](who_is_listed.md#one-person-several-rows).
5. **The two raw tables are one list.** Use one of them; never add them up.
6. **Row 1979 is a test:** `test,test`, office `TEST`, 01/20/2017.
7. **Odd years are high.** Terms end on 3 January of odd years, and the staff leave with the Members. 2023 has 678 rows, 2022 has 239. Compare [two-year Congresses](who_is_listed.md#rows-by-year), not years.
8. **The last months are incomplete.** Staff who left in November and December 2026 were not yet on the list of 31 December. [Lag](who_is_listed.md#lag).
9. **Not every departed Member is there.** Members who died in office are absent, and so are most who moved to the Senate, but 17 movers are listed: a row does not mean having left Congress. [Members against the record](who_is_listed.md#members-against-the-record).
10. **The last day of a term is 2 January in 2013 and 2015** and 3 January in other years. [Dates](who_is_listed.md#dates).
11. **Office names are cut at about 30 characters,** and a committee changes its name with the majority. [Offices](names_and_offices.md#offices).
12. **A vacant seat is an office.** When a Member dies or resigns the staff stay under the Clerk, and leave an office named for the district. [Vacant districts](names_and_offices.md#vacant-districts).

## Files in this directory

| File | Covers |
|---|---|
| [restrictions_and_thresholds.md](restrictions_and_thresholds.md) | The law: who is barred from whom, for how long, from what pay; exceptions, penalties, changes since 2007 |
| [who_is_listed.md](who_is_listed.md) | Coverage by year, lag, Members missing, duplicates, what the dates mean, comparing with the Senate |
| [names_and_offices.md](names_and_offices.md) | How names and offices are written, finding Members, committee renames, joining other datasets |
| [clean_tables.md](clean_tables.md) | How the clean table is derived, checked and queried |
| [post_employment_clean_data_dictionary.md](post_employment_clean_data_dictionary.md) | Every column of the clean table |
| [post_employment_data_dictionary.md](post_employment_data_dictionary.md) | Every column of the two raw tables |

## References

| Document | What it covers |
|---|---|
| [18 U.S.C. 207](https://www.govinfo.gov/content/pkg/USCODE-2024-title18/html/USCODE-2024-title18-partI-chap11-sec207.htm) | The restrictions. Subsection (e) is the legislative branch |
| [2 U.S.C. 4702](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap47-subchapI-sec4702.htm) | The notices and their posting online |
| [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm) | The Honest Leadership and Open Government Act of 2007, which created both and dates them |
| [Clerk's page](https://disclosures-clerk.house.gov/PostEmploymentNotification) | The list, a search, and whom to ask |
| [Ethics Committee memo for staff, December 2026](https://ethics.house.gov/wp-content/uploads/2026/12/FINAL-Post-Employment-for-Staff-2026.pdf), [for Members and officers](https://ethics.house.gov/wp-content/uploads/2026/12/FINAL-Post-Employment-Member-and-Officer-2026.pdf) | The guidance in force, with examples |
| Memos of 2024 [for staff](https://ethics.house.gov/wp-content/uploads/2024/12/FINAL-Post-Employment-for-Staff.pdf), [for Members](https://ethics.house.gov/wp-content/uploads/2024/12/FINAL-Post-Employment-Member-2024.pdf) | The same a Congress earlier |
| [Annual pay memo, 2026](https://ethics.house.gov/wp-content/uploads/2026/01/2026-Annual-Pay-Memo.pdf) | The thresholds of the year, also for the House's support offices |
| [House Ethics Manual: post-employment restrictions](https://ethics.house.gov/manual/post-employment-restrictions/) | The rules as of 2008, with that year's thresholds |
| [CRS RL31126](https://www.senate.gov/reference/resources/pdf/RL31126.pdf) | Lobbying Congress: the rules on lobbyists and on former Members and staff |
