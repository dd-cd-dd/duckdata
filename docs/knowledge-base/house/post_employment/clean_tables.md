# House post-employment notifications: how the clean table is derived

Why `duckdata.data.house.post_employment.notifications` has its shape, the rules that read its names and offices, how to join it, and what a person does when a build refuses. Every column is in the [clean data dictionary](post_employment_clean_data_dictionary.md). The DDL and comments are [V82](../../../../incubator/V82__data_house_post_employment.sql), the build is [`house/post_employment.py`](../../../../packages/dd_clean/src/dd_clean/house/post_employment.py) with [`_post_employment.py`](../../../../packages/dd_clean/src/dd_clean/_post_employment.py), which the Senate's shares. Counts are of the list read on 2027-01-01. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

One table, one row per person and office left. The [Senate's](../../senate/post_employment/clean_tables.md) has the same columns, so the two can be read as one with `union all by name`. Compare the chambers by `restriction_start_date` or `eligibility_date`, never by `termination_date`, which is [a day apart](who_is_listed.md#comparing-with-the-senate).

| Rule | Why |
|---|---|
| The rows are those of the text file. The XML must say the same, row by row, but for spaces in a name | They are [one list in two formats](README.md#quirks) |
| Nothing is merged or dropped: 5,291 rows in, 5,291 out | A repeat may be two jobs. Two Members are entered twice: `repeats_notification_id` points from the earlier row to the later |
| `notification_id` is made of the name, office and day | The source has no identifier, and a row's number shifts. An entry the Clerk corrects gets another |
| Names, offices and dates are kept as published beside what is read from them | The reading is ours |
| `restriction_start_date` is the day after `termination_date`, and `restriction_end_date` the day before `eligibility_date` | The Senate publishes these two days, the House the others |
| `is_in_force` is of the day the list was read | A build of the same landing gives the same rows. For today, ask `eligibility_date > current_date` |

## Names

`name_as_published` is read as last name, suffix, first name, middle initials and nickname; `The Honorable` is left out.

- **First and last name swapped,** 5 rows, are put right: two because a last name does not end in an initial (`FREDERICK R.,HILL`, `LEIGH R.,GREDEN`), three because the office has them the other way (`DAN,BURTON` left `BURTON, DAN`; `VITO,FOSSELLA`; `RODNEY,ALEXANDER`).
- **Misspellings stay:** `LEUTKEMEYER`, `BUCHSON`, `Rodriquez`.
- **`first_name_key` and `last_name_key`** are lower-case letters alone, the first name's first word. They are made like `last_name_key` of `house.members.name_keys`.

## Who is a Member

The source does not say. `person_kind` does, and `member_known_by` says how we know.

| `member_known_by` | Rows | Rule |
|---|---:|---|
| `title` | 385 | `The Honorable` stands before the first name |
| `own office` | 296 | The office is a Member's of the same last and first name, or of the same names in another order (`RUSSELL PLATTS,TODD`). Two are named in the code, as no rule finds them: Richard Baker, who left `LA-06`, and Ciro Rodriguez, misspelt |

That is 681 rows, 679 departures. Compared with `house.members` on 2027-01-01 no other row has the name of a Member whose service ended within 40 days of it, but for Todd Young of Doc Hastings's staff, who shares it with a Member from Indiana, and two staff named Eugene Green and Carol Miller. Everybody else is `officer or employee`: the list does not tell the two apart.

## Offices

`office_kind` is read from the name of the office.

| Kind | Rows | Also filled |
|---|---:|---|
| `member` | 2,937 | The Member's last and first name, 2,796 rows; for a [vacant district](names_and_offices.md#vacant-districts) `office_state` and `office_district`, 140. `OFC OF 34TH CONGRESSIONAL DIST` has no state |
| `committee` | 1,848 | `committee_name`, and `committee_code` where the committee exists today |
| `administration` | 270 | |
| `leadership` | 221 | `leadership_office`, one name for all spellings: `Speaker` 94, `Minority Leader` 31, `Majority Leader` 29, ten more; `office_party`, where the name says it; the Member of `PRICE, TOM/ Republican Policy Committee` |
| `member organization` | 14 | |
| `test` | 1 | |

- **A committee has one name and code whatever it was called,** those of today: `GO00` is Oversight under all its [names](names_and_offices.md#committees-change-their-names). Which name goes with which code is our reading.
- **56 rows have no code:** committees that ended, and `TASK FORCE`, which does not say which.
- **A Member has several spellings.** Group by `office_member_last_name_key` and `office_member_first_name_key`: `K. MICHAEL` and `MICHAEL K.` are both `michael`. It makes 1,035 of 1,144. `STEVE` and `STEVEN` stay two.
- **A new office is `unclassified`,** kept, and named in a warning of the build. None is today.

## Joining

**The Members' own rows to `house.members`.** By last name, first initial and the day, 669 of the 681 rows find one Member. Left over are 10 whose name is spelt or ordered in another way, and two pairs of namesakes who served together: Duncan Hunter, father and son, and Mike Rogers of Michigan and of Alabama.

```sql
select
    n.person_name, n.termination_date,
    coalesce(
        min(k.bioguide_id) filter (list_contains(k.first_name_keys, n.first_name_key)),
        min(k.bioguide_id)
    ) as bioguide_id
from duckdata.data.house.post_employment.notifications as n
left join duckdata.data.house.members.name_keys as k
    on k.chamber = n.chamber
    and list_contains(k.last_name_keys, n.last_name_key)
    and list_contains(k.first_initials, n.first_name_key[1])
    and n.termination_date between k.valid_from and k.valid_to + 5
where n.person_kind = 'member'
group by n.notification_id, n.person_name, n.termination_date
having count(distinct k.bioguide_id) = 1
    or count(distinct k.bioguide_id) filter (list_contains(k.first_name_keys, n.first_name_key)) = 1
order by n.termination_date desc;
```

On 12 of the 669 rows the last name and initial fit two people, and the first name decides.

**Staff to the Member they worked for.** Staff can stay on the payroll after their Member has gone, hence 70 days:

```sql
select
    n.person_name, n.office_name, n.termination_date,
    coalesce(
        min(k.bioguide_id) filter (list_contains(k.first_name_keys, n.office_member_first_name_key)),
        min(k.bioguide_id)
    ) as office_bioguide_id
from duckdata.data.house.post_employment.notifications as n
inner join duckdata.data.house.members.name_keys as k
    on k.chamber = n.chamber
    and list_contains(k.last_name_keys, n.office_member_last_name_key)
    and (
        n.office_member_first_name is null
        or list_contains(k.first_initials, lower(n.office_member_first_name[1]))
        or list_contains(k.first_name_keys, n.office_member_first_name_key)
    )
    and (n.office_state is null or k.state = n.office_state)
    and n.termination_date > k.valid_from
    and n.termination_date <= k.valid_to + 70
where n.person_kind = 'officer or employee' and n.office_kind = 'member'
group by n.notification_id, n.person_name, n.office_name, n.termination_date
having count(distinct k.bioguide_id) = 1
    or count(distinct k.bioguide_id) filter (list_contains(k.first_name_keys, n.office_member_first_name_key)) = 1
order by n.termination_date desc, n.person_name;
```

It finds 2,100 of 2,116. For 14 nobody is found: Members whose name the two lists write or order in another way, such as `ROCHESTER, LISA BLUNT`. Two left a `ROGERS, MIKE`, of whom there were two. The 140 rows of [vacant districts](names_and_offices.md#vacant-districts) have no Member's name.

**Committees** join `house.members.committees` on `committee_code`: all 23 codes are there.

**Lobbyists,** by name alone. A name is not a person: of 5,291 rows 1,296 share a first and last name with a lobbyist on a registration. Keep those whose `covered_position`, where a lobbyist states former government jobs, names the same office:

```sql
with registered as (
    select
        regexp_replace(lower(strip_accents(lobbyist_last_name)), '[^a-z]', '', 'g') as last_name_key,
        regexp_replace(lower(strip_accents(split_part(lobbyist_first_name, ' ', 1))), '[^a-z]', '', 'g') as first_name_key,
        regexp_replace(lower(strip_accents(covered_position)), '[^a-z]', '', 'g') as position_key,
        covered_position, registrant_name, client_name, report_year
    from duckdata.data.house.lobbying_disclosures.registration_lobbyists
    where is_latest and covered_position is not null
)
select
    n.person_name, n.office_name, n.termination_date, n.eligibility_date,
    r.report_year, r.registrant_name, r.client_name, r.covered_position
from duckdata.data.house.post_employment.notifications as n
inner join registered as r
    on r.last_name_key = n.last_name_key
    and r.first_name_key = n.first_name_key
    and contains(r.position_key, n.office_member_last_name_key)
    and r.report_year between n.termination_year and n.termination_year + 3
where n.person_kind = 'officer or employee'
order by n.termination_date desc, n.person_name, r.registrant_name, r.client_name;
```

It finds 181 of the 2,117 staff of named Members. A registration within the year is [no sign of a violation](restrictions_and_thresholds.md#what-a-row-states).

**The Senate's list,** on `last_name_key` and `first_name_key`: 359 rows here have a namesake there. Compare the [middle initial](../../senate/post_employment/names_and_offices.md#joining-the-house-list) too.

## What changed between landings

The clean table is the list as last read. Raw keeps every list landed, whole. This names each entry that was not on the first list or is no longer on the last; a corrected entry is there twice, as it was and as it is. With one landing, as on 2027-01-01, it is empty.

```sql
with entries as (
    select
        employee_name, office_name, termination_date, lobbying_eligibility_date,
        min(dd_sourced_at) as first_seen, max(dd_sourced_at) as last_seen
    from duckdata.raw.house.post_employment.notifications_txt
    group by all
)
select *, last_seen < max(last_seen) over () as is_gone
from entries
qualify first_seen > min(first_seen) over () or is_gone
order by is_gone desc, first_seen desc, employee_name;
```

## How it is written

`just build house post_employment` reads both raw tables from one snapshot of the lake, makes the table and replaces it whole, in about a second. Nothing is replaced if a check fails.

```sh
just scrape --if-changed house post_employment
just build house post_employment
```

## What a person does when a check refuses

| Message | Refuses | What to do |
|---|---|---|
| `is empty: just scrape ...` | A list that has never landed | Run the command it gives |
| `text = xml` | A row that one of the two files has and the other has not | Read both in raw. If the files now differ for good, decide which counts and change the build |
| `is not a last and a first name` | A name without its comma | Add its form to `person` |
| `unique_key` | One name, office and day twice | Read the rows in raw. A true repeat needs a rule that merges them |
| `termination_is_a_day` | A date of leaving that the calendar has not | The scrape refuses it first. Read the row in raw |
| `a_year_or_two` | A restriction not of about one year. Two are the Senators' alone | A typing error at the source, or a change of the [law](restrictions_and_thresholds.md) |
| `name_in_parts` | A name with no letters in its first or last part | Read the row in raw |

Two warnings refuse nothing. One names `unclassified` offices: add each to the patterns in `_post_employment.py`. The other names rows whose eligibility date is no day: their end, eligibility and `is_in_force` are null. None is today.

## Deliberately left out

Every column of `notifications_txt` is carried. Not carried are:

- **`notifications_xml`:** compared on each build, and the same but for a space after the last name's comma.
- **`The Honorable`** in the parts of a name: `member_known_by` says `title`, and `name_as_published` has the words.
- **A second space** in `office_name`, 141 rows.
- **Earlier landings:** the [query above](#what-changed-between-landings).
- **A Member's Bioguide id:** the join is a judgement that the reader should see.
- **Any repair** of a misspelling or of a date that looks wrong ([row 1461](who_is_listed.md#rows-to-leave-out)).

## Reference figures

A later list moves them; no check holds them.

| Figure | Value |
|---|---|
| Rows, raw and clean | 5,291 |
| Rows by `person_kind` | `officer or employee` 4,609, `member` 681, `test` 1 |
| `restriction_days` | 365 on 4,648, 366 on 643 |
| `termination_date` | 2007-11-26 to 2026-12-03 |
| In force on 2027-01-01 | 257, of them 6 Members |
| Distinct people and days, by the name keys | 5,266 |
| The publisher's total | None stated. Its search returns the same 5,291 |
