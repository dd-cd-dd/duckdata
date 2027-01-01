# Senators and their committees (`senate/members`)

Every Senator since 1789 with the Bioguide ID, class of the seat and days of service, and today's 100 with their leaders and places on committees and subcommittees, from the Senate's own files and pages. How they are fetched: [sourcing](../../../sourcing/senate/MEM_member_lists.md). To find a person by name, or who sat in a Congress in either chamber, use [`house/members`](../../house/members/README.md): its `persons`, `terms`, `name_keys`, `biographies`, hearings, Congressional Record and History of Bills cover both chambers, and are there because they come from the Clerk's and GPO's lists. Counts are of the snapshot of 2027-01-01, whose files were written on 2026-12-31.

| Aspect | Value |
|---|---|
| Unit | A Senator; a Senator's place on a committee or subcommittee |
| Producer | The [Secretary of the Senate](https://www.senate.gov/general/XML.htm), and the Senate Historical Office |
| Tables | Raw: 6 in `duckdata.raw.senate.members`. Clean: [clean_tables.md](clean_tables.md) |
| Time span | Senators: since 1789. Contact data and committees: one day in the tables; booklets of committees since 2006 as text |
| Size | 2,021 Senators since 1789, in 2,197 periods of service; 100 today; 27 committees, 70 subcommittees, 1,380 places; 79 documents |
| Frequency and lag | Two of the three kinds of file are written every morning; the contact list when a Senator changes |
| Revised | In place. The landings are the only history |
| Not in it | Committee places of the past as columns, roll calls, the House members of joint committees |

## Quirks

1. **Two identifiers.** `bioguide_id` joins nearly everything, `lis_member_id` the Senate's roll calls. `senators_lis` has both. [Identifiers](identifiers_and_joins.md#two-identifiers).
2. **Committee files name people without an ID.** Join on surname and state, without accents: `Lujan` there is `Luján` in the contact list. [Joining committee places](identifiers_and_joins.md#joining-committee-places).
3. **"Graham, SC" is two people.** Lindsey Graham (`G000359`) died on 2026-07-11, Darline Graham (`G000608`) holds the seat now. [The same seat](classes_terms_and_seats.md#who-came-and-went-in-2025-and-2026).
4. **Independents are `D` in the committee files.** King and Sanders are `I` in both lists of Senators. [Party](committees_and_codes.md#party-in-the-committee-files).
5. **`email` is the address of a form,** not of a mailbox.
6. **Text comes with its spaces.** 59 first names end in one or more; `suffix` is eight spaces and a line break for 99 Senators. Trim before comparing.
7. **`state_rank` is seniority in the State,** and a Senator who returns starts again. [Rank](classes_terms_and_seats.md#rank-in-the-state).
8. **Not everything with a code is a committee.** One is a caucus, one a commission, one a committee of 2024 whose file is stale. [Codes](committees_and_codes.md#all-27).
9. **The class says when the term ends.** In raw it is in one list only, `senators`; for the past it is in the clean `state_senators`. [Classes](classes_terms_and_seats.md#classes).
10. **Two lists of all Senators differ by days.** The start of 60 services is another in the chronological list than on the page of the State. [Historical lists](historical_lists.md#the-page-of-each-state).

## Where to start

| To | Use |
|---|---|
| See today's Senators with both identifiers, class, leaders, offices | `senators` |
| See who sits on which committee today | `committee_assignments` |
| Know who held a seat, and how each came and left | `state_senators` |
| Know who was a Senator on a day | `service_periods` |

Who has held the seats of a State since 1950:

```sql
select senate_class, senator_name, party, bioguide_id, start_date, end_date, comments
from duckdata.data.senate.members.state_senators
where state = 'OH' and (end_date > '1950-01-01' or is_serving)
order by senate_class, start_date;
```

Chairs and ranking members of the full committees:

```sql
select committee_name, position, first_names, last_name, party, state, bioguide_id
from duckdata.data.senate.members.committee_assignments
where kind = 'committee' and position in ('Chairman', 'Ranking')
order by committee_name, position;
```

## Reading the current snapshot

Clean tables are of the current snapshot. In raw the five tables land together, in one run; `documents` by file ([model](../../../dev/ARCHITECTURE.md#landings)). So the last `dd_sourced_at` of `senators` is that of all five:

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

## Files in this directory

| File | Covers |
|---|---|
| [classes_terms_and_seats.md](classes_terms_and_seats.md) | The three classes, vacancies and appointments, who came and went, rank, leaders |
| [committees_and_codes.md](committees_and_codes.md) | The 27 codes, sizes by rule and in fact, positions, ex officio places, limits |
| [identifiers_and_joins.md](identifiers_and_joins.md) | Bioguide and LIS IDs, joins to committees, votes, disclosures and lobbying |
| [historical_lists.md](historical_lists.md) | The 79 documents: every Senator since 1789, by time and by State, appointments, deaths, changes of party, committee booklets |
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
