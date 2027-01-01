# Senate post-employment notifications: how the clean tables are derived

Why `duckdata.data.senate.post_employment` has its shape, how overlapping reports become one row a person, how to join it, and what a person does when a build refuses. Every column is in the [clean data dictionary](post_employment_clean_data_dictionary.md). The DDL and comments are [V83](../../../../incubator/V83__data_senate_post_employment.sql), the build is [`senate/post_employment.py`](../../../../packages/dd_clean/src/dd_clean/senate/post_employment.py) with [`_post_employment.py`](../../../../packages/dd_clean/src/dd_clean/_post_employment.py), which the House's shares. The raw tables are in the [sourcing file](../../../sourcing/senate/PEN_post_employment_reports.md). Counts are of the reports read on 2027-01-01. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | What for |
|---|---|
| `notifications` | One row per person, office and day of leaving. Count and join this one. Its columns are those of the [House's](../../house/post_employment/clean_tables.md), so the two can be read as one with `union all by name`; compare them by `restriction_start_date` or `eligibility_date` |
| `report_entries` | Each line of each report as it reads there, with the `notification_id` it tells of |
| `reports` | The links to the yearly reports, the dead ones too |
| `web_pages` | The text of the front page and of each report's page |

| Rule | Why |
|---|---|
| The reports counted are those the last run found served | A report the Senate removes leaves the clean tables. Raw keeps it |
| A notification is a first name, last name, office and first day, whatever the capitals and spaces | A report is kept through its year, left as it was, and published again as an archive: 5,072 lines are 4,283 such notifications |
| Its row comes from the report changed last; `source_filename` and `source_row_no` say which | 3,994 come from an archive, 286 from the report of 2026, and two from the old running reports of 2023 and 2024, whose archives lack them: Alana Guzman and Victoria Kelley |
| A day is corrected by a later report: see [below](#corrections) | One notification, so 4,282 rows |
| `is_in_force` is of the day the reports were read | A build of the same landing gives the same rows. For today, ask `eligibility_date > current_date` |

## Corrections

Two lines of one person leaving one office on different days are one notification when the first day stands only in running reports, a report changed later gives a day at most 31 days away, and that report no longer has the first. The later report counts. `report_entries.is_corrected` marks the line that gave way.

It is one case: Rey Anthony Lastre of Senator Moody's office, 2026-01-30 in the report of 2025 and 2026-02-02 in that of 2026.

Two others stay two rows each, as archives have both: Baker of Senator Cotton's office, 46 days apart, and Donoghue of Senator Kyl's, 59. People come back.

## Dates

| Column | From |
|---|---|
| `termination_date` | `begin_date`, the first day of the restriction. The Senate gives no other day of leaving. For staff it is the day after the last; for 98 of 121 Senators it is the last day in office itself ([cases](reports_and_coverage.md#dates)) |
| `restriction_start_date` | The same day. In the House's table it is the day after `termination_date`, so this column means the same in both |
| `restriction_end_date` | `end_date`, the last day of the restriction |
| `eligibility_date` | The day after. The [House](../../house/post_employment/clean_tables.md) publishes this one |

- **One end is no day:** `02/29/2009` for Robert Hammond. `restriction_end_date`, `eligibility_date`, `restriction_days` and `is_in_force` are null there, and each build warns of it, and `end_date_as_published` has the text. Nothing is put in its place.
- **Two periods are short,** as published: 354 days for Scott McCandless, 362 for Soncera Berry.

## Who is a Senator

The source does not say, but the period does: [two years](https://www.govinfo.gov/content/pkg/USCODE-2023-title18/html/USCODE-2023-title18-partI-chap11-sec207.htm) for a Senator, one for an officer or employee (18 U.S.C. 207(e)). `member_known_by` says how we know.

| `person_kind` | `member_known_by` | Rows | Rule |
|---|---|---:|---|
| `member` | `two years` | 120 | The months between the two dates as published, so that an end that is no day counts too. The build refuses a two-year row whose office is not of the same last name |
| `vice president` | `two years` | 2 | Biden in 2017 and Pence in 2021, marked `*`: notification not required by statute |
| `member` | `own office` | 1 | Trent Lott, who left in December 2007. The two years are for those who left from 2007-12-31 on ([Public Law 110-81, section 105](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm)) |
| `officer or employee` | null | 4,159 | Everybody else. The reports do not tell the two apart |

Christopher Harris and Tamia Booker share a Senator's last name and have one year: they are staff.

## Offices

`office_kind` is read from the name of the office.

| Kind | Rows | Also filled |
|---|---:|---|
| `member` | 2,277 | The Senator's last name; the state or first initial, where the name has one to tell two Senators apart |
| `committee` | 1,765 | `committee_name`; `committee_code` where the committee exists; `office_party`: `D`, `R`, or `N` [as published](names_and_offices.md#parentheses); the Senator, where the staff were a member's own (`JUDGRAHAM`) |
| `leadership` | 202 | `leadership_office`, one name for all spellings, a leader's consultants included: `Minority Leader` 52, `Majority Leader` 49, ten more; `office_party` where given |
| `vice president` | 26 | The Vice President's name where given |
| `administration` | 10 | |
| `other` | 2 | `PRIOR FED AGENCY` |

- **A subcommittee counts under its committee.** `office_name` tells them apart.
- **Codes are those of today,** under all earlier names. Which name goes with which code is our reading.
- **118 rows have no code:** `DISPLACED COMMITTEE` (109), the inaugural committees, and the deficit committee of 2011.
- **A new office is `unclassified`,** kept, and named in a warning of the build. None is today.

## Joining

**Senators to `senate.members`,** by last name, first initial and the day: 120 of 121 find one. Mitt Romney is published as `Willard Mitt`.

```sql
select
    n.person_name, n.termination_date,
    coalesce(
        min(k.bioguide_id) filter (list_contains(k.first_name_keys, n.first_name_key)),
        min(k.bioguide_id)
    ) as bioguide_id
from duckdata.data.senate.post_employment.notifications as n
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

The name keys of both chambers are in `house.members`. For Scott Brown the first name decides, as Sherrod Brown sat beside him.

**Staff to their Senator.** Staff stay on the payroll for [60 days or more](reports_and_coverage.md#displaced-staff) after their Senator has gone: with 5 days in place of 70, 286 would find nobody.

```sql
select
    n.person_name, n.office_name, n.termination_date,
    coalesce(
        min(k.bioguide_id) filter (list_contains(k.first_name_keys, n.office_member_first_name_key)),
        min(k.bioguide_id)
    ) as office_bioguide_id
from duckdata.data.senate.post_employment.notifications as n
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

It finds 2,138 of 2,156. Three left offices whose Senator had gone longer before (Baucus, Bayh, Rockefeller). 15 fit two Senators of one name who sat together: Scott of Florida and of South Carolina (10), and Johnson of South Dakota and of Wisconsin (5). Nothing in the reports tells them apart.

**Committees** join `senate.members.committees` on `committee_code`: all 21 codes are there.

**Lobbyists,** by name alone: 1,116 of the 4,282 rows share a first and last name with a lobbyist on a registration. The [query for the House](../../house/post_employment/clean_tables.md#joining) works here with the other table, and finds 174 of the 2,171 staff of named Senators. A registration is no sign of a violation.

## What changed between landings

Raw lands a report when its lines change, whole. This names each line that was not in the first landing of its report or is no longer in the last; a corrected line is there twice. With one landing, as on 2027-01-01, it is empty.

```sql
with lines as (
    select
        filename, first, middle, last, office_name, begin_date, end_date,
        min(dd_sourced_at) as first_seen, max(dd_sourced_at) as last_seen
    from duckdata.raw.senate.post_employment.separations
    group by all
)
select *, last_seen < max(last_seen) over (partition by filename) as is_gone
from lines
qualify first_seen > min(first_seen) over (partition by filename) or is_gone
order by is_gone desc, first_seen desc, filename, last;
```

A report that is no longer served: compare `served` by `filename` over the `dd_sourced_at` of `duckdata.raw.senate.post_employment.reports`, which has the list of every run.

## How it is written

`just build senate post_employment` reads the three raw tables from one snapshot of the lake, makes the four tables and replaces them together, in about a second. Nothing is replaced if a check fails.

```sh
just scrape --if-changed senate post_employment
just build senate post_employment
```

## What a person does when a check refuses

| Message | Refuses | What to do |
|---|---|---|
| `is empty: just scrape ...` | Reports that have never landed | Run the command it gives |
| `people = lines` | A report with other lines than the list says it has people | The landing is not whole. Scrape again with `--from-scratch` |
| `has no month and year` | A last day not written `MM/DD/YYYY` | Read the line in raw. Its length tells a Senator from staff, so a rule is needed |
| `is no day` | A first day that the calendar has not | Read the line in raw. A rule is needed, as the day is part of the key |
| `unique_key` | One person, office and day twice in one report | Read the lines in raw |
| `two_years_are_a_senators` | Two years for somebody whose office has another name | A Senator listed under another office, or a typing error. Read the page |
| `a_year_or_two` | A restriction not of about one or two years | A typing error at the source, or a change of the law |
| `name_in_parts` | A name with no letters in its first or last part | Read the line in raw |
| `pages = reports` | A report with people but without its page, or no front page | Scrape again with `--from-scratch` |

Two warnings refuse nothing. One names `unclassified` offices: add each to the patterns in `_post_employment.py`. The other names rows whose last day is no day: Hammond's, on every build.

## Deliberately left out

Every column of `reports` and `separations` is carried. Not carried are:

- **The HTML of the pages,** `pages.content`: `web_pages` has the text it shows, and the scrape reads the links, labels, marks and footnotes from it. The markup differs on each download by a token of the site's.
- **`pages.filename`:** the end of `page_url`.
- **Spaces** around a name or office and doubled within it, and a middle name of spaces alone: `middle_name` is null both where the Senate sends a blank and where it sends no such element.
- **Earlier landings:** the [query above](#what-changed-between-landings).
- **A Senator's Bioguide id:** the join is a judgement that the reader should see.
- **Any repair** of a name, an office or a date.

## Reference figures

A later report moves them; no check holds them.

| Figure | Value |
|---|---|
| Lines of the 22 reports served, raw and clean; the sum of `people` | 5,072, 5,072 and 5,072 |
| Dates on the pages against lines | Two a line, on each of the 22 |
| `notifications`, by `person_kind` | 4,282: `officer or employee` 4,159, `member` 121, `vice president` 2 |
| `restriction_days` | 365 on 3,378, 366 on 779, 730 on 70, 731 on 52, 354 and 362 on one each, null on one |
| `termination_date` | 2007-11-20 to 2026-12-15 |
| In force on 2027-01-01 | 294, of them 15 Senators |
| `reports` | 37 links, 22 served |
| The publisher's total | None stated |
