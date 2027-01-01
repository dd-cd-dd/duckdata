# Filing types

`filing_type` in `duckdata.raw.house.financial_disclosures.yearly_index` is one letter. The Clerk publishes no key to it: the names below are the labels of the Clerk's own search for the same PDFs, which agree one to one for every filing in both lists. Counts are of the landing of 2026-12-31.

| Code | Label in the search | What it is | Index rows | Filed under |
|---|---|---|---:|---|
| `C` | Candidate/Misc | Report of a candidate, Form B | 10,467 | 2013 to 2026 |
| `O` | FD Original | Annual report of a Member, Form A. To 2012 also reports of candidates and new Members | 8,596 | 2008 to 2025 |
| `P` | PTR Original (PTR Amendment) | Periodic transaction report: trades | 8,525 | 2013 to 2026; in the searches from 2012 |
| `X` | Extension | Request for more time | 6,313 | 2011 to 2026 |
| `A` | FD Amendment | Correction of a report that is not a PTR, as a new form or a letter | 3,740 | 2008 to 2026 |
| `D` | FEC Non-Filer | Candidate's notice of not having passed $5,000 | 2,397 | 2011 to 2026 |
| `W` | Withdrawal | Candidate's notice of having left the race | 1,155 | 2011 to 2026 |
| `T` | Termination | Last report of a Member who leaves, Form A | 630 | 2009 to 2026 |
| `H` | New Filer | First report of a new Member, Form B | 396 | 2014 to 2026 |
| `G` | Gift Waiver | Request not to disclose a gift, such as those of a wedding | 56 | 2010 to 2025 |
| `E` | Term. Exemption | Leaver goes to a federal job with its own public report, and files no `T` | 40 | 2013 to 2025 |
| `B` | Blind Trust | Papers of a qualified blind trust: agreement, amendment, approval | 25 | 2012 to 2025 |
| `R` | PTR Waiver | Leave not to file PTRs for a trust | 3 | 2012 and 2013 |

"Filed under" is the index's `year`, [not always the year of filing](coverage_and_gaps.md#what-year-means).

## By year

Rows of the index, by `year`:

| Year | O | A | C | H | T | P | X | D | W | Other |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2008 | 436 | 140 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2009 | 440 | 165 | 0 | 0 | 50 | 0 | 0 | 0 | 0 | 0 |
| 2010 | 445 | 193 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 1 |
| 2011 | 528 | 171 | 0 | 0 | 97 | 0 | 5 | 21 | 8 | 0 |
| 2012 | 663 | 201 | 0 | 0 | 10 | 0 | 122 | 34 | 9 | 3 |
| 2013 | 1,221 | 448 | 15 | 0 | 76 | 8 | 322 | 92 | 16 | 11 |
| 2014 | 396 | 306 | 776 | 50 | 5 | 708 | 208 | 224 | 109 | 6 |
| 2015 | 440 | 213 | 401 | 0 | 50 | 728 | 298 | 130 | 31 | 6 |
| 2016 | 393 | 230 | 715 | 45 | 5 | 765 | 299 | 164 | 87 | 1 |
| 2017 | 437 | 256 | 1,001 | 0 | 49 | 801 | 509 | 336 | 91 | 8 |
| 2018 | 355 | 239 | 1,075 | 87 | 6 | 830 | 319 | 228 | 279 | 25 |
| 2019 | 434 | 202 | 964 | 0 | 85 | 683 | 743 | 413 | 107 | 5 |
| 2020 | 374 | 161 | 780 | 62 | 4 | 733 | 567 | 164 | 83 | 2 |
| 2021 | 432 | 164 | 753 | 1 | 53 | 680 | 489 | 116 | 19 | 11 |
| 2022 | 367 | 184 | 862 | 76 | 8 | 624 | 464 | 86 | 71 | 7 |
| 2023 | 431 | 139 | 621 | 4 | 65 | 460 | 553 | 79 | 19 | 18 |
| 2024 | 372 | 143 | 666 | 66 | 7 | 451 | 454 | 70 | 67 | 8 |
| 2025 | 432 | 136 | 934 | 3 | 53 | 515 | 714 | 135 | 50 | 12 |
| 2026 | 0 | 49 | 904 | 2 | 2 | 539 | 247 | 105 | 109 | 0 |

How to read it:

- **`O` falls in even years, where `H` rises.** A freshman of January 2025 files a new filer report for 2024, not an annual one. `O` and `H` together stay near 440.
- **`T` rises in odd years.** Members who leave with the old Congress in January report within 30 days, under the new year.
- **2026 has no `O` yet.** The annual reports for 2026 come in May 2027. Those filed in 2026 are under 2025.
- **`C` peaks with the election,** and a race of 2026 starts in 2025.
- **`X` begins with filings of 2012,** when the STOCK Act [opened extensions to the public](https://ethics.house.gov/wp-content/uploads/2012/04/Stock-Act-Pink-Sheet.pdf).

## Reports

### `O`, `A`, `T`, `H`, `C`

The five with [schedules](schedules_and_value_bands.md).

| Code | Form | Period covered | Due |
|---|---|---|---|
| `O` | A | The calendar year before | May 15 |
| `T` | A | The current year to the day of leaving, and the year before if its report is not filed | 30 days after leaving |
| `H` | B | The calendar year before | May 15 |
| `C` | B | From January 1 of the year before to a day at most 30 days before filing | 30 days after passing $5,000 or May 15, the later, but 30 days before an election at the latest |
| `A` | That of the report amended, or a letter | That of the report amended | [Timely to the end of the year](law_and_deadlines.md#amendments) of the original |

The rules are in [law and deadlines](law_and_deadlines.md); the source is the [guide for 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf).

- **Candidate reports before 2013 are `O`.** Tell them from Members' by the search: `candidate_search` lists 680 `FD Original`.
- **An `A` does not say what it amends.** The PDF does, sometimes: 8209044 is [one letter for ten years](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2003/8209044.pdf) of reports, 2002 to 2011.
- **An e-filed amendment repeats the whole report.** The corrected version stands alone. A paper one may be a page or a [letter](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2008/9110829.pdf) that makes sense only beside the original.
- **1,243 `A` are of candidates,** 2,509 of Members or former Members, by the searches.

### `P`

[Its own file](periodic_transaction_reports.md). Candidates owe none. Six stand in the candidate search all the same: four of people who were or soon became Members, two of others.

## Notices

One page each, with no assets on them. What the e-filed ones say is in `duckdata.data.house.financial_disclosures.notices`, a row each ([how they are read](clean_tables.md#how-the-letters-are-read)).

| Code | What the PDF states | Example | Form |
|---|---|---|---|
| `X` | Request date, length in days, old and new due date, type and year of the report due; of a leaver, the last day in office | [30000435](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2013/30000435.pdf) | [Members and staff](https://ethics.house.gov/wp-content/uploads/2026/02/FINAL-CY-2025-Extension-Request-for-Members_Officers_and_Employees-1.pdf), [candidates](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Extension-Request-for-Candidates-1.pdf) |
| `D` | "I have not yet raised ... or spent in excess of $5,000 for my campaign" | | [Campaign notice](https://ethics.house.gov/wp-content/uploads/2025/04/Withdraw-Under-5000-1.pdf) |
| `W` | Withdrawal under the laws of a state, on a date. A report already due is still owed | | The same form |
| `G` | The date the Committee waived the gift rule, the occasion and its date | [50000145](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2021/50000145.pdf) | [Waiver request](https://ethics.house.gov/wp-content/uploads/2024/11/FD-waiver-form-2023-new-logo.pdf) |
| `E` | The new federal position and its first day | [40004775](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2025/40004775.pdf) | [Exemption](https://ethics.house.gov/wp-content/uploads/2026/03/12-Final-CY-2025-Appendix-G-Termination-Exemption-Form.pdf) |
| `B` | Free form: a trust agreement, its amendment, the letter that revokes it | [9114253](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2018/9114253.pdf) | None |
| `R` | The Committee's letter to the Clerk, naming the trusts freed from PTRs | [8210783](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2013/8210783.pdf) | None |

- **An `X` is a request.** By the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) the Clerk must post notices of the extensions of Members and candidates. No list says whether one was refused.
- **`X` says a report is coming,** not that it came. Match it on person and year to the `O`, `C` or `T` ([query](clean_tables.md#who-filed-late)).
- **One report can have several `X`.** A second asks for more days on top of the first, so `New Due Date` can be later than `Original Due Date` and the length together.
- **`D` is not proof of a small campaign.** It is true on the day it is signed; the same person may file a `C` later.
- **`W` has the worst data:** 659 of 1,155 rows have no date and 495 no seat, all with 7-digit ids. The 464 with 4-digit ids have both. The paper form asks for state, district and date, so the scan may have what the row lacks: [9109411](https://disclosures-clerk.house.gov/public_disc/financial-pdfs/2016/9109411.pdf) says Texas 32, filed May 2016.
- **`B` is the trust's paperwork,** and 19 of the 25 are of one Member, Phillips of MN03. The holdings of a [qualified blind trust](law_and_deadlines.md#trusts) stay secret even from its owner.
- **`E` marks a move,** most often to the Senate (Murphy in 2013, Cotton in 2015, Schiff in 2024), otherwise to the executive branch (Pompeo in 2017, Fudge in 2021). The person's next reports are in the Senate's system or at the Office of Government Ethics, not here.
- **`R` has not been used since 2013,** though the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) still provides for it.

## Queries

Filings by type and year, from the current landing:

```sql
with rows as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
select year, filing_type, count(distinct doc_id) as filings
from rows
group by all
order by year, filings desc;
```

The searches' names for each code:

```sql
with idx as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
), members as (
    from duckdata.raw.house.financial_disclosures.member_search
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.financial_disclosures.member_search)
)
select idx.filing_type, members.filing, count(distinct members.href) as filings
from idx
join members on members.href = 'public_disc/'
    || case when idx.filing_type = 'P' then 'ptr-pdfs' else 'financial-pdfs' end
    || '/' || idx.year || '/' || idx.doc_id || '.pdf'
group by all
order by filings desc;
```
