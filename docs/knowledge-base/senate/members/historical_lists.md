# Historical lists

`duckdata.raw.senate.members.documents` has 29 files as the Senate and GPO serve them: what there is on Senators before today. None has an identifier. Read on 2027-01-01.

| `document_id` | Holds | Since |
|---|---|---|
| [`artandhistory/history/resources/pdf/chronlist.pdf`](#chronlistpdf) | Every Senator in order of service, 2,021 | 1789 |
| [`senators/AppointedSenators.htm`](#appointed-senators) | Senators appointed, 207 entries | 1913 |
| [`senators/SenatorsDiedinOffice.htm`](#senators-who-died) | Senators dead in office, 303 | 1789 |
| [`senators/Biographical/necrology.htm`](#senators-who-died) | Senators dead in or after service, 151 | 2000 |
| `senators/Biographical/former_senators_alphabetical.htm` | Living former Senators, 144, with party and State | Today |
| [`senators/SenatorsWhoChangedPartiesDuringSenateService.htm`](#changes-of-party) | Senators who changed party, as prose | 1890 |
| `general/resources/pdf/senators_phone_list.pdf` | Suites and telephones of today | Today |
| [`committee_assignments/`, 20 files, and `general/resources/pdf/`, 2](#committee-booklets) | Committees and subcommittees | 2006 |

The five pages and the chronological list are revised when the Senate changes; an older landing holds the older text. How to put a file together from its parts: [documents](../../house/members/documents.md#putting-a-file-together), with `duckdata.raw.senate.members.documents`.

## `chronlist.pdf`

[Senators of the United States, 1789 to present](https://www.senate.gov/artandhistory/history/resources/pdf/chronlist.pdf), by the Senate Historical Office, edition of 2026-12-15.

- **A line is a person's first start of service:** day, surname and first name, party and State, and the end of service. The start is the day of the heading above when a line has none.
- **Who served again is in the line of the first start,** with `(Served again 1802)` under it, 157 times, and again at the later date. So lines outnumber the 2,021 Senators.
- **Party is in abbreviations of the list's own,** several with a slash for who changed: `Anti-Admin/F`. The key at the end has more than 40, from `Adams` to `Whig`. `R` is Republican; `DR` Democratic Republican.
- **Start is not the oath.** Notes at the foot of pages say when an appointed Senator was sworn in, or an elected one came late.
- **The order is not seniority,** as the list says: the parties and the Rules Committee keep their own.
- Same surname and State: father and son, or the two [Grahams of South Carolina](classes_terms_and_seats.md#who-came-and-went-in-2025-and-2026). Dates tell them apart.

To give a past Senator a Bioguide ID, match surname, State and dates to the [Directory or the Record](../../house/members/bioguide_ids.md#coverage-by-period).

## Appointed Senators

[The page](https://www.senate.gov/senators/AppointedSenators.htm) lists Senators appointed under the Seventeenth Amendment: name, party and State; appointed; sworn in; what became of it, such as `No, defeated on November 3, 2026.` It leaves out those appointed to a seat they had already won.

- Each date cell holds a hidden sort key before the date: `20260713Jul 13, 2026`. Read the date, not the key: some keys are wrong, among them `20260334` for 24 March 2026 and `19180322` for a January date.
- A name cell repeats the surname: `GrahamDarline Graham (R-SC)`.

## Senators who died

- [`SenatorsDiedinOffice.htm`](https://www.senate.gov/senators/SenatorsDiedinOffice.htm): name, State, `Congress/Session`, date as `MM/DD/YYYY`. Some dates have a `*`; the page does not explain it here, and it may mean a death between sessions (unverified). No party.
- [`necrology.htm`](https://www.senate.gov/senators/Biographical/necrology.htm): who died since 2000, with party, State, dates of service and of death. More than one service stand together without a space: `01/03/1995-01/03/201309/04/2018-12/31/2018`.

## Changes of party

[The page](https://www.senate.gov/senators/SenatorsWhoChangedPartiesDuringSenateService.htm) tells of each Senator who changed party while in office since 1890, in 23 chapters. It has no table: read the text for the date. The changes since 1997 can be seen in the [Directory's editions](../../house/members/congressional_directory.md#party) as well.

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
