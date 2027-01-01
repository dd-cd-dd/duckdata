# Report of the Secretary of the Senate: clean tables data dictionary (`duckdata.data.senate.disbursements.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V91](../../../../incubator/V91__data_senate_disbursements.sql). Counts are of 2027-01-01. Those marked † grow while the scans land.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.disbursements`) |
|---|---|---:|---|
| [`duckdata.data.senate.disbursements.reports`](#duckdatadatasenatedisbursementsreports) | One row per report: `report_id` | 221 | `packages`, `report_files` |
| [`duckdata.data.senate.disbursements.report_parts`](#duckdatadatasenatedisbursementsreport_parts) | One row per PDF: `document_id`; also `url` | 296 | `package_files`, `packages`, `report_files`, `documents` |
| [`duckdata.data.senate.disbursements.pages`](#duckdatadatasenatedisbursementspages) | One row per page of a PDF: (`document_id`, `page_no`) | 176,041 † | `documents` |
| [`duckdata.data.senate.disbursements.documents`](#duckdatadatasenatedisbursementsdocuments) | One row per file landed: `document_id` | 10,312 † | `documents` |
| [`duckdata.data.senate.disbursements.scanned_pages`](#duckdatadatasenatedisbursementsscanned_pages) | One row per page text landed: `document_id`; also (`package_id`, `page_no`) | 10,178 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.scanned_words`](#duckdatadatasenatedisbursementsscanned_words) | One row per word: (`document_id`, `word_no`) | 6,614,825 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.scanned_layout`](#duckdatadatasenatedisbursementsscanned_layout) | One row per box: (`document_id`, `box_no`) | 1,869,441 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.files`](#duckdatadatasenatedisbursementsfiles) | One row per file GPO records: `document_id`; also `url` | 114,868 | `package_files`, `documents` |
| [`duckdata.data.senate.disbursements.catalogue_fields`](#duckdatadatasenatedisbursementscatalogue_fields) | One row per value of a record: (`package_id`, `field_no`) | 39,994 | `packages` |
| [`duckdata.data.senate.disbursements.senate_documents`](#duckdatadatasenatedisbursementssenate_documents) | One row per PDF of a Senate document: `url`; also (`browse_path`, `browse_row_no`) | 26,158 | `senate_documents` |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages` and the three `scanned_` tables take in the files landed since the last build. The other five are replaced whole, together. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). What they say here is in the last table. |

## `duckdata.data.senate.disbursements.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | The govinfo package to read it in: of its first volume, if it has two. `GPO-CDOC-119sdoc8`, `SERIALSET-01278_00_00-055-0054-0000`. The same in every build, unless GPO adds a signed report or a first volume. |
| `citation` | varchar | Always. | `S. Doc. 119-8`. **No key:** to 1905 two sessions of a Congress can share one, and nine are two reports each. Joins `senate_documents.citation`. |
| `congress` | integer | Always. | Congress it was sent to. |
| `session` | integer | Always. | Session of the Congress. 0 is a special session of the Senate, one report; two reports of the 67th Congress have 4. |
| `document_kind_code` | varchar | Always. | `SDOC` 155, `SMDOC` 63, `SEDOC` 2, `SRPT` 1. |
| `document_kind_name` | varchar | Always. | In the same order: `Senate Document`, `Senate Miscellaneous Document`, `Senate Executive Document`, `Senate Report`. |
| `document_no` | integer | Always. | Number in its series, which began anew each session to 1905 at least. |
| `title` | varchar | Always. | As GPO catalogues it; long for scans, with what the Senate did with it. |
| `report_kind` | varchar | Always. | `receipts and expenditures` 131, `property` 41, `contingent fund` 31, `staff` 13, `other` 4, `index` 1. Read from the title: [kinds](clean_tables.md#kinds). |
| `has_property` | boolean | Always. | Whether the title names a list of the property in the Secretary's hands. True on 47, 41 of them nothing else. |
| `period_start` | date | 217. Null where neither title nor report says. | First day covered. Ours where `period_basis` is `year ending` or `year`: [periods](clean_tables.md#periods). |
| `period_end` | date | 217: the same. | Last day covered; the day itself for a list of property. |
| `period_basis` | varchar | 217: the same. | How it is stated: `dates` 129, `day` 41, `year ending` 27, `year` 19, `month` 1. [What each means](clean_tables.md#periods). |
| `period_source` | varchar | 217: the same. | Where: `title` 192, `page 1` 20, `page 2` 4, `page 3` 1. |
| `issue_date` | date | Always. | GPO's date of issue. Read it with `issue_date_basis`. |
| `issue_date_basis` | varchar | Always. | `day` 165, `period end` 42, `year` 14. `year`: only the year is known, and the date is January 1. `period end`: the date is the last day covered, and may stand in for the day of issue. |
| `page_count` | integer | Null where it is no scan and a PDF has not landed. | Pages of its counted PDFs. |
| `package_count` | integer | Always. | govinfo packages that hold it or a part of it: 1, or 2 on 8 reports. |
| `details_url` | varchar | Always. | Its page on govinfo. |
| `senate_period` | varchar | 31. Null for reports before 2011. | Period as the Senate's page writes it. |
| `senate_details_url` | varchar | 31. Null for reports before 2011. | Link of the Senate's page to govinfo. |

## `duckdata.data.senate.disbursements.report_parts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name of the PDF; joins `documents`, `pages` and `files`. |
| `report_id` | varchar | Always. | Joins `reports`. |
| `package_id` | varchar | Always. | govinfo package the file is in; joins `files` and `catalogue_fields`. |
| `edition` | varchar | Always. | `scan` 191, `signed report` 93, `congressional series` 12. The congressional series has second editions of seven signed reports. |
| `part_no` | integer | 83. | As GPO names it, 1 or 2. **Eight scans named 1 [hold both parts](clean_tables.md#rules).** |
| `is_counted` | boolean | Always. | True for the PDFs that together hold the report once. |
| `is_landed` | boolean | Always. | Whether the lake has the file, as GPO now records it. |
| `page_count` | integer | Null until the PDF has landed. | Pages of the PDF. |
| `scan_page_count` | integer | 191. Null if it is no scan. | Pages GPO has a machine-read text of. Equal to the pages of the PDF, which the build checks. |
| `scan_pages_landed` | integer | 191. Null if it is no scan. | Those of them in `scanned_pages`. |
| `text_status` | varchar | Null until it lands. | `text`: every page has some; `partial`: a blank page or more; `none`; `unreadable`. |
| `url` | varchar | Always. | The PDF on govinfo. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, by GPO's record. |
| `serial_set_no` | varchar | 191. Null if it is no scan. | Volume of the Congressional Serial Set scanned: 12670-2. |
| `serial_set_title` | varchar | 191. Null if it is no scan. | That volume's title. |
| `package_title` | varchar | Always. | Title of the package. Another than `reports.title` in a second edition or volume. |
| `package_issue_date` | date | Always. | GPO's date of issue of this edition. |
| `senate_label` | varchar | 93: all signed reports. | Link on the Senate's page: Full Report, Part I or Part II. |
| `senate_file_size` | varchar | 93: the same. | Size as that page writes it, `6.3 MB`. |
| `cover_document_id` | varchar | 12: all of the congressional series. | GPO's web page for the PDF, in files. For the congressional series only. |
| `cover_text` | varchar | Null where `cover_document_id` is, and until it has landed. | What that page says: title page, period, day tabled. Not the report. |
| `catalogue_url` | varchar | Always. | The package's catalogue record (MODS), all in `catalogue_fields`. |

## `duckdata.data.senate.disbursements.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; joins `report_parts`. |
| `page_no` | integer | Always. | Page of the PDF, from 1; not the number printed on it. |
| `page_text` | varchar | Always. | In the order of the file; '' for a page without text. |

## `duckdata.data.senate.disbursements.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name on govinfo, or `report_secsen.htm`, the Senate's page. |
| `url` | varchar | Always. | Where the file is served. |
| `media_type` | varchar | Always. | `application/pdf`, `text/xml` or `text/html`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file. |
| `page_count` | integer | Null if it is no PDF. | Pages of the PDF. |
| `text_page_count` | integer | Null if it is no PDF. | Those with text. |
| `text_status` | varchar | Always. | `text`: every page has some; `partial`; `none`; `unreadable`; `not_pdf`: a page text, a cover page or the Senate's own page. |

## `duckdata.data.senate.disbursements.scanned_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the text is from; joins `files` and `scanned_words`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `pdf_document_id` | varchar | Always. | PDF of the scan; joins, with `page_no`, pages, and `report_parts`. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `page_text` | varchar | Always. | A line per line read, a blank one between blocks; '' if nothing was read. |
| `word_count` | integer | Always. | Words read; 0 for a blank page or one taken for a picture. |
| `mean_confidence` | double | Null where no word was read. | Mean of `scanned_words.confidence`, 0 to 1. |
| `width_px` | integer | Always. | Width of the page image. |
| `height_px` | integer | Always. | Height of the page image. |
| `ocr_software` | varchar | Always. | Program that read the page, with its version: ABBYY FineReader 11, Tesseract 4 or 5. |
| `ocr_date` | date | Null where the file does not say. | Day it was read. |
| `image_file` | varchar | Null where the file does not say. | Image it was read from, as the file names it. |

## `duckdata.data.senate.disbursements.scanned_words`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the word is from; joins `scanned_pages`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `word_no` | integer | Always. | Place of the word in the file, from 1: block by block, not row by row. |
| `line_box_no` | integer | Always. | Line it is in: `box_no` in `scanned_layout`. |
| `word` | varchar | Always. | As read, marks included. |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the word. |
| `height_px` | integer | Always. | Height of the word. |
| `confidence` | double | Always. | How sure the software was, 0 to 1. [Not correctness](older_reports.md#how-good-the-text-is). |
| `style` | varchar | Null for plain. | `subscript`, `superscript`. |
| `hyphen_part` | integer | Null for a whole word. | 1 or 2: half of a word broken over two lines. |
| `whole_word` | varchar | The same. | The broken word put together. |
| `has_hyphen` | boolean | Always. | Whether a hyphen follows at the line's end; word is without it. |

## `duckdata.data.senate.disbursements.scanned_layout`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the box is from; joins `scanned_pages`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `box_no` | integer | Always. | Place of the box in the file, from 1; a box comes before those in it. |
| `parent_box_no` | integer | Null for the margins and the print space. | Box it is in. |
| `box_kind` | varchar | Always. | As [ALTO](https://www.loc.gov/standards/alto/) names it: `TextLine`, `TextBlock`, `ComposedBlock`, `GraphicalElement`, `Illustration`, `PrintSpace` and the four margins. |
| `block_type` | varchar | Null where not said. | As sent: `container`, `table`, `separatorsBox`. |
| `language` | varchar | Null where the file does not say. | Language the block was read in, `en-US`. |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the box. |
| `height_px` | integer | Always. | Height of the box. |
| `polygon` | varchar | Null for a rectangle. | Corners of a block that is no rectangle, as sent. |

## `duckdata.data.senate.disbursements.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name, unique on govinfo. |
| `package_id` | varchar | Always. | govinfo package it is in. |
| `file_kind` | varchar | Always. | `page text` 57,280, `page thumbnail` 57,280, `pdf` 296, `cover page` 12. |
| `page_no` | integer | 114,560. Null for a PDF and a cover page. | Page of the PDF, from 1: the rank of the image's number in the package. |
| `volume_image_no` | integer | 114,560. Null as `page_no` is. | Number of the page's image in the bound volume. |
| `url` | varchar | Always. | The file on govinfo. |
| `media_type` | varchar | Always. | `application/pdf`, `text/html`, `text/xml` or `image/gif`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, as GPO states it. |
| `format_code` | varchar | Always. | [PRONOM](https://www.nationalarchives.gov.uk/PRONOM/) key: `fmt/101` 57,280, `fmt/4` 57,280, `fmt/477` 191, `fmt/20` 84, `fmt/276` 19, `fmt/96` 12, `fmt/18` 2. |
| `format_name` | varchar | Always. | The format in words. |
| `signer` | varchar | 296. Null for a file without a signature, all but PDFs. | Who signed the file. |
| `gpo_object_id` | varchar | Always. | GPO's id of this version of the file. |
| `is_landed` | boolean | Always. | Whether the lake has the file, as GPO now records it. |

## `duckdata.data.senate.disbursements.catalogue_fields`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins `report_parts` and files. |
| `field_no` | integer | Always. | Place of the value in the record, from 1. |
| `field_path` | varchar | Always. | Element, by the names of [MODS](https://www.loc.gov/standards/mods/) below `mods`: `relatedItem/titleInfo/title`. |
| `field_position` | varchar | Always. | The same with numbers, to tell repeats: `relatedItem[3]/titleInfo[1]/title[1]`. |
| `attribute` | varchar | 16,539. Null for the element's text. | Attribute the value is of. |
| `value` | varchar | Always. | As sent, without the spaces around it. `''` on 34 attributes that GPO sends empty. |

## `duckdata.data.senate.disbursements.senate_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `url` | varchar | Always. | The PDF on govinfo. |
| `package_id` | varchar | Always. | govinfo package; recent ones have a PDF per part. |
| `report_id` | varchar | 202. Null for a document that is none of them. | Joins `reports`: 196 of them. Signed reports are not in GPO's list, their second editions are. |
| `citation` | varchar | 24,146. Null for front matter and indexes, which have no number. | `S. Doc. 98-28`, `S. Mis. Doc.`, `S. Ex. Doc.`; on 16 rows a document of the House. `Senate Document 116-13` and `S. Doc 117-12` are written like the others. |
| `part` | varchar | 71. Null for others. | Of a document in several PDFs, as written: `Volume 10 Part 3`, `Part II`. |
| `title` | varchar | Always. | As GPO lists it, without the number and the volume of the Serial Set. `: ` where GPO writes `:;` before a subtitle. |
| `serial_set_volume` | varchar | 25,817. Null if made digital. | Bound volume scanned, number and title. |
| `congress` | integer | Always. | Congress it is listed under. The citation says another on one row: `S. Doc. 1-38`, listed under the 101st. |
| `congress_start_year` | integer | Always. | Year that Congress began, as listed. |
| `congress_end_year` | integer | Always. | Year it ended, as listed. |
| `document_kind_code` | varchar | Always. | `SDOC` 17,079, `SEDOC` 4,664, `SMDOC` 4,415. |
| `document_kind_name` | varchar | Always. | In the same order: `Senate Document`, `Senate Executive Document`, `Senate Miscellaneous Document`. |
| `publish_date` | date | Always. | GPO's date; January 1 or a period's end where the day is not known. |
| `pdf_mib` | double | Always. | Size of the PDF in MiB, as listed: rounded to a tenth of its unit. Within 4% of the bytes, on the 202 rows that are in `files` too. |
| `browse_path` | varchar | Always. | Where GPO's list has it: Congress, kind, range of numbers. |
| `browse_row_no` | integer | Always. | Its place there, from 1. |

## Lineage columns

`dd_sourced_at` is the start of the scrape that landed the row.

| Table | `dd_effective_date` | `dd_as_at_date` |
|---|---|---|
| `reports` | issue_date: of the edition to read. | When GPO last changed the package's catalogue record. |
| `report_parts` | package_issue_date. | When GPO last changed the record the file is in. |
| `pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `documents` | GPO's date of issue; the day read for the Senate's page. | When GPO last changed the record the file is in. |
| `scanned_pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_words` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_layout` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `files` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `catalogue_fields` | GPO's date of issue of the package. | When GPO last changed the record. |
| `senate_documents` | publish_date. | When GPO's list was read: it says no more. |
