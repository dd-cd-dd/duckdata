# House committees

Codes, places, ranks and ratios in `committees`, `subcommittees`, `committee_assignments` and `committee_sheet`, and the codes of GPO and the Senate beside them. Counts are of `MemberData.xml` as modified on 2026-12-28. Only the current Congress is here; for older ones see [past committees](#past-committees).

## What there is

| `type` | Committees | How it comes to be |
|---|---:|---|
| `standing` | 20 | [Rule X](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf) names it and its jurisdiction |
| `select` | 3 | Intelligence by Rule X; the others for a time |
| `joint` | 4 | Statute; half of it Senators, who are not listed |

109 subcommittees belong to 19 of them. `committee_sheet` has the same 136 names and codes, and the websites of 25 committees.

| Code | Committee | Majority | Minority | Seated | Subcommittees |
|---|---|---:|---:|---:|---:|
| `AG00` | Agriculture | 29 | 25 | 53 | 6 |
| `AP00` | Appropriations | 35 | 28 | 63 | 12 |
| `AS00` | Armed Services | 30 | 27 | 57 | 7 |
| `BA00` | Financial Services | 30 | 24 | 54 | 6 |
| `BU00` | Budget | 21 | 16 | 37 | 0 |
| `ED00` | Education and Workforce | 21 | 16 | 37 | 4 |
| `FA00` | Foreign Affairs | 28 | 25 | 53 | 7 |
| `GO00` | Oversight and Government Reform | 26 | 21 | 46 | 7 |
| `HA00` | House Administration | 8 | 4 | 12 | 2 |
| `HM00` | Homeland Security | 18 | 15 | 33 | 6 |
| `IF00` | Energy and Commerce | 30 | 24 | 54 | 6 |
| `II00` | Natural Resources | 25 | 20 | 44 | 5 |
| `JU00` | Judiciary | 25 | 19 | 44 | 6 |
| `PW00` | Transportation and Infrastructure | 36 | 31 | 67 | 6 |
| `RU00` | Rules | 9 | 4 | 13 | 2 |
| `SM00` | Small Business | 15 | 12 | 27 | 5 |
| `SO00` | Ethics | 5 | 5 | 10 | 0 |
| `SY00` | Science, Space, and Technology | 22 | 18 | 40 | 5 |
| `VR00` | Veterans' Affairs | 14 | 11 | 25 | 5 |
| `WM00` | Ways and Means | 26 | 19 | 43 | 6 |
| `IG00` | Permanent Select Committee on Intelligence | 15 | 12 | 26 | 6 |
| `QJ00` | Select Subcommittee on January 6, 2021 | 5 | 3 | 7 | 0 |
| `ZS00` | Select Committee on the Chinese Communist Party | 13 | 11 | 24 | 0 |
| `EC00` | Joint Economic Committee | 0 | 0 | 10 | 0 |
| `IT00` | Joint Committee on Taxation | 0 | 0 | 5 | 0 |
| `JL00` | Joint Committee on the Library | 0 | 0 | 5 | 0 |
| `JP00` | Joint Committee on Printing | 6 | 4 | 5 | 0 |

## Traps

- **The ratio is an entitlement, not a head count.** Where a seat is empty fewer sit. For joint committees it is 0, or as for Printing not what sits. Count places for the real number; 30 of the 109 subcommittees differ too.
- **The ranking minority member is not marked.** `leadership` has chairs and vice chairs only. The first of the minority by `rank` is usually that person; that is a reading of ours.
- **One office, several words.** `Chair`, `Chairman` and `Chairwoman` are the same place, as each committee styles it. Every subcommittee has exactly one.
- **`rank` runs by side, not by committee.** Each caucus counts from 1, so two Members share rank 1. In Taxation, the Library, Printing and the Economic Committee it runs on across both. Gaps mark a place left.
- **Kevin Kiley ranks among Republicans** though his `party` is `I`. Group by `caucus`.
- **Ex officio members are not rows.** `header_text` says for 10 committees that the chair and ranking member belong to all subcommittees, with or without a vote. Seven have it empty, ten not at all.
- **A Member may have no committee.** Ten of the 441 seats have one row with a null `code`: the four vacant ones, Mike Johnson, Scalise, Jeffries, Clark, Pelosi and Wahab, who had been sworn in on 2026-09-02.
- **A subcommittee's name does not identify it.** `Oversight and Investigations` is five of them. Use `subcomcode`.

## Limits on a Member

[Rule X, clause 5](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf): the House elects standing committees within seven days of convening, from names the party caucuses put up. A Member may sit on two standing committees and four subcommittees of them, unless the House lets more. In the file 90 Members have one committee of any type, 232 two, 96 three and 13 four; select and joint ones are not under the limit.

Two rules give fixed sizes. Ethics has ten, five of each party. Intelligence has at most 25, no more than 14 of one party (clause 11); the file shows a ratio of 15 to 12 and 26 seated. By what order the House allowed that is unverified.

## Joint committees

| Committee | House members | Law |
|---|---|---|
| Economic | 10: 6 majority, 4 minority | [15 U.S.C. 1024](https://www.govinfo.gov/link/uscode/15/1024) |
| Taxation | 5 of Ways and Means: 3 and 2 | [26 U.S.C. 8002](https://www.govinfo.gov/link/uscode/26/8002) |
| Library | The chair and 4 of House Administration | [2 U.S.C. 132b](https://www.govinfo.gov/link/uscode/2/132b) |
| Printing | The chair and 4 of House Administration | [44 U.S.C. 101](https://www.govinfo.gov/link/uscode/44/101) |

Their Senators are in [`senate/members`](../../senate/members/committees_and_codes.md), with the Commission on Security and Cooperation in Europe, whose House members the Clerk does not list.

## Codes across sources

A committee is two letters and `00`, a subcommittee the two letters and its number. The [guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) says codes of standing committees hold from Congress to Congress, those of select committees may be used again, and those of subcommittees are good for one Congress. Its list, of 2016, lacks `II00`, `QJ00` and `ZS00`.

| Source | Natural Resources | Form |
|---|---|---|
| Clerk | `II00` | Two letters and two digits |
| GPO, in `gpo_records.extension` | `hsii00` | `h` for the House, `s` standing or `l` select, then the Clerk's code; lower case |
| Senate | `SSEG00`, its Energy committee | The same scheme, upper case |

So `'hs' || lower(comcode)` is GPO's `authorityId` of a standing committee. 16 of the Clerk's codes, and 20 of the Senate's, occur in the 1,595 hearings landed on 2027-01-01. That the three schemes are one is our finding from these values; no document of it was found.

- **A code outlives the name.** `HSGO00` is Government Operations in 1980 and Oversight and Government Reform today; `HSII00` was Interior and Insular Affairs. The name beside the code can be that of the day or a later one.
- **Codes of committees that are gone** occur only at GPO: `HSMM00` Merchant Marine and Fisheries, `HSPO00` Post Office and Civil Service, `HSDT00` District of Columbia, and select ones such as `HLNA00` Narcotics and `HLIG00` Intelligence.

Committees of the landed hearings, by GPO's code:

```sql
with record as (
    select package_id, extension, dd_sourced_at
    from duckdata.raw.house.members.gpo_records
    where collection = 'CHRG'
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by package_id)
), element as (
    select package_id, unnest(from_json(extension, '["json"]')) as part
    from record
)
select
    upper(part ->> 'authorityId') as code,
    count(distinct package_id) as hearings,
    max(part -> 'children' -> 0 ->> 'text') as a_name
from element
where part ->> 'tag' = 'congCommittee' and part ->> 'authorityId' is not null
group by code
order by hearings desc;
```

## Who sits where

```sql
with head as (
    select filename, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.member_files
    where filename = 'MemberData.xml'
    group by filename
)
select m.caucus, a.rank::int as rank, a.leadership, m.official_name, m.statedistrict, m.bioguide_id
from duckdata.raw.house.members.committee_assignments as a
join head using (filename, dd_sourced_at)
join duckdata.raw.house.members.members as m using (filename, dd_sourced_at, statedistrict)
where a.code = 'WM00'
order by m.caucus = 'R' desc, a.rank::int;
```

## Past committees

| For | Use |
|---|---|
| 1961 to 1981, members of a committee | [Hearing records](hearings_and_record.md), which name them |
| Any Congress since the 41st | The [Directory volumes](congressional_directory.md#the-volumes): lists of committees and of assignments, as text |
| The end of this Congress | `committee_info/scsoal.pdf` and `committee_info/oal.pdf` in [`documents`](documents.md#the-clerks-lists), which a scrape in January 2027 will replace |
| Each state of the XML that was landed | Older landings of `committee_assignments` |
