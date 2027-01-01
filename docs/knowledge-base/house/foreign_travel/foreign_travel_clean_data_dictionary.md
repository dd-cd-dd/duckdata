# House Foreign Travel Reports: clean tables data dictionary (`duckdata.data.house.foreign_travel.*`)

Derivation, checks and safe querying: [clean_tables.md](clean_tables.md). What a report means: [what_a_report_says.md](what_a_report_says.md). Types from [V77](../../../../incubator/V77__data_house_foreign_travel.sql), comments from it. Counts are of the build of 2027-01-01.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.foreign_travel`) |
|---|---|---:|---|
| [`duckdata.data.house.foreign_travel.reports`](#duckdatadatahouseforeign_travelreports) | Report printed: `report_id` | 4,048 | `report_texts`, `documents` |
| [`duckdata.data.house.foreign_travel.travel_lines`](#duckdatadatahouseforeign_traveltravel_lines) | Line of a report: (`report_id`, `line_no`) | 82,178 | `report_texts` |
| [`duckdata.data.house.foreign_travel.report_totals`](#duckdatadatahouseforeign_travelreport_totals) | Printed total: (`report_id`, `total_no`) | 3,333 | `report_texts` |
| [`duckdata.data.house.foreign_travel.report_notes`](#duckdatadatahouseforeign_travelreport_notes) | Footnote: (`report_id`, `note_no`) | 10,109 | `report_texts` |
| [`duckdata.data.house.foreign_travel.printings`](#duckdatadatahouseforeign_travelprintings) | Report in a file: (`text_filename`, `printing_no`) | 8,031 | `report_texts` |
| [`duckdata.data.house.foreign_travel.text_files`](#duckdatadatahouseforeign_traveltext_files) | Text file: `text_filename` | 972 | `report_texts` |
| [`duckdata.data.house.foreign_travel.text_lines`](#duckdatadatahouseforeign_traveltext_lines) | Line of a file: (`text_filename`, `line_no`) | 366,317 | `report_texts` |
| [`duckdata.data.house.foreign_travel.scanned_reports`](#duckdatadatahouseforeign_travelscanned_reports) | Heading on a page: (`document_id`, `page_no`, `heading_no`) | 3,033 | `documents`, `record_sections` |
| [`duckdata.data.house.foreign_travel.documents`](#duckdatadatahouseforeign_traveldocuments) | PDF: `document_id` | 1,223 | `documents` |
| [`duckdata.data.house.foreign_travel.pages`](#duckdatadatahouseforeign_travelpages) | Page of a PDF: (`document_id`, `page_no`) | 27,251 | `documents` |
| [`duckdata.data.house.foreign_travel.record_sections`](#duckdatadatahouseforeign_travelrecord_sections) | Section found: `section_id` | 1,655 | `record_sections` |
| [`duckdata.data.house.foreign_travel.clerk_listings`](#duckdatadatahouseforeign_travelclerk_listings) | Day listed: (`year`, `quarter`, `row_no`) | 473 | `search_results` |
| [`duckdata.data.house.foreign_travel.quarters`](#duckdatadatahouseforeign_travelquarters) | Year and quarter of printing: (`year`, `quarter`) | 132 | `searches` |

| All tables | |
|---|---|
| Rebuilt | All but `documents` and `pages` whole, in one transaction; those two grow by the PDFs that have landed since. |
| Presence | "Always" is a not-null constraint. Counts are of the rows that have a value. |
| Lists | Empty, never null. |
| Row order | Not guaranteed: use `order by`. |
| Money | `_usd` columns are US dollars, `_foreign` columns units of `foreign_currency`; neither is adjusted for inflation. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). `dd_effective_date` is the day of the Record. |

## `duckdata.data.house.foreign_travel.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | `printed_date` and `report_no`: 2022-01-12-01; joins every other table. |
| `printed_date` | date | Always. | Day of the Congressional Record, months after the travel. |
| `report_no` | integer | Always. | Place among the reports of the day, from 1. |
| `heading` | varchar | Always. | The heading in full, as printed, its lines joined. |
| `body` | varchar | All, so far. | Whose travel: the committee, delegation or person the heading names. |
| `body_kind` | varchar | Always. | committee, delegation, or other: mostly one person. `committee` 2,806, `delegation` 809, `other` 433. |
| `committee_code` | varchar | 2,637. Null: delegations, persons, and committees without a successor. | Clerk's code of the committee of today: FA00 for International Relations too. |
| `period_printed` | varchar | All, so far. | The period in the heading's words. |
| `period_start` | date | All, so far. | First day of it, a misprinted year put right; a committee's is a quarter. |
| `period_end` | date | All, so far. | Last day of it, likewise; June 31 is read as June 30. |
| `is_period_corrected` | boolean | Always. | Whether the year in `period_printed` is a misprint, put right in the two days before this. True on 10. |
| `is_amended` | boolean | Always. | Whether the heading says amended, corrected or addendum. True on 220. |
| `earlier_report_id` | varchar | 314. Null: where none was found. | The report before it that it replaces or adds to. |
| `earlier_relation` | varchar | 314. Null: where none was found. | replaces: has half of that one's visits or amounts, or more; adds_to: same body and period, fewer. `replaces` 177, `adds_to` 137. |
| `replaced_by_report_id` | varchar | 178. Null: reports that none replaces. | The later report that replaces this one. |
| `is_current` | boolean | Always. | false where a later report replaces this one. True on 3,870. |
| `signer_name` | varchar | 3,972. Null: unsigned. | Who signed, as printed: the chair, mostly. |
| `signer_bioguide_id` | varchar | 3,367. Null: staff, or not exactly one Member fits. | Bioguide ID of the signer, by name and day: [IDs](clean_tables.md#committees-and-names). Joins `house.members`. |
| `signer_title` | varchar | 2,267. Null: from 2019 most give none. | Chairman and the like. |
| `signed_date` | date | 3,802. Null: where none is printed. | Day beside the signature. |
| `signature` | varchar | 3,973. Null: unsigned. | The signature as printed, its lines joined. |
| `parse_status` | varchar | Always. | parsed: every line read, and the totals agree or none is printed; parsed_with_gaps: an amount could not be read; checks_failed: all read, but a printed total is not that of its lines; nothing_spent: the form's box for no expenditures; no_lines: an empty table. `parsed` 2,879, `parsed_with_gaps` 24, `checks_failed` 316, `nothing_spent` 828, `no_lines` 1. |
| `parse_problems` | varchar | 340. Null: nothing wrong. | The cells that could not be read, and the totals that do not add up, a line each. |
| `totals_status` | varchar | Always. | Of its `report_totals`, line by line as printed: agrees, grand_total_agrees, differs, none_printed. `agrees` 2,398, `none_printed` 951, `grand_total_agrees` 373, `differs` 326. |
| `line_count` | integer | Always. | Rows of `travel_lines`. |
| `traveler_count` | integer | Always. | Different names among them. |
| `per_diem_usd` | double | Always. | US dollars of per diem, lodging and meals, in its lines as printed, misprints with them. |
| `transportation_usd` | double | Always. | US dollars of transportation, likewise; military flights have no price. |
| `other_purposes_usd` | double | Always. | US dollars of other purposes, likewise. |
| `spent_usd` | double | Always. | US dollars in all: the sum of `travel_lines.spent_usd`. |
| `printed_total_usd` | double | 3,053. Null: where none is printed for all of it. | The total the report prints for itself, in US dollars: its last, with those of its other tables. |
| `spent_difference_usd` | double | 3,053. Null: where the report prints no total. | `spent_usd` less `printed_total_usd`: by how much the lines and the report's own total disagree. |
| `text_filename` | varchar | Always. | The file it is read from; joins `text_files` and `text_lines`. |
| `first_line` | integer | Always. | Its heading there. |
| `last_line` | integer | Always. | The end of its notes and signature there. |
| `text_url` | varchar | Always. | Address of that file. |
| `document_id` | varchar | All, so far. Null: where no PDF has landed, as of 1994 before the scans do. | The PDF that holds it: its pages, the day's whole issue or the scan of its day; joins `documents` and `pages`. |
| `pdf_url` | varchar | All, so far. Null: likewise. | Address of the PDF. |

## `duckdata.data.house.foreign_travel.travel_lines`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Joins `reports`. |
| `line_no` | integer | Always. | Place among the lines of the report, from 1. |
| `kind` | varchar | Always. | visit: a traveler in a country; cost: a line that names a cost or no country. `visit` 72,707, `cost` 9,471. |
| `printed_date` | date | Always. | As in reports. |
| `body` | varchar | All, so far. | As in reports: the committee, delegation or person. |
| `committee_code` | varchar | 62,937. Null: where reports has none. | As in reports. |
| `visit` | varchar | 10,408. Null: most reports have none. | The heading over the line: Visit to ..., CODEL ..., a staff. |
| `traveler` | varchar | 81,735. Null: a cost of no one person. | The name as printed, with title and remarks. |
| `traveler_name` | varchar | 81,735. Null: a cost of no one person. | The name without title, office and remarks; spelling varies between reports. |
| `bioguide_id` | varchar | 33,800. Null: staff, or not exactly one Member fits. | Bioguide ID of a traveler with Hon., by name and day: [IDs](clean_tables.md#committees-and-names). Joins `house.members`. |
| `is_honorable` | boolean | Always. | Whether the name has Hon.: Members, mostly. True on 34,933. |
| `cost_item` | varchar | 7,669. Null: visits. | What the cost is, as printed: Commercial airfare. |
| `arrival_printed` | varchar | 73,401. Null: where nothing is printed. | The arrival cell: month/day, or words such as Canceled. |
| `departure_printed` | varchar | 73,665. Null: where nothing is printed. | The departure cell. |
| `arrival_date` | date | 73,297. Null: where there is no day. | The day of arrival; the year is not printed but the nearest to the period. |
| `departure_date` | date | 73,553. Null: where there is no day. | The day of departure, in the year nearest to the arrival; misprints stay. |
| `country` | varchar | 73,393. Null: most costs; visits left out. | The country as printed: also cities, regions and lists; spelling varies. |
| `per_diem_foreign` | double | 1,481. Null: most lines: dollars alone are printed. | Per diem in `foreign_currency`. |
| `per_diem_usd` | double | 67,828. Null: where nothing is printed. | Per diem, lodging and meals, in US dollars; refunds negative where so printed. |
| `transportation_foreign` | double | 132. Null: most lines. | Transportation in `foreign_currency`. |
| `transportation_usd` | double | 20,545. Null: where nothing is printed, as of a military flight. | Transportation in US dollars. |
| `other_purposes_foreign` | double | 160. Null: most lines. | Other purposes in `foreign_currency`. |
| `other_purposes_usd` | double | 9,135. Null: where nothing is printed. | Other purposes in US dollars. |
| `total_foreign` | double | 789. Null: most lines. | The line's total in `foreign_currency`. |
| `total_usd` | double | 69,708. Null: where nothing is printed. | The line's total in US dollars as printed; at times of the whole trip. |
| `spent_usd` | double | 77,714. Null: without an amount. | US dollars of the line: its three costs added up, or what `spent_basis` says where they are not printed, misprinted or set as foreign. |
| `spent_basis` | varchar | Always. | What `spent_usd` is: costs, costs_some_set_as_foreign, costs_less_a_shared_one, total, total_not_costs, nothing. `costs` 77,033, `nothing` 4,464, `costs_some_set_as_foreign` 318, `total` 188, `total_not_costs` 150, `costs_less_a_shared_one` 25. |
| `foreign_currency` | varchar | 1,018. Null: seldom printed beside an amount. | The currency in the words of the cells: Euro, FF, Zloty. |
| `remark` | varchar | 304. Null: most lines. | Other words in the money cells or under the line: (Lodging), N/A. |
| `unread_amounts` | varchar | 30. Null: nearly all lines. | Column and text of cells with figures that are no one amount: 1,484/00. |
| `is_military_transport` | boolean | Always. | Whether a footnote, cell or cost says that the military flew them. True on 22,852. |
| `note_marks` | varchar[] | Always. | Marks of the footnotes that qualify the line, in order; [] without. |
| `notes` | varchar[] | Always. | Their words, in the same order; `''` for a mark without a footnote. |
| `is_current` | boolean | Always. | false where a later report prints the line again or replaces its report; `is_counted` is the one filter to add up by. True on 76,407. |
| `is_counted` | boolean | Always. | Whether to add the line up: current, and no other report has the same visit or cost with as much or more. True on 75,979. |
| `also_in_report_id` | varchar | 853. Null: visits and costs reported once. | Another current report with the same visit or cost; `is_counted` is true in one of the two. |
| `also_in_usd` | double | 853. Null: where `also_in_report_id` is. | US dollars that report has for the visit, or for the cost. |
| `first_line` | integer | Always. | The line it begins on; joins `text_lines` on reports.text_filename. |
| `last_line` | integer | Always. | The line it ends on. |

## `duckdata.data.house.foreign_travel.report_totals`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Joins `reports`. |
| `total_no` | integer | Always. | Place among the totals of the report, from 1. |
| `label` | varchar | Always. | As printed: Committee total; `''` for a row that adds up the lines above it without saying so. |
| `covers` | varchar | Always. | report: all lines above it; section: some of them, or the total of one of two tables. `report` 3,165, `section` 168. |
| `first_travel_line` | integer | 3,331. Null: above all lines. | First `travel_lines.line_no` it is compared with. |
| `last_travel_line` | integer | 3,331. Null: above all lines. | Last of them. |
| `status` | varchar | Always. | agrees: every printed dollar figure, to a dollar; grand_total_agrees: that one alone; differs; blank. `agrees` 2,446, `grand_total_agrees` 454, `differs` 336, `blank` 97. |
| `printed_per_diem_foreign` | double | 44. Null: where nothing is printed. | Per diem, in foreign currency; a few hold dollars set a column too far left. |
| `printed_per_diem_usd` | double | 2,714. Null: where nothing is printed. | Per diem, in US dollars, as printed. |
| `printed_transportation_foreign` | double | 20. Null: where nothing is printed. | Transportation, in foreign currency; a few hold dollars set a column too far left. |
| `printed_transportation_usd` | double | 2,151. Null: where nothing is printed. | Transportation, in US dollars, as printed. |
| `printed_other_purposes_foreign` | double | 25. Null: where nothing is printed. | Other purposes, in foreign currency; a few hold dollars set a column too far left. |
| `printed_other_purposes_usd` | double | 1,003. Null: where nothing is printed. | Other purposes, in US dollars, as printed. |
| `printed_total_foreign` | double | 41. Null: where nothing is printed. | Total, in foreign currency; a few hold dollars set a column too far left. |
| `printed_total_usd` | double | 3,194. Null: where nothing is printed. | Total, in US dollars, as printed. |
| `summed_per_diem_usd` | double | Always. | Sum of `per_diem_usd` of the lines it covers. |
| `summed_transportation_usd` | double | Always. | Sum of `transportation_usd`. |
| `summed_other_purposes_usd` | double | Always. | Sum of `other_purposes_usd`. |
| `summed_total_usd` | double | Always. | Sum of `total_usd`, as printed line by line. |
| `unread_amounts` | varchar | 1. Null: nearly all. | Column and text of cells with figures that are no one amount. |
| `source_line` | integer | Always. | The line it is on; joins `text_lines` on reports.text_filename. |

## `duckdata.data.house.foreign_travel.report_notes`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Joins `reports`. |
| `note_no` | integer | Always. | Place under the table, from 1. |
| `mark` | varchar | 10,013. Null: a remark on the whole report. | The mark it explains: 3, or an abbreviation in the table. |
| `note_text` | varchar | Always. | Its words, lines joined. |
| `travel_lines_marked` | integer | Always. | Lines of the report that have the mark. |

## `duckdata.data.house.foreign_travel.printings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `text_filename` | varchar | Always. | Joins `text_files`. |
| `printing_no` | integer | Always. | Place among the reports of the file, from 1. |
| `first_line` | integer | Always. | Its heading; joins `text_lines.line_no`. |
| `last_line` | integer | Always. | The end of its notes and signature. |
| `heading` | varchar | Always. | Its heading in this file. |
| `report_id` | varchar | Always. | Joins `reports`. |
| `agreement` | varchar | Always. | kept; same as it; heading_differs, or is cut off, the rows the same; rows_differ, the heading the same. `kept` 4,048, `same` 3,925, `heading_differs` 58. |

## `duckdata.data.house.foreign_travel.text_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `text_filename` | varchar | Always. | CREC-... is the Record's own, 2022q1jan12.txt the Clerk's copy. |
| `publisher` | varchar | Always. | record or clerk. `record` 499, `clerk` 473. |
| `printed_date` | date | Always. | Day the file's publisher gives it; three of the Clerk's hold the section of another day, which reports.printed_date has. |
| `url` | varchar | Always. | Address it was fetched from. |
| `media_type` | varchar | Always. | text/html, the Record's, or text/plain. `text/html` 499, `text/plain` 473. |
| `encoding` | varchar | Always. | Encoding of the bytes: utf-8, or cp1252 for Windows-1252. `utf-8` 971, `cp1252` 1. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of the file's bytes, in hexadecimal. |
| `record_issue` | varchar | 942. Null: where the text has no such line. | Volume, number and day of the Record, from the top of the text. |
| `record_pages` | varchar | 947. Null: where the text has no such line. | Its pages, such as H6043-H6045. |
| `line_ending` | varchar | Always. | crlf, the Clerk's, or lf. `lf` 518, `crlf` 454. |
| `line_count` | integer | Always. | Rows of `text_lines`. |
| `report_count` | integer | Always. | Rows of `printings`: reports found in it. |
| `unread_headings` | integer | Always. | Lines that head a report but no table that was found. |

## `duckdata.data.house.foreign_travel.text_lines`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `text_filename` | varchar | Always. | Joins `text_files`. |
| `line_no` | integer | Always. | From 1. |
| `kind` | varchar | Always. | heading, column_names, row, rule, note, signature, or other for all else. `row` 182,505, `other` 65,098, `column_names` 64,447, `note` 19,836, `rule` 14,479, `signature` 11,707, `heading` 8,245. |
| `report_id` | varchar | 308,414. Null: lines outside reports. | The report this is a printing of, kept or a copy; see `printings`. |
| `line_text` | varchar | Always. | The line without its end, blanks and marks included. |

## `duckdata.data.house.foreign_travel.scanned_reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The day of the House; joins `documents` and `pages`. |
| `page_no` | integer | Always. | Page of that PDF the heading is on. |
| `heading_no` | integer | Always. | Place among the headings of the page, from 1. |
| `printed_date` | date | Always. | Day of the Record. |
| `heading` | varchar | Always. | As the scan's text has it, its lines joined; ends in Continued where the table goes on from the page before. |
| `body` | varchar | All, so far. | Whose travel, as far as it was read. |
| `body_kind` | varchar | Always. | committee, delegation or other, as in reports. |
| `committee_code` | varchar | 1,784. Null: where the committee has none today, or was misread. | Clerk's code of the committee of today, as in reports. |
| `period_printed` | varchar | 2,988. Null: where none was read. | The period in the heading's words. |
| `period_start` | date | 2,985. Null: where the dates were not read. | First day of it. |
| `period_end` | date | 2,985. Null: where the dates were not read. | Last day of it. |

## `duckdata.data.house.foreign_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name at the publisher; joins `reports`, `scanned_reports`, `clerk_listings` and `record_sections`. |
| `url` | varchar | Always. | Address it was fetched from. |
| `media_type` | varchar | Always. | application/pdf. `application/pdf` 1,223. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of its bytes, in hexadecimal; the same for the same file. |
| `page_count` | integer | All, so far. | Pages; null where the file could not be read. |
| `text_page_count` | integer | All, so far. | Pages that have text; null likewise. |
| `text_status` | varchar | Always. | text: every page has some; partial; none; unreadable; not_pdf. `text` 1,221, `partial` 2. |

## `duckdata.data.house.foreign_travel.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Joins `documents`. |
| `page_no` | integer | Always. | From 1, in the file: not the page of the Record. |
| `page_text` | varchar | Always. | Its text; `''` where it has none. |

## `duckdata.data.house.foreign_travel.record_sections`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `section_id` | varchar | Always. | `granule_id`, or `package_id` where a whole volume was found. |
| `edition` | varchar | Always. | daily, from 1994, or bound, 1959 to 1995. `bound` 1,156, `daily` 499. |
| `year` | integer | Always. | Year searched. |
| `title` | varchar | Always. | Title of the section, as sent. |
| `proceedings_date` | date | 1,323. Null: a bound section whose title has no day. | Day the House sat, as title or issue has it. |
| `issue_date` | date | Always. | Day of the issue; of a bound volume the last day in it. |
| `package_id` | varchar | Always. | GPO's id of the issue or volume. |
| `granule_id` | varchar | 1,333. Null: whole volumes: 322 of the bound edition. | GPO's id of the section in it. |
| `collection_code` | varchar | Always. | GPO's collection: CREC, or GPO;CRECB for the bound edition. `GPO;CRECB` 1,156, `CREC` 499. |
| `citation` | varchar | Always. | Citation and title, as sent: 161 Cong. Rec. H4342 - . |
| `issue` | varchar | Always. | Name of the issue, as sent, with its day and for some a speaker. |
| `url` | varchar | Always. | Address of the section at www.govinfo.gov. |
| `pdf_file` | varchar | 1,645. Null: where there is none. | Path of the PDF in the package, as sent. |
| `pdf_size` | varchar | All, so far. | Its size in words, such as 225.5 KB, as sent. |
| `html_file` | varchar | 499. Null: the bound edition has none. | Path of the text in the package, as sent. |
| `html_size` | varchar | 499. Null: the bound edition has none. | Its size in words. |
| `document_id` | varchar | 1,645. Null: where there is none. | The PDF; joins `documents` and `pages` where it was fetched. |
| `text_filename` | varchar | 499. Null: the bound edition has none. | The text; joins `text_files`. |

## `duckdata.data.house.foreign_travel.clerk_listings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | integer | Always. | Year searched; joins `quarters`. |
| `quarter` | integer | Always. | Quarter searched; joins `quarters`. |
| `row_no` | integer | Always. | Place in the list, from 1. |
| `printed_date` | date | Always. | `report_date` as a day of year. |
| `report_date` | varchar | Always. | The day as the page prints it, such as February 10. |
| `pdf_href` | varchar | 468. Null: where the page says Not available. | Link to the PDF as sent, relative to https://disclosures-clerk.house.gov/; `''` leads nowhere. |
| `txt_href` | varchar | All, so far. | Link to the text as sent, likewise. |
| `document_id` | varchar | 466. Null: without a link. | The PDF; joins `documents` and `pages` once it has landed. |
| `text_filename` | varchar | All, so far. | The text; joins `text_files` and `printings` once it has landed. |

## `duckdata.data.house.foreign_travel.quarters`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | integer | Always. | Year the reports were printed in. |
| `quarter` | integer | Always. | 1 to 4, of that year. |
| `quarter_name` | varchar | Always. | The quarter as the form names it. |
| `days_listed` | integer | Always. | Rows of `clerk_listings` for it: days, not reports. |
| `message` | varchar | 5. Null: where days were listed. | What the page says in place of a list. |
