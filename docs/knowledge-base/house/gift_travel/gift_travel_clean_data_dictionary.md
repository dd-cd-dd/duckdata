# House gift travel: clean tables data dictionary (`duckdata.data.house.gift_travel.*`)

Derivation, safe queries and checks: [clean_tables.md](clean_tables.md). Types from [V51](../../../../incubator/V51__data_house_gift_travel.sql) and [V52](../../../../incubator/V52__data_house_gift_travel_trips.sql). Counts are of the lists as of 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.gift_travel`) |
|---|---|---:|---|
| [`duckdata.data.house.gift_travel.filings`](#duckdatadatahousegift_travelfilings) | One row per filing: `document_id`. | 10,038 | `yearly_index`, `search_results` |
| [`duckdata.data.house.gift_travel.destinations`](#duckdatadatahousegift_traveldestinations) | One row per place a filing names: (`document_id`, `destination_no`). | 11,316 | `search_results`, `yearly_index` |
| [`duckdata.data.house.gift_travel.index_entries`](#duckdatadatahousegift_travelindex_entries) | One row per yearly file and filing in it: (`index_file`, `document_id`). | 10,133 | `yearly_index` |
| [`duckdata.data.house.gift_travel.documents`](#duckdatadatahousegift_traveldocuments) | One row per PDF held: `document_id`. | up to 10,004 | `documents` |
| [`duckdata.data.house.gift_travel.pages`](#duckdatadatahousegift_travelpages) | One row per page of a PDF held: (`document_id`, `page_no`). | about 25 a PDF | `documents` |
| [`duckdata.data.house.gift_travel.trip_documents`](#duckdatadatahousegift_traveltrip_documents) | One row per PDF held: `document_id`. | 10,004 | `documents` |
| [`duckdata.data.house.gift_travel.traveler_forms`](#duckdatadatahousegift_traveltraveler_forms) | One row per traveler's post-travel form: (`document_id`, `page_no`). | 2,195 | `documents` |
| [`duckdata.data.house.gift_travel.sponsor_forms`](#duckdatadatahousegift_travelsponsor_forms) | One row per sponsor's post-travel form: (`document_id`, `page_no`). | 4,259 | `documents` |
| [`duckdata.data.house.gift_travel.trip_expenses`](#duckdatadatahousegift_traveltrip_expenses) | One row per amount in a sponsor's form: (`document_id`, `page_no`, `person`, `expense_type`, `item_no`). | 21,271 | `documents` |
| [`duckdata.data.house.gift_travel.trip_approvals`](#duckdatadatahousegift_traveltrip_approvals) | One row per letter of approval: (`document_id`, `page_no`). | 6,342 | `documents` |
| [`duckdata.data.house.gift_travel.form_entries`](#duckdatadatahousegift_travelform_entries) | One row per thing filled in on a page: (`document_id`, `page_no`, `entry_no`). | 186,629 | `documents` |

The counts of the last six, and of the filled rows in their columns below, are of the PDFs, all 10,004 that the Clerk listed on 2026-12-31. An answer is null where the form leaves it empty or it cannot be read; on a scan (`unparsed_scan`) all are.

| All tables | |
|---|---|
| Joins | `document_id` is the same in all of them. Every row of the others has its filing. The tables of the forms join on `page_no` too: `trip_documents` names the page to use. |
| Rebuilt | `filings`, `destinations` and `index_entries` whole and together. The others by the PDF, when one lands. |
| Presence | "Always" is a not-null constraint. |
| Lists | Empty, never null, where nothing was sent. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.house.gift_travel.filings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The Clerk's `DocID`, nine digits. |
| `filing_year` | bigint | 10,022. Null on the 16 withdrawn filings without details: the year of a blank row is not that of filing. | Year of filing, and the folder of its PDF: 2018 to 2026. Not always the year of the trip. |
| `is_amendment` | boolean | Always. | Listed as an amendment: 389. The Clerk does not say of which filing. |
| `filer_name` | varchar | 10,022. Null on 16 withdrawn filings. | Who travelled, first name first. Free text: one person can have several spellings. |
| `filer_role_code` | varchar | 10,004. Null if the search never listed the filing. | Folder of the PDF: `MT` or `ST`. |
| `filer_role` | varchar | As `filer_role_code`. | `member` (`MT`, 1,841) or `employee` (`ST`, 8,163). About 1 in 150 is in the wrong folder. |
| `member_name` | varchar | Always. | Member the filer is or works for: `Stefanik, Elise`. A few head another office, such as `Swagel, Phillip`. |
| `member_last_name` | varchar | Always. | `member_name` before the comma. |
| `member_first_name` | varchar | Always. | `member_name` after the comma. Often the formal name: `Panetta, James` is Jimmy Panetta. |
| `member_bioguide_id` | varchar | 10,008. | [Bioguide ID](../members/bioguide_ids.md) of that Member, [found by name, State and day](clean_tables.md#shape). Null for heads of other offices, and where nobody or more than one fits. |
| `state_code` | varchar | 9,991. Null where the Clerk gives none, mostly former Members in 2020. | State of the Member's seat. American Samoa is `AQ`, not the postal `AS`. |
| `state_name` | varchar | As `state_code`. | The state in words. |
| `district` | bigint | As `state_code`. | The Member's latest district, on filings of any year. 0 is at large or a delegate. |
| `state_district` | varchar | As `state_code`. | Both, `CA12`, `AK00`. Has the form of `statedistrict` in the Clerk's [Member list](https://clerk.house.gov/xml/lists/MemberData.xml). |
| `departure_date` | date | 10,022. Null as `filer_name`. | Day the sponsor started paying. A few are mistyped. |
| `return_date` | date | 10,022. Null as `filer_name`. | Day the sponsor stopped paying. |
| `destinations` | varchar[] | Always; empty on 16 withdrawn filings. | The places as typed, up to 4. `destinations` (the table) has them a row each. |
| `sponsor` | varchar | 10,022. Null as `filer_name`. | Who paid, on one line; 848 spellings. |
| `sponsor_lines` | varchar[] | Always; empty as `destinations`. | `sponsor` in its lines as typed; several on 517. A line is a sponsor, or a part of a long name. |
| `trip_filing_no` | bigint | 10,007. Null on the 31 withdrawn. | Numbers the filings of one filer (ignoring case) with the same dates: originals first, then by `document_id`. 1 is one row per trip. |
| `trip_filing_count` | bigint | As `trip_filing_no`. | How many there are, up to 4. Above 1 on 797 filings: amended, or filed again. |
| `pdf_url` | varchar | 10,004. Null as `filer_role_code`. | Address of the PDF at the Clerk. |
| `pdf_held` | boolean | Always. | Whether the PDF is in `documents`. |
| `in_index` | boolean | Always. | In the yearly files as last read. |
| `in_search` | boolean | Always. | In the search as last read, so still online. |
| `is_withdrawn` | boolean | Always. | The yearly file has a blank row for it, and the search does not list it: 31. That it was withdrawn is inferred. |
| `dd_effective_date` | date | Always. | Day the filing was due: 15 days after `return_date`, weekends ignored. For the 16 without dates, the day of the yearly file. |
| `dd_as_at_date` | timestamptz | Always. | When the last list that names it was made or answered. |
| `dd_sourced_at` | timestamptz | Always. | Start of the last scrape that landed a list naming it. |

## `duckdata.data.house.gift_travel.destinations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing. |
| `destination_no` | bigint | Always. | From 1, in the order of the search, which need not be that of the trip. |
| `destination` | varchar | Always. | As typed: `Cambridge, MD`. A place abroad is often the country alone. 5 rows hold several places, a few none (`n/a`). |
| `country` | varchar | 11,254. | Country the text names, one spelling each: `UAE` is `United Arab Emirates`, `Scotland` is `United Kingdom`. Null for a city alone, no place, or several countries. |
| `us_state_code` | varchar | 8,088. Null outside the United States. | State, DC or territory, postal code. |
| `dd_effective_date` | date | Always. | As the filing's. |
| `dd_as_at_date` | timestamptz | Always. | As the filing's. |
| `dd_sourced_at` | timestamptz | Always. | As the filing's. |

## `duckdata.data.house.gift_travel.index_entries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `index_file` | varchar | Always. | `2020Travel.zip`. 95 filings are in the 2018 or 2019 file and a later one. |
| `document_id` | varchar | Always. | `DocID`. |
| `first_row_no` | bigint | Always. | The filing's first row in the file, from 1. Its other rows follow. |
| `row_count` | bigint | Always. | Its rows: one per destination in 2018 and 2019, up to 3; else 1. |
| `filing_year` | bigint | Always. | `Year`. On a blank row the file's own, not that of the filing. |
| `filing_type` | varchar | Always. | `Original` or `Amendment`. A blank row has `Original`, also for an amendment. |
| `filer_name` | varchar | 10,102. Null on the 31 blank rows. | `FilerName`, as sent. |
| `member_name` | varchar | Always. | `MemberName`, as sent. In 2018 and 2019 with middle initials: `Stefanik, Elise M.` |
| `state_code` | varchar | 10,076. | `State`. |
| `district_code` | varchar | 10,076. | `District`, as sent: `03`, but `3` in 2018 and 2019. |
| `departure_date` | date | 10,102. Null as `filer_name`. | `DepartureDate`. |
| `return_date` | date | 10,102. Null as `filer_name`. | `ReturnDate`. |
| `destination` | varchar | 10,102. Null as `filer_name`. | `Destination`, as sent: places joined by commas. The several rows of 2018 and 2019 are joined the same way. Three have `&amp;` for `&`. |
| `sponsor` | varchar | 10,102. Null as `filer_name`. | `TravelSponsor`, as sent, with its line breaks. |
| `dd_effective_date` | date | Always. | 15 days after `return_date`; the day of the file on a blank row. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the ZIP. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the file. |

## `duckdata.data.house.gift_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing. |
| `url` | varchar | Always. | Address it was read from; that of `filings.pdf_url`. |
| `media_type` | varchar | Always. | `application/pdf`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of the file as served, in hexadecimal. |
| `page_count` | integer | Null where the file cannot be read. | Pages. |
| `text_page_count` | integer | Null as `page_count`. | Pages with any text of their own. |
| `text_status` | varchar | Always. | `text`: every page has text. `partial`: some have. `none`: a scan. `unreadable`, `not_pdf`: not read. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the PDF, the nearest thing to a day of filing. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed this version. |

## `duckdata.data.house.gift_travel.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always; empty for a page without text. | Text the file itself holds, in the order of the file. A form filled by hand gives only its printed words. |
| `dd_effective_date` | date | Always. | As the PDF's. |
| `dd_as_at_date` | timestamptz | Always. | As the PDF's. |
| `dd_sourced_at` | timestamptz | Always. | As the PDF's. |

## `duckdata.data.house.gift_travel.trip_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key: the filing; joins filings, documents and pages. |
| `parse_status` | varchar | Always. | `parsed` (both forms in full), `parsed_with_gaps`, or why neither was: see [what the forms give](clean_tables.md#what-the-forms-give). |
| `traveler_form_status` | varchar | 2,152. | Of the traveler's form, as in traveler_forms; null: none seen in the text. |
| `traveler_form_page_no` | integer | 2,152. | The page to use in traveler_forms: the amended one if there is one. |
| `sponsor_form_status` | varchar | 4,165. | Of the sponsor's form, as in sponsor_forms; null: none seen in the text. |
| `sponsor_form_page_no` | integer | 4,165. | The page to use in sponsor_forms and trip_expenses, likewise. Of most amended filings only a form ticked Original can be read: see [querying safely](clean_tables.md#querying-safely). |
| `approval_status` | varchar | 6,311. | Of the Committee's letter, as in trip_approvals; null: none seen. |
| `approval_page_no` | integer | 6,311. | The page to use in trip_approvals. |
| `official_purpose` | varchar | 555. | Why the trip is official business, from the request; null if not in fields. |
| `official_purpose_page_no` | integer | 555. | The page official_purpose is on: question 8 of the Traveler Form. |
| `sha256` | varchar | Always. | Of the PDF that was read, as in documents. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |

## `duckdata.data.house.gift_travel.traveler_forms`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing; joins trip_documents, filings and pages. |
| `page_no` | integer | Always. | Page of the PDF; key with document_id. |
| `form` | varchar | Always. | employee, or member: the form of Members and officers. |
| `form_version` | varchar | 1,741. | Month the Committee dates the form: 12/2018, 3/2021, 7/2023; null if unknown. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps`, `unparsed_scan`, `unparsed_layout` or `unparsed_blank`: see [what the forms give](clean_tables.md#what-the-forms-give). |
| `unread_answers` | varchar[] | Always. | Of name, dates, destination, sponsors, signed_date, those that are null. |
| `is_amendment` | boolean | 783. | Box ticked: Amendment or Original; null if neither or both. |
| `traveler_name` | varchar | 1,453. | Question 1, as typed. |
| `has_relative` | boolean | 1,305. | Whether one came along: named, or a box ticked; null if nothing is said. |
| `relative_name` | varchar | 137. | Question 2a; None and N/A are null. |
| `relative_relation` | varchar | 174. | spouse, child, or as typed; other if only that box is ticked. |
| `departure_date` | date | 1,341. | Question 3a; null where it gives no year. |
| `return_date` | date | 1,342. | Question 3a, likewise. |
| `personal_dates` | varchar | 138. | Question 3b: days the traveler paid for, as typed. |
| `departure_city` | varchar | 1,451. | Question 4, as typed. |
| `destination` | varchar | 1,441. | Question 4, as typed. |
| `return_city` | varchar | 1,436. | Question 4, as typed. |
| `sponsors` | varchar | 1,437. | Question 5: who paid, as typed. |
| `meetings_attended` | varchar | 1,435. | Question 6: what was done there; often see attached. |
| `attended_all` | boolean | 1,482. | Box ticked: took part in every activity of the agenda. |
| `not_attended_reason` | varchar | 63. | If not, why. |
| `signed_date` | date | 1,381. | As typed beside the signature; null where written by hand. |
| `supervisor_name` | varchar | 1,230. | Member who authorised it; not asked on a Member's form. |
| `supervisor_signed_date` | date | 1,206. | As typed beside that signature. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |

## `duckdata.data.house.gift_travel.sponsor_forms`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing; joins trip_documents, filings and pages. |
| `page_no` | integer | Always. | Page of the PDF; key with document_id; joins trip_expenses. |
| `form_version` | varchar | 4,061. | Month the Committee dates the form: 12/2018, 3/2021, 7/2023; null if unknown. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps`, `unparsed_scan`, `unparsed_layout` or `unparsed_blank`: see [what the forms give](clean_tables.md#what-the-forms-give). |
| `unread_answers` | varchar[] | Always. | Of the answers asked for, expenses among them, those not read. |
| `is_amendment` | boolean | 2,769. | Box ticked: Amendment or Original; null if neither or both. |
| `sponsors` | varchar | 3,312. | Question 1, as typed. |
| `destination` | varchar | 3,312. | Question 2, as typed. |
| `departure_date` | date | 3,220. | Question 3; null where it gives no year. |
| `return_date` | date | 3,141. | Question 3, likewise. |
| `travelers` | varchar | 3,286. | Question 4: one name, several, or see attached list. |
| `is_actual_cost` | boolean | 3,339. | Question 6, box ticked: costs incurred, not a per diem or lump sum. |
| `signer_name` | varchar | 3,297. | Who signed for the sponsor. |
| `signer_title` | varchar | 3,302. | Their post. |
| `signer_organization` | varchar | 3,306. | Their organisation: one sponsor signs for all. |
| `signed_date` | date | 3,096. | As typed beside the signature; null where written by hand. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |

## `duckdata.data.house.gift_travel.trip_expenses`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing; joins trip_documents and filings. |
| `page_no` | integer | Always. | Page of the PDF; joins sponsor_forms. |
| `person` | varchar | Always. | traveler, or relative: the accompanying family member. |
| `expense_type` | varchar | Always. | transportation, lodging, meals or other. |
| `item_no` | integer | Always. | From 1, where a cell lists several amounts; key with the four before. |
| `amount_status` | varchar | Always. | stated; none: N/A or the like; unread: words or a sum that does not add up. |
| `amount_usd` | double | 14,533. | Dollars; null unless stated. |
| `description` | varchar | 4,161. | What the cell says it was for, if anything. |
| `cell_text` | varchar | Always. | The whole cell as typed, on each of its rows. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |

## `duckdata.data.house.gift_travel.trip_approvals`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing; joins trip_documents, filings and pages. |
| `page_no` | integer | Always. | Page of the PDF; key with document_id. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps` or `unparsed_scan`: its text is a scanner's. |
| `unread_answers` | varchar[] | Always. | Of letter_date, destination, dates and sponsors, those not read. |
| `letter_date` | date | 6,251. | Day of the approval. |
| `addressee` | varchar | 6,245. | Who may travel, with Mr., Ms. or The Honorable. |
| `is_relative_approved` | boolean | 6,255. | Whether a relative may come along. |
| `relative_relation` | varchar | 821. | spouse, child, mother ...; null if none. |
| `destination` | varchar | 6,255. | As the letter names it: Cambridge, Maryland. |
| `departure_date` | date | 6,255. | First day approved. |
| `return_date` | date | 6,255. | Last day approved. |
| `sponsors` | varchar | 6,255. | Who pays, by the letter. |
| `is_late_request` | boolean | 6,255. | The letter says the request missed the deadline. |
| `is_retroactive` | boolean | 6,255. | Approved after the trip. |
| `conditions` | varchar | 728. | What the letter notes, such as a day at the traveler's own expense. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |

## `duckdata.data.house.gift_travel.form_entries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing; joins trip_documents, filings and pages. |
| `page_no` | integer | Always. | Page of the PDF. |
| `entry_no` | integer | Always. | From 1 on each page; key with document_id and page_no. |
| `entry_kind` | varchar | Always. | field, checkbox (ticked), signature, note, or typed: among the page's text. |
| `field_name` | varchar | 145,906. | The field's name in the PDF; null for a note or typed text. |
| `question` | varchar | 95,087. | Column or box of the form it answers; null on any other page. |
| `entry_text` | varchar | Always. | As the page shows it; for a box the name of its ticked state. |
| `left_pt` | double | Always. | Points from the left of the page. |
| `bottom_pt` | double | Always. | Points from its foot. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the PDF (Last-Modified). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the PDF. |
