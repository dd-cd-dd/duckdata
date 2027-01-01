# Printed volumes of Members' financial disclosures (`house/printed_financial_disclosures`)

The yearly reports in which Members of the House stated their outside income, assets, trades, debts, gifts and travel, for eight volumes of the calendar years 1982 to 1991: printed as House Documents, scanned by GPO. How they are fetched: [sourcing](../../../sourcing/house/FDP_printed_financial_disclosures.md). Counts are of the landing of 2027-01-01 and of current rows only. All eight PDFs had landed then, and the page texts of one volume.

| Aspect | Value |
|---|---|
| Unit | A package: the scan of one printed volume, with its catalogue record, its PDF and a text file per page |
| Producer | The [Clerk of the House](https://clerk.house.gov/), under the Ethics in Government Act and the rules of the House. Scanned by the Law Library of Congress and the [Government Publishing Office](https://www.govinfo.gov/app/collection/serialset) (GPO) |
| Tables | Clean, in `duckdata.data.house.printed_financial_disclosures`: start with `volumes`, then the text in `pages` ([clean_tables.md](clean_tables.md)). Members and holdings are not rows yet. Raw, in `duckdata.raw.house.printed_financial_disclosures`: `listing`, `packages`, `files`, and `documents`, whose bytes the published lake [leaves out](clean_tables.md): GPO serves each file at the `url` of the clean `documents` |
| Time span | Calendar years 1982, 1984, 1985, and parts of 1987, 1988, 1989 and 1991 ([which](volumes_and_coverage.md#the-eight-volumes)) |
| Size | 8 volumes, 14,596 pages, 5.4 GB of PDFs and 1.0 GB of page texts |
| Frequency and lag | Yearly, printed in June or July after the year reported |
| Revised | No. Amendments that came in time are printed after the report they change; later ones are not in the volumes |
| Not in it | Reports of candidates and, [with exceptions](law_and_rules.md#exceptions), staff; reports filed after the cut-off; the other volumes of four of the years; anything between 1992 and [the Clerk's lists of 2008 on](../financial_disclosures/README.md) |

## Quirks

1. **Half of the alphabet is missing for some years.** Of 1987, 1988, 1989 and 1991 one volume is on govinfo and the others are not: for 1991 only Members from James H. Quillen on. A Member who is not there may have filed. [Coverage](volumes_and_coverage.md).
2. **A late report is not in the volume.** It holds what reached the Clerk by May 15 for the volumes of 1982 to 1988, and by June 15 for those of 1989 and 1991. [The cut-off](law_and_rules.md#the-cut-off).
3. **A band's letter means another amount after the form of 1991,** and on one form income and assets have letters of their own. Category D of an asset is $50,001 to $100,000, of income $5,001 to $15,000. [Value bands](forms_and_value_bands.md#value-bands).
4. **The top is open and low:** "over $250,000" for an asset to the reports on 1989, "over $1,000,000" for 1991. [Value bands](forms_and_value_bands.md#value-bands).
5. **Earned income is in dollars, all else in bands.** [Sections](forms_and_value_bands.md#sections).
6. **A year of report is the year before it was filed.** The volume of 1991 was filed in 1992. The Clerk's lists of today go by another year: [what `year` means](../financial_disclosures/coverage_and_gaps.md#what-year-means).
7. **Pages are forms filled in by hand or typewriter,** with brokers' printouts, letters and even probate papers between them: one Member's report can run to 200 pages. Ticks, handwriting and sideways pages do not read well. [Reading](reading_the_volumes.md).
8. **No exact count of reports comes from the raw tables.** The text finds about 460 first pages of a form in the volumes of 1982 and of 1984, 530 in the two of 1985, and 268, 255, 273 and 102 in those of 1987, 1988, 1989 and 1991, amended forms among them. [Finding a Member](reading_the_volumes.md#finding-a-member).
9. **The forms carry home addresses, signatures, and names of spouses and children.** They are in the public record; think before you republish them by themselves. [Use](law_and_rules.md#use-of-the-reports).
10. **Nothing joins by an id.** [Names and years](related_datasets.md).

## Files in this directory

| File | Covers |
|---|---|
| [volumes_and_coverage.md](volumes_and_coverage.md) | The eight volumes with citation, pages and first and last Member; what is missing and where it might be |
| [forms_and_value_bands.md](forms_and_value_bands.md) | The sections of the forms on 1982 to 1991, thresholds, how things were valued, every band, what changed, how they compare with today's |
| [law_and_rules.md](law_and_rules.md) | The act of 1978, the rule on printing and its end, who filed, deadlines, amendments, the earned income limits, honoraria, retention |
| [reading_the_volumes.md](reading_the_volumes.md) | Front matter, page numbers, finding a Member, quality of the text |
| [related_datasets.md](related_datasets.md) | Joining to the disclosures since 2008, disbursements, gift travel, the Senate |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [printed_financial_disclosures_clean_data_dictionary.md](printed_financial_disclosures_clean_data_dictionary.md) | Every column of the clean tables |
| [printed_financial_disclosures_data_dictionary.md](printed_financial_disclosures_data_dictionary.md) | Every column of the four raw tables |

The numbers of a package, the fields of its catalogue record and its dates are as for the [scanned disbursement reports](../disbursement_scans/catalogue_records.md).

## Sample queries

Of raw, current landing only, and with its `documents`, which the published lake lacks: there, use `volumes` and the text in `pages` of the [clean tables](clean_tables.md). The volumes, and how much of each has landed:

```sql
with volumes as (
    from duckdata.raw.house.printed_financial_disclosures.packages
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), served as (
    from duckdata.raw.house.printed_financial_disclosures.files
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), held as (
    select distinct document_id, sha256 from duckdata.raw.house.printed_financial_disclosures.documents
)
select v.date_issued, v.package_id, regexp_extract(v.mods, '<citation>([^<]*)', 1) as citation,
    count(*) filter (f.media_type = 'text/xml') as pages,
    count(h.document_id) filter (f.media_type = 'application/pdf') as pdfs_landed,
    count(h.document_id) filter (f.media_type = 'text/xml') as texts_landed
from volumes as v
inner join served as f on v.package_id = f.package_id
left join held as h on f.file_name = h.document_id and f.sha256 = h.sha256
group by all
order by v.date_issued, v.package_id;
```

Pages on which a word stands, in the volumes whose page texts have landed:

```sql
with pages as (
    from duckdata.raw.house.printed_financial_disclosures.documents
    where media_type = 'text/xml'
    qualify dense_rank() over (partition by document_id order by dd_sourced_at desc) = 1
), texts as (
    select document_id,
        array_to_string(regexp_extract_all(string_agg(decode(content), '' order by part_no), 'CONTENT="([^"]*)"', 1), ' ')
            as words
    from pages
    group by document_id
)
select document_id, substr(words, greatest(1, position('Eastman Kodak' in words) - 40), 120) as around
from texts
where words like '%Eastman Kodak%'
order by document_id
limit 10;
```

## References

| Document | What it covers |
|---|---|
| [House Ethics Manual](https://ethics.house.gov/manual/statutes-and-rules-governing-disclosure-of-financial-interests) (Committee on Ethics, 2022) | The law and the rule, with the printing of Members' reports still described |
| [Ethics Manual of 1979](https://www.govinfo.gov/app/details/CPRT-96HPRT37680) (Committee on Standards of Official Conduct) | The act of 1978 as first applied: what to report, bands, blind trusts, the first cap on earned income |
| [Ethics Manual of 1992](https://www.govinfo.gov/app/details/CPRT-102HPRT53077) (Committee on Standards of Official Conduct, April 1992) | How to fill in the report on 1991: who files, values, trusts, exceptions, amendments; the caps on income |
| [History of the Committee](https://ethics.house.gov/manual/history-of-the-committee) | The reforms of 1968, 1977, 1978 and 1989 |
| [Ethics Reform Act of 1989](https://www.oge.gov/Web/OGE.nsf/0/3942A940906D39B0852585B6005A15AE/$FILE/PL101-194.pdf) | Title II: contents of reports and bands from 1991 |
| [GAO, GGD-94-76](https://www.gao.gov/assets/ggd-94-76.pdf) (1994) | How the House ran the system: filers of 1991, review, publication |
| [Rules of the House, 104th Congress, rule XLIV](https://www.govinfo.gov/content/pkg/HMAN-104/html/HMAN-104-pg774.htm) | The rule in the numbering of the volumes |
| [5 U.S.C. 13101 to 13111](https://www.law.cornell.edu/uscode/text/5/13101) | The act as it stands now |
