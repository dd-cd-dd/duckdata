# Coverage and comparability

Which filings there are, what old ones lack, and what differs between years.

## Filings by year

By the year a filing is **for**, as the API counted them on 2026-12-31:

| For year | LD-1 and LD-2 | With an amount | LD-203 |
|---|---:|---:|---:|
| 1999 | 31,498 | 16,110 | |
| 2000 | 31,555 | 21,945 | |
| 2001 | 35,898 | 28,861 | |
| 2002 | 38,352 | 31,918 | |
| 2003 | 43,292 | 35,563 | |
| 2004 | 44,704 | 37,281 | |
| 2005 | 49,353 | 39,895 | |
| 2006 | 49,068 | 36,593 | |
| 2007 | 52,390 | 32,669 | |
| 2008 | 94,010 | 62,042 | 39,442 |
| 2009 | 95,600 | 62,844 | 38,547 |
| 2010 | 90,786 | 61,668 | 37,703 |
| 2011 | 84,349 | 57,478 | 36,794 |
| 2012 | 77,892 | 53,670 | 35,509 |
| 2013 | 75,822 | 52,319 | 35,292 |
| 2014 | 74,386 | 51,624 | 33,654 |
| 2015 | 73,908 | 52,055 | 33,280 |
| 2016 | 72,193 | 51,513 | 33,129 |
| 2017 | 77,225 | 54,858 | 35,256 |
| 2018 | 78,418 | 56,271 | 34,795 |
| 2019 | 80,047 | 57,335 | 35,381 |
| 2020 | 84,097 | 60,112 | 35,165 |
| 2021 | 90,778 | 65,616 | 36,168 |
| 2022 | 93,517 | 69,669 | 38,495 |
| 2023 | 95,314 | 71,236 | 38,913 |
| 2024 | 96,970 | 73,497 | 38,903 |
| 2025 | 109,259 | 82,281 | 40,675 |
| 2026 | 85,103 | 64,247 | 20,693 |

In all 2,005,784 filings, 1,441,170 of them with an amount, and 677,794 contribution reports. 2026 lacks its fourth quarter and its second half-year, which were not yet due.

- **The jump in 2008** is the change from half-yearly to quarterly reports, not more lobbying. Each client then has four reports a year in place of two.
- **Counts fell** from 95,600 for 2009 to 72,193 for 2016 and have grown since. The data do not say why. [Higher thresholds](law_and_forms.md#from-what-amount) in 2009, 2013, 2017, 2021 and 2025 let small clients leave the register without having stopped, but came in years of growth too.
- **Registrations are flows:** 123,126 new clients and 19,826 amendments over all years. For who was registered at a time, use the reports for that quarter, which every live registration owes.

**What is complete in the lake** is in `listings`: a part with a row of kind `total` was read whole ([query](../../../sourcing/senate/LDA_lobbying_disclosure.md#raw-tables)).

## Before 1999

The law began in 1996. In 2008 the Senate had [filings from 1996 in its office and from 1998 online](https://www.everycrsreport.com/reports/RS20725.html). The API refuses `filing_year=1998`, and the Senate's [former bulk files](https://www.senate.gov/legislative/Public_Disclosure/database_download.htm) also began with 1999. So 1996 to 1998 are in neither copy: the [House's](../../house/lobbying_disclosures/coverage_and_comparability.md#filings-by-year) starts in earnest in 2012.

## Old filings are thin

The filings of before 2008 came mostly on paper, and their records hold what was typed in from it. Filled, of the filings for 1999 and for 2016, read on 2027-01-01:

| What | 1999: 31,498 filings | 2016: 72,193 filings |
|---|---:|---:|
| Document | PDF of page images, all | HTML, all |
| `dt_posted` | A day, at midnight Eastern | A time |
| `posted_by_name`, registrant's address | none | all |
| `termination_date`, of terminations and their amendments | none | all |
| An amount, of reports with activity | 70% | 85% |
| `expenses_method`, beside expenses | none | all |
| `client.general_description` | 4% | 68% |
| **`description`, the specific issues** | **4 of 51,930** | all |
| `foreign_entity_issues` | none | `''` where there is none |
| Covered positions | `N/A` on 96% | null on 80% |
| Foreign entities | Name, country, contribution | Also address, city and share owned |

- **What was lobbied on is not in the record for 1999,** beyond the issue area. It is in the document.
- **The years between differ among themselves.** In one page of 25 filings read per year, the specific issues were on all posted in January 2005, on half of those of October 2007 and on none of February 2003. Since mid-2008 records are full.
- **PDF or HTML** is told by `filing_document_content_type` alone. Both occur for 2008, and a filing for 1999 posted in 2009 is a PDF.

## When filings arrive

For 1999 two months hold three quarters of the filings: August 1999 and February 2000, when the two half-yearly reports were due.

Without amendments, by the day due:

| For 2016 | In time | Within 30 days after | Within a year |
|---|---:|---:|---:|
| LD-2 | 88.0% | 95.0% | 99.7% |
| LD-203 | 78.6% | 86.9% | 98.6% |

- **Late filings and amendments come for years.** Of the filings for 2016, 53,119 were posted that year and 18,314 the next; then 516, 79, 84, 55, 12, 4, 3, 1, and six in 2026.
- **The current quarter is never complete.** Before its due day it holds early terminations and little else.
- **Registrations** are due in 45 days. Against the client's effective date, 1,817 of 2,638 for 2016 were; 135 were sent before that date, as the date is the client's present one.
- **One wrong date:** a filing for 1999 is posted on 1905-06-24.

To see a period as it stood on a day, keep the filings with `dd_effective_date` up to it. That does not bring back what the Senate has changed since.

## Breaks in series

| From | What changes |
|---|---|
| 2008 | Half-years turn to quarters; rounding from $20,000 to $10,000; thresholds halved; past posts of 20 years in place of two |
| 2009-09 | `TAR` is split from `TRD` |
| 2019 | Convictions |
| 2021-02-14 | Agencies per issue for filings posted since, [per filing before](reading_the_fields.md#agencies-are-of-the-filing) |

`HOM` and `INT` do not occur for 1999, so older homeland security and intelligence issues are under other codes. When the two were added is unverified.

## Against the House's copy

The Clerk's files for 2016 and the API's were compared, filing by filing ([how](identifiers_and_matching.md#matching-the-houses-copy)):

| For 2016 | Senate | House | In both | Senate only | House only |
|---|---:|---:|---:|---:|---:|
| LD-1, LD-2 | 72,193 | 73,190 | 71,971 | 222 | 1,219 |
| LD-203 | 33,129 | 33,127 | 33,103 | 26 | not counted |

- **They agree:** of the 71,971, every one has the same income and expenses in both.
- **1.7% of the House's filings are not at LDA.gov.** 950 of the 1,219 carry a Senate client number that the API does not know for that registrant and year. The number was probably typed wrong, and the filing lost on the Senate's side (inference). For 146 the House holds a twin that is at LDA.gov too, so nothing is missing there.
- **Which to use:** the Senate's for 1999 to 2012, for the second quarter of 2025, and for numbers of lobbyists. The House's for agencies by issue, for [who and what was removed](law_and_forms.md#what-the-api-leaves-out), and for the registrant and client as they were named on the day.
- **Other years** were not compared whole. Of 1999 the House has nothing.

### One query for both

The clean tables name and code alike what both copies have, so a filing is joined by its registrant, type, year, client number and day. Neither chamber gives the other's key, so `filing_id` and `filing_uuid` stay apart.

```sql
with pairs as (
    select
        h.filing_date = s.filing_date as same_day,
        h.is_latest = s.is_latest as same_is_latest,
        h.income_usd is not distinct from s.income_usd
        and h.expenses_usd is not distinct from s.expenses_usd as same_amount,
        abs(epoch(s.posted_at - h.signed_at)) as seconds_apart
    from duckdata.data.house.lobbying_disclosures.reports as h
    join duckdata.data.senate.lobbying_disclosures.filings as s
        on h.registrant_id = s.registrant_id
        and h.filing_type_code = s.filing_type_code
        and h.report_year = s.report_year
        and h.client_senate_id = s.client_senate_id::varchar
        and abs(h.filing_date - s.filing_date) <= 1
    where h.report_year = 2016
    qualify
        row_number() over (partition by h.filing_id order by seconds_apart) = 1
        and row_number() over (partition by s.filing_uuid order by seconds_apart) = 1
)
select
    count(*) as joined,
    count(*) filter (same_day) as same_day,
    count(*) filter (same_is_latest) as same_is_latest,
    count(*) filter (same_amount) as same_amount
from pairs;
```

| For 2016, by this rule | Joined | Of the Senate's | Of the House's | Same day | Same `is_latest` | Same amounts |
|---|---:|---:|---:|---:|---:|---:|
| LD-2 | 68,733 | 99.4% | 98.1% | 99.95% | 99.84% | all but 4 |
| LD-1, where a client number that is not typed counts as the same | 3,037 | 99.3% | 96.9% | all but 1 | 92.8% | none stated |
| LD-203, by registrant, lobbyist's last name and type | 32,694 | 98.7% | 98.7% | all but 4 | 99.9% | |

- **The bodies contacted agree** on 57,296 of the 57,297 joined reports that name any, by `entity_code`.
- **`is_latest` differs** where the chambers number a client apart: the House asks for its `house_id`, the Senate for `registrant_id` and `client_id`. On LD-1 it differs more because this was measured with the Senate's filings for 1999 and 2016 alone: a registration amended in 2017 was still the latest there.
- **Kept apart, as they are not the same thing:** the two filing keys; the order of versions, by document number there and by `posted_at` here; countries, by Olympic codes there and by LDA.gov's here; a lobbyist's `lobbyist_id` here, which the House has none of; and `signed_at` there, `posted_at` here, half a minute apart until 2022.

## What lobbying is not here

- **Below the bar:** advisers under 20% of their time, clients under the threshold, unpaid work.
- **By others:** public bodies' own staff, and agents of foreign governments and parties ([FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md)).
- **Elsewhere:** state lobbying, but for expenses by [method B or C](codes.md#expense-methods).
- **Who met whom.** A report names chambers and agencies, never an official or a date of contact.
