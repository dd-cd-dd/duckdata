# Members of Congress: how the clean tables are derived

Why `duckdata.data.house.members` has its 27 tables, how to find a person by name in them, the rules that make them from raw, what a build checks and what is left out. Every column is in the [clean data dictionary](members_clean_data_dictionary.md). The DDL and comments are [V72](../../../../incubator/V72__data_house_members.sql), the build is [`dd_clean/house/members.py`](../../../../packages/dd_clean/src/dd_clean/house/members.py), the raw tables are in the [sourcing file](../../../sourcing/house/MEM_member_lists.md). The Senate's own lists are in [`senate/members`](../../senate/members/clean_tables.md). Counts are of the build of 2027-01-01. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

## Which table

| Question | Table | Rows |
|---|---|---:|
| **Who is this name, in this State, on this day?** | `name_keys` | 26,278 |
| Who is this Bioguide ID? | `persons` | 4,176 |
| Who sat in which Congress and chamber, and when? | `terms` | 26,278 |
| Who holds which seat today? Which are vacant? | `current_members` | 441 |
| Who sits on which House committee today? | `committee_assignments`, `committees` | 2,506 and 136 |
| Who was elected to the 119th and 120th Congress? | `members_elect`, `member_lists` | 882 and 3 |
| How long has a Member of today served? | `service_tenures` | 437 |
| Who was a person of 1774 to 2005, ID or not? | `biographies`, `biography_service` | 12,184 and 13,945 |
| What did the Congressional Directory print of a Member? | `directory_members` | 11,646 |
| Which editions and sections has it? | `directory_editions`, `directory_sections` | 239 and 15,024 |
| Who voted how in the roll calls read? | `roll_calls`, `roll_call_votes` | 438 and 189,332 |
| Whom does an issue of the Congressional Record name? | `record_issues`, `record_members` | 405 and 234,331 |
| Who sponsored or cosponsored a bill in a year? | `bill_histories`, `bill_history_members` | 44 and 49,858 |
| Who was on the committee of a hearing, and what was it on? | `hearings` | 11,057 |
| | `hearing_members`, `hearing_committees`, `hearing_references` | 233,138, 11,264, 19,640 |
| What does a file say? | `documents`, `pages`, `passages` | 264, 30,943, 121,661 |

Each thing a source publishes has a table of its own, so no table blends two accounts. Three are made of all of them: `persons`, `terms` and `name_keys`. They cover **both chambers**, as one identifier does.

**Why both chambers are under `house`.** `persons`, `terms`, `name_keys`, `biographies`, the hearings, the Congressional Record and the History of Bills are of the House and the Senate alike. They are here because the lists they start from are the Clerk's and GPO's, which one scrape reads, and because an ID belongs to a person, who may sit in both. What only the Senate publishes is in [`senate.members`](../../senate/members/README.md).

## Matching a name

Other records of Congress, such as financial disclosures, gift travel filings and office expenses, name a person by surname, first name, State and a date. Three steps, in one query:

1. Fold the surname to its letters and look it up in `last_name_keys`, within State, chamber and the days `valid_from` to `valid_to`.
2. Where there is a first name, its first letter must be in `first_initials`.
3. If some of those left have that first name in `first_name_keys`, keep only them. Accept the match if **one** person is left.

```sql
create or replace temp macro name_key(t) as
    nullif(regexp_replace(lower(strip_accents(t)), '[^a-z]', '', 'g'), '');
with filers(id, surname, first_names, state, chamber, day) as (
    values (1, 'Sánchez', 'Linda T.', 'CA', 'house', date '2012-05-15'),
        (2, 'Rodgers', null, 'WA', 'house', date '2019-08-01'),
        (3, 'Graham', 'Lindsey', 'SC', 'senate', date '2026-05-15'),
        (4, 'Payne', 'Donald', 'NJ', 'house', date '2011-05-15')
), found as (
    select f.id, k.bioguide_id,
        coalesce(
            list_contains(k.first_name_keys, name_key(split_part(trim(f.first_names), ' ', 1))), false
        ) as is_named
    from filers as f
    inner join duckdata.data.house.members.name_keys as k
        on f.state = k.state and f.chamber = k.chamber
        and list_contains(k.last_name_keys, name_key(f.surname))
        and f.day >= k.valid_from and f.day < k.valid_to
        and (
            name_key(f.first_names) is null
            or list_contains(k.first_initials, name_key(f.first_names)[1])
        )
    qualify is_named = bool_or(is_named) over (partition by f.id)
)
select f.id, f.surname, any_value(p.bioguide_id) as bioguide_id, any_value(p.name) as name
from filers as f
left join found using (id)
left join duckdata.data.house.members.persons as p on found.bioguide_id = p.bioguide_id
group by all
having count(distinct p.bioguide_id) <= 1
order by f.id;
```

The fourth has no row: two Donald Paynes of New Jersey, father and son, fit that Congress.

**How well it works.** Since 2003 the Clerk gives the ID beside the name, so the recipe can be tested on 123,513 votes:

| Rule | One person, the right one | Wrong | Several | None |
|---|---:|---:|---:|---:|
| Surname, State, day | 120,748 | 0 | 2,757 | 8 |
| The same and first initial | 122,857 | 0 | 648 | 8 |
| All three steps | **123,478** | **0** | 27 | 8 |

In the Congressional Record, 1994 to 2026, surname, State, chamber and day alone find 229,290 of 233,470 names, four of them wrong: the Record of a day goes on naming who has died, and by then the successor of the same name sits.

**How often a name is not enough.** Of the 9,315 combinations of Congress, State and surname since 1993, in either chamber:

| Two people at the same time for one | Combinations | Pairs of people |
|---|---:|---|
| Congress, State, surname, chamber | 70 | 17, all in the House |
| and first initial | 16 | 3: George and Gary Miller, Loretta and Linda Sánchez (CA), Donald Payne father and son (NJ) |
| and first name | 1 | The Paynes, in the 112th Congress |
| Congress, State, surname, no chamber | 95 | Brothers, fathers and sons, and the merely alike |
| and first name, no chamber | 2 | Also Robert Menendez, father and son (NJ), in the 118th |

Without the State, 464 of 8,711 surnames in a chamber and Congress are of several people. `same_name_in_state` tells on each row whether the surname alone is enough: where it is 0, it is.

**What to watch**

- **Use the day of the filing's period, not of its receipt.** A report for 2025 filed in May 2026 can be of someone who left.
- **Extend `valid_to` for reports filed after leaving.** A departing Member files a last report; try the day first, then the year before.
- **Titles and States in the name come off first:** `Mr. TOM DAVIS of Virginia` is surname `Davis`, first name `Tom`.
- **Before 1973 a missing match in the House proves nothing.** [Coverage](#coverage-of-terms). Look in `biography_service` then.
- **Staff, candidates and officers are not Members.** A name that matches nobody may be right.
- `is_stated` is false where no source states the days and those of the Congress stand in: 35 in 100 rows since 1993, nearly all of the House since 2005. Two Members of one seat in one Congress can then both fit. Who went on to the Senate within a Congress is matched to the House up to the first day there.

### Which datasets have the ID

Their builds do the above, so their clean tables have the ID as `bioguide_id` where it is of the row's own person, and with a word before it where the row names somebody else. Each ID is of the **one** person who fits; where several fit, or nobody, it is null.

| `duckdata.data` | Column | Whose | Day, and how long after the last day in office | Found |
|---|---|---|---|---:|
| `house.financial_disclosures.filings` | `bioguide_id` | Member or former Member who filed | Day of filing, 400 days | 24,470 of 24,540 |
| `senate.financial_disclosures`, all tables of reports | `bioguide_id` | Senator, former Senator, or candidate who ever sat | Day of filing, 3,000 days | 5,224 of 5,224 Senators; 47 of 521 candidates |
| `house.gift_travel.filings` | `member_bioguide_id` | Member the traveller works for, or is | Day of departure, 70 days | 10,008 of 10,038 |
| `senate.gift_travel.filings` | `member_bioguide_id` | The same, a Senator | First day of the trip, 70 days | 1,986 of 1,992 |
| `house.disbursements.offices` | `bioguide_id` | Member whose office it is | Budget year | 59,034 of 59,198 |
| `house.disbursements.allowances` | `bioguide_id` | Member who has the allowance | Year, with the State | 30,782 of 30,811 |
| `house.foreign_travel.travel_lines` | `bioguide_id` | Traveler with `Hon.` | First day of the trip, 70 days | 33,834 of 34,933 |
| `house.foreign_travel.reports` | `signer_bioguide_id` | Who signed, with `Hon.` or a title | Day of signing, 70 days | 3,095 of 3,231 |
| `senate.disbursements.accounts` | `bioguide_id` | Senator whose office it is, or its interns or protection | Year of the money, 365 days | 14,523 of 14,540 |
| `senate.disbursements.mail_allocations` | `bioguide_id` | Senator who has the allocation | Quarter, 365 days | 6,525 of 6,552 |
| `senate.disbursements.salaries` | `bioguide_id` | Senator whose own pay it is | Half-year, 183 days | 3,058 of 3,067 |
| `house.post_employment.notifications` | `bioguide_id` | Who left, if a Member | Last day, 5 days | 672 of 681 |
| | `office_member_bioguide_id` | Member whose office was left | Last day, 70 days | 2,784 of 2,797 |
| `senate.post_employment.notifications` | `bioguide_id` | Who left, if a Senator | Last day, 5 days | 120 of 121 |
| | `office_member_bioguide_id` | Senator whose office was left | Last day, 70 days | 2,268 of 2,294 |

They add to the three steps, in [`_bioguide.py`](../../../../packages/dd_clean/src/dd_clean/_bioguide.py):

- **A surname may begin among the first names:** `Bonnie Watson` `Coleman`.
- **A first name that is not one of theirs is accepted late.** `Patrick` is not among the names of Pat Toomey, so surname, State and chamber decide. That holds only for a day at least 30 days before the lists were last read, or for a spelling that passed on such a day: a Member who has just been sworn in could otherwise be taken for a namesake. Without a State an initial has to fit, and a name written out has to be like one of theirs: `Tom` for `Thomas`, `Shelia` for `Sheila`, never `David` for `Deborah`.

**Build order.** `house members` and `senate members` come first, as the others read `name_keys`. Its files must be on the machine. If it was never built, the others are built without IDs and a warning says so.

**When a new Member is sworn in,** filings that name them have no ID yet: no build stops for it. The warning counts the rows and names the people. Scrape and build `house members` and `senate members`, then build the dataset again: IDs are found anew for every row at each build.

## Querying safely

Everybody who has held a seat in both chambers, and sits today:

```sql
select p.name, p.born_date, count(*) filter (where t.chamber = 'house') as house_terms,
    count(*) filter (where t.chamber = 'senate') as senate_congresses
from duckdata.data.house.members.persons as p
inner join duckdata.data.house.members.terms as t using (bioguide_id)
where p.is_current and p.in_house and p.in_senate
group by all
order by house_terms desc;
```

Chairs of the House committees of today:

```sql
select a.committee_name, m.official_name, m.seat, m.party
from duckdata.data.house.members.committee_assignments as a
inner join duckdata.data.house.members.current_members as m using (seat)
where a.kind = 'committee' and a.leadership_position ilike 'chair%'
order by a.committee_name;
```

From a row to the page it was read from:

```sql
select b.name_as_printed, b.born_date, p.page_no, p.page_text
from duckdata.data.house.members.biographies as b
inner join duckdata.data.house.members.pages as p
    on b.document_id = p.document_id and p.page_no between b.first_page_no and b.last_page_no
where b.last_name = 'RAYBURN';
```

| Query | Goes wrong because | Instead |
|---|---|---|
| Counting `current_members` as Representatives | Six are Delegates or the Resident Commissioner, four seats are vacant | `where district_name not in ('Delegate', 'Resident Commissioner') and not is_vacant` |
| Counting a majority by `party` | An independent sits with a side | `caucus` |
| `members_elect` as a list of who sat | It lists who won an election | `terms` |
| `terms` before 1973 as the whole House | Only people with an ID are in it | `biography_service`, by `first_congress` and `last_congress` |
| `party` in `hearing_members` | GPO gives that of a later career | `party` in `terms` |
| `party = 'D'` before 1830 | Parties had other names: DR, J, AJ | `party_name` |
| `issued_date` of a hearing as its day | December 31 and January 1 stand for a year | `where is_day_known` |
| `last_seen_date` as the end of a service | The Record names the departed, a sample of days misses the last | `end_date`, null where nobody states it |
| `died_date is null` as alive | Deaths after 2005 are told of Senators and today's vacancies only | |
| Counting `roll_call_votes` as a voting record | One roll call a month is here | It tells who sat |
| Presence at a hearing from `hearing_members` | It is the committee's roster, not the attendance | |
| Join `committees` to `hearing_committees` | The Clerk's `AG00` and GPO's `hsag00` are two systems | [Codes across sources](house_committees.md#codes-across-sources) |
| Filtering `record_members` by one row a person | A person has a row a role, and now and then one a spelling | `count(distinct bioguide_id)` |

## The rules

- **Current landings only.** A file, edition, roll call or GPO record is read at its last landing, and its detail rows at that of their head, from one lake snapshot. What changed before is in the raw landings.
- **Today and elect.** `MemberData.xml` is today's House; every other file of Members goes to `members_elect`. When the file of a new Congress replaces it, the seats of the last one leave `current_members` and stay in `terms`, by the roll calls and GPO's records.
- **A vacancy is a row** with `is_vacant`, without a Member, with the predecessor. Nobody is filled in.
- **Committees** merge the Clerk's list with the Clerk's sheet, both by code; `in_list` and `in_sheet` tell which has it. In the first weeks of a Congress the list has none. The build refuses if the two name a committee differently.
- **Names** are split as the source splits them. `nickname` and `suffix` are taken out of first and middle names where they are in quotation marks or brackets.
- **A vote before 2003** gets its ID by the steps above within its Congress: `bioguide_id_from` is `name`. 65,796 of 65,808 do. Twelve stay null: two Smiths of Oregon sat in the 101st Congress, and Julian Dixon was on the roll a week after his death.

### Biographies

The [Biographical Directory of 2005](documents.md) is the one list of everybody since 1774 with dates, and it has no Bioguide IDs. The build cuts its 2,225 pages at each heading in capitals that is followed by an office, and reads birth, death, every span of service with its days, and each party with the Congress it was of. Judges, governors and the like have spans too, which are left out.

An ID is then tied to a biography if **one** person known by ID served for that State in a Congress the biography covers, under that surname: first those whose first names agree and who sat in more of those Congresses, then, among people nobody else claims, by surname alone. 3,277 of 12,184 biographies get one. Nobody gets one by likeness alone, so no ID is a guess across States or times.

Known slips: a birth with a year alone has no `born_date` (the words are in `born`); 29 spans have no first day, misprinted or not given; a span that ends with a change of party ends the span, not the service. Of the 12,171 whole biographies some 380 have no span: Delegates to the Continental Congress, for whom the book gives years alone, and Senators of 2005, whose service it leaves open. Thirteen entries only refer to another: `see_also`. Where the book and the later Congressional Directory give another birthday, 12 of 713, `persons` has the book's.

### Terms

`terms` has a row if any source says that the person sat in the chamber in that Congress. `told_by` lists which:

| `told_by` | Source | States days |
|---|---|---|
| `senate chronology` | The Historical Office's list of Senators | Yes, first choice |
| `senate by state` | The Senate's page of each State | Yes |
| `terms of service` | The Clerk's PDF, Members of today | The first, first choice |
| `clerk` | Today's list, with who left | Yes |
| `biographical directory` | The book of 2005 | Yes |
| `directory` | Congressional Directory, 1997 to 2022 | No, a day seen |
| `roll call` | House roll calls since 1990, until 2002 by name | No, a day seen |
| `record` | Congressional Record, one day a month since 1994 | No, a day seen |
| `history of bills` | Bills of a year, since 1983 | No |
| `hearing` | Committee rosters to 1994 | No |
| `senate`, `senate party changes` | Today's list of Senators; the page of those who changed party | No |

`start_date` and `end_date` come from the best source that states them and are null where none does: the House from the 109th Congress on, for who has left. They are never filled with the days of the Congress; those are in `congress_start_date` and `congress_end_date`.

GPO's hearings name some people wrongly: a later Member of the same name, or a later Senator as one while still in the House. So a hearing counts only if the person was 24 at the start of that Congress and no stated service says otherwise. So does the Record, unless it names the person on two days or more. Who is on the opening roll call of a Congress and nowhere else never sat: Luke Letlow and Donald McEachin had died, Matt Gaetz declined his seat.

### Party

`party` is that of the last day of the Congress a source tells one, in the Senate's codes; `party_name` has it in words, also for a party without a code. Who changed within a Congress has both in `parties`. The sources go in this order, as GPO's can be of another year:

1. Roll calls and the Clerk's list, for the House; the Senate's [page on changes of party](../../senate/members/historical_lists.md#changes-of-party), for 22 Senators.
2. The Directory, the Record and today's list of Senators: the latest day.
3. The Biographical Directory, which says as what a person was elected.
4. The History of Bills.
5. The Senate's chronological list and the pages of the States.
6. Hearings, then the Clerk's terms of service.

Where two of one rank contradict each other `party` is null and `parties` has both: 476 terms are without a party, nearly all before 1850, when the book names few. The Senate's list prints W. Warren Barbour (1931) and Samuel Nicholson as Democrats, who were elected as Republicans; `party` follows the book.

| Code | Party | Code | Party |
|---|---|---|---|
| `D` | Democratic | `W` | Whig |
| `R` | Republican | `AJ` | Anti-Jackson |
| `I` | Independent | `J` | Jacksonian |
| `ID` | Independent Democrat | `JR` | Jackson Republican |
| `IR` | Independent Republican | `NR` | National Republican |
| `DR` | Democratic Republican, before 1830 | `CRR` | Crawford Republican |
| `F` | Federalist | `Adams`, `Adams-Clay F`, `Adams-Clay R` | Adams, Adams-Clay Federalist and Republican |
| `Pro-Admin`, `Anti-Admin` | For and against Washington's administration | `N` | Nullifier |
| `FS` | Free Soil | `L` | Liberty |
| `Am` | American (Know-Nothing) | `LO` | Law & Order |
| `OP` | Opposition | `U`, `UU` | Unionist, Unconditional Unionist |
| `C` | Conservative | `LR` | Liberal Republican |
| `RA` | Readjuster | `PO` | Populist |
| `FA` | Farmer Alliance Party | `FL` | Farmer-Labor |
| `S`, `SR` | Silver, Silver Republican | `PR` | Progressive |

The codes are the legend of the Senate's [chronological list](../../senate/members/historical_lists.md#chronlistpdf). `L` of Justin Amash in 2020 is Libertarian, which the legend lacks. What the book calls otherwise is folded in where it is the same party: Federal, Jackson Democrat, Free Soiler, Democrat-Liberal of New York. Others, such as Anti-Monopolist, have a name and no code.

### Coverage of `terms`

| Congresses | Years | House | Senate |
|---|---|---|---|
| 1st to 83rd | 1789 to 1954 | 9 to 89: who also served later, or became a Senator | All |
| 84th to 88th | 1955 to 1964 | 96 to 210 | All |
| 89th to 92nd | 1965 to 1972 | 247 to 383 | All |
| 93rd to 97th | 1973 to 1982 | 430 to 447, nearly all | All |
| 98th to 119th | 1983 to 2026 | 442 to 456, all, delegates included | All |

How many of a Congress's Members that is, and why: [coverage by period](bioguide_ids.md#coverage-by-period). Who lacks an ID is in `biographies`, with name, State and days.

## What a build checks

The documents are brought up to date first. Then every other table is made aside, checked and replaced in one transaction. A refused build leaves all of them as they were. Besides unique keys, the types of the migration and no emptied column:

| Check | Holds | If it refuses |
|---|---|---|
| `rows_kept` | Every raw row has one in the clean table made of it | A key has become ambiguous: look at the rows it names |
| `seats_tied` | A place on a committee is of a listed committee and seat | The Clerk's file contradicts itself: scrape again |
| `sheet_tied` | The Clerk's sheet and list have one name for a committee | One was renamed, and one of the two files is older. Scrape again the next day |
| `left_out_is_empty` | What is [left out](#what-is-left-out) says nothing more | The source began to use a field: give it a column |
| `votes_add_up` | Votes are as many as the totals | A landing is broken: scrape the roll call again |
| `book_read` | One biography an ID, no death before a birth | The reading of the book is wrong |
| `one_chamber` | Nobody sits in both chambers for more than 90 days | The reading of the book, or a wrong ID: look at the two sources of the row |
| `terms_in_congress` | A term lies in its Congress | Two sources contradict, or one has a misprint |
| `today_serves` | Who sits today has a current term, and nobody else | A list changed while the other did not: scrape both |
| `everybody_named` | Every ID is in `persons` | A source has an ID without a name |

It reads raw tables of `senate.members` too, so that dataset must have landed. `just build house members` takes half a minute, and the first time two and a half minutes more to read the PDFs.

## Where every raw table goes

| Raw table | Clean table | Rows |
|---|---|---|
| `member_files` | `member_lists` | 3 to 3 |
| `members` | `current_members`, `members_elect` | 1,323 to 441 and 882 |
| `committee_assignments` | `committee_assignments` | 2,516 to 2,506: ten rows say that a Member has none, six Members and four vacant seats |
| `committees`, `subcommittees`, `committee_sheet` | `committees` | 27, 109 and 136 to 136 |
| `directory_editions` | `directory_editions` | 239 to 239 |
| `directory_granules` | `directory_sections` | 15,024 to 15,024 |
| `directory_members` | `directory_members` | 11,646 to 11,646 |
| `roll_calls`, `roll_call_members` | `roll_calls`, `roll_call_votes` | 438 and 189,332, each to the same |
| `gpo_records` | `hearings`, `record_issues`, `bill_histories`, and by `extension` `hearing_committees`, `hearing_references` | 11,506 to 11,057, 405 and 44 |
| `gpo_record_members` | `hearing_members`, `record_members`, `bill_history_members` | 517,327 to 233,138, 234,331 and 49,858 |
| `documents` | `documents`, `pages`, `passages`; read into `biographies`, `biography_service`, `service_tenures` | 264 files |

An edition of the Directory, a biography and a tenure each have the `document_id` of their file. A file's text is in `pages` if `text_status` is `text` or `partial`, and in `passages`, 50 lines a row, if it is `not_pdf`.

### What is left out

| Raw column | Why |
|---|---|
| `row_no` of the Clerk's tables | The order of a list whose order says nothing; `party_rank` has the rank |
| `elected_date_text`, `sworn_date_text`, `predecessor_vacate_date_text` | The same day in words; checked |
| `footnote_ref`, `predecessor_footnote_ref` | Always `0` or absent; checked |
| `parent_committee` of the sheet, `statedistrict` beside an ID | Said by the code, and by `seat` |
| `action_time` of a roll call | The same as `time_etz`, in `voted_at`; checked |
| `authority_id` of `directory_members` | Always empty; checked |
| `text` of a link in `online` | The address again, without `http://` or `mailto:`; it stands in where a link has no address |
| `extension`: `accessId`, `collectionCode`, `category`, `branch`, `docClass`, `congress`, `chamber`, `session` | The ID, constants, or columns of the same record |
| `extension`: the letter of the chamber in a serial number | That of the hearing but for two volumes |
| `parts`, `part_no`, `content` of `documents` | The bytes stay in raw; `sha256` and `url` are here |

An element of `extension` that is none of these and has no column is kept in `other_elements`, so a new one is not lost.

The pages of vacancies and of Members' oaths, and the Clerk's PDFs of committees, seniority and the like, are text only: what they list is in the tables already or has no fixed form.

## Reference figures

| Figure | Publisher | Here |
|---|---|---:|
| Seats | 435, five Delegates and a Resident Commissioner | 441 |
| Members of today | 437 rows in the Clerk's Terms of Service, which is another file | 437 in `current_members`, all with a tenure, a current term and as many Congresses as terms |
| Senators with a current term | 100 | 100 |
| Votes of 438 roll calls | The Clerk's totals | Equal in every one |
| Votes with an ID since 2003 | 123,524 | 123,524 |
| People of 2005's book | Nearly 12,000, by its introduction | 12,184, with 13,945 spans |
| Sides in the House | | 221 R, 216 D by `caucus` |
| Terms, 118th and 119th Congress | | House 451 and 452, Senate 105 and 106 |
| Senators since 1789 | 2,021 by the chronological list | 2,020 with an ID, and William Vare |
| People on two seats of one roll call | 0 | 0 |
