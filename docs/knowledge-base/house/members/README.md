# Members of Congress by Bioguide ID (`house/members`)

Who sat in Congress, in either chamber, with the identifier that joins one list to another. First-party sources: the Clerk's lists of today and House roll calls, GPO's records of the Congressional Directory, committee hearings, the Congressional Record and the History of Bills, and the printed Biographical Directory. How they are fetched: [sourcing](../../../sourcing/house/MEM_member_lists.md). The tables of persons, terms, names, biographies, hearings, the Record and the History of Bills cover both chambers, though they stand under `house` ([why](clean_tables.md#which-table)). Today's Senators and their committees, and what else the Senate alone publishes, are in [`senate/members`](../../senate/members/README.md). Counts are of 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A seat in a list, a Member in an edition, a Member in a roll call, a Member named in a GPO record |
| Producer | The [Clerk of the House](https://clerk.house.gov/) and the [Government Publishing Office](https://www.govinfo.gov/) |
| Tables | Raw: 14 in `duckdata.raw.house.members`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | `terms`: 1789 to 2026. By source, lists: 2024-12-30 to 2026-12-28. Roll calls: 1990 to 2026. Directory: 1997 to 2022 by Member, 1869 to 2026 as text. Record: 1994 to 2026. History of Bills: 1983 to 2026. Hearings: to 1994, nearly all of 1961 to 1981. Biographies: 1774 to 2005 |
| Size | 4,176 people with an ID who served, 26,278 terms; 12,184 biographies; 441 seats; 189,332 roll call entries |
| Frequency and lag | The Clerk's file changes with a seat or an assignment; on 2026-12-28 it carried the date of 12-22 |
| Revised | In place. Each landing is a state of the file, and the landings are its only history |
| Not in it | IDs of most Representatives who left before 1973, party leaders and committees of the past as columns, contact data of district offices |

## Quirks

1. **The House before 1973 has few IDs.** Every Senator since 1789 but one has an ID, every Representative since 1983 but one, and nearly all since 1973. Who left the House before that is in `biographies`, by name, State and days. [Coverage by period](bioguide_ids.md#coverage-by-period).
2. **A surname and a state are not a person.** Darline Graham (`G000608`) followed Lindsey Graham (`G000359`) as Senator for South Carolina in July 2026. [Matching by name](bioguide_ids.md#matching-a-name).
3. **441 seats, not 435.** Five Delegates and the Resident Commissioner are in the same list, told apart only by `district`. [Seats](seats_vacancies_and_parties.md#who-is-in-the-list).
4. **A vacant seat is a row** with an empty name and ID, an office and a predecessor: four on 2026-12-28. [Vacancies](seats_vacancies_and_parties.md#vacancies).
5. **Three files of Members are not one list.** `MemberData.xml` is today's House; the two `unofficial` files are Members-elect of the 119th and 120th. Filter on `filename`. [The three files](seats_vacancies_and_parties.md#three-files).
6. **`party` and `caucus` differ** for an independent. Count a majority by `caucus`. [Party](seats_vacancies_and_parties.md#party-and-caucus).
7. **A file can have no rows in a detail table,** so read details at the landing of their head. [Reading the current landing](#reading-the-current-landing).
8. **In the Directory, `I` can mean "not matched".** 14 of its 15 entries without an ID have party `I`, vacant seats among them. [Party in the Directory](congressional_directory.md#party).
9. **Absence from a Directory edition proves nothing** in four of the 22. [Gaps](congressional_directory.md#gaps).
10. **The biography is a year old when it is printed.** An interim edition has a new date and the old closing date. [Dates of an edition](congressional_directory.md#two-dates).
11. **Roll calls have no ID before 2003.** The clean `roll_call_votes` has one for all but 12 of the 65,808 votes, found by name. [Names before 2003](roll_call_rosters.md#names-before-2003).
12. **Delegates vote only in the Committee of the Whole,** under the state `XX`, and only in some Congresses. [Who is on the roll](roll_call_rosters.md#who-is-on-the-roll).
13. **A hearing names the committee, not who came,** and GPO's chamber and party can be of a later career. Take both from `terms`. [What a role says](hearings_and_record.md#what-a-role-says).
14. **31 December and 1 January are not days of a hearing,** but stand for a year. [Dates](hearings_and_record.md#dates).
15. **GPO gives an old committee its present successor's code.** [Committee codes across sources](house_committees.md#codes-across-sources).

## Where to start

| To | Use |
|---|---|
| Find a person by name, State and day | [`name_keys`](clean_tables.md#matching-a-name) |
| Know whose filing, trip, office or departure a row of another dataset is | [Its `bioguide_id`](clean_tables.md#which-datasets-have-the-id) |
| Know who sat when, for what State and party | `terms` |
| Know who a Bioguide ID is | `persons` |
| See today's House, its vacancies and committees | `current_members`, `committee_assignments` |
| Look up somebody without an ID, back to 1774 | `biographies`, `biography_service` |

Who sat for a State on a day, in either chamber:

```sql
select t.chamber, t.district, p.name, t.party, t.bioguide_id, k.valid_from, k.valid_to
from duckdata.data.house.members.terms as t
join duckdata.data.house.members.persons as p using (bioguide_id)
join duckdata.data.house.members.name_keys as k using (bioguide_id, congress, chamber)
where t.state = 'OK' and date '2026-03-25' >= k.valid_from and date '2026-03-25' < k.valid_to
order by t.chamber, t.district;
```

Everyone who changed party, with the Congress of the change:

```sql
with turns as (
    select bioguide_id, chamber, congress, party_name,
        lag(party_name) over (partition by bioguide_id order by congress, chamber) as before
    from duckdata.data.house.members.terms
    where party is not null and congress >= 80
)
select p.name, t.chamber, t.congress, t.before, t.party_name
from turns as t
join duckdata.data.house.members.persons as p using (bioguide_id)
where t.before <> t.party_name
order by t.congress, p.name;
```

## Reading the current landing

Clean tables are of the current landings. Raw keeps every landing ([model](../../../dev/ARCHITECTURE.md#landings)). Each group of tables has a head, whose row for a file is always there. Take the head's last landing and join the details to it:

```sql
with head as (
    select filename, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.member_files
    group by filename
)
select m.statedistrict, m.bioguide_id, m.official_name, m.party
from duckdata.raw.house.members.members as m
join head using (filename, dd_sourced_at)
where m.filename = 'MemberData.xml' and m.bioguide_id <> ''
order by m.statedistrict;
```

| Head | Unit | Details |
|---|---|---|
| `member_files` | `filename` | `members`, `committee_assignments`, `committees`, `subcommittees` |
| `directory_editions` | `package_id` | `directory_granules`, `directory_members` |
| `roll_calls` | `filename` | `roll_call_members` |
| `gpo_records` | `package_id` | `gpo_record_members` |
| `committee_sheet`, `documents` | `filename`, `document_id` | none |

## Files in this directory

| File | Covers |
|---|---|
| [congresses_and_terms.md](congresses_and_terms.md) | The number and days of each Congress, when a term begins, contested seats, expulsions |
| [bioguide_ids.md](bioguide_ids.md) | What the ID is, which periods have it, other identifiers, joins to the other House and Senate datasets, matching names |
| [seats_vacancies_and_parties.md](seats_vacancies_and_parties.md) | Seats and who holds them in law, Members-elect, vacancies, oaths, names, parties |
| [house_committees.md](house_committees.md) | Codes, ranks, ratios, chairs, ex officio members, joint committees, GPO's and the Senate's codes |
| [congressional_directory.md](congressional_directory.md) | The Directory's editions, its entries and biographies, gaps and errors |
| [roll_call_rosters.md](roll_call_rosters.md) | Which roll calls, what a vote value means, the Speaker, Delegates, names before 2003 |
| [hearings_and_record.md](hearings_and_record.md) | GPO's records of hearings, the Congressional Record and the History of Bills: roles, dates, codes, errors |
| [documents.md](documents.md) | The 264 files kept as served, what each holds and how to put one together |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [members_clean_data_dictionary.md](members_clean_data_dictionary.md) | Every column of the clean tables |
| [members_data_dictionary.md](members_data_dictionary.md) | Every column of the 14 raw tables |

## References

| Document | What it covers |
|---|---|
| [House Member Data in XML: user guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf), version 1.1, 2016 | Every element of `MemberData.xml`, the Bioguide ID, committee codes |
| [Schema and DTD](https://xml.house.gov/) | Order, presence and values of its elements |
| [Rules of the House, 119th Congress](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf) | Rule III (Delegates), X (committees), XX (voting), XXIII (oath of secrecy) |
| [House Manual, 118th Congress](https://www.govinfo.gov/content/pkg/HMAN-118/pdf/HMAN-118.pdf) | The same rules with their history and precedents |
| [govinfo on the Congressional Directory](https://www.govinfo.gov/help/cdir), [hearings](https://www.govinfo.gov/help/chrg), [the Record](https://www.govinfo.gov/help/crec), [the History of Bills](https://www.govinfo.gov/help/hob) | What GPO holds, IDs and metadata fields |
| [Member endpoint of api.congress.gov](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/MemberEndpoint.md) | The fuller list, not collected: needs a key |
| [Biographical Directory, 1774-2005](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222) | A biography of every Member to 2005, without IDs |
| [2 U.S.C. 1](https://www.govinfo.gov/link/uscode/2/1), [7](https://www.govinfo.gov/link/uscode/2/7), [381](https://www.govinfo.gov/link/uscode/2/381) | Terms of Senators and Representatives, contested elections |
| [2 U.S.C. 8](https://www.govinfo.gov/link/uscode/2/8), [25](https://www.govinfo.gov/link/uscode/2/25), [26](https://www.govinfo.gov/link/uscode/2/26); [44 U.S.C. 721](https://www.govinfo.gov/link/uscode/44/721), [903](https://www.govinfo.gov/link/uscode/44/903) | Vacancies, the oath, the roll of Members-elect; the Directory and the Record |
