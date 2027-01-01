# The Bioguide ID and how to join on it

What the ID identifies, for whom this dataset has it, which other identifiers the sources carry, and how the other House and Senate datasets join. Counts are of 2027-01-01.

## What it is

- **One person, for life.** The [Clerk's guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) says the ID comes from the Biographical Directory of Congress and stays with a Member who resigns and returns, changes name, or is elected to the Senate or the Vice Presidency. 55 people in the Directory editions sat in both chambers, each under one ID.
- **A letter and six digits.** All 2,277 IDs here have that form. The guide says the letter is that of the surname; it is the surname of the day it was assigned. Marie Gluesenkamp Perez is `G000600` and filed here under Perez.
- **Given before a Member is sworn.** All 441 Members-elect of the 120th Congress had one in the file of 2026-12-17.
- **Not a seat or a term.** For those use `statedistrict` and the Congress.
- The number has no meaning that we found documented.

The [Library of Congress](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/MemberEndpoint.md), GPO, the Clerk and the Senate all use the same ID. The directory itself, bioguide.congress.gov, [may not be crawled](../../../sourcing/house/MEM_member_lists.md#the-biographical-directory).

## Coverage by period

| Served | House | Senate |
|---|---|---|
| Before 1955 | None, unless they still served later | The same |
| 1955 to 1981 | Members of committees whose hearings GPO has described | The same |
| 1982 to 1993 | Those who still served in 1994, or had served by 1981 | The same |
| 1994 to 2002 | Who spoke or voted on one of about 12 days a year, or is in the Directory | The same |
| Since 2003 | The same, and every roll call roster taken once a month | The same, without rosters |
| Today | Everyone | Everyone, in [`senate/members`](../../senate/members/README.md) |

| Source | People with an ID | In no other source |
|---|---:|---:|
| Congressional Record | 1,782 | 118 |
| Directory | 1,428 | 2 |
| Roll calls | 1,258 | 2 |
| The Clerk's three files | 568 | 109 |
| Hearings, 1,595 of 11,057 landed | 543 | 373 |
| Senate lists | 100 | 1 |
| All | 2,277 | |

The hearings are still being collected, so their numbers grow; the query in the [README](README.md#reading-the-current-landing) gives today's. The Clerk's own are mostly people elected in 2026. For scale, the introduction of the printed [Biographical Directory](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222) counts nearly 12,000 people to 2005, and the Library of Congress's API listed 2,697 on 2027-01-01.

A Member without an ID can still be found by name in the [documents](documents.md): the printed Biographical Directory to 2005, every Directory since 1869, and for the Senate [`chronlist.pdf`](../../senate/members/historical_lists.md#chronlistpdf).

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
| `gpoId`, `authorityId` | `gpo_record_members.ids_other` | GPO's own numbers. `authorityId` is on all entries of hearings, `gpoId` on some |
| `houseRefId`, `chamberIdCode` | the same | On two entries; no documentation found |
| Committee codes | several | [Codes across sources](house_committees.md#codes-across-sources) |

The sources have no FEC candidate ID and no ICPSR number.

## Joining the other datasets

| Dataset | What it has | Join |
|---|---|---|
| House financial disclosures | `state_district` such as `CA12`, last and first name | `statedistrict` with the last name. The district is that of the filing, so an old filing needs the seat's holder then, not today's |
| House gift travel | Member as `Last, First`, `state_district` | The same. Its district is the Member's latest on filings of any year |
| House disbursements | `HON.` and a name; from 2022 Q4 an office code that starts `LA04` | Name first. The code can keep a former district until 2025 Q2 |
| House and Senate lobbying disclosures | Lobbyists' former offices, and Members honoured or paid for, as free text | Only by reading names out of the text |
| Senate financial disclosures | `bioguide_id` in its clean tables | Directly |
| Senate gift travel | `senator_bioguide_id` in its clean tables | Directly |
| Senate roll calls, not collected | `lis_member_id` | Through `senators_lis`, for today's Senators |

What to check in any of them:

- **Redistricting moves people, not IDs.** 10 people have two districts in the Clerk's three files, among them Lois Frankel, `FL22` and `FL23`.
- **A district is a seat with several holders in one Congress.** 16 seats changed hands or fell vacant in the 119th. Use [`predecessor_memindex`](seats_vacancies_and_parties.md#vacancies) and the dates.
- **Use the time.** The Directory edition or roll call nearest the filing says who held the seat then.

Who held a seat on a date, by the roll call before it. The roster has a state but no district:

```sql
with roll as (
    select filename, dd_sourced_at
    from duckdata.raw.house.members.roll_calls
    where dd_effective_date <= date '2015-06-30'
    order by dd_effective_date desc, rollcall_num::int desc, dd_sourced_at desc
    limit 1
)
select m.name_id as bioguide_id, m.name, m.party, m.state
from duckdata.raw.house.members.roll_call_members as m
join roll using (filename, dd_sourced_at)
where m.state = 'AL'
order by m.name;
```

The Directory gives the district, for the 22 dates it has:

```sql
with head as (
    select package_id, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.directory_editions
    group by package_id
)
select m.package_id, m.bioguide_id, m.name_first_last, m.party
from duckdata.raw.house.members.directory_members as m
join head using (package_id, dd_sourced_at)
where m.state = 'CA' and m.district = '12' and m.chamber = 'H'
order by m.package_id;
```

## Matching a name

Where the other side has a name only, compare within one state, one chamber and one period, and accept a match only if it is the only one.

- **Same surname, same state, other person.** Two Senators Graham of South Carolina; Raúl Grijalva and Adelita Grijalva in Arizona's 7th; two Representatives Garcia of Texas in the 120th.
- **Same full name.** Two Mike Rogers, of Alabama (`R000575`) and Michigan (`R000572`), served together; Duncan Hunter of California is father (`H000981`) and son (`H001048`).
- **One person, several spellings.** 168 of 1,258 people on the roll calls since 2003 have more than one `name`: `Davis (IL)`, `Davis, Danny`, `Davis, Danny K.`
- **Names change.** Mary Bono and Mary Bono Mack are `B001228`; Cathy McMorris became McMorris Rodgers.
- **Accents.** The Senate's contact list has Luján, its LIS list and committee files Lujan. Strip accents on both sides.
- **The name on the floor.** `formal_name` has the forms the Record uses, with a state where two are alike: `Mr. Smith of Missouri`. It is unique among the 437 sitting Members. The Clerk says such a form stays for the whole Congress even when the other Member leaves, and prints the [list of similar names](documents.md#the-clerks-lists).
