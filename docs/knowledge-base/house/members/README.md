# Members of Congress by Bioguide ID (`house/members`)

Who sat in the House, and since 1955 in large part the Senate, with the identifier that joins one list to another. Five first-party sources: the Clerk's lists of today, GPO's records of the Congressional Directory, House roll calls, committee hearings and the Congressional Record. How they are fetched: [sourcing](../../../sourcing/house/MEM_member_lists.md). Today's Senators and their committees are in [`senate/members`](../../senate/members/README.md). Counts are of the landing of 2026-12-31, read on 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A seat in a list, a Member in an edition, a Member in a roll call, a Member named in a GPO record |
| Producer | The [Clerk of the House](https://clerk.house.gov/) and the [Government Publishing Office](https://www.govinfo.gov/) |
| Tables | Raw: 14 in `duckdata.raw.house.members`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | Lists: 2024-12-30 to 2026-12-28. Roll calls: 1990 to 2026. Directory: 1997 to 2022 by Member, 1869 to 2026 as text. Record: 1994 to 2026. Hearings: to 1994, nearly all of 1961 to 1981 |
| Size | 2,277 people with an ID; 441 seats; 189,332 roll call entries; 11,646 Directory entries |
| Frequency and lag | The Clerk's file changes with a seat or an assignment; on 2026-12-28 it carried the date of 12-22 |
| Revised | In place. Each landing is a state of the file, and the landings are its only history |
| Not in it | A full list of past Members with IDs, dates of birth or of terms as columns, contact data of district offices |

## Quirks

1. **There is no complete list of IDs here.** People who left before 1955, and many who served only between 1982 and 1993, have none. [Coverage by period](bioguide_ids.md#coverage-by-period).
2. **A surname and a state are not a person.** Darline Graham (`G000608`) followed Lindsey Graham (`G000359`) as Senator for South Carolina in July 2026. [Matching by name](bioguide_ids.md#matching-a-name).
3. **441 seats, not 435.** Five Delegates and the Resident Commissioner are in the same list, told apart only by `district`. [Seats](seats_vacancies_and_parties.md#who-is-in-the-list).
4. **A vacant seat is a row** with an empty name and ID, an office and a predecessor: four on 2026-12-28. [Vacancies](seats_vacancies_and_parties.md#vacancies).
5. **Three files of Members are not one list.** `MemberData.xml` is today's House; the two `unofficial` files are Members-elect of the 119th and 120th. Filter on `filename`. [The three files](seats_vacancies_and_parties.md#three-files).
6. **`party` and `caucus` differ** for an independent. Count a majority by `caucus`. [Party](seats_vacancies_and_parties.md#party-and-caucus).
7. **A file can have no rows in a detail table,** so read details at the landing of their head. [Reading the current landing](#reading-the-current-landing).
8. **In the Directory, `I` can mean "not matched".** 14 of its 15 entries without an ID have party `I`, vacant seats among them. [Party in the Directory](congressional_directory.md#party).
9. **Absence from a Directory edition proves nothing** in four of the 22. [Gaps](congressional_directory.md#gaps).
10. **The biography is a year old when it is printed.** An interim edition has a new date and the old closing date. [Dates of an edition](congressional_directory.md#two-dates).
11. **Roll calls have no ID before 2003.** Names match the Record's spelling in 99 of 100 cases from 1993. [Names before 2003](roll_call_rosters.md#names-before-2003).
12. **Delegates vote only in the Committee of the Whole,** under the state `XX`, and only in some Congresses. [Who is on the roll](roll_call_rosters.md#who-is-on-the-roll).
13. **A hearing names the committee, not who came.** [What a role says](hearings_and_record.md#what-a-role-says).
14. **GPO gives an old committee its present successor's code.** [Committee codes across sources](house_committees.md#codes-across-sources).

## Reading the current landing

Raw keeps every landing ([model](../../../dev/ARCHITECTURE.md#landings)). Each group of tables has a head, whose row for a file is always there. Take the head's last landing and join the details to it:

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

Every person with an ID, and where each was seen. The list grows with each landing:

```sql
with ids as (
    select bioguide_id, 'clerk' as seen_in from duckdata.raw.house.members.members where bioguide_id <> ''
    union select bioguide_id, 'directory' from duckdata.raw.house.members.directory_members
    union select name_id, 'roll calls' from duckdata.raw.house.members.roll_call_members
    union select bioguide_id, 'hearings and Record' from duckdata.raw.house.members.gpo_record_members
)
select seen_in, count(*) as people
from ids
where bioguide_id is not null
group by seen_in
order by people desc;
```

This one reads all landings on purpose: an ID once given stays valid.

## Files in this directory

| File | Covers |
|---|---|
| [bioguide_ids.md](bioguide_ids.md) | What the ID is, which periods have it, other identifiers, joins to the other House and Senate datasets, matching names |
| [seats_vacancies_and_parties.md](seats_vacancies_and_parties.md) | Seats and who holds them in law, Members-elect, vacancies, oaths, names, parties |
| [house_committees.md](house_committees.md) | Codes, ranks, ratios, chairs, ex officio members, joint committees, GPO's and the Senate's codes |
| [congressional_directory.md](congressional_directory.md) | The Directory's editions, its entries and biographies, gaps and errors |
| [roll_call_rosters.md](roll_call_rosters.md) | Which roll calls, what a vote value means, the Speaker, Delegates, names before 2003 |
| [hearings_and_record.md](hearings_and_record.md) | GPO's records of hearings and the Congressional Record: roles, dates, codes, errors |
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
| [govinfo on the Congressional Directory](https://www.govinfo.gov/help/cdir), [hearings](https://www.govinfo.gov/help/chrg), [the Record](https://www.govinfo.gov/help/crec) | What GPO holds, IDs and metadata fields |
| [Member endpoint of api.congress.gov](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/MemberEndpoint.md) | The fuller list, not collected: needs a key |
| [Biographical Directory, 1774-2005](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222) | A biography of every Member to 2005, without IDs |
| [2 U.S.C. 8](https://www.govinfo.gov/link/uscode/2/8), [25](https://www.govinfo.gov/link/uscode/2/25), [26](https://www.govinfo.gov/link/uscode/2/26); [44 U.S.C. 721](https://www.govinfo.gov/link/uscode/44/721), [903](https://www.govinfo.gov/link/uscode/44/903) | Vacancies, the oath, the roll of Members-elect; the Directory and the Record |
