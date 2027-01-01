# Senators and their committees (`senate/members`)

Today's 100 Senators with the two identifiers in use for them, their seats, leaders and places on committees and subcommittees, from the Senate's own XML files, and its historical lists as files. How they are fetched: [sourcing](../../../sourcing/senate/MEM_member_lists.md). IDs of past Senators, and of today's in other sources, are in [`house/members`](../../house/members/README.md), which covers both chambers. Counts are of the snapshot of 2027-01-01, whose files were written on 2026-12-31.

| Aspect | Value |
|---|---|
| Unit | A Senator; a Senator's place on a committee or subcommittee |
| Producer | The [Secretary of the Senate](https://www.senate.gov/general/XML.htm), and the Senate Historical Office |
| Tables | Raw: 6 in `duckdata.raw.senate.members`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | One day in the tables. Documents: Senators since 1789, committee booklets since 2006 |
| Size | 100 Senators; 27 committees, 70 subcommittees, 1,380 places; 29 documents |
| Frequency and lag | Two of the three kinds of file are written every morning; the contact list when a Senator changes |
| Revised | In place. The landings are the only history |
| Not in it | IDs in the committee files, dates of a term or an oath, the House members of joint committees |

## Quirks

1. **Two identifiers.** `bioguide_id` joins nearly everything, `lis_member_id` the Senate's roll calls. `senators_lis` has both. [Identifiers](identifiers_and_joins.md#two-identifiers).
2. **Committee files name people without an ID.** Join on surname and state, without accents: `Lujan` there is `Luján` in the contact list. [Joining committee places](identifiers_and_joins.md#joining-committee-places).
3. **"Graham, SC" is two people.** Lindsey Graham (`G000359`) died on 2026-07-11, Darline Graham (`G000608`) holds the seat now. [The same seat](classes_terms_and_seats.md#who-came-and-went-in-2025-and-2026).
4. **Independents are `D` in the committee files.** King and Sanders are `I` in both lists of Senators. [Party](committees_and_codes.md#party-in-the-committee-files).
5. **`email` is the address of a form,** not of a mailbox.
6. **Text comes with its spaces.** 59 first names end in one or more; `suffix` is eight spaces and a line break for 99 Senators. Trim before comparing.
7. **`state_rank` is seniority in the State,** and a Senator who returns starts again. [Rank](classes_terms_and_seats.md#rank-in-the-state).
8. **Not everything with a code is a committee.** One is a caucus, one a commission, one a committee of 2024 whose file is stale. [Codes](committees_and_codes.md#all-27).
9. **The class is in one list only,** `senators`, and says when the term ends. [Classes](classes_terms_and_seats.md#classes).

## Reading the current snapshot

The five tables land together, in one run; `documents` by file ([model](../../../dev/ARCHITECTURE.md#landings)). So the last `dd_sourced_at` of `senators` is that of all five:

```sql
with snapshot as (
    select max(dd_sourced_at) as dd_sourced_at from duckdata.raw.senate.members.senators
)
select s.state, s.class, s.bioguide_id, l.lis_member_id, s.member_full, s.leadership_position
from duckdata.raw.senate.members.senators as s
join snapshot using (dd_sourced_at)
join duckdata.raw.senate.members.senators_lis as l using (bioguide_id, dd_sourced_at)
order by s.state, s.class;
```

Chairs and ranking members of the full committees, with IDs:

```sql
with snapshot as (
    select max(dd_sourced_at) as dd_sourced_at from duckdata.raw.senate.members.senators
)
select c.name, c.position, s.member_full, c.bioguide_id
from duckdata.raw.senate.members.senators_lis_committees as c
join snapshot using (dd_sourced_at)
join duckdata.raw.senate.members.senators as s using (bioguide_id, dd_sourced_at)
where c.position is not null
order by c.name, c.position;
```

## Files in this directory

| File | Covers |
|---|---|
| [classes_terms_and_seats.md](classes_terms_and_seats.md) | The three classes, vacancies and appointments, who came and went, rank, leaders |
| [committees_and_codes.md](committees_and_codes.md) | The 27 codes, sizes by rule and in fact, positions, ex officio places, limits |
| [identifiers_and_joins.md](identifiers_and_joins.md) | Bioguide and LIS IDs, joins to committees, votes, disclosures and lobbying |
| [historical_lists.md](historical_lists.md) | The 29 documents: every Senator since 1789, appointments, deaths, changes of party, committee booklets |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [members_clean_data_dictionary.md](members_clean_data_dictionary.md) | Every column of the clean tables |
| [members_data_dictionary.md](members_data_dictionary.md) | Every column of the six raw tables |

## References

| Document | What it covers |
|---|---|
| [XML sources of Senate.gov](https://www.senate.gov/general/XML.htm) | The files, and others not collected |
| [Standing Rules of the Senate](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf), S. Doc. 117-9 | Rule XXIV (appointment to committees), XXV (committees, sizes, limits); S. Res. 400 on Intelligence |
| [The Senate committee system](https://www.senate.gov/general/common/generic/about_committees.htm) | How committees work |
| [Parties and leadership](https://www.senate.gov/about/parties-leadership.htm) | Conferences, leaders, independents |
| [Qualifications and terms of service](https://www.senate.gov/senators/qualifications_termsofservice.htm) | Who can be a Senator, for how long |
| Senators by class: [I](https://www.senate.gov/senators/Class_I.htm), [II](https://www.senate.gov/senators/Class_II.htm), [III](https://www.senate.gov/senators/Class_III.htm) | Ends of terms |
| [Electing and appointing Senators](https://www.senate.gov/about/origins-foundations/electing-appointing-senators/overview.htm) | From state legislatures to the Seventeenth Amendment |
