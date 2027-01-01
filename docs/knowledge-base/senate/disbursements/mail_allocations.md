# Official mail and mass mailings

Section D, the last pages of each report: a table per quarter. All 62 quarters since April 2011 are in `duckdata.data.senate.disbursements.mail_allocations`, a row an office. The scans of the early 1990s have such tables in another form. Law: [mail rules](law_and_rules.md#mail).

| Column | Meaning |
|---|---|
| Office | A Senator's surname, or a committee or officer |
| FY allocation | Official mail money for the **whole fiscal year**, the same in both of its quarters in a report: never add quarters |
| Total pieces | Mass mailings sent in the quarter |
| Pieces per capita | Divided by the state's population |
| Total costs | "Includes cost of postage, paper and other operating expenses" |
| Cost per capita | The same of the cost |

- **Allocations come to $7,600,000 every year** from fiscal 2012 to 2026, and $7,427,786 in 2011. The table to March 31, 2019 has $7,640,358. By population and addresses of the state: $29,157 for the smallest to $280,293 in fiscal 2026.
- **The allocation is not spending.** Franked mail of Senators is paid from [their own account](law_and_rules.md#a-senators-budget). CRS put all official mail of the Senate at $1.5 million in fiscal 2015 ([RL34188](https://www.everycrsreport.com/reports/RL34188.html)). The appropriation for official mail, 0132, is $300,000 a year ([Pub. L. 119-37](https://www.govinfo.gov/content/pkg/PLAW-119publ37/html/PLAW-119publ37.htm)).
- **Only mass mail is counted,** more than 500 alike. Letters, e-mail and newsletters by e-mail are not.
- **Most offices send none:** 1 to 16 a quarter did, and none at all in six quarters. July to September peaks: the fiscal year ends, and money lapses. The 60 days before a general election are closed to all Senators.
- **Officers and committees** have rows without an allocation and per-capita figures: null, not 0.

Mass mail by quarter of the calendar year, 30.7 million pieces for $10.8 million in all:

| Quarter | Pieces | Cost, $ | Quarter | Pieces | Cost, $ | Quarter | Pieces | Cost, $ |
|---|---:|---:|---|---:|---:|---|---:|---:|
| 2011 Q2 | 188,014 | 62,533 | 2016 Q3 | 1,218,295 | 381,470 | 2021 Q4 | 114,306 | 34,406 |
| 2011 Q3 | 1,577,445 | 429,546 | 2016 Q4 | 31,106 | 27,859 | 2022 Q1 | 0 | 0 |
| 2011 Q4 | 161,993 | 56,431 | 2017 Q1 | 39,491 | 30,751 | 2022 Q2 | 452,535 | 179,105 |
| 2012 Q1 | 129,782 | 51,576 | 2017 Q2 | 403,320 | 151,847 | 2022 Q3 | 1,713,331 | 625,370 |
| 2012 Q2 | 560,277 | 179,110 | 2017 Q3 | 1,539,775 | 489,491 | 2022 Q4 | 0 | 0 |
| 2012 Q3 | 837,309 | 247,174 | 2017 Q4 | 53,106 | 29,021 | 2023 Q1 | 0 | 0 |
| 2012 Q4 | 19,184 | 15,026 | 2018 Q1 | 510,578 | 202,142 | 2023 Q2 | 238,557 | 89,420 |
| 2013 Q1 | 59,854 | 23,815 | 2018 Q2 | 293,511 | 105,621 | 2023 Q3 | 1,226,236 | 476,737 |
| 2013 Q2 | 45,778 | 20,993 | 2018 Q3 | 1,333,754 | 454,339 | 2023 Q4 | 135,884 | 54,985 |
| 2013 Q3 | 1,160,431 | 376,076 | 2018 Q4 | 14,749 | 10,066 | 2024 Q1 | 0 | 0 |
| 2013 Q4 | 266,191 | 86,046 | 2019 Q1 | 40,533 | 25,427 | 2024 Q2 | 340,925 | 135,682 |
| 2014 Q1 | 295,817 | 107,288 | 2019 Q2 | 63,219 | 30,657 | 2024 Q3 | 665,397 | 260,063 |
| 2014 Q2 | 340,036 | 117,795 | 2019 Q3 | 1,849,210 | 602,108 | 2024 Q4 | 131,441 | 57,058 |
| 2014 Q3 | 936,070 | 281,130 | 2019 Q4 | 172,391 | 63,435 | 2025 Q1 | 346,447 | 121,802 |
| 2014 Q4 | 87,560 | 34,310 | 2020 Q1 | 110,511 | 48,146 | 2025 Q2 | 110,165 | 63,050 |
| 2015 Q1 | 168,201 | 97,415 | 2020 Q2 | 1,365,649 | 401,347 | 2025 Q3 | 1,235,755 | 519,657 |
| 2015 Q2 | 44,056 | 25,563 | 2020 Q3 | 977,581 | 327,635 | 2025 Q4 | 0 | 0 |
| 2015 Q3 | 1,071,038 | 362,169 | 2020 Q4 | 319,987 | 104,602 | 2026 Q1 | 348,513 | 189,479 |
| 2015 Q4 | 179,304 | 75,381 | 2021 Q1 | 0 | 0 | 2026 Q2 | 78,281 | 27,085 |
| 2016 Q1 | 273,426 | 120,777 | 2021 Q2 | 345,496 | 115,879 | 2026 Q3 | 1,254,345 | 512,500 |
| 2016 Q2 | 218,922 | 100,019 | 2021 Q3 | 3,006,098 | 971,934 |  | |  |

A piece cost $0.33 in 2011 Q2 and $0.41 in 2026 Q3.

Who sent most in a quarter:

```sql
select office_name, pieces, cost_usd, pieces_per_capita
from duckdata.data.senate.disbursements.mail_allocations
where period_end = date '2026-09-30' and pieces > 0
order by pieces desc;
```

**Traps:** surnames are not always those of Section B ([names](offices_and_senators.md#how-an-office-is-named)); the table for the quarter to March 31, 2021 is headed 03/31/2020, which the clean table puts right. The pages of 1993 are too badly read by machine to use.
