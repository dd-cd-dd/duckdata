# Senators and their committees: how the clean tables are derived

Why `duckdata.data.senate.members` has its 11 tables, the rules that make them from raw, how to query them, what a build checks and what is left out. Every column is in the [clean data dictionary](members_clean_data_dictionary.md). The DDL and comments are [V73](../../../../incubator/V73__data_senate_members.sql), the build is [`dd_clean/senate/members.py`](../../../../packages/dd_clean/src/dd_clean/senate/members.py), the raw tables are in the [sourcing file](../../../sourcing/senate/MEM_member_lists.md). Counts are of the build of 2027-01-01. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

## Which table

| Question | Table | Rows |
|---|---|---:|
| Who is a Senator today? | `senators` | 100 |
| Who sits on which committee today? | `committee_assignments`, `committees` | 1,380 and 97 |
| Who was a Senator when, since 1789? | `service_periods` | 2,195 |
| Who was appointed and not elected, since 1913? | `appointments` | 209 |
| Who died in office? | `deaths_in_office` | 303 |
| Which former Senators live, and who died since 2000? | `former_senators` | 303 |
| Who changed party as a Senator, since 1890? | `party_changes` | 53, of 22 names |
| What does a file say? | `documents`, `pages`, `passages` | 29, 987, 36 |

**To find a Senator by name, or to ask who sat in a Congress, use the House's dataset:** `persons`, `terms` and `name_keys` of [`house.members`](../../house/members/clean_tables.md) cover both chambers.

`senators` merges the Senate's two lists of today, as they name the same 100 people by the same ID. The historical pages stay a table each: they overlap and differ, and say different things.

## Querying safely

Committees and their chairs, with the ranking member beside:

```sql
select committee_name,
    any_value(first_names || ' ' || last_name) filter (where position = 'Chairman') as chair,
    any_value(first_names || ' ' || last_name) filter (where position = 'Ranking') as ranking
from duckdata.data.senate.members.committee_assignments
where kind = 'committee'
group by committee_name
order by committee_name;
```

Who sat for a State on a day:

```sql
select name_as_printed, party, bioguide_id, start_date, end_date
from duckdata.data.senate.members.service_periods
where state = 'SC' and start_date <= '2026-05-15' and (end_date > '2026-05-15' or is_serving);
```

| Query | Goes wrong because | Instead |
|---|---|---|
| `end_date is null` as serving | Twelve ends are printed without a whole date, such as `October 1797` | `is_serving`, and mind [Sullivan](#errors-in-the-sources) |
| Counting Senators by `service_periods` | Who came back has a row a period | Group by `name_as_printed` and `state`, or by `bioguide_id` where there is one |
| Joining everything by `bioguide_id` | 1,335 of the 2,195 periods have none | [IDs of former Senators](#ids-of-former-senators) |
| Majority by `party` in `senators` | Two are `I` and sit with the Democrats | `party` in `committee_assignments`, which is the side |
| `lis_position is null` as no position | The legislative system has no subcommittees | `position` |
| Full committees only, by `in_senator_list` | It is the other list's view | `kind = 'committee'` |

## The rules

- **One snapshot.** The five lists land together and are read at their last landing, each document at its own, all from one lake snapshot.
- **A place on a committee** is a row of the committee's file, tied to a Senator by surname without accents and State, which [is unique](identifiers_and_joins.md#joining-committee-places). A place only the legislative system lists would be a row too: today it has 445, all of them also in the committees' files, and no subcommittee.
- **`service_periods`** reads each line of the PDF below the year and day it stands under. The days are typed where whole; the words stay beside them in `start_as_printed` and `end_as_printed`. Three names printed without a comma are split as the others.
- **`deaths_in_office`**: an asterisk on the page is `after_adjournment`.
- **`party_changes`**: one row a party, by year, and the account of the page on each. One line names no party but a candidacy.

### IDs of former Senators

The chronological list has no identifiers. The build ties a period to the one person who, by another first-party source, is known by ID to have been a Senator for that State at that time, under that surname; between two, the first names decide. Those sources are the links on the Senate's own pages, the Directory and GPO's records in `house.members`. Who served again has the ID of the other period.

| Service began | Periods | With an ID |
|---|---:|---:|
| 1789 to 1899 | 1,080 | 150 |
| 1900 to 1939 | 451 | 156 |
| 1940 to 1959 | 222 | 122 |
| 1960 to 1979 | 148 | 140 |
| 1980 to 1999 | 120 | 119 |
| Since 2000 | 173 | 173 |

One more has no first day. The counts before 1980 can grow while GPO's records of hearings are being fetched: build again after.

## What a build checks

All tables but the three of documents are replaced in one transaction; a refused build leaves them as they were.

| Check | Holds | If it refuses |
|---|---|---|
| `lists_agree` | Both lists name the same Senators, of the same State and party | One is a day older, as when a Senator leaves: scrape again the next day |
| `seats_filled` | Every place is a Senator's | A committee's file still names someone who left: the same |
| `seats_kept` | No place is lost | Two Senators of a State share a surname: the join needs a first name |
| `service_in_order` | The list of service runs by year, and none ends before it starts | The PDF has a new layout, or a misprint |
| `deaths_counted` | The page lists as many dead as it says | The page has a new layout |

The raw tables of `house.members` must have landed: they tell most IDs of former Senators. `just build senate members` takes ten seconds.

## Where every raw table goes

| Raw table | Clean table | Rows |
|---|---|---|
| `senators`, `senators_lis` | `senators` | 100 and 100 to 100 |
| `committees` | `committees` | 97 to 97 |
| `committee_members` | `committee_assignments` | 1,380 to 1,380 |
| `senators_lis_committees` | The same, as `lis_position` and `in_senator_list` | 445, each on one of those |
| `documents` | `documents`, `pages`, `passages`; read into the five historical tables | 29 files |

The five historical tables have the `document_id` of their page. The booklets of committee assignments since the 109th Congress are text in `pages`, not rows: a table drawn for the eye, which another first-party source has only for today.

Left out:

| Raw column | Why |
|---|---|
| `row_no` | The order of the files, kept as `list_position` of a committee's members, where it is by rank |
| `party` and `state` of `senators_lis` and of the committees' files | Those of `senators`; checked, and the committees' `party` is kept |
| `name` of `senators_lis_committees` | The name in `committees` |
| `content`, `parts`, `part_no` of `documents` | The bytes stay in raw |
| Links in the web pages other than the IDs | Navigation |

## Errors in the sources

Kept as the source has them, or null where no date can be read:

- **Dan Sullivan of Alaska** is shown as leaving on 2023-01-03 in the chronological list, though he serves. `is_serving` is false there; `terms` in `house.members` follows the list of today.
- **The day order breaks twice**, at Buchanan in 1834 and Turpie in 1863.
- **Carter Glass** was appointed in 1920; the page of appointments says 1919.
- **Days of death differ between lists** for a few, among them William Bradley of Kentucky: March or May 23, 1914.
- **Two Republicans are printed as Democrats** in the chronological list: W. Warren Barbour of New Jersey for 1931 and Samuel Nicholson of Colorado. `service_periods` has what is printed, `terms` in `house.members` the party they were elected for.
- **One Senator's first day** is `(unknown)`, and one end, `May 17,`, has no year.
- **Arthur Vandenberg** has neither party nor State on the page of appointments.

## Reference figures

| Figure | Publisher | Here |
|---|---|---:|
| Senators | 100 | 100, two a State |
| Deaths in office | "There have been 303 senators who have died" | 303 |
| Committees | 27 with a file | 27, and 70 subcommittees |
| Places on full committees | 445 in the legislative system | 445 |
| Periods still running | | 99 and Sullivan's |
| Former Senators | | 146 living, 157 dead since 2000 |
