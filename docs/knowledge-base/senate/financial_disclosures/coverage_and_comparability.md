# Coverage and comparability

Whose reports the lake holds for each year, which are gone, and how to count without doubling. Counts are of the list read on 2026-12-31, 5,745 reports, unless they say otherwise; "inference" marks a reading of ours. What a report states is in [what_a_report_contains.md](what_a_report_contains.md).

## Senators who have left

A Senator's reports are public for [six years after leaving](https://www.law.cornell.edu/uscode/text/5/13107). The list is what was still public when it was read, so **the further back, the more Senators are missing, with everything they filed**.

Senators in office on 15 May of each year, and how many of them have a first annual or other report of type 7 filed that year:

| Filed in | Of 100 Senators | Filed in | Of 100 Senators |
|---|---:|---|---:|
| 2012 | 56 | 2017 | 88 |
| 2013 | 67 | 2018 | 91 |
| 2014 | 70 | 2019 to 2026 | 100 each |
| 2015 | 82 | | |
| 2016 | 82 | | |

Matched by surname and state with [congress-legislators](https://github.com/unitedstates/congress-legislators).

- **Compare years only from 2019 on.** Before it, a rise in reports, trades or wealth is partly the return of Senators who have not yet expired.
- **The missing are not a random part.** They are those who left by January 2019: retired, beaten or dead. Everyone who left later is listed. None of 16 such Senators looked up, among them Boxer, Corker, Flake, Hatch, McCain, McCaskill and Reid, has one report.
- **Two are listed with nothing behind it.** Not one report of Isakson, who left in December 2019, or McSally, who left in December 2020, opens. So the content covers 98 of the 100 in 2019 and 99 in 2020.
- **The edge moves every January of an odd year.** Those who left in January 2021 reach six years in January 2027. The list holds 364 reports of nine of them: Alexander, Enzi, Gardner, Harris, Jones, Loeffler, Perdue, Roberts and Udall. 2019 and 2020 will then have gaps too, unless the lake has them.
- **What was landed stays in the lake.** A report that leaves eFD stays in raw under the landings that saw it, though not among the current rows of `reports`. The clean `duckdata.data.senate.financial_disclosures.reports` keeps it, with `is_listed` false.

Reports have been sought elsewhere by others: [senate-stock-watcher-data](https://github.com/timothycarambat/senate-stock-watcher-data) kept trades of online PTRs up to 2021, including Senators gone from eFD. It is a third party's reading, not used here.

### Reports that should have gone

Expiry is not exact, in either direction.

| Case | Reports |
|---|---|
| Listed, but the address leads back to the search | 190: 173 of the 521 under *candidate*, 10 of them by Sessions, and 17 of the 1,300 under *former Senator*: all 7 of Isakson and all 6 of McSally, 2 of Butler, 1 each of Inhofe and Loeffler. None under *Senator* |
| Still listed and open though the Senator left in January 2018 | Franken: 4 paper reports of 2012 and 2013. His later ones are gone |
| Still listed though the Senator left in April 2018 | Cochran: 33 paper reports of 2012 and 2013, the later ones gone too |
| Kept by a later candidacy | Sessions left in February 2017 and is listed as a candidate, for his run of 2020 |

Why the paper reports of 2012 and 2013 outlive the rule is not known. The reports that do not open are in `duckdata.raw.senate.financial_disclosures.reports_not_opened`; they count in the list and have no content.

## Candidates

Losing candidates' reports go [one year after the candidacy](https://www.law.cornell.edu/uscode/text/5/13107). So the list is a picture of the last two elections, not a series: 2, 2 and 5 names filed in 2014 to 2016, 39 in 2023, 75 in 2024, 67 in 2025 and 105 in 2026. **And the content is of the last one only**: the reports of the losers of 2024 are still listed but no longer open.

| Filed in | Listed under *candidate* | Open | Do not open |
|---|---:|---:|---:|
| 2014 to 2021 | 26 | 12 | 14 |
| 2022 | 16 | 5 | 11 |
| 2023 | 58 | 9 | 49 |
| 2024 | 125 | 26 | 99 |
| 2025 | 110 | 110 | 0 |
| 2026 | 186 | 186 | 0 |


- A few old ones remain: 11 names whose last report is from before 2023 (Sessions aside).
- **Candidates who won are not under "candidate".** Their candidate reports move with them: of 651 reports with a title beginning `Candidate Report`, 506 are under *candidate*, 119 under *Senator* and 26 under *former Senator*.
- Not every candidate files. A filing with the Federal Election Commission does not count as one here (p. 4 of the [instructions](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf)), and reports that are owed and missing are not listed.

## Filer type is today's

Filer type is a fact about the person on the day the list was read, put on all their reports:

| Type | Reports | Who |
|---|---:|---|
| `1` Senator | 3,924 | Mostly Senators in office |
| `5` Former Senator | 1,300 | Nearly all left since December 2019; with what they filed as candidates and as Senators |
| `4` Candidate | 521 | Candidates since about 2023, a few older, and Sessions |

- **Do not use it for the office held when filing.** Use the title and the date.
- **It is not reliable for who is in office now.** Many paper reports of former Senators stand under `Senator`, those of Carper, Toomey, Burr and Cochran among them. The list of [Senators in office](https://www.senate.gov/general/contact_information/senators_cfm.xml) says who is.

## Reports by year

| Filed in | All | Senator | Candidate | Former | Annual type, online | PTR, online | Extension, online | Paper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2012 | 172 | 167 | 0 | 5 | 0 | 0 | 0 | 172 |
| 2013 | 306 | 303 | 0 | 3 | 0 | 0 | 0 | 306 |
| 2014 | 266 | 186 | 3 | 77 | 77 | 91 | 10 | 88 |
| 2015 | 355 | 216 | 3 | 136 | 113 | 161 | 28 | 53 |
| 2016 | 372 | 237 | 9 | 126 | 123 | 166 | 30 | 53 |
| 2017 | 388 | 251 | 1 | 136 | 118 | 182 | 37 | 51 |
| 2018 | 438 | 273 | 0 | 165 | 140 | 185 | 42 | 71 |
| 2019 | 434 | 264 | 2 | 168 | 133 | 178 | 52 | 71 |
| 2020 | 446 | 293 | 0 | 153 | 143 | 146 | 105 | 52 |
| 2021 | 383 | 274 | 8 | 101 | 156 | 123 | 59 | 45 |
| 2022 | 317 | 240 | 16 | 61 | 137 | 100 | 48 | 32 |
| 2023 | 395 | 278 | 58 | 59 | 204 | 100 | 58 | 33 |
| 2024 | 460 | 278 | 125 | 57 | 249 | 115 | 66 | 30 |
| 2025 | 480 | 325 | 110 | 45 | 193 | 146 | 105 | 36 |
| 2026 | 533 | 339 | 186 | 8 | 249 | 150 | 112 | 22 |

The list begins on 2012-01-13 because the STOCK Act orders the posting of forms [filed in 2012 and after](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm). Earlier reports were public on paper and are [destroyed after six years](https://www.law.cornell.edu/uscode/text/5/13107).

## Paper and online

Online filing began in January 2014; the first online report is of 2014-01-29. All 478 reports of 2012 and 2013 are scans, and 637 since. A table of assets or trades made from the web pages therefore

- starts in 2014, though reports start in 2012;
- leaves out a few Senators for good: 4 to 12 a year still filed a first annual report on paper from 2014 on, and some file nearly all [PTRs on paper](periodic_transactions.md#who-files-on-paper);
- shows a person who changes from paper to online as if they had begun to trade.

Say which reports a figure is based on. Members now need approval to file on paper (p. 5 of the [instructions](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf)), so the share falls: 22 of 533 in 2026.

`filing_date`, in raw `date_filed`, is the day of filing online and the day the Secretary received it on paper.

## Count one version of a report

An amendment is a report beside the one it corrects, and online it repeats the whole. In the clean `duckdata.data.senate.financial_disclosures.reports`, `is_superseded` marks reports with a later version ([how it is decided](clean_tables.md)). On raw, keep the highest number of each:

```sql
with listed as (
    select * from duckdata.raw.senate.financial_disclosures.reports
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.financial_disclosures.reports)
      and (path like '%/annual/%' or path like '%/ptr/%')
)
select
    last_name, first_name, title, date_filed, report_id,
    trim(regexp_replace(title, '\s*\(Amendment \d+\)$', '')) as report,
    coalesce(try_cast(regexp_extract(title, '\(Amendment (\d+)\)$', 1) as integer), 0) as version
from listed
qualify version = max(version) over (partition by last_name, first_name, report)
order by last_name, date_filed;
```

What it gets wrong:

- **Two PTRs filed on one day share a title.** 51 name-and-date pairs have two or three first versions; the query keeps them all but may drop one of them if the other is amended. Compare trades.
- **Candidate reports carry no year**: `Candidate Report` of 2024 and of 2026 look alike. For those add the filing year, and expect an amendment to be filed in a later year than its report.
- **Paper amendments have no number** and may hold a few pages only. The query leaves paper out.
- **Names vary** between paper and online and sometimes within online: [names](names_and_joins.md#one-person-several-names).
- **An amendment can be wrong too**, or be made for a detail years later. To see what was known on a day, take versions filed up to that day.

## Years that do not compare

| Change | Effect |
|---|---|
| Online since 2014 | No values, trades or assets as text before |
| `Asset Type` of PTR lines empty until 2015 | [Types start in 2016](periodic_transactions.md#how-the-page-shows-a-trade) |
| Mortgages of Senators reportable since 2012 | [Part 7](what_a_report_contains.md#part-7-liabilities) |
| Gift and travel threshold moves every three years | $350 in 2011, $525 in 2026: [by year](history_of_the_rules.md#gift-and-travel-thresholds) |
| Bands are not adjusted for prices | The same share count climbs bands with the market |
| Extended deadlines | An August report covers the same year as a May one |
| More extensions in some years | 105 notices online in 2020, 89 of them in April, against 52 in 2019; the pandemic is the likely cause (inference) |
