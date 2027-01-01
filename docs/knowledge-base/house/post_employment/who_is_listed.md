# Who is listed

Coverage of the House list, measured 2027-01-01 on the list last changed 2026-12-31. Who must be told is [law](restrictions_and_thresholds.md#who-may-not-contact-whom).

## Rows by year

| Left in | Rows | Members | 2 January | 3 January |
|---|---:|---:|---:|---:|
| 2007, from 26 November | 5 | 1 | 0 | 0 |
| 2008 | 103 | 3 | 2 | 0 |
| 2009 | 237 | 52 | 63 | 53 |
| 2010 | 120 | 5 | 4 | 1 |
| 2011 | 405 | 97 | 191 | 97 |
| 2012 | 91 | 7 | 1 | 0 |
| 2013 | 304 | 75 | 176 | 2 |
| 2014 | 112 | 4 | 3 | 1 |
| 2015 | 258 | 56 | 137 | 0 |
| 2016 | 127 | 4 | 1 | 0 |
| 2017 | 278 | 59 | 49 | 51 |
| 2018 | 143 | 8 | 1 | 0 |
| 2019 | 454 | 91 | 211 | 90 |
| 2020 | 121 | 5 | 2 | 0 |
| 2021 | 426 | 59 | 97 | 58 |
| 2022 | 239 | 9 | 0 | 0 |
| 2023 | 678 | 75 | 347 | 73 |
| 2024 | 276 | 7 | 8 | 0 |
| 2025 | 653 | 58 | 179 | 60 |
| 2026, incomplete | 261 | 6 | 8 | 2 |
| Total | 5,291 | 681 | 1,480 | 488 |

- **Members** are rows matched by name to people who left a House seat ([method](#members-against-the-record)), two of them entered twice.
- **The sawtooth is the calendar.** Terms end on 3 January of odd years. Staff of departing Members, and of committees that change hands, leave the day before. The largest month is January 2023, with 448 rows.
- **Group by Congress for a trend:** a departure on 2 or 3 January 2023 belongs to the 117th Congress.

## Lag

- **Staff: about two months.** In the list of 31 December 2026 the last staff member left on 25 October. Of those who left later it has only two Members, Hern (27 November) and Gomez (3 December). It is one observation: each later landing adds another.
- **Late entries exist.** One person who left two offices on 2022-08-31 stands among rows of July 2023 (rows 3979 and 3980).
- **So recent counts are floors.** Leave out the last three months, or compare landings.

## Members against the record

Compared by name with the community-kept [congress-legislators](https://github.com/unitedstates/congress-legislators) lists, used for this check alone and not in the lake: 745 times somebody left a House seat between November 2007 and the end of 2026. The list has 679 of them and lacks 66.

| Not on the list | Number | |
|---|---:|---|
| Died in office | 26 | None of the dead is listed: nobody is left to notify |
| Went straight to the Senate | 29 | Another 17 who did are listed, among them Blunt, Duckworth, Young, Blackburn, Mullin and Hern. Why they and not the rest is unverified |
| Others | 11 | Wynn (2008), Hooley, Solis, Tauscher and McHugh (2009), Quayle (2013), Griffin and Schneider (2015), Hardy (2017), Brindisi (2021); Boebert, who resigned on 2026-12-21, is too recent |

- **Absence proves nothing.** The bar follows from the law, not from the list.
- **Presence does not mean having left Congress.** The 17 became Senators within days.

## One person, several rows

`employee_name`, `office_name` and `termination_date` together are unique. None alone is.

- **Shared staff have a row per office.** Joe E. Leonard has 17, from 2008-05-31 to 2009-04-03. 24 names as typed stand on more than one row, 66 rows in all; people typed in two ways come on top.
- **Who changed offices in the last year** has a year for each: gone from a Member's office on 30 June and from a committee on 30 December, barred from the one until July and the other until December ([memo](https://ethics.house.gov/wp-content/uploads/2026/12/FINAL-Post-Employment-for-Staff-2026.pdf), Example 11). So one person's rows can have different dates.
- **Two Members are entered twice,** Gary Miller and George Miller on 01/02/2015, once with `THE HONORABLE` and once without.
- **Some staff of 2015 are entered twice** under two offices, with and without a middle initial: Aiken, Bobbitt, Delgado, Poppleton, Slayton, Sullivan, Grantz, Russell, Roe. Whether those are two jobs or a correction is unverified.
- **Who comes back is listed again.** Ann Kirkpatrick left in 2011, 2017 and 2023.
- **To count departures,** count distinct people and days, and match names without middle initials, capitals and spaces. The clean table has keys for that: [clean_tables.md](clean_tables.md).

## Rows to leave out

- **Row 1979** is a test: `test,test`, `TEST`, 01/20/2017.
- **Row 1461,** Hinton of Agriculture, 01/02/2018, stands among rows of February 2015. Probably 2015 was meant (inference).

## Dates

- **`termination_date` is the last day on the payroll,** or the end of the term. It is not the last day at work: accrued leave comes first ([rule](restrictions_and_thresholds.md#when-the-year-starts)).
- **A term's end is written 01/02 in 2013 and 2015** for 72 and 53 Members, and 01/03 in the other years. Staff mostly have 01/02 throughout. Do not read a day's difference between years as a fact.
- **`lobbying_eligibility_date` is the same day a year on,** on all 5,291 rows: 365 days on 4,648, 366 where a 29 February lies between. It adds nothing to the first date.
- **Any day of the week occurs,** Sundays 877 times: the dates are the payroll's.
- **Still barred on 2027-01-01:** 257 rows, whose eligibility date is later.
- **When the notice was sent is not stated,** nor when a row was added. The rows look to be in order of entry (unverified), so `row_no` and successive landings are the nearest thing to a date of publication.

## Comparing with the Senate

The [Senate's reports](../../senate/post_employment/README.md) give the first and last day of the bar; the House gives the last day in the job and the first day free (inference from both chambers' data and rules).

| | House | Senate |
|---|---|---|
| Last day in the job | `termination_date` | `begin_date` less one day; for a Senator whose term ended, and for most appointees, the day itself ([counts](../../senate/post_employment/reports_and_coverage.md#dates)) |
| First day barred | `termination_date` plus one day | `begin_date` |
| Last day barred | `lobbying_eligibility_date` less one day | `end_date` |
| First day free | `lobbying_eligibility_date` | `end_date` plus one day |
| Term of a Member | One year | Two years |
| Staff barred from | Their own office, mostly | The whole Senate |
| Threshold | $130,500; [level IV](restrictions_and_thresholds.md#level-iv), $197,200 in 2026, in the support offices | $130,500 |

The two clean tables have the same columns, but `termination_date` is the last day in the House and, for staff, the day after it in the Senate: `begin_date` ([why](../../senate/post_employment/clean_tables.md#dates)). Compare the chambers by `restriction_start_date`, the first day barred in both, or `eligibility_date`, the first day free in both. Years by `termination_date` do not match: 74 Senate staff have 1 January, whom the House would have on 31 December.

The same row therefore means a much narrower bar in the House. Add the two lists to count departures of senior staff, not to measure restriction.
