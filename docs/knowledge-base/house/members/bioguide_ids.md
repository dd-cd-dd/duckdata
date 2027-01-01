# The Bioguide ID and how to join on it

What the ID identifies, for whom this dataset has it, which other identifiers the sources carry, and how the other House and Senate datasets join. Counts are of 2027-01-01, with 8,551 of 11,057 hearings landed.

## What it is

- **One person, for life.** The [Clerk's guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) says the ID comes from the Biographical Directory of Congress and stays with a Member who resigns and returns, changes name, or is elected to the Senate or the Vice Presidency. 55 people in the Directory editions sat in both chambers, each under one ID.
- **A letter and six digits.** All 4,273 IDs here have that form. The guide says the letter is that of the surname; it is the surname of the day it was assigned. Marie Gluesenkamp Perez is `G000600` and filed here under Perez.
- **Given before a Member is sworn.** All 441 Members-elect of the 120th Congress had one in the file of 2026-12-17.
- **Not a seat or a term.** For those use `statedistrict` and the Congress.
- The number has no meaning that we found documented.

The [Library of Congress](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/MemberEndpoint.md), GPO, the Clerk and the Senate all use the same ID. The directory itself, bioguide.congress.gov, [may not be crawled](../../../sourcing/house/MEM_member_lists.md#the-biographical-directory).

## Coverage by period

The [Biographical Directory of 2005](documents.md#the-biographical-directory) names everybody who served, without IDs, so it measures what the other sources have. Of a Congress's people in the book, those with an ID:

| Congresses | Years | House | Senate |
|---|---|---|---|
| 1st to 83rd | 1789 to 1954 | 8 in 100: who also served later, or became a Senator | All but William Vare |
| 84th to 89th | 1955 to 1966 | 20 rising to 53 in 100 | All |
| 90th and 91st | 1967 to 1970 | 65 and 73 in 100 | All |
| 92nd | 1971 to 1972 | 83 in 100 | All |
| 93rd to 97th | 1973 to 1982 | 96 to 100 in 100 | All |
| Since the 98th | Since 1983 | All but Catherine Long of Louisiana (99th), `L000411` in the [Congressional Record Index](https://www.govinfo.gov/app/collection/cri) of 1985 | All |

The book ends with 2004. Since then the House is known by its roll calls, one a month, and by the bills of each year. William Vare of Pennsylvania was elected in 1926 and never seated; the Senate's page of the State leaves him out.

| Source | People with an ID | In no other source |
|---|---:|---:|
| The Senate's page of each State | 2,020 | 1,160 |
| History of Bills, since 1983 | 2,126 | 107 |
| Congressional Record, since 1994 | 1,782 | 0 |
| Directory, 1997 to 2022 | 1,428 | 1 |
| Roll calls, since 2003 | 1,258 | 1 |
| Hearings, 8,551 of 11,057 landed | 867 | 370 |
| The Clerk's three files | 568 | 109 |
| All | 4,273 | |

Those only in the Clerk's files were elected in 2026 and have not sat. `persons` has the 4,163 who did, 2,853 of them in the House and 2,019 in the Senate. For scale, the introduction of the printed [Biographical Directory](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222) counts nearly 12,000 people to 2005, and the Library of Congress's API listed 2,697 on 2027-01-01.

The gap is the House before 1973. No first-party source open to automated access lists those IDs: the directory's own site refuses it, and GPO's records name Members from 1961 on. Use `biographies` and `biography_service` for them: name, State, party and days, back to 1774.

## Names of the column

| Table | Column | No ID is |
|---|---|---|
| `members`, `committee_assignments` | `bioguide_id` | `''`, a vacant seat |
| `members` | `predecessor_memindex`, the ID of who left | null |
| `directory_members` | `bioguide_id` | null |
| `roll_call_members` | `name_id` | null, all votes before 2003 |
| `gpo_record_members` | `bioguide_id` | null |
| `duckdata.raw.senate.members`: `senators`, `senators_lis`, `senators_lis_committees` | `bioguide_id` | never |

## Other identifiers

| Identifier | Where | Use |
|---|---|---|
| `statedistrict`, `CA12` | `members` | A seat of today. `00` at large, a Delegate or the Resident Commissioner. American Samoa is `AQ`, not the postal `AS` |
| `lis_member_id`, `S428` | `duckdata.raw.senate.members.senators_lis` | Joins the Senate's [roll call XML](https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00001.xml), which has no Bioguide ID |
| `gpoId`, `authorityId` | `gpo_record_members.ids_other` | GPO's own numbers. `authorityId` is on a third of the entries of hearings, `gpoId` on few |
| `houseRefId`, `chamberIdCode` | the same | On two entries, empty |
| Committee codes | several | [Codes across sources](house_committees.md#codes-across-sources) |

The sources have no FEC candidate ID and no ICPSR number.

## Joining the other datasets

Where the other dataset has a name only, join [`name_keys`](clean_tables.md#matching-a-name) by surname, State, chamber and the day of its record. One query, which finds the right person for 123,478 of 123,513 votes and nobody wrong.

| Dataset | What it has | Join |
|---|---|---|
| House financial disclosures | `state_district` such as `CA12`, last and first name | `name_keys` by the State in `state_district`, the surname and the end of the year reported. The district is that of the filing |
| House gift travel | Member as `Last, First`, `state_district` | The same, on the day of departure. Its district is the Member's latest on filings of any year |
| House disbursements | `HON.` and a name; from 2022 Q4 an office code that starts `LA04` | `name_keys` by first initial and surname within the quarter, and by State where there is a code. The code can keep a former district until 2025 Q2 |
| House and Senate lobbying disclosures | Lobbyists' former offices, and Members honoured or paid for, as free text | Only by reading names out of the text |
| Senate financial disclosures | `bioguide_id` in its clean tables | Directly |
| Senate gift travel | `senator_bioguide_id` in its clean tables | Directly |
| Senate roll calls, not collected | `lis_member_id` | `persons`, for today's Senators |

What to check in any of them:

- **Redistricting moves people, not IDs.** 10 people have two districts in the Clerk's three files, among them Lois Frankel, `FL22` and `FL23`.
- **A district is a seat with several holders in one Congress.** 16 seats changed hands or fell vacant in the 119th. Use [`predecessor_memindex`](seats_vacancies_and_parties.md#vacancies) and the dates.
- **Use the time.** `name_keys` has the days a person can have signed as a Member, `valid_from` to `valid_to`.

Who held a seat on a date. `district` is what a source last told in that Congress, null before 1997:

```sql
select p.name, t.party, t.bioguide_id, t.start_date, t.end_date
from duckdata.data.house.members.terms as t
join duckdata.data.house.members.persons as p using (bioguide_id)
join duckdata.data.house.members.name_keys as k using (bioguide_id, congress, chamber)
where t.chamber = 'house' and t.state = 'AZ' and t.district = 7
    and date '2025-02-01' >= k.valid_from and date '2025-02-01' < k.valid_to;
```

## Matching a name

Where the other side has a name only, compare within one state, one chamber and one period, and accept a match only if it is the only one. [`name_keys`](clean_tables.md#matching-a-name) is made for it, with the query. What it guards against:

- **Same surname, same state, other person.** Two Senators Graham of South Carolina; Raúl Grijalva and Adelita Grijalva in Arizona's 7th; two Representatives Garcia of Texas in the 120th.
- **Same full name.** Two Mike Rogers, of Alabama (`R000575`) and Michigan (`R000572`), served together; Duncan Hunter of California is father (`H000981`) and son (`H001048`).
- **One person, several spellings.** 168 of 1,258 people on the roll calls since 2003 have more than one `name`: `Davis (IL)`, `Davis, Danny`, `Davis, Danny K.`
- **Names change.** Mary Bono and Mary Bono Mack are `B001228`; Cathy McMorris became McMorris Rodgers.
- **Accents.** The Senate's contact list has Luján, its LIS list and committee files Lujan. Strip accents on both sides.
- **The name on the floor.** `formal_name` has the forms the Record uses, with a state where two are alike: `Mr. Smith of Missouri`. It is unique among the 437 sitting Members. The Clerk says such a form stays for the whole Congress even when the other Member leaves, and prints the [list of similar names](documents.md#the-clerks-lists).
