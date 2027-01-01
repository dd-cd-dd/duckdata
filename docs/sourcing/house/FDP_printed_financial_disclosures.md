# Printed volumes of Members' financial disclosure reports

Found in the [Congressional Serial Set](https://www.govinfo.gov/app/collection/serialset) of GPO's govinfo.

Raw lake tables: four in `duckdata.raw.house.printed_financial_disclosures`, each ending with the three [lineage columns](#lineage-columns) (`incubator/V85__raw_house_printed_financial_disclosures.sql`). They have the columns of those of the [scanned disbursement reports](SDS_disbursement_scans.md#raw-tables), come from the same endpoints and land the same way.

**Modes:** `--if-changed` and `--from-scratch`, each resumable with `--resume`; a subset is the package ids whose files to take: `just scrape --if-changed house printed_financial_disclosures [SERIALSET-14117_00_00-002-0366-0000]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)).

One package is the scan of one printed volume: the reports that Members of the House filed with the Clerk for a calendar year, as filed, printed as a House Document. Reports filed from 2008 on are [a dataset of the Clerk's](FD_financial_disclosure_reports.md). Forms, value bands and rules: [knowledge base](../../knowledge-base/house/printed_financial_disclosures/README.md).

| Table | What | Rows |
|---|---|---:|
| `listing` | The packages, as GPO's browse pages list them | 8 |
| `packages` | GPO's catalogue record of each, whole, with its main fields | 8 |
| `files` | Every file GPO serves of each, with size and SHA-256 | 29,200 |
| `documents` | The PDFs, and the text of each page. Not in the published lake: GPO serves it at `url` | 8 PDFs and 14,596 texts listed, 6.4 GB |

Measured 2027-01-01, unless dated otherwise.

## Coverage

| Calendar year | Volume | Package | Citation | Pages | PDF |
|---|---|---|---|---:|---:|
| 1982 | Whole | `SERIALSET-13525_00_00-009-0071-0000` | H. Doc. 98-71 | 1,700 | 627 MB |
| 1984 | Whole | `SERIALSET-13636_00_00-002-0076-0000` | H. Doc. 99-76 | 1,850 | 625 MB |
| 1985 | 1 of 2 | `SERIALSET-13692_00_00-002-0236-0000` | H. Doc. 99-236 | 1,798 | 722 MB |
| 1985 | 2 of 2 | `SERIALSET-13693_00_00-002-0236-0000` | H. Doc. 99-236 | 1,648 | 658 MB |
| 1987 | 1 of 2 | `SERIALSET-13878_00_00-002-0209-0000` | H. Doc. 100-209 | 1,903 | 721 MB |
| 1988 | 1 of 2 | `SERIALSET-13940_00_00-002-0075-0000` | H. Doc. 101-75 | 1,909 | 663 MB |
| 1989 | 2 of 2 | `SERIALSET-14000_00_00-002-0218-0000` | H. Doc. 101-218 | 2,047 | 850 MB |
| 1991 | 3 of 3 | `SERIALSET-14117_00_00-002-0366-0000` | H. Doc. 102-366 | 1,741 | 561 MB |

- **Not on govinfo:** the other volumes of 1987 to 1989 and 1991, and the years 1978 to 1981, 1983, 1986 and 1990. The House Documents of the 95th to the 119th Congress were read whole, 5,264 titles.
- **Nothing between 1991 and the Clerk's 2008.** Reports of those years were kept at the [Legislative Resource Center](https://clerk.house.gov/about/viewLRCDetails) and are destroyed after six years, today counted from when a Member leaves ([retention](../../knowledge-base/house/printed_financial_disclosures/law_and_rules.md#retention)).
- **The number of volumes** is in GPO's title, and for 1988 and 1989 only on the printed cover.
- **Members are in order of name:** the volumes of 1982 and 1984 and the two of 1985 run from Gary L. Ackerman to Ed Zschau, volume 1 of 1987 ends with Thomas J. Manton, that of 1988 with Jerry Lewis, volume 2 of 1989 begins with Paul E. Kanjorski, volume 3 of 1991 with James H. Quillen.
- **Only what came in on time:** reports filed by May 15 for the volumes of 1982 to 1988, by June 15 for those of 1989 and 1991, of Members and not of staff or candidates ([the rule](../../knowledge-base/house/printed_financial_disclosures/law_and_rules.md#the-rule-on-printing)).

## Links

| Link | Why |
|---|---|
| [Serial Set](https://www.govinfo.gov/app/collection/serialset), [about it](https://www.govinfo.gov/help/serial-set) | The collection: what a volume holds, how far the scanning is |
| [Congressional Documents](https://www.govinfo.gov/app/collection/cdoc) | The same House Documents by Congress and number |
| [A volume's page](https://www.govinfo.gov/app/details/SERIALSET-14117_00_00-002-0366-0000) | Calendar year 1991, volume 3: title, citation, links to its files |
| [Past disclosures](https://ethics.house.gov/past-financial-disclosures/) (Committee on Ethics) | Forms and guides since 2008, none of these years |

## Access

As for the [scanned disbursement reports](SDS_disbursement_scans.md#access). The list takes 125 requests and 7 minutes, the records 16 requests and 1 minute, a PDF 4 to 17 minutes. All eight volumes took some 2 hours of PDFs. Page texts come in a zip if GPO builds it, and else one by one, 3 seconds each and 12 hours for all ([Page texts](SDS_disbursement_scans.md#page-texts)).

### Policy

[govinfo policies](https://www.govinfo.gov/about/policies): public documents can generally be reprinted without legal restriction; packages may be downloaded and stored.

### Keys and accounts

None needed.

## Format

As for the [scanned disbursement reports](SDS_disbursement_scans.md#format).

- **The pages are pictures of forms,** many filled in by hand, with letters, brokerage statements and tables of the filer's own between them. Some are turned on their side.
- **The text is for searching, not for parsing.** Typed lines read well, handwriting and ticked boxes do not: on page 1501 of volume 3 of 1991, "MINNEAPOLIS TEACHER RETIREMENT ASSOCIATION" came out as "LINNERPOILS TERCH ER. S Re ear Assoc in Tien". That volume has 442,953 words on 1,741 pages. Its median page has a mean `WC` of 0.85, the worst tenth under 0.72, which speaks only of the words that were found.
- **Account and tax numbers** are blacked out in the print on a page seen (page 301 of volume 3 of 1991).

## Raw tables

The columns, the refusal of unknown shapes and the joins are those of the [scanned disbursement reports](SDS_disbursement_scans.md#raw-tables); every column is described in the [data dictionary](../../knowledge-base/house/printed_financial_disclosures/printed_financial_disclosures_data_dictionary.md). The volumes, and whether the PDF and the page texts of each have landed, on the lake that landed them (in the published one: `is_pdf_landed` and `page_texts_landed` of [`volumes`](../../knowledge-base/house/printed_financial_disclosures/clean_tables.md#shape)):

```sql
with served as (
    from duckdata.raw.house.printed_financial_disclosures.files
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), held as (
    select distinct document_id, sha256 from duckdata.raw.house.printed_financial_disclosures.documents
)
select f.package_id, count(h.document_id) filter (f.media_type = 'application/pdf') = 1 as has_pdf,
    count(h.document_id) filter (f.media_type = 'text/xml') = count(*) filter (f.media_type = 'text/xml') as has_texts,
    count(*) filter (f.media_type = 'text/xml') as pages
from served as f
left join held as h on f.file_name = h.document_id and f.sha256 = h.sha256
group by all
order by package_id;
```

### Landing

As for the [scanned disbursement reports](SDS_disbursement_scans.md#landing): list, records and hashes in one transaction, then each PDF on its own and the page texts of a volume together. Units: the whole list in `listing`, a `package_id` in `packages` and `files`, a `document_id` in `documents`.

### Lineage columns

| Column | `listing` | `packages` | `files`, `documents` |
|---|---|---|---|
| `dd_effective_date` | The `publish_date` | The issue date in `mods.xml` | The same as the package |
| `dd_as_at_date` | `Date` of the page's response | `Last-Modified` of `mods.xml` | `Last-Modified` of `premis.xml` |
| `dd_sourced_at` | The run's start, whole UTC seconds, kept by `--resume` | The same | The same |

The volume of 1987 has January 1, 1988, because GPO knows its year alone. Its cover says June 27, 1988, so `dd_effective_date` is too early by half a year.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | None for the volumes, the last of which is of 1992. GPO adds scans at no fixed time |
| Publication lag | GPO ingested the eight between 2026-03-14 and 2026-03-31 |
| Revised in place | The records, yes: by `Last-Modified`, two were last changed in April 2026, three in July and three in September |
| Removed | None seen |
| Vintages | None at the source. The lake keeps every landing |
| Change detection | As for the [scanned disbursement reports](SDS_disbursement_scans.md#updates-and-revisions) |
| `dd_effective_date` | The issue date in GPO's record: the day a volume was referred, January 1, 1988 for that of 1987, printed on June 27 |
