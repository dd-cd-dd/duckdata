# Scanned disbursement reports of the House: clean data dictionary (`duckdata.data.house.disbursement_scans.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V86](../../../../incubator/V86__data_house_disbursement_scans.sql). Counts are of 2027-01-02. Those marked † grow while the scans land.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.disbursement_scans`) |
|---|---|---:|---|
| [`duckdata.data.house.disbursement_scans.volumes`](#duckdatadatahousedisbursement_scansvolumes) | One row per scanned report: `package_id` | 230 | `packages`, `listing`, `files`, `documents` |
| [`duckdata.data.house.disbursement_scans.pages`](#duckdatadatahousedisbursement_scanspages) | One row per page of a PDF: (`document_id`, `page_no`) | 46,693 † | `documents` |
| [`duckdata.data.house.disbursement_scans.documents`](#duckdatadatahousedisbursement_scansdocuments) | One row per file landed: `document_id` | 22,097 † | `documents` |
| [`duckdata.data.house.disbursement_scans.scanned_pages`](#duckdatadatahousedisbursement_scansscanned_pages) | One row per page text landed: `document_id`; also (`package_id`, `page_no`) | 22,069 † | `documents`, `files` |
| [`duckdata.data.house.disbursement_scans.scanned_words`](#duckdatadatahousedisbursement_scansscanned_words) | One row per word: (`document_id`, `word_no`) | 11,964,335 † | `documents`, `files` |
| [`duckdata.data.house.disbursement_scans.scanned_layout`](#duckdatadatahousedisbursement_scansscanned_layout) | One row per box: (`document_id`, `box_no`) | 4,998,765 † | `documents`, `files` |
| [`duckdata.data.house.disbursement_scans.files`](#duckdatadatahousedisbursement_scansfiles) | One row per file GPO has: `document_id`; also `url` | 215,952 | `files`, `documents` |
| [`duckdata.data.house.disbursement_scans.listing`](#duckdatadatahousedisbursement_scanslisting) | One row per package listed: `package_id`; also (`browse_path`, `browse_row_no`) | 230 | `listing` |
| [`duckdata.data.house.disbursement_scans.catalogue_fields`](#duckdatadatahousedisbursement_scanscatalogue_fields) | One row per value of a record: (`package_id`, `field_no`) | 36,592 | `packages` |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages` and the three `scanned_` tables take in the files landed since the last build. The other four are replaced whole, together. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). What they say here is in the last table. |

## `duckdata.data.house.disbursement_scans.volumes`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package, stable; joins every other table here, and is the id in GPO's API. `SERIALSET-12948_02_00-002-0155-0000`, `CPRT-91HPRT32075`. |
| `collection_code` | varchar | Always. | `SERIALSET` 216, `CPRT` 14. The Congressional Serial Set, or committee prints. |
| `title` | varchar | Always. | As GPO catalogues it, with what the House did with it. |
| `report_kind` | varchar | Always. | `clerk` 165, `staff_list` 27, `sergeant_at_arms` 21, `single_matter` 17. Whose account, read from the title: [kinds](clean_tables.md#kinds). |
| `period_start` | date | 155 of 230. Null where the title does not say. | First day covered. Ours where `period_basis` is `year_ending`, `fiscal_year` or `year`; null too where it is `to_a_day`: [periods](clean_tables.md#periods). |
| `period_end` | date | 159 of 230. Null where the title does not say. | Last day covered. Ours where `period_basis` is `fiscal_year` or `year`; can then be after `issue_date`. |
| `period_basis` | varchar | 159 of 230. | `dates` 93, `year_ending` 29, `year` 22, `fiscal_year` 11, `to_a_day` 4. [What each means](clean_tables.md#periods). |
| `period_source` | varchar | 159 of 230. | `title` 151, `catalogue` 8. `catalogue`: GPO's list of what the bound volume holds. |
| `congress` | integer | Always. | Congress it was printed for. |
| `session` | integer | Always. | Session of the Congress. |
| `citation` | varchar | 216 of 230. Null for a committee print. | H. Doc. 99-76; no key, as numbers begin anew. |
| `document_kind_code` | varchar | Always. | `HDOC` 131, `HMDOC` 85, `HPRT` 14. |
| `document_kind_name` | varchar | Always. | `House Document` 131, `House Miscellaneous Document` 85, `House Committee Print` 14. |
| `document_no` | integer | 216 of 230. Null for a committee print. | Number in its series, which begins anew. |
| `jacket_no` | varchar | 14 of 230. Null but for a committee print. | GPO's number of the print job. |
| `serial_set_no` | varchar | 216 of 230. Null for a committee print. | Bound volume of the Serial Set: `12948-2`. |
| `serial_set_title` | varchar | 216 of 230. Null for a committee print. | That volume's name. |
| `committee_name` | varchar | 89 of 230. Null where GPO names none. | Committee it went to or is from. |
| `issue_date` | date | Always. | GPO's date of issue: see issue_date_basis. |
| `issue_date_basis` | varchar | Always. | `day` 200, `period_start` 14, `period_end` 9, `year` 7. `year`: only the year is known, the date is January 1. `period_start`, all the committee prints: GPO dates them by the first day covered. `period_end`: the date is the last day covered and the title has not that day: it stands in for the day of printing. |
| `title_date` | date | 201 of 230. Null where it has none. | Day the House took it up, in the title. |
| `page_count` | integer | Always. | Pages, as the catalogue and the page texts agree. |
| `pdf_page_count` | integer | 28 of 230 †. Null until it lands. | Pages in the PDF, which should be as many. |
| `is_listed` | boolean | Always. | Whether GPO's list still has it. |
| `is_pdf_landed` | boolean | Always. † | Whether the lake has the PDF, as GPO now records it: pages has its text. |
| `are_page_texts_landed` | boolean | Always. † | Whether scanned_pages has every page. |
| `page_texts_landed` | integer | Always. † | Pages that scanned_pages has: 0 to page_count. |
| `text_page_share` | double | 28 of 230 †. Null until it lands. | Share of the PDF's pages with any text, 0 to 1. The rest are mostly blank. |
| `garbled_word_share` | double | 28 of 230 †. Null until it lands or without words. | Share of the words in the PDF's text that have five consonants in a row (`x` and `y` not counted) or the same vowel three times, as `ccccsccecscccs` for a line of dots. 0.002 is a good reading, 0.04 a bad one: [how well it was read](clean_tables.md#how-well-a-volume-was-read). |
| `mean_confidence` | double | 41 of 230 †. Null until page texts land. | Mean of `scanned_words.confidence`, 0 to 1. Two programs read the scans, each with a scale of its own. |
| `pdf_document_id` | varchar | Always. | File name of the PDF; joins documents and pages. |
| `pdf_url` | varchar | Always. | The PDF on govinfo. |
| `pdf_bytes` | bigint | Always. | Size of the PDF. |
| `details_url` | varchar | Always. | Its page on govinfo. |
| `ingested_date` | date | Always. | Day GPO took the scan in. |
| `record_changed_date` | date | Always. | Day GPO last changed the record, as the record says. |

## `duckdata.data.house.disbursement_scans.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; pdf_document_id in volumes. |
| `page_no` | integer | Always. | Page of the PDF, from 1; not the number printed on it. |
| `page_text` | varchar | Always. | In the order of the file; `''` for a page without text. |

## `duckdata.data.house.disbursement_scans.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name on govinfo; joins files. |
| `url` | varchar | Always. | Where the file is served. |
| `media_type` | varchar | Always. | application/pdf or text/xml. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file. |
| `page_count` | integer | 28 of 22,097 †. Null if it is no PDF. | Pages of the PDF. |
| `text_page_count` | integer | 28 of 22,097 †. Null if it is no PDF. | Those with text. |
| `text_status` | varchar | Always. | Of PDFs: `text`, every page has some; `partial`, a blank page or more; `none`; `unreadable`. `not_pdf`: a page text. So far `not_pdf` 22,069, `partial` 27, `text` 1 †. |

## `duckdata.data.house.disbursement_scans.scanned_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the text is from; joins files and scanned_words. |
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `pdf_document_id` | varchar | Always. | PDF of the scan; joins, with page_no, pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `page_text` | varchar | Always. | A line per line read, a blank one between blocks; `''` if nothing was read. |
| `word_count` | integer | Always. | Words read; 0 for a blank page or one taken for a picture. |
| `mean_confidence` | double | 21,922 of 22,069 †. Null where no word was read. | Mean of scanned_words.confidence, 0 to 1. |
| `width_px` | integer | Always. | Width of the page image. |
| `height_px` | integer | Always. | Height of the page image. |
| `ocr_software` | varchar | Always. | What read the page, with its version. So far `tesseract 5.1.0` 14,696, `ABBYY FineReader Engine 11` 2,862, `ABBYY FineReader Engine 12` 2,622, `tesseract 4.1.1` 1,889 †. |
| `ocr_date` | date | 5,484 of 22,069 †. Null where the file does not say. | Day it was read. |
| `image_file` | varchar | 14,696 of 22,069 †. Null where it does not. | Image it was read from, as the file names it. |

## `duckdata.data.house.disbursement_scans.scanned_words`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the word is from; joins scanned_pages. |
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `word_no` | integer | Always. | Place of the word in the file, from 1: block by block, not row by row. |
| `line_box_no` | integer | Always. | Line it is in: box_no in scanned_layout. |
| `word` | varchar | Always. | As read, marks included. |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the word. |
| `height_px` | integer | Always. | Height of the word. |
| `confidence` | double | Always. | How sure the software was, 0 to 1. |
| `style` | varchar | 11,410 of 11,964,335 †. Null for plain. | As sent. So far `superscript` 9,340, `subscript` 2,070 †. |
| `hyphen_part` | integer | 17,982 of 11,964,335 †. Null for a whole word. | 1 or 2: half of a word broken over two lines. |
| `whole_word` | varchar | 17,982 of 11,964,335 †. Null for a whole word. | The broken word put together. |
| `has_hyphen` | boolean | Always. | Whether a hyphen follows at the line's end; word is without it. |

## `duckdata.data.house.disbursement_scans.scanned_layout`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the box is from; joins scanned_pages. |
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `box_no` | integer | Always. | Place of the box in the file, from 1; a box comes before those in it. |
| `parent_box_no` | integer | 4,955,122 of 4,998,765 †. Null for the margins and the print space. | Box it is in. |
| `box_kind` | varchar | Always. | As ALTO names it. So far `TextLine` 2,606,932, `GraphicalElement` 1,169,851, `TextBlock` 705,763, `ComposedBlock` 451,338, `PrintSpace` 22,002, `Illustration` 21,238, `BottomMargin` 5,463, `RightMargin` 5,394, `TopMargin` 5,394, `LeftMargin` 5,390 †. |
| `block_type` | varchar | 8,457 of 4,998,765 †. Null where not said. | As sent. So far `container` 6,325, `table` 1,291, `separatorsBox` 841 †. |
| `language` | varchar | 211,917 of 4,998,765 †. Null where the file does not say. | Language a block was read in. So far `en-US` 211,917 †. |
| `is_corrected` | boolean | Always. | Whether the file marks the box as corrected by hand (CS). |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the box. |
| `height_px` | integer | Always. | Height of the box. |
| `polygon` | varchar | 24,054 of 4,998,765 †. Null for the others. | Corners of a block that is no rectangle, as sent. |

## `duckdata.data.house.disbursement_scans.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name, unique on govinfo. |
| `package_id` | varchar | Always. | govinfo package it is in. |
| `file_kind` | varchar | Always. | `page_text` 109,623, `page_thumbnail` 106,099, `pdf` 230. |
| `page_no` | integer | 215,722 of 215,952. Null for a PDF. | Page of the PDF, from 1. |
| `volume_image_no` | integer | 215,722 of 215,952. Null for a PDF. | Number of the page's image in the bound volume. |
| `url` | varchar | Always. | The file on govinfo. |
| `media_type` | varchar | Always. | `text/xml` 109,623, `image/gif` 106,099, `application/pdf` 230. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, as GPO states it. |
| `is_landed` | boolean | Always. † | Whether the lake has the file, as GPO now records it. |

## `duckdata.data.house.disbursement_scans.listing`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `title` | varchar | Always. | As listed: with the Serial Set volume after it, but for committee prints. |
| `browse_line1` | varchar | Always. | Heading shown: citation and title, cut at about 200 characters. |
| `browse_line2` | varchar | Always. | Caption shown: Serial Set volume, committee, date. |
| `publish_date` | date | Always. | GPO's date of issue: issue_date in volumes. |
| `pdf_url` | varchar | Always. | The PDF on govinfo. |
| `pdf_mib` | double | Always. | Size of the PDF in MiB, as listed: rounded to a tenth of its unit. |
| `browse_path` | varchar | Always. | Where GPO's list has it: Congress, kind, range of numbers. |
| `browse_row_no` | integer | Always. | Its place there, from 1. |

## `duckdata.data.house.disbursement_scans.catalogue_fields`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `field_no` | integer | Always. | Place of the value in the record, from 1. |
| `field_path` | varchar | Always. | Element below mods, by name: relatedItem/titleInfo/title. |
| `field_position` | varchar | Always. | The same numbered, to tell repeats: relatedItem[3]/titleInfo[1]/title[1]. |
| `attribute` | varchar | 13,681 of 36,592. Null for the element's text. | Attribute the value is of. |
| `value` | varchar | Always. | As sent, without the spaces around it. |

## Lineage columns

`dd_sourced_at` is the start of the scrape that landed the row.

| Table | `dd_effective_date` | `dd_as_at_date` |
|---|---|---|
| `volumes` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the package's catalogue record. |
| `pages` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `documents` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `scanned_pages` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `scanned_words` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `scanned_layout` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `files` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the record the file is in. |
| `listing` | GPO's date of issue, or of a print the day after its period. | When GPO's list was read: it says no more. |
| `catalogue_fields` | GPO's date of issue, or of a print the day after its period. | When GPO last changed the package's catalogue record. |
