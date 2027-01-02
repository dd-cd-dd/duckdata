# Scanned disbursement reports: raw data dictionary (`duckdata.raw.house.disbursement_scans.*`)

Types from [V84](../../../../incubator/V84__raw_house_disbursement_scans.sql). How files become tables: [sourcing](../../../sourcing/house/SDS_disbursement_scans.md#raw-tables). Counts are of the landing of 2027-01-01.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.disbursement_scans.listing`](#duckdatarawhousedisbursement_scanslisting) | Package, as GPO's browse pages list it | `package_id`; or `browse_path`, `row_no` | 230 |
| [`duckdata.raw.house.disbursement_scans.packages`](#duckdatarawhousedisbursement_scanspackages) | Package, with its catalogue record | `package_id` | 230 |
| [`duckdata.raw.house.disbursement_scans.files`](#duckdatarawhousedisbursement_scansfiles) | File GPO serves | `file_name` | 215,952 |
| [`duckdata.raw.house.disbursement_scans.documents`](#duckdatarawhousedisbursement_scansdocuments) | Part of a landed PDF or page text | `document_id`, `part_no` | 28,656 of 22,097 files on 2027-01-02; 109,853 files are listed |

| All tables | |
|---|---|
| Key | Within one landing: add `dd_sourced_at`. |
| Current landing | The greatest `dd_sourced_at`: of the whole table in `listing`, of each `package_id` in `packages` and `files`, of each `document_id` in `documents`. |
| Null | None. Text is `''` where GPO gives none, which no column of these rows is. |
| Joins | `listing`, `packages`, `files` by `package_id`; `files.file_name` = `documents.document_id`, with equal `sha256`. |

## Lineage columns

| Column | Type | Semantics |
|---|---|---|
| `dd_effective_date` | date | The issue date, 1824-03-19 to 1994-11-29; for a committee print the day after its period. |
| `dd_as_at_date` | timestamptz | In `listing` when the page was sent. In `packages` the `Last-Modified` of `mods.xml`, in `files` and `documents` of `premis.xml`: 2024-10-12 to 2026-09-29. |
| `dd_sourced_at` | timestamptz | Start of the run that read it, kept when a run is resumed, the same in all four tables. |

## `duckdata.raw.house.disbursement_scans.listing`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `browse_path` | varchar | Always. | Branch of the browse tree, `cdoc/101-1989-1990/hdoc/[100 - 199]`: collection, Congress with years, document class, range of numbers. `[*-*]` is an undivided class. 108 branches. |
| `row_no` | integer | Always. | Place in the branch, from 1, 296 at most. Counts documents of other subjects too, so it has gaps. |
| `package_id` | varchar | Always. | GPO's id: [what it is made of](catalogue_records.md#numbers-of-a-report). Joins the other tables. |
| `title` | varchar | Always. | Full title. In the 216 of the Serial Set followed by `;` and the name of the volume, so it is never equal to `packages.title` there. |
| `browse_line1` | varchar | Always. | First line shown: citation and title, cut off with `...`. |
| `browse_line2` | varchar | Always. | Second line shown: volume, committee if known, date. |
| `publish_date` | varchar | Always. | Date in words, `May 21, 1990`. The same day as `packages.date_issued`. |
| `pdf_file` | varchar | Always. | Path of the PDF below `https://www.govinfo.gov/content/pkg/`. |
| `pdf_size` | varchar | Always. | Size as GPO writes it, `147.6 MB`. 55 begin with `D`, `D1.0 GB`: those of 200 MB and more. Rounded; take `files.bytes`. |

## `duckdata.raw.house.disbursement_scans.packages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | As in `listing`. |
| `collection_code` | varchar | Always. | `SERIALSET` 216, the bound Congressional Serial Set; `CPRT` 14, committee prints. |
| `doc_class` | varchar | Always. | `HDOC` 131, House Document; `HMDOC` 85, House Miscellaneous Document, 1847 to 1894; `HPRT` 14, House committee print. |
| `title` | varchar | Always. | Title of the report. Holds the period covered and, in the Serial Set, mostly the date and committee of referral. Spelling as printed or catalogued, `employes [sic]`. |
| `date_issued` | date | Always. | GPO's date of the report. [Not always the day of printing](catalogue_records.md#dates-in-a-record): January 1 where only the year is known, the first day of the period for `CPRT`. |
| `page_extent` | varchar | Always. | Pages of the scan: `1690 p.`, for `CPRT` `192 digital object pages`. |
| `date_ingested` | date | Always. | When GPO put the package online: 2021-08-11 to 2026-08-13. |
| `record_change_date` | date | Always. | When the record says it was last changed: 2024-10-12 to 2026-08-13. |
| `mods` | varchar | Always. | The whole record, [MODS](https://www.loc.gov/standards/mods/) XML of 5,184 to 10,641 characters: [its fields](catalogue_records.md#what-mods-holds). |

## `duckdata.raw.house.disbursement_scans.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | As in `listing`. |
| `file_name` | varchar | Always. | `{package_id}.pdf`, `{package_id}-{number}.xml` and `.gif`. The n-th `.xml` by name is page n of the PDF; the numbers begin at 1 in committee prints, at 3 in a volume that holds one report, and further on in one that holds several: they count the pages of the volume. |
| `media_type` | varchar | Always. | `application/pdf` 230; `text/xml` 109,623, a page's text; `image/gif` 106,099, a page's thumbnail, none for committee prints. |
| `bytes` | bigint | Always. | Size. PDFs 434 KB to 1.33 GB, page texts 829 bytes to 229 KB. |
| `sha256` | varchar | Always. | Hash GPO states, lower-case hex. Four pairs of page texts share one, each of 895 or 1,212 bytes: most likely blank pages. |
| `url` | varchar | Always. | Address of the file. |

## `duckdata.raw.house.disbursement_scans.documents`

Not in the published lake, for its size: GPO serves each file at its `url`, which the clean [`documents`](clean_tables.md) has too, with the `sha256`.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The file's name, as `files.file_name`. |
| `url` | varchar | Always. | As in `files`. |
| `media_type` | varchar | Always. | `application/pdf` or `text/xml`. Thumbnails are not collected. |
| `bytes` | bigint | Always. | Size of the whole file, on each part. Do not add over parts. |
| `sha256` | varchar | Always. | Hash of the whole file, checked against GPO's. |
| `part_no` | integer | Always. | Place of the part, from 1. |
| `parts` | integer | Always. | Number of parts: 1 for a page text, 226 for a PDF of 946 MB. |
| `content` | blob | Always. | The bytes as served, at most 4 MiB a part. A page text is [ALTO](https://www.loc.gov/standards/alto/) XML in UTF-8: [reading it](reading_the_volumes.md#words-of-a-page). |
