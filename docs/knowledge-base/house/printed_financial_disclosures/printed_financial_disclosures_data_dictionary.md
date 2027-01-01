# Printed financial disclosure volumes: raw data dictionary (`duckdata.raw.house.printed_financial_disclosures.*`)

Types from [V85](../../../../incubator/V85__raw_house_printed_financial_disclosures.sql). How files become tables: [sourcing](../../../sourcing/house/FDP_printed_financial_disclosures.md#raw-tables). Counts are of the landing of 2027-01-01.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.printed_financial_disclosures.listing`](#duckdatarawhouseprinted_financial_disclosureslisting) | Package, as GPO's browse pages list it | `package_id`; or `browse_path`, `row_no` | 8 |
| [`duckdata.raw.house.printed_financial_disclosures.packages`](#duckdatarawhouseprinted_financial_disclosurespackages) | Package, with its catalogue record | `package_id` | 8 |
| [`duckdata.raw.house.printed_financial_disclosures.files`](#duckdatarawhouseprinted_financial_disclosuresfiles) | File GPO serves | `file_name` | 29,200 |
| [`duckdata.raw.house.printed_financial_disclosures.documents`](#duckdatarawhouseprinted_financial_disclosuresdocuments) | Part of a landed PDF or page text | `document_id`, `part_no` | 3,039 of 1,749 files on 2027-01-01; 14,604 files are listed |

| All tables | |
|---|---|
| Key | Within one landing: add `dd_sourced_at`. |
| Current landing | The greatest `dd_sourced_at`: of the whole table in `listing`, of each `package_id` in `packages` and `files`, of each `document_id` in `documents`. |
| Null | None. Text is `''` where GPO gives none, which no column of these rows is. |
| Joins | `listing`, `packages`, `files` by `package_id`; `files.file_name` = `documents.document_id`, with equal `sha256`. |

## Lineage columns

| Column | Type | Semantics |
|---|---|---|
| `dd_effective_date` | date | The issue date, 1983-06-21 to 1992-07-24. |
| `dd_as_at_date` | timestamptz | In `listing` when the page was sent. In `packages` the `Last-Modified` of `mods.xml`, in `files` and `documents` of `premis.xml`: April to September 2026. |
| `dd_sourced_at` | timestamptz | Start of the run that read it, kept when a run is resumed, the same in all four tables. |

## `duckdata.raw.house.printed_financial_disclosures.listing`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `browse_path` | varchar | Always. | Branch of the browse tree, `cdoc/101-1989-1990/hdoc/[100 - 199]`: collection, Congress with years, document class, range of numbers. 7 branches. |
| `row_no` | integer | Always. | Place in the branch, 10 to 86. Counts documents of other subjects too. |
| `package_id` | varchar | Always. | GPO's id: [what it is made of](../disbursement_scans/catalogue_records.md#numbers-of-a-report). Joins the other tables. |
| `title` | varchar | Always. | Full title, followed by `;` and the name of the Serial Set volume, so it is never equal to `packages.title`. |
| `browse_line1` | varchar | Always. | First line shown: citation and title, cut off with `...`. |
| `browse_line2` | varchar | Always. | Second line shown: volume, committee if known, date. |
| `publish_date` | varchar | Always. | Date in words, `July 27, 1990`. The same day as `packages.date_issued`. |
| `pdf_file` | varchar | Always. | Path of the PDF below `https://www.govinfo.gov/content/pkg/`. |
| `pdf_size` | varchar | Always. | Size as GPO writes it, `D687.8 MB`, all eight with the `D` of files of 200 MB and more. Rounded; take `files.bytes`. |

## `duckdata.raw.house.printed_financial_disclosures.packages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | As in `listing`. |
| `collection_code` | varchar | Always. | `SERIALSET`, the bound Congressional Serial Set. |
| `doc_class` | varchar | Always. | `HDOC`, House Document. |
| `title` | varchar | Always. | Title of the volume: calendar year reported and, for all but one, date and committee of referral. The number of volumes is missing for 1988 and 1989: [all eight](volumes_and_coverage.md#the-eight-volumes). |
| `date_issued` | date | Always. | GPO's date of the report. January 1, 1988 for the volume of 1987, whose cover has June 27, 1988. |
| `page_extent` | varchar | Always. | Pages of the scan: `1700 p.`. |
| `date_ingested` | date | Always. | When GPO put the package online: 2026-03-14 to 2026-03-31. |
| `record_change_date` | date | Always. | When the record says it was last changed: 2026-04-11 to 2026-07-16. |
| `mods` | varchar | Always. | The whole record, [MODS](https://www.loc.gov/standards/mods/) XML of 8,989 to 10,176 characters: [its fields](../disbursement_scans/catalogue_records.md#what-mods-holds). |

## `duckdata.raw.house.printed_financial_disclosures.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | As in `listing`. |
| `file_name` | varchar | Always. | `{package_id}.pdf`, `{package_id}-{number}.xml` and `.gif`. The n-th `.xml` by name is page n of the PDF; the numbers begin at 3, and at 231 for the volume of 1982, which is bound behind other documents. |
| `media_type` | varchar | Always. | `application/pdf` 8; `text/xml` 14,596, a page's text; `image/gif` 14,596, a page's thumbnail. |
| `bytes` | bigint | Always. | Size. PDFs 561 to 850 MB, page texts 1,008 bytes to 177 KB. |
| `sha256` | varchar | Always. | Hash GPO states, lower-case hex. No two files share one. |
| `url` | varchar | Always. | Address of the file. |

## `duckdata.raw.house.printed_financial_disclosures.documents`

Not in the published lake, for its size: GPO serves each file at its `url`, which the clean [`documents`](clean_tables.md) has too, with the `sha256`.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The file's name, as `files.file_name`. |
| `url` | varchar | Always. | As in `files`. |
| `media_type` | varchar | Always. | `application/pdf` or `text/xml`. Thumbnails are not collected. |
| `bytes` | bigint | Always. | Size of the whole file, on each part. Do not add over parts. |
| `sha256` | varchar | Always. | Hash of the whole file, checked against GPO's. |
| `part_no` | integer | Always. | Place of the part, from 1. |
| `parts` | integer | Always. | Number of parts: 1 for a page text, 203 for a PDF of 850 MB. |
| `content` | blob | Always. | The bytes as served, at most 4 MiB a part. A page text is [ALTO](https://www.loc.gov/standards/alto/) XML in UTF-8: [reading it](reading_the_volumes.md#finding-a-member). |
