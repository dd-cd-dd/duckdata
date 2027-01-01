# Scanned disbursement reports of the House (`house/disbursement_scans`)

What the US House of Representatives paid, to whom and for what, in the printed reports of its officers from 1823 to 1994, as GPO has scanned them: page images and machine-read text. How they are fetched: [sourcing](../../../sourcing/house/SDS_disbursement_scans.md). Counts are of the landing of 2027-01-01 and of current rows only. The PDFs and page texts were still landing then, so what is said of the pages rests on the volumes named in [reading_the_volumes.md](reading_the_volumes.md).

| Aspect | Value |
|---|---|
| Unit | A package: the scan of one printed report, with its catalogue record, its PDF and a text file per page |
| Producer | The [Clerk of the House](https://clerk.house.gov/) above all, the Sergeant at Arms and the Committee on House Administration. Scanned by the Law Library of Congress and the [Government Publishing Office](https://www.govinfo.gov/app/collection/serialset) (GPO) |
| Tables | Clean, in `duckdata.data.house.disbursement_scans`: start with `volumes`, then the text in `pages` ([clean_tables.md](clean_tables.md)). Payments are not rows yet. Raw, in `duckdata.raw.house.disbursement_scans`: `listing`, `packages`, `files`, and `documents`, whose bytes the published lake [leaves out](clean_tables.md): GPO serves each file at the `url` of the clean `documents` |
| Time span | Printed from March 1824 to November 1994, with [gaps](series_and_periods.md#what-is-missing): 1932 to mid 1961, 1970 and most of 1971 to 1981 above all |
| Size | 230 reports, 109,623 pages, 60.6 GB of PDFs and 10.2 GB of page texts |
| Frequency and lag | Annual to 1931, then half-yearly, quarterly from 1982 on. A quarterly report was printed 55 days after the quarter in the median, 98 at most |
| Revised | The reports, never: a mistake is put right by a line in a later one. GPO corrects its records and adds scans |
| Not in it | Members' own salaries, but for the Sergeant at Arms' accounts of 1891 to 1918; 1995 to 2009 Q2; from 2009 Q3 there is the [Statement of Disbursements](../disbursements/README.md) |

Reports and pages by decade of printing:

| Printed | Reports | Pages | Printed | Reports | Pages |
|---|---:|---:|---|---:|---:|
| 1820s | 6 | 44 | 1900s | 19 | 3,115 |
| 1830s | 8 | 74 | 1910s | 18 | 3,763 |
| 1840s | 14 | 1,112 | 1920s | 10 | 5,002 |
| 1850s | 15 | 1,080 | 1930, 1931 | 2 | 915 |
| 1860s | 26 | 1,562 | 1961 to 1969 | 14 | 3,524 |
| 1870s | 16 | 1,374 | 1971, 1972 | 2 | 782 |
| 1880s | 14 | 1,887 | 1982 to 1989 | 28 | 47,534 |
| 1890s | 19 | 2,292 | 1990 to 1994 | 19 | 35,563 |

Three quarters of the pages are of the 47 quarterly reports.

## Quirks

1. **The facts are on pages, not in columns.** The raw tables describe documents; amounts are in the PDFs, as images with text under them. [How to read a page](reading_the_volumes.md).
2. **A report's period is only in its title.** `date_issued` is the day of printing, for committee prints the first day of the period, and for some reports the last. [Dates](catalogue_records.md#dates-in-a-record).
3. **One year can take two reports,** from 1875 to 1896, and neighbours overlap by a day or so. [Before adding years up](series_and_periods.md#before-adding-years-up).
4. **The subject widens.** At first only the contingent fund, from fiscal 1893 all receipts and disbursements by title, from fiscal 1920 also Members' clerks. A rise may be a wider report. [Series](series_and_periods.md).
5. **The committee prints of 1961 to 1969 leave out the payroll** of Members' offices. [The contingent fund](accounts_and_categories.md#the-contingent-fund).
6. **A Member's salary is not in the Clerk's reports:** the Sergeant at Arms paid it. [Who paid what](law_and_rules.md#who-paid-what).
7. **Internal charges stand where a payee does,** in parentheses, and the goods are paid for a second time in the House's own accounts. [Charges in parentheses](accounts_and_categories.md#charges-in-parentheses).
8. **Totals are among the lines.** [Layouts](reading_the_volumes.md#layouts).
9. **The text errs, and unevenly:** amounts are malformed in 0.4% of cases in the 1969 sample and 15.5% in that of 1971. Commas become digits, `2,450.01` is `29450.01`. [Quality](reading_the_volumes.md#quality-of-the-text).
10. **Voucher numbers of the quarterly reports seem to hold the date of entry.** [Voucher numbers](reading_the_volumes.md#voucher-numbers-of-the-quarterly-reports).
11. **A citation is not unique:** 208 for 216 Serial Set packages. [Numbers](catalogue_records.md#numbers-of-a-report).
12. **Cash, not accrual:** a report holds what was paid in its period, for goods and days before it. [Who checked it](law_and_rules.md#who-checked-it).
13. **GPO serves no thumbnails of the 14 committee prints,** so their `files` have a PDF and texts alone.
14. **A PDF can be there before its texts.** `is_pdf_landed` and `page_texts_landed` of `volumes` say what has landed.

## Files in this directory

| File | Covers |
|---|---|
| [series_and_periods.md](series_and_periods.md) | All reports with period, pages and link; gaps; overlaps; what can be added up |
| [reading_the_volumes.md](reading_the_volumes.md) | Page layouts, voucher numbers, page offsets, quality of the text and its usual errors |
| [accounts_and_categories.md](accounts_and_categories.md) | The contingent fund and its accounts, sections of the quarterly report, allowances, the statement of accountability |
| [member_allowances.md](member_allowances.md) | What a Member could spend on staff, offices, travel and mail, 1965 to 1994, by order of the House |
| [law_and_rules.md](law_and_rules.md) | The resolution of 1823, the acts of 1842 and 1964, who paid what, fiscal years, GAO's audit |
| [catalogue_records.md](catalogue_records.md) | Package ids, citations, Serial Set volumes, what `mods` holds, which date means what |
| [related_datasets.md](related_datasets.md) | Joining to the House's reports since 2009, the Senate's, Members and disclosures |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [disbursement_scans_clean_data_dictionary.md](disbursement_scans_clean_data_dictionary.md) | Every column of the clean tables |
| [disbursement_scans_data_dictionary.md](disbursement_scans_data_dictionary.md) | Every column of the four raw tables |

## Sample queries

Of raw, current landing only. The [clean tables](clean_tables.md#how-to-query-it-safely) are the easier start: each report has its period and how well it reads. What has landed and what has not is [in sourcing](../../../sourcing/house/SDS_disbursement_scans.md#raw-tables).

Reports and pages by decade:

```sql
with reports as (
    from duckdata.raw.house.disbursement_scans.packages
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), served as (
    from duckdata.raw.house.disbursement_scans.files
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
)
select year(r.date_issued) // 10 * 10 as decade, count(distinct r.package_id) as reports,
    count(*) filter (f.media_type = 'text/xml') as pages,
    round(sum(f.bytes) filter (f.media_type = 'application/pdf') / 1e9, 1) as pdf_gb
from reports as r
inner join served as f on r.package_id = f.package_id
group by decade
order by decade;
```

One report's PDF, to a file (`copy` of DuckDB 1.4 and later writes a blob as it is). It reads the raw `documents`, which the published lake lacks: there, take the PDF from `pdf_url` of `volumes`.

```sql
copy (
    select string_agg(hex(content), '' order by part_no).unhex() as pdf
    from (
        from duckdata.raw.house.disbursement_scans.documents
        where document_id = 'CPRT-91HPRT32075.pdf'
        qualify dense_rank() over (partition by document_id order by dd_sourced_at desc) = 1
    )
) to '/tmp/CPRT-91HPRT32075.pdf' (format blob);
```

## References

| Document | What it covers |
|---|---|
| [Serial Set](https://www.govinfo.gov/help/serial-set) (GPO) | What the collection is and how far its scanning has come |
| [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/) | The half-yearly report since 1964, with notes on amendments |
| [2 U.S.C. 102, edition of 1997](https://docs.uscode.justia.com/1997/title2/USCODE-1997-title2/pdf/USCODE-1997-title2-chap4-sec102.pdf) | What the older sections required, and their repeal |
| [Act of August 26, 1842](https://dheller.org/Timeline-files/US-Statutes/v5/c27/s2/pub/ch202-p523.pdf) | Sections 11 and 20: names of employees, statement of the contingent fund |
| [2 U.S.C. 57, edition of 1994](https://www.govinfo.gov/content/pkg/USCODE-1994-title2/html/USCODE-1994-title2-chap3-sec57.htm) | The orders that set Members' allowances, 1972 to 1991 |
| [GAO, GGD-78-94](https://www.gao.gov/assets/ggd-78-94.pdf) (1978) | Audit of the House Finance Office, July 1976 to September 1977 |
| [Disbursements of the House and Senate](https://guides.bpl.org/Congress/Disbursements) (Boston Public Library) | Which printed volumes exist, and scans elsewhere |
| [ALTO](https://www.loc.gov/standards/alto/), [MODS](https://www.loc.gov/standards/mods/) (Library of Congress) | The formats of the page texts and the catalogue records |
