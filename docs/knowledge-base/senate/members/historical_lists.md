# Historical lists

`duckdata.raw.senate.members.documents` has 79 files as the Senate and GPO serve them: what there is on Senators before today. The web pages link each name to its Bioguide ID; the chronological list and the booklets have none. The clean tables named below are read from them. Counts are of 2027-01-01.

| `document_id` | Holds | Since | Clean table |
|---|---|---|---|
| [`artandhistory/history/resources/pdf/chronlist.pdf`](#chronlistpdf) | Every Senator in order of service, 2,021 | 1789 | `service_periods` |
| [`states/AL/senators.htm`](#the-page-of-each-state) and 49 more | The Senators of a State by class of seat | 1789 | `state_senators` |
| [`senators/AppointedSenators.htm`](#appointed-senators) | Senators appointed, 210 | 1913 | `appointments` |
| [`senators/SenatorsDiedinOffice.htm`](#senators-who-died) | Senators dead in office, 303 | 1789 | `deaths_in_office` |
| [`senators/Biographical/necrology.htm`](#senators-who-died) | Senators dead after service, 157 | 2000 | `former_senators` |
| `senators/Biographical/former_senators_alphabetical.htm` | Living former Senators, 146, with party and State | Today | `former_senators` |
| [`senators/SenatorsWhoChangedPartiesDuringSenateService.htm`](#changes-of-party) | Senators who changed party, 22 | 1890 | `party_changes` |
| `general/resources/pdf/senators_phone_list.pdf` | Suites and telephones of today | Today | Text only |
| [`committee_assignments/`, 20 files, and `general/resources/pdf/`, 2](#committee-booklets) | Committees and subcommittees | 2006 | Text only |

The pages and the chronological list are revised when the Senate changes; an older landing holds the older text. How to put a file together from its parts: [documents](../../house/members/documents.md#putting-a-file-together), with `duckdata.raw.senate.members.documents`.

## `chronlist.pdf`

[Senators of the United States, 1789 to present](https://www.senate.gov/artandhistory/history/resources/pdf/chronlist.pdf), by the Senate Historical Office, edition of 2026-12-15.

- **A line is a person's first start of service:** day, surname and first name, party and State, and the end of service. The start is the day of the heading above when a line has none.
- **Who served again is in the line of the first start,** with `(Served again 1802)` under it, 157 times, and again at the later date. So lines outnumber the 2,021 Senators.
- **Party is in abbreviations of the list's own,** several with a slash for who changed: `Anti-Admin/F`. The key at the end is [a table here](../../house/members/clean_tables.md#party).
- **Start is not the oath.** Notes at the foot of pages say when an appointed Senator was sworn in, or an elected one came late.
- **The order is not seniority,** as the list says: the parties and the Rules Committee keep their own.
- Same surname and State: father and son, or the two [Grahams of South Carolina](classes_terms_and_seats.md#who-came-and-went-in-2025-and-2026). Dates tell them apart.

It has no ID. `service_periods` takes that of the page of the State, by surname and time, for 2,196 of its 2,197 periods. William Vare of Pennsylvania has none: elected in 1926, he was never seated, and his State's page leaves him out.

## The page of each State

Such as [Ohio's](https://www.senate.gov/states/OH/senators.htm): under each class of seat its holders in turn, with the Congresses, party, first and last day, and how each came or left: `Appointed, then elected`, `Died`, `Resigned`, `Expelled`. 2,192 rows for 2,020 Senators, each linked by Bioguide ID. **The one first-party list with the ID of every Senator.**

- **Count Congresses by the days.** More than a hundred of the printed ranges are of another: `50th-51st` for 1887 to 1891. `first_congress` and `last_congress` of `state_senators` are counted.
- **The start differs from the chronological list** for about 60 services, by days or weeks: appointment, election, oath or the day the Congress opened.
- **Several parties stand in turn:** `D, R`. The page does not say when; [changes of party](#changes-of-party) does for 22.
- **Slips:** the two rows of William Purtell of Connecticut (`P000575`) have no name; Robert C. Winthrop is `Withrop`.
- A note to a row tells of a vacancy, a late election or an oath: `footnotes`.

## Appointed Senators

[The page](https://www.senate.gov/senators/AppointedSenators.htm) lists Senators appointed under the Seventeenth Amendment: name, party and State; appointed; sworn in; what became of it, such as `No, defeated on November 3, 2026.` It leaves out those appointed to a seat they had already won. One row, appointed on 1952-08-29, has no name: William Purtell of Connecticut, whom `appointments` has.

- Each date cell holds a hidden sort key before the date: `20260713Jul 13, 2026`. Read the date, not the key: some keys are wrong, among them `20260334` for 24 March 2026 and `19180322` for a January date.
- A name cell repeats the surname: `GrahamDarline Graham (R-SC)`.

## Senators who died

- [`SenatorsDiedinOffice.htm`](https://www.senate.gov/senators/SenatorsDiedinOffice.htm): name, State, `Congress/Session`, date as `MM/DD/YYYY`. A `*` says, by the page's own note, that the death followed the final adjournment of the Congress: `after_adjournment`. No party.
- [`necrology.htm`](https://www.senate.gov/senators/Biographical/necrology.htm): who died since 2000, with party, State, dates of service and of death. More than one service stand together without a space: `01/03/1995-01/03/201309/04/2018-12/31/2018`.

## Changes of party

[The page](https://www.senate.gov/senators/SenatorsWhoChangedPartiesDuringSenateService.htm) tells of each Senator who changed party while in office since 1890, in 23 chapters, each with the parties and years of the person. `party_changes` has them as rows, and `terms` of [`house.members`](../../house/members/clean_tables.md#party) the party of each Congress.

## Committee booklets

22 booklets, *Committee and Subcommittee Assignments*, prepared for the Secretary of the Senate, one or more a Congress from the 109th (2006-03-09) to the 119th (2025-06-12). They are the only source here of subcommittee places in the past.

| Congress | Booklets |
|---|---|
| 109th | S. Pub. 109-20 |
| 110th | 110-5, 110-16 |
| 111th | 111-9, 111-13, 111-15, 111-20, 111-24, 111-27 |
| 112th | 112-6, 112-11 |
| 113th | 113-5, 113-11, 113-14, 113-19 |
| 114th | 114-5 |
| 115th | 115-4, 115-10 |
| 116th to 119th | 116-2, 117-5, 118-3, 119-4 |

- The `document_id` has the number, `committee_assignments/GPO-CPUB-119spub4.pdf`. Two are from senate.gov: `112_committee_subcommittee_assignments.pdf` is 112-6, and `committee_subcommittee_assingments113-11.pdf`, spelt so, 113-11.
- Each has the committees with their subcommittees, then every Senator with their committees, then Senators by State.
- The majority is in the left column, the minority in the right. Extract with the layout kept. Names in subcommittees are surnames, with the State where two share one: `Mr. Brown, of Ohio`.
- The two from senate.gov are read from scans: 112-6 is full of errors, 113-11 has some. The others are clean.
- `dd_effective_date` is that of the file, years after some booklets. The date of the booklet is on its first page; for 111-27, 112-11, 113-5 and 113-11 see the [Senate's list](https://www.senate.gov/committees/committee_assignments.htm).
