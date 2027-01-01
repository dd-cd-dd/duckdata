# Hearings, the Congressional Record and the History of Bills

GPO's catalogue names the Members in three collections, with their Bioguide IDs: committee hearings to 1994 (`CHRG`), a day a month of the Congressional Record since 1994 (`CREC`), and the History of Bills of every year since 1983 (`HOB`). In raw they are `gpo_records` and `gpo_record_members`; in clean each has tables of its own, such as `hearings` and `hearing_members`. Counts are of 2027-01-01.

## What a role says

| `role` | In | Entries | Is |
|---|---|---:|---|
| `COMMMEMBER` | Hearings | 233,138 | On the committee or subcommittee that held it. **Not that they came** |
| `SPONSOR` | History of Bills | 24,076 | Introduced a bill or resolution that year |
| `COSPONSOR` | History of Bills | 25,782 | Signed one of another Member's |
| `SPEAKING` | Record | 38,667 | Spoke, or had words printed, that day |
| `VOTED YES`, `VOTED NO` | Record | 180,882 | Voted so in a roll call that day |
| `NOT VOTING - NV` | Record | 9,540 | Listed as not voting |
| `VOTED PRESENT` | Record | 5,240 | Voted present |
| null | Record | 2 | GPO gives none |

- **A row is a distinct entry of a record,** `mentions` how often GPO repeats it: a Member who voted yes in five roll calls that day has one row with 5, and who sponsored 20 bills in a year one with 20. Which votes or bills they were is not kept.
- **The Record prints what was not said.** Members may revise and extend remarks; the daily edition may differ from the bound one ([44 U.S.C. 903](https://www.govinfo.gov/link/uscode/44/903) provides for both). These are of the [daily edition](https://www.govinfo.gov/help/crec).
- **A Member silent and absent from votes is not named.** 405 issues name 1,782 people; 12 of those issues, such as `CREC-2019-03-15`, name nobody.

## The History of Bills

GPO's [History of Bills](https://www.govinfo.gov/help/hob) is the index of bills in the Congressional Record: of each bill its sponsor, cosponsors and steps. `bill_histories` has a row for each year, `bill_history_members` who is named in it.

- **It names nearly everybody who sat,** 2,126 people since 1983, as hardly a Member lets a year pass without a bill of their own or another's. It is the one source with IDs for both chambers of 1983 to 1993.
- **The party can lag.** Mike Parker of Mississippi, a Republican since November 1995, is `D` in 1996. `terms` takes a party from roll calls first.
- A year has one row with the bills of all months, so it does not date who came or left.
- 1,361 entries were not matched by GPO and have `name_parsed` only.

## Hearings say who a person became

GPO matched the names of old hearings to people long after. So `chamber`, `party` and `state` of a `COMMMEMBER` can be those of a later career:

- **Chamber.** 1,916 of the 4,935 House hearings that name somebody have as `S` one or more of 108 people who then sat in the House and became Senators later, among them Albert Gore, Barbara Mikulski, Edward Markey and Tom Harkin. Markey became one in 2013, in hearings of 1979.
- **Party.** Phil Gramm and Richard Shelby are `R` in some hearings of the 96th Congress and `D` in others; both were Democrats then. Strom Thurmond, a Republican since 1964, is `D` in some. (Shelby and Thurmond: [the Senate's page on changes of party](https://www.senate.gov/senators/SenatorsWhoChangedPartiesDuringSenateService.htm).) 51 times a person has two parties within one Congress.
- **State** is safe: no ID here has two in hearings.
- **The record's own chamber can be wrong too.** `CHRG-96hhrg54947Op2` is filed as a House hearing and its title says Senate.

**Take chamber and party from [`terms`](clean_tables.md#terms),** by `bioguide_id` and `congress`: it weighs all sources, and a hearing counts there only where nothing better speaks.

## Coverage

| Congress | Hearings | That name Members | People |
|---|---:|---:|---:|
| 87th (1961 to 1962) | 696 | 625 | 186 |
| 88th (1963 to 1964) | 666 | 562 | 228 |
| 89th (1965 to 1966) | 764 | 686 | 264 |
| 90th (1967 to 1968) | 730 | 701 | 330 |
| 91st (1969 to 1970) | 873 | 831 | 384 |
| 92nd (1971 to 1972) | 1,051 | 1,005 | 428 |
| 93rd (1973 to 1974) | 1,281 | 1,133 | 502 |
| 94th (1975 to 1976) | 1,454 | 1,329 | 541 |
| 95th (1977 to 1978) | 1,575 | 1,406 | 530 |
| 96th (1979 to 1980) | 1,554 | 1,406 | 522 |
| 97th (1981 to 1982) | 142 | 132 | 169 |
| 103rd (1993 to 1994) | 188 | 0 | 0 |
| Others | 83 | 43 | |

- GPO publishes [only the hearings that committees send it](https://www.govinfo.gov/help/chrg), and is adding older ones. Those of 1961 to 1981 are scans it described in detail; the electronic ones from 1993 on name no Member.
- 17 members is the middle number for a hearing, 1 the least and 110 the most.
- The list of a hearing is of the committee when it was printed. Somebody who left or joined in the middle may be missing (inference).

## Dates

- **31 December and 1 January mean "some time that year".** 1,226 hearings have the one and 103 the other. `heldDate` in `extension` does not help: it repeats the made-up day. One did sit on a 31 December and has more days: part 5 of the Pearl Harbor inquiry, 1945 (`CHRG-79jhrg79716p5`).
- **A few dates are those of the subject.** `CHRG-109shrg26254` is dated 1936, after the Act it was to repeal; `CHRG-106shrg59371` 1950 and `CHRG-104hhrg24568` 1966. 49 hearings have a day outside their Congress.
- **`is_day_known` of `hearings` is false for all of these,** 1,377. Use the Congress of those, not the day.
- **A wrong date leads to the wrong Congress of the Members too.** In the first two the Members' `congress` is 74 and 81, and most have no ID.
- `congress` of a Member also differs on six entries of the Record: those of the last day of one Congress printed with the first of the next.
- `session` and `part_number` are as GPO has them; `part_number` of the Record is volume and number, `Vol. 140, no. 114`.

## Names

| Column | Hearings | Record and History of Bills |
|---|---|---|
| `name_first_last`, `name_last_first` | GPO's form for the person | The same |
| `names_other` | Mostly `[]` | Other forms, `["Steny Hoyer"]` |
| `name_parsed` | null, but where there is no ID | As printed that day: `Young (AK)`, `Mr. HOYER` |
| `ids_other` | `authorityId` for a third, `gpoId` for few | Mostly `{}` |

861 of the 234,331 entries of the Record have no ID, with few people behind them: Cathy McMorris Rodgers (156 as `McMorris Rodgers`), Mary Bono, Sheila Jackson-Lee, Scott Franklin, Bob Schaffer. Of hearings 40 entries have none, all in two misdated ones: names such as `KEN SALAZAR of Colorado` that GPO looked up in the wrong Congress.

GPO's form of a name varies a little over time, `Sanford D. Bishop Jr.` and `Sanford D. Bishop, Jr.`, so group by ID.

## What else a hearing's record has

`extension` is a JSON array of elements with a `tag`. All are explained by [govinfo](https://www.govinfo.gov/help/chrg) only in part.

| `tag` | Is |
|---|---|
| `congCommittee` | Committee and, inside it, subcommittee; `authorityId` is [its code](house_committees.md#codes-across-sources) |
| `heldDate` | A day on which it sat; several a hearing |
| `type` | Kind of hearing: `G` general, `AP` appropriations, `O` oversight, `N` nomination, `AU` authorization, `T` treaty, `F` field, `M` markup |
| `bill`, `law`, `USCode`, `statuteAtLarge`, `congDoc` | What it was on |
| `agency`, `nominee`, `fiscalyear` | Agencies concerned, nominees with the office, year of the budget |
| `classification` | SuDocs number, the key to library catalogues |
| `jacketId`, `congSerial` | GPO's printing job; the committee's serial number |
| `witness` | On 12 records only |

The clean tables have these as columns: `hearings`, `hearing_committees`, and `hearing_references` for what a hearing was on.

Hearings of a committee, with the days they sat:

```sql
select h.package_id, h.title, h.held_dates, c.subcommittees
from duckdata.data.house.members.hearings as h
join duckdata.data.house.members.hearing_committees as c using (package_id)
where c.committee_name ilike '%armed services%' and h.congress = 96 and h.is_day_known
order by h.issued_date
limit 20;
```

Members of House committees in a Congress, by the hearings that name them, with the party they then had:

```sql
select m.bioguide_id, p.name, t.state, t.party, count(distinct m.package_id) as hearings
from duckdata.data.house.members.hearing_members as m
join duckdata.data.house.members.hearings as h using (package_id)
join duckdata.data.house.members.persons as p using (bioguide_id)
join duckdata.data.house.members.terms as t
    on t.bioguide_id = m.bioguide_id and t.congress = h.congress and t.chamber = h.chamber
where h.chamber = 'house' and h.congress = 96
group by all
order by hearings desc;
```

## Identifiers of a record

- `package_id` is `CHRG-`, the Congress, `hhrg` House, `shrg` Senate or `jhrg` joint, and the jacket number; a suffix `O`, `Op1` or `p1` tells parts of one hearing apart. The Congress in it is not always that of the hearing: `CHRG-99shrg24235p6` is of the 91st.
- `https://www.govinfo.gov/app/details/<package_id>` shows it, and `pdf_url` is the document.
- `CREC-2023-01-03-v168` and `-v169` are two issues of one day, the last of the 117th Congress and the first of the 118th.
- `HOB-1995` is the History of Bills of 1995.
