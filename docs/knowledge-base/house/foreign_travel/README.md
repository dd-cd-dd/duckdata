# House Foreign Travel Reports (`house/foreign_travel`)

What committees, delegations and travelers of the US House of Representatives reported spending on official travel abroad, paid with public funds, as printed in the Congressional Record. How it is fetched: [sourcing](../../../sourcing/house/FTR_foreign_travel_reports.md). Counts are of the landing of 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A report: one committee and quarter, or one trip authorized by the Speaker. In it, a row per traveler and country |
| Producer | Committee chairs, trip leaders and travelers report to the [Clerk of the House](https://disclosures-clerk.house.gov/ForeignTravel); the Record prints it, under [22 U.S.C. 1754(b)](https://uscode.house.gov/us/usc/t22/s1754/) |
| Tables | Clean: start with `travel_lines`, a row per traveler and country, and `reports`, a row per report, in `duckdata.data.house.foreign_travel`; [all of them](clean_tables.md#the-tables). Raw: five in `duckdata.raw.house.foreign_travel` |
| Time span | Printed 1994-02-10 to 2026-12-21 as text; 1959 to 1993 as scans only |
| Size | 4,048 reports on 497 days of the Record, 1994 on, with 82,178 lines of travel and $169 million counted once |
| Frequency and lag | One or two days a month: 11 to 25 days of reports a year since 2007. Half of the reports are printed within 50 days of the end of the period they cover, nine in ten within 132 |
| Revised | By a new report, printed later and headed `AMENDED` |
| Not in it | The cost of military aircraft, the cost to embassies, the purpose of a trip, the Senate's travel, travel paid by private sponsors or foreign governments |

## Quirks

1. **It is not the cost of the travel.** `(\3\)` in the transportation column mostly means a military aircraft, whose cost is not given. [What is left out](what_a_report_says.md#what-is-left-out).
2. **The printed day is not the travel.** A report is filed under the day the Record printed it, usually the quarter after the trip. The period is only in its title.
3. **Two kinds of report, two periods.** A committee's covers a calendar quarter, a delegation's the days of its trip. [Who reports](what_a_report_says.md#who-reports).
4. **A report can be printed more than once:** amended, reprinted whole, or in two sections of one day. Adding up all reports counts twice, and keeping only the last loses travelers: two in five of the amended reports hold only some of them, or only new ones. `travel_lines.is_counted` [does it](clean_tables.md#one-filter-for-every-sum). [Amended reports](what_a_report_says.md#amended-reports), [repeats](quality_and_traps.md#the-same-report-twice).
5. **A note to tick a box means nothing was spent.** 828 reports say so, the first in 1998. Before, a committee without travel printed nothing. [Nil reports](what_a_report_says.md#nil-reports).
6. **The Intelligence Committee names regions, not countries,** as the law lets it. [Countries](quality_and_traps.md#countries).
7. **Amounts hold typing errors that change them a hundredfold:** `40,135,73` for 40,135.73, `7,202,000` for 7,202.00. [Amounts](quality_and_traps.md#amounts).
8. **The reports print no identifier.** Names are typed by each office. `Hon.` marks a Member, for whom the clean tables have a Bioguide ID. [Names](quality_and_traps.md#names).
9. **Dates lack a year,** and a few are impossible (`3/39`) or day first (`22/11`). [Dates](quality_and_traps.md#dates).
10. **The foreign currency columns are nearly always empty,** though they are why the reports exist. [Columns](what_a_report_says.md#the-columns).
11. **None was found between 1973-04-30 and 1977-03-22.** Congress had repealed the duty to print them. [The law](law_and_deadlines.md#how-the-law-changed).
12. **The years before 1994 are scans,** whose text layer garbles the tables. [Coverage](coverage_and_comparability.md#what-each-period-holds).

## Files in this directory

| File | Covers |
|---|---|
| [what_a_report_says.md](what_a_report_says.md) | Who reports, every column and mark of the form, nil and amended reports, what the figures leave out |
| [law_and_deadlines.md](law_and_deadlines.md) | The statute and House rules, who authorizes, deadlines and how well they are met, the money, the history since 1954 |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Reports by year, what each period holds, the forms of the time, gaps, checks against the Congressional Research Service |
| [quality_and_traps.md](quality_and_traps.md) | Repeats, amounts, dates, countries, names, and how the reports relate to other House and Senate datasets |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [foreign_travel_clean_data_dictionary.md](foreign_travel_clean_data_dictionary.md) | Every column of the clean tables |
| [foreign_travel_data_dictionary.md](foreign_travel_data_dictionary.md) | Every column of the five raw tables |

## Sample query of the clean tables

What each committee spent on travel of 2025, each dollar once. More: [clean_tables.md](clean_tables.md#querying-the-tables).

```sql
select r.body, count(distinct t.traveler_name) as travelers, round(sum(t.spent_usd)) as usd
from duckdata.data.house.foreign_travel.travel_lines as t
inner join duckdata.data.house.foreign_travel.reports as r on t.report_id = r.report_id
where t.is_counted and r.body_kind = 'committee' and year(r.period_end) = 2025
group by r.body
order by usd desc;
```

## Sample queries of the raw tables

Reports printed by year, from the Record's own texts. A report is known by its title line:

```sql
select year(dd_effective_date) as printed, count(*) as reports,
    count(*) filter (title like '%COMMITTEE%') as committees,
    count(*) filter (title like '%DELEGATION%') as delegations
from (
    select dd_effective_date, unnest(regexp_extract_all(content,
        '(?m)^[ (]*(AMENDED|ADDENDUM|CORRECTED|AMENDMENT TO)?[)]? *(REPORTS? +OF +)?EXPENDITURES? +(FOR|OF) +OFF?I[A-Z]+ +[^\n]*')) as title
    from (
        from duckdata.raw.house.foreign_travel.report_texts
        qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
    )
    where filename like 'CREC-%'
)
group by printed
order by printed desc;
```

Every line of a text that names a traveler:

```sql
select dd_effective_date as printed, filename, trim(line) as line
from (
    select dd_effective_date, filename, unnest(string_split(content, chr(10))) as line
    from (
        from duckdata.raw.house.foreign_travel.report_texts
        qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
    )
    where filename like 'CREC-%'
)
where line ilike '%Pelosi%...%'
order by printed;
```

Days of reports that the Clerk's page lacks:

```sql
with record as (
    from duckdata.raw.house.foreign_travel.record_sections
    qualify dd_sourced_at = max(dd_sourced_at) over ()
), clerk as (
    from duckdata.raw.house.foreign_travel.search_results
    qualify dd_sourced_at = max(dd_sourced_at) over ()
)
select record.dd_effective_date as printed, record.granule_id, record.url
from record
anti join clerk on clerk.dd_effective_date = record.dd_effective_date
where record.search = 'daily'
order by printed;
```

## References

| Document | What it covers |
|---|---|
| [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/) | Who may authorize travel, what a report must itemize, deadlines, printing, and every amendment since 1954 |
| [House Rule X, clause 8](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg463.htm) (119th Congress) | Limits on committee travel, the traveler's report to the chair, and its history |
| [House Rule XXIV, clause 10](https://www.govinfo.gov/content/pkg/HMAN-118/html/HMAN-118-pg1000.htm) (118th Congress) | No travel for Members who were not reelected |
| [22 U.S.C. 276c-1](https://uscode.house.gov/us/usc/t22/s276c-1/) | Yearly reports of interparliamentary groups |
| [Committees' Congressional Handbook, 2022](https://democrats-cha.house.gov/sites/evo-subsites/democrats-cha.house.gov/files/evo-media-document/2022_117th_committees_congressional_handbook_10_256.pdf), printed pages 32 to 34 | The House's own guide to foreign travel and its reports. The [2024 edition](https://democrats-cha.house.gov/sites/evo-subsites/democrats-cha.house.gov/files/evo-media-document/Committee%27s%20Congressional%20Handbook%2011.04.24.pdf) is shorter and points to a User's Guide that was not found |
| [House Ethics Manual: official travel](https://ethics.house.gov/manual/official-travel/) | CODELs and STAFFDELs, and how they differ from sponsored travel |
| [The Clerk's page](https://disclosures-clerk.house.gov/ForeignTravel) | The Clerk's one-paragraph description, and the files |
| [CRS IF10142, Disclosure of International Travel by Congress](https://www.everycrsreport.com/reports/IF10142.html) (2024) | What the reports leave out |
| [CRS R41388, International Travel by Congress](https://www.everycrsreport.com/reports/R41388.html) (2010) | Counts, sums by fiscal year and destinations, 1993 to 2010: the best outside check |
| [GAO, B-129650, 67 Comp. Gen. 119](https://www.gao.gov/products/463349) (1987) | The permanent appropriation that pays for the travel |
| [14 FAM 570](https://fam.state.gov/fam/14fam/14fam0570.html) | The State Department's rules on per diem |
| [Foreign per diem rates](https://allowances.state.gov/Web920/per_diem.asp) | The State Department's maximum for each place, by month: what a traveler's per diem can be held against. The site did not answer when tried on 2027-01-01 |
| [Budget of 2027, table 16-1](https://www.whitehouse.gov/wp-content/uploads/2026/04/ap_16-1_fy2027.pdf) | The account that pays, `001-10-0488`, in millions of dollars by year: [compared](clean_tables.md#how-well-it-reconciles) |
