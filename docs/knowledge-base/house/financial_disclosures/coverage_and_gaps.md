# Coverage and gaps

What the lists hold, where they disagree and what is wrong in them. Measured on the landing of 2026-12-31, 22:23 UTC. A PDF is told apart by its folder, year and `doc_id`; the lists name 43,314.

## What `year` means

The index's `year` is its file and the folder of the PDF. It is not one thing:

| Years | `year` of an annual report | Example |
|---|---|---|
| 2008 to 2012 | The year it was filed | A report on 2010, filed May 2011: 2011 |
| 2013 | Both: filed in 2013 for 2012, and filed in 2014 for 2013 | 1,221 rows `O`, against 355 to 440 a year since |
| 2014 on | The year it covers | A report on 2024, filed in August 2025: 2024 |

Rows by `year` and by whether they were filed in that year or the next:

| `year` | `O` same | `O` next | `A` same | `A` next | `C` same | `C` next | `X` same | `X` next | `P` same | `P` later |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2012 | 657 | 5 | 129 | 62 | | | 119 | 3 | | |
| 2013 | 724 | 488 | 109 | 242 | 0 | 14 | 190 | 128 | 0 | 8 |
| 2014 | 6 | 389 | 53 | 195 | 761 | 11 | 74 | 128 | 667 | 41 |
| 2024 | 1 | 371 | 36 | 31 | 617 | 34 | 183 | 271 | 442 | 9 |

- **Candidates' reports (`C`) carry the year filed,** more or less: of a race in 2026, those filed in 2025 are under 2025.
- **PTRs carry the year filed,** except for 213 rows, 204 of them filed the year after.
- **Extensions follow the report they are for:** a Member's under the year covered, a candidate's under the year filed.
- **Amendments** come up to 13 years after their `year`.
- **So count by `filing_date`,** and take the period covered from the PDF.

The member search's `filing_year` is another reckoning. To 2012 it shows the year reported on, one less than the folder (3,816 rows), as if the filing had been put under the year covered. A range such as `2012 - 2013` stands on 509 rows of all years: 318 terminations, 139 extensions, 38 exemptions and 14 others. Its second year is the folder. Other filings since 2014 show the folder's year.

## Three lists that disagree

| List | Rows | PDFs only here |
|---|---:|---:|
| Yearly index, 19 files | 42,343 | 557 |
| Search for Members | 24,544 | 983 |
| Search for candidates | 18,232 | 7 |

- **No PDF is in both searches.** A person who ran, won and served has filings in each.
- **Where a filing is in the index and a search, the seat agrees,** on all 41,767, once the search's words around it are taken off. So does the type.
- **The searches have no filing date,** and the index has no word on whether a filer is a Member or a candidate. Join the two for both ([query](#queries)).

### Trade reports of 2012 and 2013

The index has no PTR of 2012 and 8 of 2013. The searches name 978 more: 198 in the folder of 2012 and 780 in that of 2013, 80 of them amendments. Use a search, or the clean `filings`, for the first 18 months of trade reports. All have 7-digit ids, so they are scans.

### Other filings only in a search

Twelve amendments, in folders 2003 to 2007 and a mistyped 2103. Each was filed later than its folder says: five by Rangel in October 2012 for reports from 2002 on, one by [Cooper](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2103/8214121.pdf) in February 2014.

### Filings only in the index

521 of the 557 are withdrawals (`W`), mostly without a date or a seat. The others are 23 extensions, 8 `D`, 3 `C` and 2 `G`, and the Clerk answers 404 for the PDFs of all 36, so they look like filings taken down in one place and not in the other (inference).

## Against the Committee's own counts

The Clerk states no totals. The Committee on Ethics does: its [summary of activities](https://ethics.house.gov/summary-of-activities/) for each Congress says how many reports the Clerk passed on to it in each year. Beside them, the filings here by `filing_date`:

| Filed in | PTRs of Members, Committee | `P` here | Candidates' reports, Committee | `C` here | PTRs of staff, Committee |
|---|---:|---:|---:|---:|---:|
| 2014 | 559 | 675 | 754 | 775 | 787 |
| 2015 | 554 | 731 | 339 | 284 | 639 |
| 2016 | 818 | 777 | 820 | 820 | 1,198 |
| 2017 | 803 | 803 | 761 | 761 | 1,303 |
| 2018 | 831 | 832 | 1,288 | 1,290 | 1,374 |
| 2019 | 689 | 691 | 729 | 729 | 1,163 |
| 2020 | 669 | 735 | 968 | 968 | 1,204 |
| 2021 | 653 | 683 | 643 | 643 | 861 |
| 2022 | 590 | 621 | 999 | 1,002 | 807 |
| 2023 | 450 | 469 | 567 | 483 | 886 |
| 2024 | 423 | 445 | 885 | 793 | 1,016 |
| 2025 | 518 | 518 | 721 | 723 | 927 |
| 2026 | 489 | 545 | 1,173 | 1,183 | 923 |

- **Many years meet.** Trade reports differ by 2 at most in 2017, 2018, 2019 and 2025, candidates' reports by 3 at most in eight of the thirteen years. In those years the lists lack no large part of what Members and candidates file.
- **Why the others differ is not known.** The lists have 19 to 177 trade reports more in 2014, 2015, 2020 to 2024 and 2026, and 41 fewer in 2016. They have 55 to 92 candidates' reports fewer in 2015, 2023 and 2024.
- **Staff file more trade reports than Members,** 64% of those of 2025. None is online: this dataset has about a third to a half of the trade reports the Clerk receives.
- **For 2013** the Committee counts 697 trade reports of Members; the search has 780 in that folder, without a date. For 2012 it counts 141, before the year was over; the searches have 198.
- **The Committee's figures do not always add up.** For 2024 it writes 3,046 statements of Members and staff and 885 of candidates, and 3,591 in all; for 2026 it has 1,173 candidates' reports in the text and 1,143 in the table.

Sources: the summaries for the [112th](https://www.govinfo.gov/content/pkg/CRPT-112hrpt739/pdf/CRPT-112hrpt739.pdf), [113th](https://www.govinfo.gov/content/pkg/CRPT-113hrpt727/pdf/CRPT-113hrpt727.pdf), [114th](https://www.govinfo.gov/content/pkg/CRPT-114hrpt910/pdf/CRPT-114hrpt910.pdf), [115th](https://www.govinfo.gov/content/pkg/CRPT-115hrpt1125/pdf/CRPT-115hrpt1125.pdf), [116th](https://www.govinfo.gov/content/pkg/CRPT-116hrpt703/pdf/CRPT-116hrpt703.pdf), [117th](https://ethics.house.gov/wp-content/uploads/2023/01/CRPT-117hrpt706_0.pdf), [118th](https://ethics.house.gov/wp-content/uploads/2025/01/Summary-of-Activities-118th.pdf), [119th](https://ethics.house.gov/wp-content/uploads/2026/12/Summary-of-Activities-119th-Congress.pdf) Congress.

## Listed but not served

The Clerk lists a filing whose PDF is not there. `documents_missing` holds each such answer, with the day it was asked. Known so far: all 36 above, by samples, and some 4-digit `W`, 11 of the 161 asked of folder years 2024 to 2026. A filing in neither `documents` nor `documents_missing` has not been asked for yet: the first crawl of the PDFs began on 2026-12-31, newest first. To see how far it is:

```sql
select split_part(document_id, '/', 1) as folder, split_part(document_id, '/', 2) as year,
    count(distinct document_id) as pdfs
from duckdata.raw.house.financial_disclosures.documents
group by all
order by year desc, folder;
```

## Not there at all

| Missing | Why |
|---|---|
| Staff reports | [Not online since the law of 2013](law_and_deadlines.md#public-access) |
| Reports filed before 2008 | The Clerk's duty to post began then. Printed volumes for 1983 to 1992 are [on govinfo](../../../sourcing/house/FD_financial_disclosure_reports.md#not-collected) |
| Extensions before 2012 | [Not public](https://ethics.house.gov/wp-content/uploads/2012/04/Stock-Act-Pink-Sheet.pdf) |
| Candidates' type of their own before 2013 | They are `O` |
| Late fees, waivers of them, the Committee's questions | Confidential |
| Who never filed | No list. A Member with no `O`, `H` or `X` for a year may be one, or may have left in time |

## Blank and wrong fields

| Field | What is wrong | Rows |
|---|---|---:|
| `filing_date` | Blank: 659 `W`, 43 `D`, 8 `X`, 1 `E` | 711 |
| `filing_date` | Year 3013: 8212289, filed in 2013 | 1 |
| `state_dst` | Blank, all `W` | 495 |
| `state_dst` | No district, or another form: `ME`, `MS`, `OK`, `IA`, `ND`, `KS/01` | 8 |
| `state_dst` | Districts that do not exist, as typed by candidates: `TN47`, `PA64`, `MI80`, `ID10` | some |
| `state_dst` | `AQ` for American Samoa on 18 rows of 2013 to 2021, `AS` on its other 20; `CE00` on 2, unexplained | 20 |
| `election_year` | 0 | 401 |
| `election_year` | 2089, 2924 | 2 |
| `filing_year` | 2102, for 2012 | 1 |
| `name` | A dot too many: `Sessions, Hon.. Pete` | most Members |
| `first` | Titles inside: `Richard Dean Dr`, `Lucia Kay Ms`, `Sapan MD JD` | 551 |
| `last`, `first` | All capitals: 99% of the rows to 2012, 60% of 2013, 11 since | 5,088 |
| `prefix` | `Hon.` or `HONORABLE` marks a Member, but not always: 691 `O` have none | |

Whole rows repeat: 19 in the index, 4 and 15 in the searches. 9110829 is in five yearly files, and in a sixth folder by the search: one letter that amends six reports.

## Old years still change

The index of a past year gains rows as late filings and amendments come: 977 for 2025 between 2026-02-06 and 2026-12-18. The [sourcing page](../../../sourcing/house/FD_financial_disclosure_reports.md#updates-and-revisions) says how often each list is made again.

## Queries

Every PDF the lists name, once, with who names it:

```sql
with idx as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
), named as (
    select 'index' as list, case when filing_type = 'P' then 'ptr-pdfs' else 'financial-pdfs' end
        || '/' || year || '/' || doc_id as document_id
    from idx
    union
    select 'members', regexp_extract(href, '^public_disc/(.+)\.pdf$', 1)
    from duckdata.raw.house.financial_disclosures.member_search
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.financial_disclosures.member_search)
    union
    select 'candidates', regexp_extract(href, '^public_disc/(.+)\.pdf$', 1)
    from duckdata.raw.house.financial_disclosures.candidate_search
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.financial_disclosures.candidate_search)
), filings as (
    select document_id, string_agg(list, ' + ' order by list) as lists from named group by document_id
)
select lists, count(*) as pdfs from filings group by lists order by pdfs desc;
```
