# Seats, vacancies and parties

Who the Clerk's lists of Members hold, how a seat changes hands, and what the names, dates and parties in `duckdata.raw.house.members.members` mean. Counts are of `MemberData.xml` as modified on 2026-12-28, unless another file is named.

## Who is in the list

| Kind | `district` | Seats | In law |
|---|---|---:|---|
| Representative | `1st` to `52nd`, or `At Large` | 435 | One per district, [2 U.S.C. 2c](https://www.govinfo.gov/link/uscode/2/2c); shared out again after each census, [2 U.S.C. 2a](https://www.govinfo.gov/link/uscode/2/2a) |
| Delegate | `Delegate` | 5 | District of Columbia, [2 U.S.C. 25a](https://www.govinfo.gov/link/uscode/2/25a); Guam and the Virgin Islands, [48 U.S.C. 1711](https://www.govinfo.gov/link/uscode/48/1711); American Samoa, [48 U.S.C. 1731](https://www.govinfo.gov/link/uscode/48/1731); Northern Marianas, [48 U.S.C. 1751](https://www.govinfo.gov/link/uscode/48/1751) |
| Resident Commissioner | `Resident Commissioner` | 1 | Puerto Rico, for four years, [48 U.S.C. 891](https://www.govinfo.gov/link/uscode/48/891) |

- **The six non-voting seats count in no majority.** Leave them out by `district not in ('Delegate', 'Resident Commissioner')`. They sit and vote in committees, and [at times in the Committee of the Whole](roll_call_rosters.md#who-is-on-the-roll).
- **`statedistrict` is state and two digits;** `00` is at large, a Delegate or the Resident Commissioner. The Clerk's codes are postal but for American Samoa, `AQ`.
- **A term** is two years from 3 January of an odd year ([2 U.S.C. 7](https://www.govinfo.gov/link/uscode/2/7)).

## Three files

| `filename` | Shows | Seats filled | Committees |
|---|---|---:|---|
| `MemberData.xml` | The House of today; from January 2027 the 120th Congress | 437 | Yes |
| `unofficial-120-member-elect-data.xml` | Who was elected to the 120th, as of 2026-12-17 | 441 | None |
| `unofficial-119-member-elect-data.xml` | The same for the 119th, as of 2024-12-30 | 441 | None |

- In the two lists of Members-elect `sworn_date` is empty. Offices are those of the new Congress: in that of the 120th 241 of 441 seats have another room than in `MemberData.xml`. Matt Gaetz is in that of the 119th, though he never took his seat in it.
- The head row repeats the Clerk's own slips: the file of the 120th gives `session` `2`.
- `publish_date` is the date of the Clerk's printed list. The file itself changed on 2026-12-28, six days after it: `dd_as_at_date` has that.

## Party and caucus

| File | Voting, R | Voting, D | Voting, I | Vacant | Non-voting |
|---|---:|---:|---:|---:|---|
| `MemberData.xml` | 217 | 213 | 1 | 4 | 3 R, 3 D |
| Members-elect, 119th | 220 | 215 | 0 | 0 | 3 R, 3 D |
| Members-elect, 120th | 175 | 260 | 0 | 0 | 2 R, 4 D |

- **`party` is what the Member is; `caucus` is whose side they sit on,** and it decides committee seats. The [guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) allows `R`, `D` and `I` for the one, `R` and `D` for the other. Only Kevin Kiley of California differs: `I`, caucus `R`. He is `R` in the list of the 119th's Members-elect, and `I` in the landed roll calls from 2026-04-14 on.
- **Rules tie committees to the caucus.** A Member who leaves the caucus that nominated them loses its committee seats ([Rule X, clause 5](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf)).
- **No list dates a change of party.** The sequence of Directory editions or roll calls brackets it. 10 Members changed between editions: Rodney Alexander, Justin Amash, Michael P. Forbes, Virgil Goode, Ralph Hall, James Jeffords, Joseph Lieberman, Matthew Martinez, Paul Mitchell and Arlen Specter. Senators' changes since 1890 are in [a page of the Senate](../../senate/members/historical_lists.md).

## Vacancies

Sixteen seats fell vacant in the 119th Congress; twelve were filled. The columns `predecessor_*` are of the last holder and apply to this Congress only.

| Seat | Left | Cause | On | Followed by | Elected | Sworn in |
|---|---|---|---|---|---|---|
| FL01 | Matt Gaetz `G000578` | R | 2025-01-03 | Jimmy Patronis `P000622` | 2025-04-01 | 2025-04-02 |
| FL06 | Michael Waltz `W000823` | R | 2025-01-20 | Randy Fine `F000484` | 2025-04-01 | 2025-04-02 |
| TX18 | Sylvester Turner `T000489` | D | 2025-03-05 | Christian D. Menefee `M001245` | 2026-01-31 | 2026-02-02 |
| AZ07 | Raúl M. Grijalva `G000551` | D | 2025-03-13 | Adelita S. Grijalva `G000606` | 2025-09-23 | 2025-11-12 |
| VA11 | Gerald E. Connolly `C001078` | D | 2025-05-21 | James R. Walkinshaw `W000831` | 2025-09-09 | 2025-09-10 |
| TN07 | Mark E. Green `G000590` | R | 2025-07-20 | Matt Van Epps `V000139` | 2025-12-02 | 2025-12-04 |
| NJ11 | Mikie Sherrill `S001207` | R | 2025-11-20 | Analilia Mejia `M001246` | 2026-04-16 | 2026-04-20 |
| GA14 | Marjorie Taylor Greene `G000596` | R | 2026-01-05 | Clay Fuller `F000485` | 2026-04-07 | 2026-04-14 |
| CA01 | Doug LaMalfa `L000578` | D | 2026-01-06 | James Gallagher `G000607` | 2026-06-02 | 2026-06-10 |
| CA14 | Eric Swalwell `S001193` | R | 2026-04-14 | Aisha Wahab `W000832` | 2026-08-18 | 2026-09-02 |
| TX23 | Tony Gonzales `G000594` | R | 2026-04-14 | vacant | | |
| FL20 | Sheila Cherfilus-McCormick `C001127` | R | 2026-04-21 | vacant | | |
| GA13 | David Scott `S001157` | D | 2026-04-22 | Everton Blair Jr. `B001328` | 2026-08-25 | 2026-09-01 |
| OK01 | Kevin Hern `H001082` | R | 2026-11-27 | Mark Tedford `T000493` | 2026-11-03 | 2026-11-30 |
| CA34 | Jimmy Gomez `G000585` | R | 2026-12-03 | vacant | | |
| CO04 | Lauren Boebert `B000825` | R | 2026-12-21 | vacant | | |

- **`predecessor_cause` here is not a party:** `R` resigned, `D` died, and by the guide `E` expelled, which none was. `predecessor_party` is the party.
- **Cause `R` covers Gaetz,** who declined to be seated; the footnote says so.
- **The day of the vacancy is not always the day of leaving.** Kevin Hern left the House to become a Senator and his successor had been elected before the seat was vacant.
- `predecessor_footnote` is empty for AZ07 and VA11, `predecessor_title` for all.
- **Representatives are elected, never appointed.** A State sets the day; only if more than 100 seats are vacant must it be within 49 days ([2 U.S.C. 8](https://www.govinfo.gov/link/uscode/2/8)). Senators can be [appointed](../../senate/members/classes_terms_and_seats.md#vacancies-and-appointments).
- A row has room for one predecessor, so a seat that changed twice would show its last change only (inference; none did). The Clerk's [vacancies page](https://clerk.house.gov/Members/ViewVacancies), in `documents` as `Members/ViewVacancies`, has them all.

Vacancies and how they were filled:

```sql
with head as (
    select filename, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.member_files
    where filename = 'MemberData.xml'
    group by filename
)
select
    statedistrict,
    predecessor_official_name,
    predecessor_memindex,
    strptime(predecessor_vacate_date, '%Y%m%d')::date as vacated,
    nullif(official_name, '') as holder,
    try_strptime(sworn_date, '%Y%m%d')::date as sworn
from duckdata.raw.house.members.members
join head using (filename, dd_sourced_at)
where predecessor_memindex is not null
order by vacated;
```

## Dates in a Member's row

| Column | Is | Note |
|---|---|---|
| `elected_date` | The election to this term | The run-off where there was one: the [guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf). LA05 and LA06 of the 120th have 2026-12-12 |
| `sworn_date` | The oath in this Congress | 2025-01-03 for the 425 sworn on opening day |
| `prior_congress` | The last Congress before this one in which the person sat | `0` never; 77 of the 437. Three returned after a gap: Cleo Fields (104th), Marlin Stutzman (114th), Gilbert Cisneros (116th) |

- **Elected, sworn and paid are different things.** Adelita Grijalva was elected on 2025-09-23 and sworn in on 2025-11-12. The Speaker administers the oath, and the signed copies are [conclusive proof](https://www.govinfo.gov/link/uscode/2/25) of it.
- The Clerk's [oaths page](https://clerk.house.gov/Members/ViewMemberOaths) gives 2025-01-31 for the oath of the Members "en masse", where the XML has 2025-01-03. Why is not stated.
- The date a person first entered the House is in none of the tables. The Clerk's [terms of service](documents.md#the-clerks-lists) has the beginning of the present service.

## Names

| Column | Example | Use |
|---|---|---|
| `official_name` | `Sanford D. Bishop, Jr.` | As the Member signs, by the guide |
| `formal_name` | `Mr. Smith of New Jersey` | As read on the floor; unique among sitting Members |
| `namelist` | `Smith, Christopher` | Sorting for people |
| `sort_name` | `HERNANDEZ,PABLO` | Capitals, no accents, no spaces |
| `lastname`, `firstname`, `middlename`, `suffix` | `Perez`, `Marie` | `middlename` is empty for two in three; so a full name needs `official_name` |
| `courtesy` | `Mr.`, `Mrs.`, `Ms.` | The one hint at sex in the file |
| `townname` | `Salem` | Hometown the Member gives, not a district office |

## Offices

`office_building` is `RHOB` Rayburn, `LHOB` Longworth or `CHOB` Cannon; the guide also has `FHOB` Ford and `OFOB` O'Neill. Committees add `C`, the Capitol, and `DSOB`, the Senate's Dirksen Building, which the guide lacks. All ZIP codes are 20515. A vacant seat keeps its office and telephone. The number belongs to the seat: 426 of 441 have the same in the list of the 120th.
