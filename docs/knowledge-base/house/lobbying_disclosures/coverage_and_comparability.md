# Coverage and comparability

What the House's ZIPs hold of the filings that exist, where they stop, and what differs between years. Counts are of the crawl of 2026-12-31, by the year a filing is **for**, not when it was sent.

## Filings by year

| For year | LD-1 | LD-2 | LD-203 |
|---|---:|---:|---:|
| 2002 | 5 | 0 |  |
| 2003 | 7 | 1 |  |
| 2004 | 2 | 5 |  |
| 2005 | 9 | 9 |  |
| 2006 | 7 | 11 |  |
| 2007 | 14 | 12 |  |
| 2008 | 24 | 46 | 39,507 |
| 2009 | 42 | 200 | 38,568 |
| 2010 | 62 | 735 | 37,841 |
| 2011 | 202 | 2,803 | 36,813 |
| 2012 | 896 | 23,778 | 35,528 |
| 2013 | 3,825 | 72,210 | 35,350 |
| 2014 | 3,437 | 72,023 | 33,669 |
| 2015 | 3,836 | 71,088 | 33,285 |
| 2016 | 3,135 | 70,055 | 33,127 |
| 2017 | 4,812 | 73,425 | 34,346 |
| 2018 | 3,957 | 75,129 | 34,090 |
| 2019 | 4,324 | 76,498 | 34,397 |
| 2020 | 4,963 | 79,648 | 34,018 |
| 2021 | 6,154 | 85,309 | 34,833 |
| 2022 | 4,565 | 88,988 | 36,333 |
| 2023 | 4,940 | 90,870 | 37,063 |
| 2024 | 4,570 | 92,833 | 37,254 |
| 2025 | 7,881 | 76,178 | 38,737 |
| 2026 | 5,812 | 79,019 | 19,895 |

LD-1 and LD-2 before the last quarter of 2012 are strays: 9,347 reports for 2002 to the third quarter of 2012, against 18,253 for the fourth alone. **Start LD-2 series with the fourth quarter of 2012 and registrations with 2013.** LD-203 reports are full from the first half of 2008, when the form began.

- **Why:** the House does not say. Until 2015-01-20 there were two ways to file, online and by a downloaded form. A report by the form has a `signed_date` without the time of day (inference). Of these there are 2,896 for periods before the fourth quarter of 2012, and 16,167 for that quarter alone. So the ZIPs seem to have all that was sent since January 2013, and of what came before nearly only the filings made online, which began slowly.
- **The oldest are late ones.** Half or more of the reports for each year up to 2010 were signed in July 2012 or later.
- **Before that:** [LDA.gov](../../../sourcing/senate/LDA_lobbying_disclosure.md) has the Senate's copy from 1999: 94,010 LD-1 and LD-2 filings for 2008 alone.

LD-2 reports by quarter around the start:

| For year | Q1 | Q2 | Q3 | Q4 |
|---|---:|---:|---:|---:|
| 2008 | 10 | 9 | 13 | 14 |
| 2009 | 34 | 62 | 53 | 51 |
| 2010 | 87 | 126 | 160 | 362 |
| 2011 | 375 | 629 | 749 | 1,050 |
| 2012 | 1,467 | 1,584 | 2,474 | 18,253 |
| 2013 | 18,284 | 18,100 | 17,838 | 17,988 |

## The second quarter of 2025 is missing

`LD/2025_2ndQuarter_XML.zip` is in no list and its address answers 500 like any file that is not there. The list had 113 ZIPs on 2026-12-20 and 112 on 2026-12-31, so it was probably there and was taken down (inference). Every other quarter from 2008 is on offer.

- **A total for 2025 lacks a quarter,** about 25,000 reports. Compare quarters, not years.
- **LDA.gov should have the quarter.** On 2026-12-20 it [counted](../../../sourcing/senate/LDA_lobbying_disclosure.md#access) 109,253 registrations and reports for 2025, about 25,000 more than are here.

## The unit of time changed

- **LD-2 was half-yearly to 2007** (`MM`, `YY`) and is quarterly since. Rounding changed on the same day: [the rules by year](law_and_forms.md#how-the-rules-and-forms-changed). With so few reports of before 2008 here, it matters only beside the Senate's copy.
- **LD-203 is half-yearly still,** so an LD-203 of `MM` covers `Q1` and `Q2`.
- **A registrant's thresholds rose** in 2009, 2013, 2017, 2021 and 2025. Small clients leave the register then without having stopped lobbying: [from what amount](law_and_forms.md#from-what-amount).
- **The conviction question** is in filings since 2019. In older ones `conviction_disclosure_indicator` is null, which is "not asked".

## When filings arrive

The deadline is the 20th day after the quarter. Of the 1,103,273 reports for quarters since 2013, 74% were signed by that day, 87% within two days more, 94% within a month of it and 99.1% within a year. 1.2% were signed before the quarter was over.

- **LD-203 reports come later.** The deadline is the 30th day after the half-year, or the Monday after a weekend. 77% were signed by then, 86% within 30 days more, 98% within a year. By year, 75% to 79% of those for 2009 to 2025 were in time. Without amendments it is 79%, 88% and 98%.
- **The current period is never complete.** On 2026-12-31 the fourth quarter of 2026 held 237 reports, nearly half of them terminations, against 26,110 for the third.
- **Late filings come for years.** 64 of the 137 ZIPs for years before 2025 hold a file written in 2026.
- **A report can come before its quarter ends:** 13,806 did, 5,397 of them terminations, which need not wait. 221 are signed before their quarter even began, so some filers give the wrong period.

To see a period as it stood on a day, keep the filings with `dd_effective_date` up to it. That leaves out what was sent later. It does not bring back what the House removed or overwrote.

## One line per filing, not per fact

- **Amendments stand beside** what they amend: [which to count](amounts.md#amendments-replace).
- **"No activity" is a filing too.** 14% of reports tick `no_lobbying`. They prove that the registration is alive, nothing more.
- **Registrations are flows.** A year's `registrations` are the new clients and amendments of that year. For who was registered at a time, use the reports for that quarter: every live registration owes one.
- **A registration of before 2013 is mostly not here,** so many reports have no LD-1: 78% of the client relationships with a report have a registration under the same `house_id`.

## Two generations of files

What the forms ask changed little, but the files of the online form and of later rebuilds of the system differ from the older ones:

| Until about | What is different in the older files |
|---|---|
| The end of 2007 | No `client_govt_entity`, `imported` or `updates_affiliated_url`; agencies in [three parts](reading_the_fields.md#federal_agencies) |
| January 2015 | `signed_date` can be a day alone: 118,987 reports and 5,782 registrations. `self_select` is blank on 23,821 reports: they are firms', with income and never expenses |
| The end of 2018 | LD-203: `amendment` is `true` or `false`, later `True` or `False`; a blank item stands first in `contributions` and `pacs`; amounts often have commas |
| Spring 2019 | No conviction question |

## Test filings

The House's own trials of 2012 and 2019 are among the real filings: 9 reports and 8 registrations by `LC System Test`, `LCS Load Test` and a registrant numbered `40511`. To leave them out, use these three and not the number of the registrant alone: three of the trials' registrant numbers, and the document numbers of most, were later given to real filers.

## Files that could not be read

20 of 1,863,028 files are not valid XML and are missing from the form tables: 1 for 2014, 1 for 2015, 3 for 2018, 3 for 2019, 1 for 2020, 2 for 2021, 1 for 2022, 5 for 2023, 3 for 2025. They are in `unreadable`, and [can be recovered](reading_the_fields.md#files-that-are-not-valid-xml).

## What lobbying is not here

- **Below the bar:** advisers under 20% of their time, clients under the threshold, unpaid work.
- **By others:** public bodies' own staff, foreign governments' and parties' agents ([FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md)), churches.
- **Elsewhere:** state and local lobbying, but for the expenses of those who use [method B or C](codes.md#expense-methods).
- **By other means:** advertising and grass-roots campaigns, except in expenses under methods B and C.
- **Who met whom.** A report names chambers and agencies, never an official, office or date of contact.
