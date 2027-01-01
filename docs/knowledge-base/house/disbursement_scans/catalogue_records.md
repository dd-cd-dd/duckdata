# Identifiers and catalogue records

How a report is numbered, and what GPO's catalogue record (`packages.mods`) says beyond the columns of the raw table. Counts are of the 230 packages current on 2027-01-01, read through the current landing.

## Numbers of a report

| Number | Example | Where | Unique here |
|---|---|---|---|
| Package id | `SERIALSET-13990_00_00-002-0153-0000` | `package_id`, every table | Yes |
| Citation | `H. Doc. 101-153`, `H. Misc. Doc. 32-5` | `mods`, `<citation>`, Serial Set only | No: 208 for 216 packages |
| Serial Set volume | `13990` | `mods`, `<serialSetNumber>` | No: 165 volumes |
| OCLC number | `1064760406` | `mods`, identifier `OCLC`; absent from one of the 216 | No: 210 for 215 |
| SuDoc class | `Y 1.1/2:13990`, `Y 1.1/7:153` | `mods`, `<classification>`: first the volume, then the document | No |
| Jacket number of a committee print | `24-312` | `mods`, `<jacketId>` | Yes |

- **A package id holds three of them:** volume `13990`, part `00_00`, place in the volume `002`, document number `0153`.
- **A citation repeats because document numbers began anew with each session.** `H. Misc. Doc. 53-5` is three papers, of August 1893, December 1893 and December 1894. Add the session (`<session>` in `mods`) or use the package id.
- **House Documents and House Miscellaneous Documents** were two numbered series. 85 packages are of the second, those of 1847 to 1894 (`doc_class` `HMDOC`), 131 of the first (`HDOC`).
- **Serial Set volumes bind several documents.** Before 1900 a volume holds dozens, and each has its own package. From 1982 a quarterly report mostly fills one.

## What `mods` holds

Present in how many of the 230 records, for fields a reader may want:

| Field | Records | What |
|---|---:|---|
| `<congress>`, `<session>`, `<chamber>` | 230 | 66 Congresses; the session is 1 to 3, in one record 4 |
| `<citation>`, `<serialSetNumber>`, `<documentNumber>`, `<serialTitle>` | 216 | Serial Set only |
| `<partnership>` | 216 | Serial Set only: "digitized by the Law Library of Congress", with GPO |
| `<browseSerial>` | 216 | The volume's own label, often with a short title: "No. 153, Report of Clerk of House, Oct. 1-Dec. 31, 1989" |
| `<congCommittee>` | 89 | To whom a report was referred: House Administration 62, Appropriations 16, Accounts 10, Ways and Means 1 |
| `<agency>` with `<department>` | 116 | The office that wrote it: the Clerk 103, the Sergeant at Arms 11, the Committee on Accounts 2 |
| `<note>` | 216 | Notes of the library. In 90 the page of the contents or the index, such as "Index, p. 1627." |
| `<subject>` | 214 | Library subjects |
| `<physicalDescription>` | 230 | Two extents: of the scan, 1,690 pages, and of the book in the library's record, 1,689 |
| `<jacketId>`, `<subType>` | 14 | Committee prints only |

- **The record is not checked by a person.** 204 say "Batch processed record: Metadata reviewed, not verified." The subject "Factory and trade waste" is on 156 of these reports. Use titles and ids, not subjects.
- **The committee and the office are missing on more than half,** so their absence says nothing.
- **Committee prints have `HPRT` and no citation, committee or serial fields** of the Serial Set kind.

Citation, volume and OCLC number of the Sergeant at Arms' accounts:

```sql
with reports as (
    from duckdata.raw.house.disbursement_scans.packages
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
)
select package_id, date_issued, regexp_extract(mods, '<citation>([^<]*)', 1) as citation,
    regexp_extract(mods, '<serialSetNumber>([^<]*)', 1) as serial_set_volume,
    regexp_extract(mods, 'type="OCLC">\(OCoLC\)([0-9]+)', 1) as oclc
from reports
where title ilike '%sergeant%at%arms%'
order by date_issued;
```

## Dates in a record

| Date | What it is |
|---|---|
| `date_issued` | GPO's date of the document. Usually the day it was referred and ordered printed |
| Exceptions | January 1 where GPO knows the year alone (7 Serial Set packages; an eighth, of 1861, has that day in its title); the last day of the period and nothing later, on 9 Serial Set reports ([six annual ones](series_and_periods.md#annual-accounts-1824-to-1931), the Sergeant at Arms' of December 1, 1906, 1987 Q2, 1989 Q1); the first day of the period, on all 14 committee prints |
| In the title | The day of referral, on most of the Serial Set. Where it disagrees with `date_issued` the title is right but for [one year](series_and_periods.md#semiannual-and-quarterly-reports-1971-to-1994) |
| `date_ingested` | When GPO put the scan online, 2021-08-11 to 2026-08-13 |
| `record_change_date` | When the record was last changed, 2024-10-12 to 2026-08-13 |
| `dd_as_at_date` | When the record file was last written, up to September 2026: later than the two above |

The format is [MODS](https://www.loc.gov/standards/mods/) of the Library of Congress; what stands in `<extension>` is GPO's own.
