# Names and joins

What identifies a filing, a traveller, an office, a trip and a sponsor, and what each joins to. Counts are of the index of 2026-12-31, 1,992 filings.

## What identifies what

| Thing | Key | Good for |
|---|---|---|
| Filing | `document_id`, year and token of the PDF's address | Joining `filings`, `documents` and the clean tables. Case matters. The tokens carry no order |
| Traveller | None. `last_name` with `first_name` | 1,076 names |
| Office | None. `office_name`, a person's name | 119 spellings of 118 people. `senator_bioguide_id` of the [clean table](clean_tables.md) is the Senator's Bioguide ID |
| Trip | None. Same traveller, office and dates | [Trips and groups](#trips-and-groups) |
| Sponsor, destination | Not in the index | [Sponsors](#sponsors) |

No identifier here occurs in any other data set, so every join out of it is by name and date.

## The office is a Senator

- **`office_name` is who signed as supervisor,** `LAST, FIRST`, not where the traveller works. The staff of a committee stand under its chairman or its ranking member: a traveller who wrote "Foreign Relations" is under `RISCH, JAMES E` ([2023](https://giftrule-disclosure.senate.gov/media/2023/cnJe2ag5jUuXGGxt52lg.pdf)).
- **So a count per Senator mixes** the personal office, the committee and the leadership office. Senators who lead a large committee look busier than others. Which staff are whose is on form RE-1 only.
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
| First names differ | 26 of those that match: `CHUCK` for Charles E., `MAGGIE` for Margaret Wood |

Party and state are the Senator's, and not in this data. Take them as of the trip.

## The traveller

- **All capitals, as typed.** Nicknames stand in brackets, `ROLLAND (RON)`; suffixes with the surname, `BURTON JR`.
- **Two people of one name are one,** and one person with two spellings is two. Neither shows in the index. 618 names occur once; the most frequent has 18 filings.
- **49 names stand under more than one office:** a new job, a committee with a new chairman, or two people.
- **The title and the duty station** are on the sponsor's certification when the portal printed it, and in the list of invitees.
- **Salaries and dates of employment** of Senate staff are in the [Report of the Secretary of the Senate](https://www.senate.gov/legislative/common/generic/report_secsen.htm), by office and name, twice a year. A join on name and period can tell a committee's staff from the Senator's, and namesakes apart. We do not collect it.

## Trips and groups

- **One traveller, several filings:** 84 trips by the rule above, with 171 filings. It undercounts: 19 further pairs of one traveller have dates that overlap but differ, mostly one trip typed twice.
- **Several travellers, one trip:** nothing ties them. Equal dates suggest it: 35 filings of 33 offices have 2023-10-27 to 29. Only the sponsor and the trip's name in the PDFs prove it.

```sql
select begin_travel_date, end_travel_date, count(distinct (last_name, first_name)) as travellers,
    count(distinct office_name) as offices
from duckdata.raw.senate.gift_travel.filings
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.gift_travel.filings)
group by all
order by travellers desc
limit 10;
```

## Sponsors

Read from the PDF, a sponsor's name can be looked up in:

| Data set | Tells | By |
|---|---|---|
| [Lobbying disclosures](../../../sourcing/senate/LDA_lobbying_disclosure.md) | Whether it lobbied, or had lobbyists, at the time; what the certification says of it can be checked | Name of registrant or client |
| [Foreign agents](../../../sourcing/doj/FARA_foreign_agents_registration.md) | The same for foreign principals | Name |
| [Tax-exempt organisations](https://www.irs.gov/charities-non-profits/tax-exempt-organization-search) (IRS) | 501(c)(3) or not, private foundation or public charity | Name, city; the certification has the address, not the tax number |
| [House gift travel](#the-house) | The same sponsor's other trips, in text | Name as typed there |

## The House

The House's [gift travel filings](../../../sourcing/house/GTF_gift_travel_filings.md) are the same kind of record under the same Act, and its index has sponsor and destination. A trip offered to both chambers, which the sponsor's form says, has filings in both. Equal dates find the candidates, and the House's sponsor then names what the Senate's index leaves out. That is a lead to check in the PDF, not a fact.

Differences that matter when the two are put together are in [Against the House](rules_and_deadlines.md#against-the-house).

## Financial disclosure

Senators and senior staff report reimbursed travel in Part 6 of their yearly report in the Senate's [eFD](https://efdsearch.senate.gov/), unless they filed it here in time ([rules](rules_and_deadlines.md#what-is-filed-elsewhere)). The two sets should overlap for late filings only. The join is the filer's name, the sponsor and the dates; there is no shared number. How eFD is reached: [sourcing](../../../sourcing/house/FD_financial_disclosure_reports.md).
