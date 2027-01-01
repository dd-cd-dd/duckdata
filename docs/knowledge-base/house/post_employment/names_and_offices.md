# Names and offices

The House list has two texts to work with, a name and an office, and no identifier. Measured 2027-01-01.

## Names

`employee_name` is `LAST,FIRST, M`, typed by hand.

| Form | Example | Rows |
|---|---|---|
| Last, first and middle initial, in two commas | `LAST,FIRST, M` | 3,836 |
| One comma | `LAST,FIRST` or `LAST,FIRST M.` | 1,436 |
| A Member since 2017 | `Carney, Jr.,The Honorable John C.` | 385 in any capitals, 382 written exactly `The Honorable` |
| Suffix after the last name, with a comma of its own | `RAHALL, II,NICK J.` | 19 |
| Nickname in quotes | `Cramer, Jr.,Robert E. "Bud"` | 5 |
| First and last name swapped | `VITO,FOSSELLA`; `DAN,BURTON`; `RODNEY,ALEXANDER`; `FREDERICK R.,HILL`; `LEIGH R.,GREDEN` | 5 found |

- **Do not split on commas alone:** `JR.` and `II` shift the parts. The clean table [has them parted](post_employment_clean_data_dictionary.md).
- **Capitals changed.** Most rows are all capitals, Members' since 2017 are in mixed case. Compare without case.
- **Misspelt Members** occur: `LEUTKEMEYER`, `BUCHSON`, `PARLMUTTER`, `RUCH`. Often the name of the office is misspelt with them.
- **The XML has a space after the last name's comma,** the text has none. That is all the two raw tables differ by.

## Finding the Members

- **From 2017 on** `The Honorable` stands before the first name. Eight rows of 2015 and 2016 have it too.
- **Before that** a Member is a row whose office bears the person's own name: `PICKERING,CHARLES W. "CHIP"` leaving his own office.
- **`LA-06`** is Richard Baker himself. `WA-04` is a member of Doc Hastings's staff named Todd Young, not the Member from Indiana of that name.
- Together they give 681 rows, Ciro Rodriguez, typed `Rodriquez`, included. The clean table marks each, and by which of the two.

```sql
select
    extract(year from strptime(termination_date, '%m/%d/%Y')) as left_in,
    count(*) as members
from duckdata.raw.house.post_employment.notifications_txt
where employee_name ilike '%the honorable%'
    and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.post_employment.notifications_txt)
group by all
order by left_in;
```

## Offices

`office_name` has 1,362 spellings, 1,339 once double spaces are made one (141 rows have them). Most are cut at 30 characters, as the payroll has them: `COMMITTEE ON FINANCIAL SERVICE`, `COMM OVERSIGHT & ACCOUNTABILIT`. Fourteen rows are longer, typed in full.

| Kind | Rows, about | Looks like |
|---|---:|---|
| Members' own departures | 681 | `LAST, FIRST M` of the same person |
| Staff of a Member | 2,120 | `LAST, FIRST M` of the Member |
| Staff of a [vacant district](#vacant-districts) | 139 | `OFC 6TH CONGRESSIONAL DIST FL` |
| Committees, leadership and [support offices](#support-offices) | 2,350 | `COMMITTEE ON APPROPRIATIONS` |

The largest: Appropriations 192, Energy and Commerce 143, Chief Administrative Office 123, Financial Services 122 in two spellings, Transportation 116, Ways and Means 95, Judiciary 92, the Speaker 92, Armed Services 90.

### Committees change their names

Most when the majority does. Group on the clean table's `committee_code`, or by hand. First and last departure under each name:

| Committee | Names on the list |
|---|---|
| Oversight | `COMM ON OVERSIGHT & GOVT REFRM` 2008 to 2018, `COMM ON OVERSIGHT AND REFORM` 2019 to February 2023, `COMM OVERSIGHT & ACCOUNTABILIT` July 2023 to January 2025, `COMM OVERSIGHT & GOVT REFORM` from February 2025; four rows in full |
| Education | `COMM ON EDUCATION AND LABOR` 2008 to 2010, `COMM ON EDU AND THE WORKFORCE` 2011 to 2018, `COMM ON EDU AND LABOR` December 2018 to January 2023, `COMM ON EDU AND WORKFORCE` from March 2023 |
| Ethics | `STANDARDS OF OFFICIAL CONDUCT` to 2009, `COMMITTEE ON ETHICS` from January 2011 |
| Science | `COMM ON SCIENCE AND TECHNOLOGY` to 2010, `COMM ON SCI, SPACE, AND TECH` from 2011 |

Committees that ended: Energy Independence and Global Warming (to January 2011), Benghazi (2016 to 2017), Climate Crisis, January 6th, Economic Disparity and Modernization (all to January 2023). `TASK FORCE`, 8 rows from August 2024 to January 2025, does not say which.

### Vacant districts

When a Member dies or resigns, the staff stay on the payroll until a successor is elected, under the Clerk ([2 U.S.C. 5324 and 5325](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap53.htm); [vacant offices today](https://clerk.house.gov/Members/ViewVacancies)). Who then leaves is listed under the district: 139 rows. `LRG` is at large, and eight rows of 2025-01-02 are `OFC LRG CONGRESSIONAL DIST PR`, Puerto Rico. The former Member's name is not given.

### Support offices

Staff of the Chief Administrative Office (123), Clerk (39), Legislative Counsel (24), Sergeant at Arms (23), General Counsel (16), Inspector General (13), Interparliamentary Affairs (10) and nine smaller offices: 270 rows. By the law their bar covers [their own office only](restrictions_and_thresholds.md#who-may-not-contact-whom), from a higher pay than other staff's: [level IV](restrictions_and_thresholds.md#level-iv).

### Leadership and member organisations

- **Leadership** offices are named for the role, not the person: `OFFICE OF THE SPEAKER`, `OFC OF MAJORITY FLOOR LEADER`. The date says whose. 21 spellings are 13 offices in the clean table's `leadership_office`. `116TH CONGRESS SPEAKER OFFICE` and its like are second accounts of that Congress (unverified).
- **`ELIGIBLE CMO-`** is an eligible congressional member organisation (ECMO): a caucus with staff of its own. 14 rows. The Ethics Committee holds them to the rules of [committee staff](restrictions_and_thresholds.md#who-may-not-contact-whom) ([memo](https://ethics.house.gov/wp-content/uploads/2026/12/FINAL-Post-Employment-for-Staff-2026.pdf), page 9). `CBC` is the Congressional Black Caucus, `RSC` the Republican Study Committee (our reading of the letters).

## Joining other datasets

Nothing but names and offices joins, and names repeat across people. Use the last name, the first name and a third fact: the office, the district or the date.

| Dataset | Joins on | What it adds |
|---|---|---|
| [`senate.post_employment`](../../senate/post_employment/names_and_offices.md#joining-the-house-list) | Name | The same person leaving the Senate: 274 pairs of rows, 245 people, by last name, first name and middle initial. Candidates, not matches |
| `house.members` | `bioguide_id`, `office_member_bioguide_id`; the district of a vacant office | State, party, terms |
| `house.disbursements` | Name and office in the last quarters before leaving | Title and pay: whether the [threshold](restrictions_and_thresholds.md#the-pay-threshold) was passed |
| `house.financial_disclosures` | Name | The termination report, due within 30 days; agreements with the next employer |
| `house.lobbying_disclosures`, [`senate.lobbying_disclosures`](../../../sourcing/senate/LDA_lobbying_disclosure.md) | Lobbyist's name, and the office in the text of `covered_position` | Who went on to lobby, for whom, since when |

Those to the Senate's list, `house.members` and `house.lobbying_disclosures` were tried: queries and match rates are under [Joining](clean_tables.md#joining). `house.disbursements` and `house.financial_disclosures` were not. A lobbyist's registration within a year of leaving is no sign of a violation: the bar is on [certain contacts](restrictions_and_thresholds.md#who-may-not-contact-whom), not on lobbying.
