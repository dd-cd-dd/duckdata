# Classes, terms and seats

What `class` and `state_rank` mean, how a seat is filled between elections, and who changed in the 119th Congress. Counts are of the snapshot of 2027-01-01.

## Classes

Each State has two Senators for six years. A third of the Senate is elected every two years, and the thirds are the classes ([the Senate on terms](https://www.senate.gov/senators/qualifications_termsofservice.htm)). A State's two are never of one class.

| `class` | Seats | D | R | I | Term ends | Elected in |
|---|---:|---:|---:|---:|---|---|
| [`Class I`](https://www.senate.gov/senators/Class_I.htm) | 33 | 17 | 14 | 2 | 2031-01-03 | 2024 |
| [`Class II`](https://www.senate.gov/senators/Class_II.htm) | 33 | 13 | 20 | 0 | 2027-01-03 | 2020, next 2026 |
| [`Class III`](https://www.senate.gov/senators/Class_III.htm) | 34 | 16 | 18 | 0 | 2029-01-03 | 2022 |

- **State and class are the seat.** It outlasts the person, and is the key for "who held this seat": `state_senators` has everybody since 1789 by both.
- **The class does not tell when a person was elected.** Who was appointed, or won a special election, serves out the term of the seat.
- **On 3 January 2027** the terms of class II end, two days after this snapshot. Kevin Hern has been elected to the term that follows; Darline Graham was defeated.
- The term begins on 3 January ([2 U.S.C. 1](https://www.govinfo.gov/link/uscode/2/1) and the Twentieth Amendment).

## Vacancies and appointments

The Seventeenth Amendment lets a State empower its governor to appoint a Senator until an election. Some States want a special election at once; a few want the appointee to be of the predecessor's party ([the Senate's list of appointed Senators](https://www.senate.gov/senators/AppointedSenators.htm)). In the House every vacancy is filled by [election](../../house/members/seats_vacancies_and_parties.md#vacancies).

- **Appointed is not sworn.** Service counts from the appointment: [`chronlist.pdf`](historical_lists.md#chronlistpdf) gives Darline Graham 2026-07-13, and a note says that she took the oath on 07-14.
- **`appointments` has both days,** `appointed_date` and `sworn_date`.
- **A Senator can be elected to one term and sworn in early for the end of another,** as Hern was on 2026-11-30 under the law of Oklahoma (note 47 of `chronlist.pdf`).

## Who came and went in 2025 and 2026

After the opening day of the 119th Congress, from `chronlist.pdf` of 2026-12-15:

| Seat | Left | Came | `bioguide_id` |
|---|---|---|---|
| West Virginia, I | | Jim Justice, 2025-01-14, elected; governor until then | `J000312` |
| Ohio, III | J. D. Vance, 2025-01-10 | Jon Husted, appointed 2025-01-18 | `H001104` |
| Florida, III | Marco Rubio, 2025-01-20 | Ashley Moody, appointed 2025-01-21 | `M001244` |
| Oklahoma, II | Markwayne Mullin, 2026-03-23 | Alan Armstrong, appointed 2026-03-24 | `A000383` |
| South Carolina, II | Lindsey Graham, died 2026-07-11, `G000359` | Darline Graham, appointed 2026-07-13 | `G000608` |
| Oklahoma, II | Alan Armstrong, 2026-11-30 | Kevin Hern, elected, sworn 2026-11-30 | `H001082` |
| Ohio, III | Jon Husted, 2026-12-15 | Sherrod Brown, elected | `B000944` |

- **The two Grahams share surname, State, party and class,** and both served in July 2026. A record of "Sen. Graham (R-SC)" needs its date. The chronological list calls her "Graham Nordone" in its note.
- **Sherrod Brown is one person with a gap:** Senator to 2025-01-03 and from 2026-12-15, with the same Bioguide ID and `lis_member_id` `S307`.
- **Kevin Hern is in both datasets:** in [`house.members`](../../house/members/seats_vacancies_and_parties.md#vacancies) as the one who left the 1st district of Oklahoma.
- 40 of the 100 were in the House in one of the [Directory editions](../../house/members/congressional_directory.md) of 1997 to 2022.

## Rank in the State

`state_rank` is `1` for the senior Senator of a State and `2` for the junior. A break seems to end it (inference): Brown, a Senator for 18 years before, is `2` in Ohio behind Bernie Moreno, who came in 2025. Seniority in the Senate as a whole is in no table. The parties keep lists of their own for committees, and the Rules Committee one for offices, as `chronlist.pdf` says.

## Leaders

`leadership_position` is filled for five:

| Senator | `leadership_position` |
|---|---|
| John Thune | `Majority Leader` |
| John Barrasso | `Majority Whip` |
| Charles E. Schumer | `Democratic Leader Chair of the Conference` |
| Richard J. Durbin | `Democratic Whip` |
| Chuck Grassley | `President Pro Tempore` |

The leaders are [chosen by the party conferences](https://www.senate.gov/about/parties-leadership.htm), which have more posts than these: secretaries, chairs of policy and campaign committees. The Vice President, who presides, is not in the lists but is in `senators_phone_list.pdf`.

## Addresses and telephones

`address` has the room and the building: Hart 50, Russell 35, Dirksen 15. All numbers start with (202). `email` is a web address of a contact form for all 100. `home_town` of `senators_lis` is the home the Senator gives.
