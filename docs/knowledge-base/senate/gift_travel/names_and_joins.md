# Names and joins

What identifies a filing, a traveller, an office, a trip and a sponsor, and what each joins to. Counts are of the index of 2026-12-31, 1,992 filings.

## What identifies what

| Thing | Key | Good for |
|---|---|---|
| Filing | `document_id`, year and token of the PDF's address | Joining `filings`, `documents` and the clean tables. Case matters. The tokens carry no order |
| Traveller | None. `last_name` with `first_name` | 1,076 names |
| Office | None. `office_name`, a person's name | 119 spellings of 118 people. The clean table calls it `member_name`, and its [`member_bioguide_id`](clean_tables.md) is the Senator's Bioguide ID |
| Trip | `trip_id` of the [clean table](clean_tables.md), by traveller, office and dates | [Trips and groups](#trips-and-groups) |
| Sponsor, destination | Not in the index | [Sponsors](#sponsors) |

No identifier here occurs in any other data set, so every join out of it is by name and date.

## The office is a Senator

- **`office_name` is who signed as supervisor,** `LAST, FIRST`, not where the traveller works. The staff of a committee stand under its chairman or its ranking member: a traveller who wrote "Foreign Relations" is under `RISCH, JAMES E` ([2023](https://giftrule-disclosure.senate.gov/media/2023/cnJe2ag5jUuXGGxt52lg.pdf)).
- **So a count per Senator mixes** the personal office, the committee and the leadership office. Senators who lead a large committee look busier than others. Which staff are whose is in the PDF: the employing office or committee stands on form RE-1, on the portal's print of the sponsor's certification and on the cover sheet of an amendment.
- **Staff move with the gavel.** A traveller found under two Senators may never have changed desks.
- **`BERRY, SONCERIA`** (6 filings of 2023) is no Senator. She was [Secretary of the Senate](https://www.senate.gov/about/officers-staff/secretary-of-the-senate/secretaries.htm) from 2021 to 2025, and signed for her own staff.
- **A Member's filing** (107, by 43 Senators) has the Senator as traveller and as office. The surnames always agree, the first names not: `DURBIN, RICHARD J` files as `RICHARD`, `CARDIN, BENJAMIN` as `BEN`. No filing of staff has the surname of its office.

## From office to Senator

The clean tables do this. By hand, the Senate's [list of Senators](https://www.senate.gov/general/contact_information/senators_cfm.xml) has the Bioguide ID, party and state of the 100 in office, and a [second list](https://www.senate.gov/legislative/LIS_MEMBER/cvc_member_data.xml) adds the LIS ID of roll calls and the committees. Both need the [US proxy](../../../../infra/README.md). By surname alone, 96 offices with 1,800 filings match one person. The traps:

| Trap | Offices |
|---|---|
| Out of office on 2026-12-31, so not on the list | `BRAUN`, `BUTLER`, `CARDIN`, `CARPER`, `CASEY`, `MANCHIN`, `MENENDEZ`, `MULLIN`, `PORTMAN`, `ROMNEY`, `RUBIO`, `SASSE`, `SINEMA`, `STABENOW`, `TOOMEY`, `VANCE` and others: with `LUJAN` and `BERRY` 21 names, 155 filings |
| Two of one surname | `SCOTT, RICK` (Florida) and `SCOTT, TIM` (South Carolina) |
| **A successor of the same surname** | `GRAHAM, LINDSEY`. The list of 2026-12-31 has another Senator Graham of South Carolina, Darline: a join by surname gives his filings to her |
| Accent | `LUJAN`, on the list `Luján` |
| Spelling varies in the index | `BUTLER, LAPHONZA` and `BUTLER., LAPHONZA` |
| No space after the comma | `BUDD,TED`, `BLUNT ROCHESTER,LISA` |
| First names differ | 26 of those that match as written, mostly by a middle name: `SUSAN` for Susan M. Eight in the first name itself, such as `CHUCK` for Charles E. and `MAGGIE` for Margaret Wood |

Party and state are the Senator's, and not in this data. Take them as of the trip.

## The traveller

- **All capitals, as typed.** Nicknames stand in brackets, `ROLLAND (RON)`; suffixes with the surname, `BURTON JR`.
- **Two people of one name are one,** and one person with two spellings is two. Neither shows in the index. 618 names occur once; the most frequent has 18 filings.
- **48 names stand under more than one office,** and one more under two spellings of the same: a new job, a committee with a new chairman, or two people.
- **The title and the duty station** are on the sponsor's certification when the portal printed it, and in the list of invitees.
- **Salaries and dates of employment** of Senate staff are in the [Report of the Secretary of the Senate](https://www.senate.gov/legislative/common/generic/report_secsen.htm), by office and name, twice a year. A join on name and period can tell a committee's staff from the Senator's, and namesakes apart. We do not collect it.

## Trips and groups

- **One traveller, several filings:** 99 trips, with 202 filings. The index has no word for it. `trip_id` puts filings of one traveller and office together that begin on the same day or share more than one day, as [amendments often have other dates](coverage_and_quality.md#wrong-dates).
- **How good the rule is:** on 84 trips at least two filings have equal dates. 17 pairs of filings have dates that overlap but differ: the first pages show one trip each time. Two pairs share only the day on which one trip ends and the next begins, and there the sponsors differ: they stay two trips ([one](https://giftrule-disclosure.senate.gov/media/2026/YlzaoTicEuNFHMO8mv2A.pdf), [two](https://giftrule-disclosure.senate.gov/media/2026/giKOuPhwJEiXkz3G2DJVOA.pdf)).
- **Where it can fail:** a wrong end date months late would draw in a later trip. In the index of 2026-12-31 it does not. An amendment typed with dates that do not overlap would stand alone.
- **Several travellers, one trip:** nothing ties them. Equal dates suggest it: 35 filings of 33 offices have 2023-10-27 to 29. Only the sponsor and the trip's name in the PDFs prove it.

```sql
select begin_travel_date, end_travel_date, count(distinct (filer_last_name, filer_first_name)) as travellers,
    count(distinct coalesce(member_bioguide_id, member_name)) as offices
from duckdata.data.senate.gift_travel.filings
group by all
order by travellers desc
limit 10;
```

## Sponsors

Read from the PDF, a sponsor's name can be looked up in:

| Data set | Tells | By |
|---|---|---|
| [Lobbying disclosures](../../house/lobbying_disclosures/README.md) | Whether it lobbied, or had lobbyists, at the time; what the certification says of it can be checked | Name of registrant or client |
| [Foreign agents](../../../sourcing/doj/FARA_foreign_agents_registration.md) | The same for foreign principals | Name |
| [Tax-exempt organisations](https://www.irs.gov/charities-non-profits/tax-exempt-organization-search) (IRS) | 501(c)(3) or not, private foundation or public charity | Name, city; the certification has the address, not the tax number |
| [House gift travel](#the-house) | The same sponsor's other trips, in text | Name as typed there |

## The House

The House's [gift travel filings](../../../sourcing/house/GTF_gift_travel_filings.md) are the same kind of record under the same Act, and its index has sponsor and destination. A trip offered to both chambers, which the sponsor's form says, has filings in both. Equal dates find the candidates, and the House's sponsor then names what the Senate's index leaves out. That is a lead to check in the PDF, not a fact.

Differences that matter when the two are put together are in [Against the House](rules_and_deadlines.md#against-the-house).

## Financial disclosure

Senators and senior staff report reimbursed travel in Part 6 of their yearly report in the Senate's [eFD](https://efdsearch.senate.gov/), unless they filed it here in time ([rules](rules_and_deadlines.md#what-is-filed-elsewhere)). The two sets should overlap only for late filings, and of those only where the source paid more than the yearly threshold, $480 in 2025 and $525 in 2026. Part 6 mostly has no amounts. The join is the filer's name, the sponsor and the dates; there is no shared number. How eFD is reached: [sourcing](../../../sourcing/house/FD_financial_disclosure_reports.md).
