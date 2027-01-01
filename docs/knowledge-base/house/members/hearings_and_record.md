# Hearings and the Congressional Record

`gpo_records` and `gpo_record_members` hold what GPO's catalogue says of committee hearings to 1994 (`collection` `CHRG`) and of a day a month of the Congressional Record since 1994 (`CREC`), and the Members each names. They are the only source here of IDs of people who left before 1997. Read on 2027-01-01, with 1,595 of 11,057 hearings landed, mostly of the 96th Congress.

## What a role says

| `role` | In | Entries | Is |
|---|---|---:|---|
| `COMMMEMBER` | Hearings | 35,800 | On the committee or subcommittee that held it. **Not that they came** |
| `SPEAKING` | Record | 38,667 | Spoke, or had words printed, that day |
| `VOTED YES`, `VOTED NO` | Record | 180,882 | Voted so in a roll call that day |
| `NOT VOTING - NV` | Record | 9,540 | Listed as not voting |
| `VOTED PRESENT` | Record | 5,240 | Voted present |
| null | Record | 2 | GPO gives none |

The count of hearings is of the 1,595 landed; that of the Record is complete.

- **A row is a distinct entry of a day,** `mentions` how often GPO repeats it: a Member who voted yes in five roll calls that day has one row with 5. Which votes they were is not kept.
- **The Record prints what was not said.** Members may revise and extend remarks; the daily edition may differ from the bound one ([44 U.S.C. 903](https://www.govinfo.gov/link/uscode/44/903) provides for both). These are of the [daily edition](https://www.govinfo.gov/help/crec).
- **A Member silent and absent from votes is not named.** 405 issues name 1,782 people; 12 of those issues, such as `CREC-2019-03-15`, name nobody.

## Hearings say who a person became

GPO matched the names of old hearings to people long after. So `chamber`, `party` and `state` of a `COMMMEMBER` can be those of a later career:

- **Chamber.** 264 of the 527 landed House hearings that name somebody have as `S` one or more of 18 people who then sat in the House and became Senators later, among them Albert Gore, Barbara Mikulski, Edward Markey and Tom Harkin. Markey became one in 2013, in hearings of 1979.
- **Party.** Phil Gramm and Richard Shelby are `R` in some hearings of the 96th Congress and `D` in others; both were Democrats then. Strom Thurmond, a Republican since 1964, is `D` in some. (Shelby and Thurmond: [the Senate's page on changes of party](https://www.senate.gov/senators/SenatorsWhoChangedPartiesDuringSenateService.htm).) 11 people have two parties in the landed hearings.
- **State** is safe: no ID here has two.
- **The record's own chamber can be wrong too.** `CHRG-96hhrg54947Op2` is filed as a House hearing and its title says Senate.

Take the chamber from the record, `gpo_records.chamber`, but for a `JOINT` one. Take a party of before 1994 from the [Biographical Directory](documents.md#the-biographical-directory) or the [Directory of the time](congressional_directory.md#the-volumes). Both follow from comparing the rows; GPO documents neither.

## Coverage

| Congress | Hearings landed | That name Members | People |
|---|---:|---:|---:|
| 96th (1979-1980) | 1,252 | 1,165 | 514 |
| 97th (1981-1982) | 142 | 132 | 169 |
| 103rd (1993-1994) | 188 | 0 | 0 |
| Others | 13 | 7 | |

- GPO publishes [only the hearings that committees send it](https://www.govinfo.gov/help/chrg), and is adding older ones. Those of 1961 to 1981 are scans it described in detail; the electronic ones from 1993 on name no Member.
- 17 members is the middle number for a hearing, 5 the least and 110 the most.
- The list of a hearing is of the committee when it was printed. Somebody who left or joined in the middle may be missing (inference).

## Dates

- **31 December can mean "some time that year".** 161 of the 1,595 hearings have it, 64 of them 1981-12-31. The days in `extension` under `heldDate` are better.
- **A few dates are those of the subject.** `CHRG-109shrg26254` is dated 1936, after the Act it was to repeal; `CHRG-106shrg59371` 1950 and `CHRG-104hhrg24568` 1966. Two of the 96th Congress are dated 1970. Check `date_issued` against `congress`.
- **A wrong date leads to the wrong Congress of the Members too.** In the first two the Members' `congress` is 74 and 81, and most have no ID.
- `congress` of a Member also differs on six entries of the Record: those of the last day of one Congress printed with the first of the next.
- `session` and `part_number` are as GPO has them; `part_number` of the Record is volume and number, `Vol. 140, no. 114`.

## Names

| Column | Hearings | Record |
|---|---|---|
| `name_first_last`, `name_last_first` | GPO's form for the person | The same |
| `names_other` | Mostly `[]` | Other forms, `["Steny Hoyer"]` |
| `name_parsed` | null, but where there is no ID | As printed that day: `Young (AK)`, `Mr. HOYER` |
| `ids_other` | `authorityId`, and `gpoId` for some | Mostly `{}` |

861 of the 234,331 entries of the Record have no ID, with few people behind them: Cathy McMorris Rodgers (156 as `McMorris Rodgers`), Mary Bono, Sheila Jackson-Lee, Scott Franklin, Bob Schaffer. A name alone in its Congress and state can be matched by hand. Of hearings, 40 of 35,800 entries have none, all in the two misdated ones: names such as `KEN SALAZAR of Colorado` that GPO looked up in the wrong Congress.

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

Hearings of a committee and when they sat:

```sql
with record as (
    select package_id, title, date_issued, extension, dd_sourced_at
    from duckdata.raw.house.members.gpo_records
    where collection = 'CHRG' and congress = '96'
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by package_id)
), element as (
    select package_id, title, unnest(from_json(extension, '["json"]')) as part
    from record
)
select package_id, title, list(part ->> 'text' order by part ->> 'text') as held_on
from element
where part ->> 'tag' = 'heldDate'
group by package_id, title
order by held_on[1]
limit 20;
```

Members of committees in a Congress, by the hearings that name them:

```sql
with record as (
    select package_id, chamber, congress, dd_sourced_at
    from duckdata.raw.house.members.gpo_records
    where collection = 'CHRG' and congress = '96' and chamber = 'HOUSE'
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by package_id)
)
select m.bioguide_id, any_value(m.name_first_last) as name, any_value(m.state) as state, count(distinct m.package_id) as hearings
from duckdata.raw.house.members.gpo_record_members as m
join record using (package_id, dd_sourced_at)
where m.bioguide_id is not null
group by m.bioguide_id
order by hearings desc;
```

## Identifiers of a record

- `package_id` is `CHRG-`, the Congress, `hhrg` House, `shrg` Senate or `jhrg` joint, and the jacket number; a suffix `O`, `Op1` or `p1` tells parts of one hearing apart. The Congress in it is not always that of the hearing: `CHRG-99shrg24235p6` is of the 91st.
- `https://www.govinfo.gov/app/details/<package_id>` shows it, and `pdf_url` is the document.
- `CREC-2023-01-03-v168` and `-v169` are two issues of one day, the last of the 117th Congress and the first of the 118th.
