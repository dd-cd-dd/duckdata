# Identifiers and joins

How a Senator is identified in each source and how to join them. Counts are of the snapshot of 2027-01-01.

## Two identifiers

| | `bioguide_id` | `lis_member_id` |
|---|---|---|
| Example | `A000382` | `S428` |
| Of | The Biographical Directory of Congress | The Senate's Legislative Information System |
| Tables here | `senators`, `senators_lis`, `senators_lis_committees` | `senators_lis`, `senators_lis_committees` |
| Used by | The House, GPO, the Library of Congress | The Senate's roll call XML |
| For whom | Members of both chambers, [for life](../../house/members/bioguide_ids.md) | Senators only |

Each of the 100 has one of both, and both lists agree on the 100. `S153` to `S442` are in use; numbers rise with the time of first service, and a Senator who returns keeps the old one (Sherrod Brown, `S307`). That is read off today's values; no definition was found.

For past Senators the [page of each State](historical_lists.md#the-page-of-each-state) has the Bioguide ID, in clean `state_senators` and `service_periods`. Nothing here has the `lis_member_id` of Senators who left before the first landing.

## Joining committee places

The clean `committee_assignments` has the ID. In raw, `committee_members` has a first name, surname, State and party. Surname and State are unique among the 100:

```sql
with snapshot as (
    select max(dd_sourced_at) as dd_sourced_at from duckdata.raw.senate.members.senators
)
select m.committee_code, m.subcommittee_code, m.position, s.bioguide_id, s.member_full
from duckdata.raw.senate.members.committee_members as m
join snapshot using (dd_sourced_at)
join duckdata.raw.senate.members.senators as s
    on s.dd_sourced_at = m.dd_sourced_at
    and s.state = m.state
    and strip_accents(trim(s.last_name)) = strip_accents(trim(m.last))
order by m.row_no;
```

- All 1,380 places join. Without `strip_accents` 15 do not, those of Ben Ray Luján.
- It would fail if the two Senators of a State shared a surname, or if a file still named a Senator who has left, whom the clean table looks up on the [page of the State](clean_tables.md#the-rules). Check that the count of rows stays 1,380, or whatever the snapshot has.
- For full committees `senators_lis_committees` has the IDs, and the same 445 places.
- Do not join on party ([independents](committees_and_codes.md#party-in-the-committee-files)) or on first names, which differ in form.

## Names

| Column | Form |
|---|---|
| `senators.member_full` | `Alsobrooks (D-MD)`: surname, party, State |
| `senators.first_name`, `last_name` | `Ben Ray`, `Luján` |
| `senators_lis.first`, `last`, `suffix`, `prefix` | `Ben Ray`, `Lujan`; trailing spaces in 59 first names; `suffix` is white space but for one |
| `committee_members.first`, `last` | As in `senators_lis` |

A surname is not unique in the Senate: Rick Scott of Florida and Tim Scott of South Carolina.

## Other datasets

| Dataset | Key it has | Join |
|---|---|---|
| [`house.members`](../../house/members/README.md) | `bioguide_id` | Everybody: `persons` and `terms` have all Senators since 1789 |
| Senate roll calls, [as XML](https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00001.xml), not collected | `lis_member_id` | `senators_lis` |
| Senate financial disclosures | `bioguide_id` in the clean tables | Directly |
| Senate gift travel | `member_bioguide_id` in the clean tables | Directly. The source names the Senator for whom a traveller works |
| Senate post-employment reports | `bioguide_id` of a Senator who left, `office_member_bioguide_id` of the Senator whose staff left | Directly |
| Senate lobbying disclosures | Names of honoured Members and lobbyists' former offices, as free text | Only by reading names out of it |
| [House committees](../../house/members/house_committees.md#joint-committees) | The House's committee codes | Joint committees have another code there: Taxation is `IT00` and here `JSTX00` |

A past record needs the Senator of its date. Today's list answers for today only: [who changed since 2025](classes_terms_and_seats.md#who-came-and-went-in-2025-and-2026).
