# Printed financial disclosure volumes: clean data dictionary (`duckdata.data.house.printed_financial_disclosures.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V87](../../../../incubator/V87__data_house_printed_financial_disclosures.sql). Counts are of 2027-01-02. Those marked † grow while the scans land.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.printed_financial_disclosures`) |
|---|---|---:|---|
| [`duckdata.data.house.printed_financial_disclosures.volumes`](#duckdatadatahouseprinted_financial_disclosuresvolumes) | One row per scanned volume: `package_id` | 8 | `packages`, `listing`, `files`, `documents` |
| [`duckdata.data.house.printed_financial_disclosures.pages`](#duckdatadatahouseprinted_financial_disclosurespages) | One row per page of a PDF: (`document_id`, `page_no`) | 14,596 † | `documents` |
| [`duckdata.data.house.printed_financial_disclosures.documents`](#duckdatadatahouseprinted_financial_disclosuresdocuments) | One row per file landed: `document_id` | 1,749 † | `documents` |
| [`duckdata.data.house.printed_financial_disclosures.scanned_pages`](#duckdatadatahouseprinted_financial_disclosuresscanned_pages) | One row per page text landed: `document_id`; also (`package_id`, `page_no`) | 1,741 † | `documents`, `files` |
| [`duckdata.data.house.printed_financial_disclosures.scanned_words`](#duckdatadatahouseprinted_financial_disclosuresscanned_words) | One row per word: (`document_id`, `word_no`) | 442,953 † | `documents`, `files` |
| [`duckdata.data.house.printed_financial_disclosures.scanned_layout`](#duckdatadatahouseprinted_financial_disclosuresscanned_layout) | One row per box: (`document_id`, `box_no`) | 161,174 † | `documents`, `files` |
| [`duckdata.data.house.printed_financial_disclosures.files`](#duckdatadatahouseprinted_financial_disclosuresfiles) | One row per file GPO has: `document_id`; also `url` | 29,200 | `files`, `documents` |
| [`duckdata.data.house.printed_financial_disclosures.listing`](#duckdatadatahouseprinted_financial_disclosureslisting) | One row per package listed: `package_id`; also (`browse_path`, `browse_row_no`) | 8 | `listing` |
| [`duckdata.data.house.printed_financial_disclosures.catalogue_fields`](#duckdatadatahouseprinted_financial_disclosurescatalogue_fields) | One row per value of a record: (`package_id`, `field_no`) | 1,362 | `packages` |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages` and the three `scanned_` tables take in the files landed since the last build. The other four are replaced whole, together. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). What they say here is in the last table. |

## `duckdata.data.house.printed_financial_disclosures.volumes`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package, stable; joins every other table here, and is the id in GPO's API. `SERIALSET-14117_00_00-002-0366-0000`. |
| `collection_code` | varchar | Always. | `SERIALSET` 8. The Congressional Serial Set. |
| `title` | varchar | Always. | As GPO catalogues it, with what the House did with it. |
| `volume_no` | integer | 6 of 8. Null where it does not say. | Which volume of the year's, by the title. |
| `volume_count` | integer | 4 of 8. Null where it does not say. | Volumes the title says the year has. |
| `period_start` | date | Always. | First day covered. January 1 of the calendar year the reports are of. |
| `period_end` | date | Always. | Last day covered. December 31 of that year. |
| `period_basis` | varchar | Always. | `dates` 8: both days are as stated. |
| `period_source` | varchar | Always. | `title` 7, `catalogue` 1. `catalogue`: GPO's list of what the bound volume holds. |
| `congress` | integer | Always. | Congress it was printed for. |
| `session` | integer | Always. | Session of the Congress. |
| `citation` | varchar | Always. | H. Doc. 99-76; two volumes of a year share it. |
| `document_kind_code` | varchar | Always. | `HDOC` 8. |
| `document_kind_name` | varchar | Always. | `House Document` 8. |
| `document_no` | integer | Always. | Number of the House Document in its Congress. |
| `serial_set_no` | varchar | Always. | Bound volume of the Serial Set: `13693`. |
| `serial_set_title` | varchar | Always. | That volume's name. |
| `committee_name` | varchar | 7 of 8. Null where GPO names none. | Committee it was referred to. |
| `issue_date` | date | Always. | GPO's date of issue: see issue_date_basis. |
| `issue_date_basis` | varchar | Always. | `day` 7, `year` 1. `year`: only the year is known, the date is January 1. |
| `title_date` | date | 7 of 8. Null where it has none. | Day the House took it up, in the title. |
| `page_count` | integer | Always. | Pages, as the catalogue and the page texts agree. |
| `pdf_page_count` | integer | 8 of 8 †. Null until it lands. | Pages in the PDF, which should be as many. |
| `is_listed` | boolean | Always. | Whether GPO's list still has it. |
| `is_pdf_landed` | boolean | Always. † | Whether the lake has the PDF, as GPO now records it: pages has its text. |
| `are_page_texts_landed` | boolean | Always. † | Whether scanned_pages has every page. |
| `page_texts_landed` | integer | Always. † | Pages that scanned_pages has: 0 to page_count. |
| `text_page_share` | double | 8 of 8 †. Null until it lands. | Share of the PDF's pages with any text, 0 to 1. The rest are mostly blank. |
| `garbled_word_share` | double | 8 of 8 †. Null until it lands or without words. | Share of the words in the PDF's text that have five consonants in a row (`x` and `y` not counted) or the same vowel three times, as `ccccsccecscccs` for a line of dots. 0.002 is a good reading, 0.04 a bad one: [how well it was read](clean_tables.md#how-well-a-volume-was-read). |
| `mean_confidence` | double | 1 of 8 †. Null until page texts land. | Mean of `scanned_words.confidence`, 0 to 1. |
| `pdf_document_id` | varchar | Always. | File name of the PDF; joins documents and pages. |
| `pdf_url` | varchar | Always. | The PDF on govinfo. |
| `pdf_bytes` | bigint | Always. | Size of the PDF. |
| `details_url` | varchar | Always. | Its page on govinfo. |
| `ingested_date` | date | Always. | Day GPO took the scan in. |
| `record_changed_date` | date | Always. | Day GPO last changed the record, as the record says. |

## `duckdata.data.house.printed_financial_disclosures.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; pdf_document_id in volumes. |
| `page_no` | integer | Always. | Page of the PDF, from 1; not the number printed on it. |
| `page_text` | varchar | Always. | In the order of the file; `''` for a page without text. |

## `duckdata.data.house.printed_financial_disclosures.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name on govinfo; joins files. |
| `url` | varchar | Always. | Where the file is served. |
| `media_type` | varchar | Always. | application/pdf or text/xml. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file. |
| `page_count` | integer | 8 of 1,749 †. Null if it is no PDF. | Pages of the PDF. |
| `text_page_count` | integer | 8 of 1,749 †. Null if it is no PDF. | Those with text. |
| `text_status` | varchar | Always. | Of PDFs: `text`, every page has some; `partial`, a blank page or more; `none`; `unreadable`. `not_pdf`: a page text. So far `not_pdf` 1,741, `partial` 8 †. |

## `duckdata.data.house.printed_financial_disclosures.scanned_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the text is from; joins files and scanned_words. |
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `pdf_document_id` | varchar | Always. | PDF of the scan; joins, with page_no, pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `page_text` | varchar | Always. | A line per line read, a blank one between blocks; `''` if nothing was read. |
| `word_count` | integer | Always. | Words read; 0 for a blank page or one taken for a picture. |
| `mean_confidence` | double | 1,738 of 1,741 †. Null where no word was read. | Mean of scanned_words.confidence, 0 to 1. |
| `width_px` | integer | Always. | Width of the page image. |
| `height_px` | integer | Always. | Height of the page image. |
| `ocr_software` | varchar | Always. | What read the page, with its version. So far `tesseract 5.1.0` 1,741 †. |
| `ocr_date` | date | 0 of 1,741 †. Null where the file does not say. | Day it was read. |
| `image_file` | varchar | 1,741 of 1,741 †. Null where it does not. | Image it was read from, as the file names it. |

## `duckdata.data.house.printed_financial_disclosures.scanned_words`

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
| `style` | varchar | 0 of 442,953 †. Null for plain. | As sent. So far none †. |
| `hyphen_part` | integer | 0 of 442,953 †. Null for a whole word. | 1 or 2: half of a word broken over two lines. |
| `whole_word` | varchar | 0 of 442,953 †. Null for a whole word. | The broken word put together. |
| `has_hyphen` | boolean | Always. | Whether a hyphen follows at the line's end; word is without it. |

## `duckdata.data.house.printed_financial_disclosures.scanned_layout`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the box is from; joins scanned_pages. |
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `box_no` | integer | Always. | Place of the box in the file, from 1; a box comes before those in it. |
| `parent_box_no` | integer | 159,433 of 161,174 †. Null for the margins and the print space. | Box it is in. |
| `box_kind` | varchar | Always. | As ALTO names it. So far `TextLine` 56,763, `GraphicalElement` 53,464, `TextBlock` 25,185, `ComposedBlock` 21,926, `Illustration` 2,095, `PrintSpace` 1,741 †. |
| `block_type` | varchar | 0 of 161,174 †. Null where not said. | As sent. So far none †. |
| `language` | varchar | 0 of 161,174 †. Null where the file does not say. | Language a block was read in. So far none †. |
| `is_corrected` | boolean | Always. | Whether the file marks the box as corrected by hand (CS). |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the box. |
| `height_px` | integer | Always. | Height of the box. |
| `polygon` | varchar | 0 of 161,174 †. Null for the others. | Corners of a block that is no rectangle, as sent. |

## `duckdata.data.house.printed_financial_disclosures.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name, unique on govinfo. |
| `package_id` | varchar | Always. | govinfo package it is in. |
| `file_kind` | varchar | Always. | `page_text` 14,596, `page_thumbnail` 14,596, `pdf` 8. |
| `page_no` | integer | 29,192 of 29,200. Null for a PDF. | Page of the PDF, from 1. |
| `volume_image_no` | integer | 29,192 of 29,200. Null for a PDF. | Number of the page's image in the bound volume. |
| `url` | varchar | Always. | The file on govinfo. |
| `media_type` | varchar | Always. | `image/gif` 14,596, `text/xml` 14,596, `application/pdf` 8. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, as GPO states it. |
| `is_landed` | boolean | Always. † | Whether the lake has the file, as GPO now records it. |

## `duckdata.data.house.printed_financial_disclosures.listing`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `title` | varchar | Always. | As listed: ends with the Serial Set volume, after a semicolon. |
| `browse_line1` | varchar | Always. | Heading shown: citation and title, cut at about 200 characters. |
| `browse_line2` | varchar | Always. | Caption shown: Serial Set volume, committee, date. |
| `publish_date` | date | Always. | GPO's date of issue: issue_date in volumes. |
| `pdf_url` | varchar | Always. | The PDF on govinfo. |
| `pdf_mib` | double | Always. | Size of the PDF in MiB, as listed: rounded to a tenth of its unit. |
| `browse_path` | varchar | Always. | Where GPO's list has it: Congress, kind, range of numbers. |
| `browse_row_no` | integer | Always. | Its place there, from 1. |

## `duckdata.data.house.printed_financial_disclosures.catalogue_fields`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins volumes. |
| `field_no` | integer | Always. | Place of the value in the record, from 1. |
| `field_path` | varchar | Always. | Element below mods, by name: relatedItem/titleInfo/title. |
| `field_position` | varchar | Always. | The same numbered, to tell repeats: relatedItem[3]/titleInfo[1]/title[1]. |
| `attribute` | varchar | 513 of 1,362. Null for the element's text. | Attribute the value is of. |
| `value` | varchar | Always. | As sent, without the spaces around it. |

## Lineage columns

`dd_sourced_at` is the start of the scrape that landed the row.

| Table | `dd_effective_date` | `dd_as_at_date` |
|---|---|---|
| `volumes` | GPO's date of issue of the package. | When GPO last changed the package's catalogue record. |
| `pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `documents` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_words` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_layout` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `files` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `listing` | GPO's date of issue of the package. | When GPO's list was read: it says no more. |
| `catalogue_fields` | GPO's date of issue of the package. | When GPO last changed the package's catalogue record. |
