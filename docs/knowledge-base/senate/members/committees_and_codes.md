# Committees and their codes

Codes, sizes and places in `committees`, `committee_members` and `senators_lis_committees`. Counts are of the snapshot of 2027-01-01.

## All 27

| Code | Name | Senators | R | D | Size by Rule XXV | Subcommittees |
|---|---|---:|---:|---:|---:|---:|
| `SSAF00` | Agriculture, Nutrition, and Forestry | 23 | 12 | 11 | 20 | 5 |
| `SSAP00` | Appropriations | 28 | 14 | 14 | 28 | 12 |
| `SSAS00` | Armed Services | 27 | 14 | 13 | 18 | 7 |
| `SSBK00` | Banking, Housing, and Urban Affairs | 24 | 13 | 11 | 22 | 6 |
| `SSCM00` | Commerce, Science, and Transportation | 28 | 15 | 13 | 20 | 6 |
| `SSEG00` | Energy and Natural Resources | 20 | 11 | 9 | 20 | 4 |
| `SSEV00` | Environment and Public Works | 18 | 9 | 9 | 18 | 4 |
| `SSFI00` | Finance | 27 | 14 | 13 | 20 | 6 |
| `SSFR00` | Foreign Relations | 22 | 12 | 10 | 18 | 7 |
| `SSHR00` | Health, Education, Labor, and Pensions | 22 | 11 | 11 | 18 | 3 |
| `SSGA00` | Homeland Security and Governmental Affairs | 15 | 8 | 7 | 16 | 3 |
| `SSJU00` | Judiciary | 22 | 12 | 10 | 18 | 7 |
| `SSBU00` | Budget | 21 | 11 | 10 | 22 | 0 |
| `SSRA00` | Rules and Administration | 17 | 9 | 8 | 16 | 0 |
| `SSSB00` | Small Business and Entrepreneurship | 18 | 9 | 9 | 18 | 0 |
| `SSVA00` | Veterans' Affairs | 19 | 10 | 9 | 14 | 0 |
| `SLIA00` | Indian Affairs | 11 | 6 | 5 | 14 | 0 |
| `SLET00` | Select Committee on Ethics | 6 | 3 | 3 | 6 | 0 |
| `SLIN00` | Select Committee on Intelligence | 21 | 11 | 10 | 19 | 0 |
| `SPAG00` | Special Committee on Aging | 12 | 6 | 6 | 18 | 0 |
| `SCNC00` | Caucus on International Narcotics Control | 7 | 4 | 3 | | 0 |
| `JSEC00` | Joint Economic Committee | 10 | 6 | 4 | 10 | 0 |
| `JSTX00` | Joint Committee on Taxation | 5 | 3 | 2 | 5 | 0 |
| `JSLC00` | Joint Committee of Congress on the Library | 5 | 3 | 2 | | 0 |
| `JSPR00` | Joint Committee on Printing | 5 | 3 | 2 | | 0 |
| `JCSE00` | Commission on Security and Cooperation in Europe | 9 | 5 | 4 | | 0 |
| `JSIK00` | Joint Congressional Committee on Inaugural Ceremonies, 2024 | 3 | 1 | 2 | | 0 |

- **The first letters tell the kind:** `SS` standing, `SL` select and Indian Affairs, `SP` special, `SC` a caucus, `J` joint. That is read off the codes; the Senate does not explain them.
- **The sizes of [Rule XXV](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf) are not the sizes of today.** Each Congress sets them by resolution, and the rule allows a temporary increase so that the majority has a majority (paragraph 4(c)). Ex officio places are counted in the table: four in Intelligence.
- **The Senate itself speaks of** [20 permanent committees and four joint ones](https://www.senate.gov/general/common/generic/about_committees.htm): 16 standing, Indian Affairs, Ethics, Intelligence and Aging.
- **`JSIK00` is over.** It arranged the inauguration of January 2025. Its file is of 2026-09-03 and still there; leave it out of counts of today. The next one will have another code (inference).
- **`JCSE00` is a commission** of nine Senators, nine Representatives and three officials ([22 U.S.C. 3003](https://www.govinfo.gov/link/uscode/22/3003)), not a committee of Congress.
- **Joint committees show their Senators only.** The Representatives are [among the House's committees](../../house/members/house_committees.md#joint-committees).
- A subcommittee has the letters of its committee and a number: `SSAP01`. 70 of them, in 12 committees.
- **The same codes are at GPO** and, with `H` before them, for the House: [codes across sources](../../house/members/house_committees.md#codes-across-sources). They outlast names: `SSHR00` was Labor and Human Resources.

## Positions

| `position` | Full committees | Subcommittees | Is |
|---|---:|---:|---|
| `Member` | 392 | 681 | |
| `Chairman` | 25 | 70 | Of the majority but for the cases below |
| `Ranking` | 18 | 70 | First of the minority |
| `Vice Chairman` | 5 | 0 | In Intelligence, Indian Affairs and Ethics the first of the minority; in the Joint Economic Committee and that on the Library the first Senator of the majority, as a Representative has the chair |
| `Cochairman` | 1 | 0 | Roger Wicker, `JCSE00` |
| `Ex Officio` | 4 | 114 | By office, without a vote |

- **Women are `Chairman` too.** The field is a code, not a title.
- **Not every `Chairman` is of the majority.** The Narcotics Caucus has two, Sheldon Whitehouse and John Cornyn. `JSIK00` still has Amy Klobuchar. `majority_party` is `R` on all files, that one included.
- **The minority's first is `Vice Chairman` in Ethics, Indian Affairs and Intelligence.** A query for `Ranking` alone misses them.
- **Ex officio places of subcommittees** are the chair and ranking member of the committee, who [may sit on any of them without a vote](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf) (Rule XXV, paragraph 4(b)(3)). Leave them out when counting votes or work.
- **The four of Intelligence** are the two leaders of the Senate and the chair and ranking member of Armed Services, by S. Res. 400 of the 94th Congress, in the same volume of rules.
- `senators_lis_committees.position` has only `Chairman`, `Ranking` and `Vice Chairman`; `Member`, `Ex Officio` and `Cochairman` are null there.

## Party in the committee files

`party` in `committee_members` is `R` or `D` only: whose side the Senator sits on. Bernie Sanders (14 places) and Angus King (10) are `D` there and `I` in the lists of Senators. For the party take `senators`, for the balance of a committee take `committee_members`.

## How many a Senator may have

Under [Rule XXV](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf), paragraph 4, a Senator serves on two of the twelve larger committees (the first twelve above) and may have one of Budget, Rules, Veterans, Small Business, Aging and the Joint Economic Committee. Intelligence is listed with these, and S. Res. 445 of 2004 counts it with the larger. Ethics, Indian Affairs and Taxation are under no such limit. The Senate makes exceptions, as the next table shows. It appoints committees by resolution from the lists of the parties (Rule XXIV).

| Places on a full committee | 2 | 3 | 4 | 5 | 6 | 7 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Senators | 1 | 9 | 51 | 22 | 12 | 3 | 1 |

That is 445 places of 99 Senators. Deb Fischer has nine. Sherrod Brown, sworn in on 2026-12-15, has none yet.

## Who sits on a committee

```sql
with snapshot as (
    select max(dd_sourced_at) as dd_sourced_at from duckdata.raw.senate.members.senators
)
select m.subcommittee_code, c.subcommittee_name, m.position, m.first, m.last, m.state, m.party
from duckdata.raw.senate.members.committee_members as m
join snapshot using (dd_sourced_at)
join duckdata.raw.senate.members.committees as c
    on c.dd_sourced_at = m.dd_sourced_at
    and c.committee_code = m.committee_code
    and c.subcommittee_code is not distinct from m.subcommittee_code
where m.committee_code = 'SSJU00' and m.position <> 'Ex Officio'
order by m.subcommittee_code nulls first, m.row_no;
```

Committees of earlier Congresses are in the [booklets](historical_lists.md#committee-booklets), and those of 1979 to 1981 in [hearing records](../../house/members/hearings_and_record.md).
