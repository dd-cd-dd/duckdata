# Reports and coverage

What the Senate's reports hold, where they overlap, and who is missing. Measured 2027-01-01. A *separation* here is a distinct person, office and period, outer and double spaces aside.

## Reports overlap

There are two files for most years, under two addresses:

| | Running report | Archive |
|---|---|---|
| `filename` | `report2025.xml` | `2025/report2025.xml` |
| Served for | 2023 to 2026 | 2008 to 2025 |
| Rows | 1,076 | 3,996 |
| Holds | The year, then the next January's first departures, then nothing more | The year, with a few of the year before or after |
| Last changed | 2024-01-18, 2025-01-22, 2026-02-04, 2026-12-31 | All on 2026-09-02, within one second |

- **Distinct separations are 4,283 of 5,072 rows.** 789 rows are repeats.
- **Neither kind is complete alone.** The archives end with 2025. All but two of the running reports' separations before 2026 are in an archive or, with another date, in the report of 2026: Guzman (`SENATOR FETTERMAN`, 2024-01-13) and Victoria Kelley (`HSGA - GENERAL INVEST (D)`, 2025-01-01) are in no later list. Whether they were withdrawn is unverified.
- **Corrections are silent.** Lastre's period begins 01/30/2026 in `report2025.xml` and 02/02/2026 in `report2026.xml`. Of two, take the file changed last.
- **The year of a file is not the year of a period.** 54 rows of the archives begin in the year before or after: 28 people of 2007 are in the archive of 2008, and 10 of 1 January 2019 in that of 2018. Use `begin_date`.
- **All archives were stamped anew on 2026-09-02,** so their `dd_as_at_date` is no date of publication.

Distinct separations by year, from the raw tables:

```sql
with separations as (
    select *
    from duckdata.raw.senate.post_employment.separations
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
)
select
    right(begin_date, 4) as begins_in,
    count(distinct (trim(first), trim(coalesce(middle, '')), trim(last),
        regexp_replace(trim(office_name), ' +', ' ', 'g'), begin_date, end_date)) as separations
from separations
group by all
order by begins_in;
```

The clean table `notifications` has one row for each, but for Lastre's two, which it reads as one: 4,282 rows ([clean_tables.md](clean_tables.md)).

## Separations by year

| Begins in | Separations | Two years | `SENATOR` offices | 3 January | 3 or 4 March |
|---|---:|---:|---:|---:|---:|
| 2007, from 20 November | 28 | 0 | 14 | 0 | 0 |
| 2008 | 105 | 1 | 57 | 1 | 1 |
| 2009 | 219 | 14 | 104 | 42 | 24 |
| 2010 | 160 | 4 | 94 | 1 | 5 |
| 2011 | 216 | 14 | 109 | 64 | 2 |
| 2012 | 89 | 0 | 37 | 1 | 1 |
| 2013 | 231 | 16 | 115 | 53 | 2 |
| 2014 | 124 | 1 | 41 | 0 | 2 |
| 2015 | 229 | 13 | 134 | 45 | 26 |
| 2016 | 101 | 0 | 46 | 0 | 0 |
| 2017 | 276 | 9 | 128 | 32 | 20 |
| 2018 | 159 | 3 | 74 | 3 | 3 |
| 2019 | 260 | 9 | 144 | 36 | 25 |
| 2020 | 117 | 2 | 54 | 1 | 2 |
| 2021 | 343 | 10 | 204 | 35 | 26 |
| 2022 | 220 | 0 | 121 | 4 | 0 |
| 2023 | 377 | 8 | 200 | 51 | 11 |
| 2024 | 200 | 3 | 123 | 0 | 0 |
| 2025 | 542 | 12 | 306 | 96 | 46 |
| 2026, incomplete | 287 | 3 | 173 | 0 | 0 |
| Total | 4,283 | 122 | 2,278 | 465 | 196 |

- **Odd years are high,** as terms end on 3 January of odd years. Group by Congress for a trend.
- **The growth is not all departures.** The threshold has stood still [since 2009](../../house/post_employment/restrictions_and_thresholds.md#the-pay-threshold) while pay rose, so more of the staff are over it. How much that explains is unverified.

## Lag

The report of 2026 was changed on 2026-12-31, and its latest period begins on 2026-12-15: about two weeks. No period in any report begins after its file was last changed, so departures are not announced ahead.

## Dates

- **`begin_date` is the first day barred.** For staff it is the day after the last day. For Senators it depends, by [their days on record](#senators-against-the-record):
  - The term ran out on 3 January: the period begins that same day, for 88.
  - Nine appointees whose appointment ended on another day, Burris and McSally among them, and Salazar, who resigned: that same day too.
  - The other 23, who resigned or, as Goodwin, Butler and Helmy, had been appointed: the day after for 22, two days after for Vance.
- **`end_date` is the last day barred:** a year less a day after `begin_date` on 4,145 separations, two years less a day on 122.
- **Days 1 and 16 are common,** as the payroll is twice a month.
- **The clean table's `termination_date` is `begin_date`,** so for staff it is a day after the last day, where the House's is the last day itself.
- **The House writes other days** for the same facts: [how to compare](../../house/post_employment/who_is_listed.md#comparing-with-the-senate).
- **Still barred on 2027-01-01:** 295 separations.

### Odd periods

16 separations have another length:

| Separations | What | |
|---|---|---|
| 12 | Begin on 1 March, end on 28 February of a leap year | The 29th was forgotten (inference) |
| Hammond, 2008 | `03/01/2008` to `02/29/2009` | No such day. Use `try_strptime` |
| Duffield, 2008 | `02/29/2008` to `02/28/2009` | One day over a year less a day; nothing wrong |
| Berry, 2011 | `10/20/2011` to `10/15/2012` | Five days short or a typing error |
| McCandless, 2012 | `09/12/2012` to `08/31/2013` | The same |

## The length tells who

No column tells a Senator from staff. The length of the period does: all 122 two-year periods are of 120 Senators and of Vice Presidents Biden (2017) and Pence (2021), the two rows marked `*`. Everybody else has one year, and with one exception none of them is a Senator: **Trent Lott,** 2007-12-19 to 2008-12-18, who resigned before the two years applied.

```sql
with separations as (
    select *
    from duckdata.raw.senate.post_employment.separations
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
)
select distinct first, last, trim(office_name) as office, begin_date, end_date
from separations
where date_diff('day', try_strptime(begin_date, '%m/%d/%Y'), try_strptime(end_date, '%m/%d/%Y')) > 400
order by last;
```

### Senators against the record

Compared with the community-kept [congress-legislators](https://github.com/unitedstates/congress-legislators) lists, used for this check alone and not in the lake: 132 Senate services ended between November 2007 and the end of 2026.

| | Number | |
|---|---:|---|
| Listed | 121 | Every Senator who resigned, retired or lost, Lott included |
| Died in office | 7 | Kennedy, Byrd, Inouye, Lautenberg, McCain, Feinstein, Graham |
| Appointed, then elected | 4 | Tina Smith, Hyde-Smith, Padilla, Moody: a new term, not a departure |

So for Senators the list is complete. For staff there is nothing public to compare with but the payroll: [joins](names_and_offices.md#joining-other-datasets).

## Displaced staff

Two rules keep Senate staff on the payroll after their job is gone, so they appear here up to two months after it ended:

- **Who employed them is gone:** staff certified as displaced are paid for up to 60 days or until they find other work ([Senate Manual, 118th Congress](https://www.govinfo.gov/content/pkg/SMAN-118/pdf/SMAN-118.pdf), section 99). That covers a change of chairman, ranking member or leader, a Senator who lost re-election or whose seat is not filled when the next term begins, and a change of Sergeant at Arms or Secretary of the Senate.
- **A Senator who dies or resigns:** the staff close the office, for up to 60 days, or longer where the Rules Committee allows it (section 98). Feinstein died on 2023-09-29, and eight of her staff have a period from 2023-12-05.

The manual of the [110th Congress](https://www.govinfo.gov/content/pkg/SMAN-110/html/SMAN-110-pg168.htm) had the same as sections 95 and 96, but not yet for a seat that stays empty, the Sergeant at Arms or the Secretary.

In the data (the link to the rule is our inference):

- **3 and 4 March of odd years,** 60 days after 3 January, are peaks: 46 separations in 2025 against 96 on 3 January.
- **`DISPLACED COMMITTEE`** is the office of 109 separations from 2008-02-29 to 2013-05-25: 44 in 2009, 39 in 2013, 24 in 2011, 2 in 2008. It is a payroll, not a committee, and the committee they came from is not given. After May 2013 it does not occur, and such staff seem to stand under their own committee. So counts by committee before mid-2013 are too low.

## One person, several separations

- **A return starts again.** 255 first and last names recur among the separations, 238 with the same middle name. Mindy Myers has four, Eric Oman three.
- **Periods of one person can overlap,** in about 27 pairs: back in the Senate, and gone again within the year. The bar then runs to the later end.
- **The same name is not the same person.** Senator Jon Tester, and Jon C Tester of Senator Crapo's staff.
