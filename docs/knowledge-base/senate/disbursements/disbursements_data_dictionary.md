# Report of the Secretary of the Senate: raw data dictionary (`duckdata.raw.senate.disbursements.*`)

Types from [V90](../../../../incubator/V90__raw_senate_disbursements.sql). How files become tables: [sourcing](../../../sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md#raw-tables). Counts are of the landing of 2027-01-01.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.senate.disbursements.report_files`](#duckdatarawsenatedisbursementsreport_files) | PDF on the Senate's page | `package_id`, `file_label`; or `url` | 93, of 31 reports |
| [`duckdata.raw.senate.disbursements.senate_documents`](#duckdatarawsenatedisbursementssenate_documents) | PDF of a Senate document on govinfo | `pdf_file`; or `browse_path`, `row_no` | 26,158, of 26,102 packages |
| [`duckdata.raw.senate.disbursements.packages`](#duckdatarawsenatedisbursementspackages) | Package of a report on govinfo | `package_id` | 229 |
| [`duckdata.raw.senate.disbursements.package_files`](#duckdatarawsenatedisbursementspackage_files) | File of a package | `file_name` | 114,868 |
| [`duckdata.raw.senate.disbursements.documents`](#duckdatarawsenatedisbursementsdocuments) | Part of a file | `document_id`, `part_no` | Grows while the scans are read |

| All tables | |
|---|---|
| Key | Within one landing: add `dd_sourced_at`. |
| Current landing | The greatest `dd_sourced_at`: of the whole table in `report_files` and `senate_documents`, of each `package_id` in `packages` and `package_files`, of each `document_id` in `documents`. |
| Null | Only `signer` can be null. |
| Joins | `package_id` in the first four; `file_name` is `document_id`; `sha256` in the last two. |

## Lineage columns

| Column | Type | Semantics |
|---|---|---|
| `dd_effective_date` | date | Day of issue: `dateIssued` of GPO's record; in `senate_documents`, `publish_date` as a date. January 1 or the end of the period where GPO had no day. Of the Senate's page, the day it was read. |
| `dd_as_at_date` | timestamptz | When GPO last changed the record (for a file, the PREMIS record). For the two lists, when they were read. |
| `dd_sourced_at` | timestamptz | Start of the run that read it. |

## `duckdata.raw.senate.disbursements.report_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | `GPO-CDOC-119sdoc8`: Congress and number of the Senate document. Joins `packages`. |
| `period` | varchar | Always. | Half-year, as written: `April 1, 2026 to September 30, 2026`. |
| `details_url` | varchar | Always. | govinfo's page about the report. |
| `file_label` | varchar | Always. | `Full Report`, `Part I`, `Part II`: 31 each. The parts are the whole again. |
| `url` | varchar | Always. | Address of the PDF. Joins `package_files.url`. |
| `file_size` | varchar | Always. | Rounded, as written: `12 MB`. |

## `duckdata.raw.senate.disbursements.senate_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `browse_path` | varchar | Always. | Place in GPO's list: `024th Congress (1835-1837)/SDOC/[200 - 299]`. `SDOC` Senate documents, 17,079 rows, 1817 to 2026; `SMDOC` miscellaneous documents, 4,415, 1847 to 1897; `SEDOC` executive documents, 4,664, 1826 to 1986. |
| `row_no` | integer | Always. | Place in `browse_path` from 1, up to 360. |
| `package_id` | varchar | Always. | `SERIALSET-` a scan, `CDOC-` a digital document. Repeats where a package has several PDFs, up to 37. Joins `packages` for the reports; the `GPO-CDOC-` ones are not in this list. |
| `title` | varchar | Always. | Title; for a scan a semicolon and the volume of the Serial Set follow. |
| `document` | varchar | Always. | Number and title: `S. Doc. 24-233 - Resolutions of ...`. Kinds: `S. Doc.`, `S. Mis. Doc.`, `S. Ex. Doc.`. An index has no number. |
| `publish_date` | varchar | Always. | As written: `March 10, 1836`. As a date: `dd_effective_date`. |
| `pdf_file` | varchar | Always. | Address below `https://www.govinfo.gov/content/pkg/`. |
| `pdf_size` | varchar | Always. | Rounded: `955.9 KB`. On 1,205 rows a `D` precedes it, `D471.5 MB`: exactly those of 200 MB or more. |

## `duckdata.raw.senate.disbursements.packages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | `GPO-CDOC-` 31, `CDOC-` 7, `SERIALSET-` 191. [The three kinds](../../../sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md#the-packages). |
| `url` | varchar | Always. | Address of the record. |
| `mods` | varchar | Always. | GPO's catalogue record, [MODS](https://www.loc.gov/standards/mods/) XML, 4 to 19 KB: title with the period, document number, Congress, session, `dateIssued`, `extent` (pages; missing in some), titles of the parts. |

## `duckdata.raw.senate.disbursements.package_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Joins `packages`. |
| `file_name` | varchar | Always. | Unique on govinfo. `...-0279.xml`: text of a scanned page, by the number of the volume's image, not of the page. |
| `url` | varchar | Always. | Address of the file. |
| `media_type` | varchar | Always. | `application/pdf` 296, `text/xml` 57,280, `image/gif` 57,280, `text/html` 12. |
| `bytes` | bigint | Always. | Size. PDFs 25.57 GB, texts 5.43 GB, thumbnails 0.57 GB. |
| `sha256` | varchar | Always. | Hash GPO states, lower-case hex. |
| `format_key` | varchar | Always. | [PRONOM](https://www.nationalarchives.gov.uk/PRONOM/) key: `fmt/477` PDF/A, the 191 scans; `fmt/20` PDF 1.6, 84; `fmt/276` PDF 1.7, 19; `fmt/18` PDF 1.4, 2; `fmt/101` XML; `fmt/4` GIF; `fmt/96` HTML. |
| `format_note` | varchar | Always. | Its name: `Acrobat PDF 1.7 - Portable Document Format`. |
| `signer` | varchar | PDFs only; null on others. | Who signed it: `Superintendent of Documents <pkisupport@gpo.gov>`, on all 296. |
| `object_id` | varchar | Always. | GPO's identifier of this version: `D09002ee1e33e1a70`. |

## `duckdata.raw.senate.disbursements.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | `package_files.file_name`, or `report_secsen.htm`, the Senate's page. |
| `url` | varchar | Always. | Address it was read from. |
| `media_type` | varchar | Always. | As in `package_files`, without `image/gif`, which is not collected. |
| `bytes` | bigint | Always. | Size of the whole file, on each part. |
| `sha256` | varchar | Always. | Hash of the whole file, on each part. Equal to that of `package_files`. |
| `part_no` | integer | Always. | Place of the part, from 1. |
| `parts` | integer | Always. | Parts of the file: 1 to 200 or so, of at most 4 MiB. |
| `content` | blob | Always. | The bytes of the part. For `text/xml`, [ALTO](https://www.loc.gov/standards/alto/): blocks, lines and words with place (pixels) and confidence `WC`, 0 to 1. |
