# Senators and their committees: clean tables data dictionary (`duckdata.data.senate.members.*`)

How they are derived, checked and matched by name: [clean_tables.md](clean_tables.md). Types from [V73](../../../../incubator/V73__data_senate_members.sql). Counts are of the build of 2027-01-01.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.members`) |
|---|---|---:|---|
| [`duckdata.data.senate.members.senators`](#duckdatadatasenatememberssenators) | One row per Senator: `bioguide_id`. | 100 | `senators`, `senators_lis` |
| [`duckdata.data.senate.members.committees`](#duckdatadatasenatememberscommittees) | One row per committee or subcommittee: `committee_code`. | 97 | `committees` |
| [`duckdata.data.senate.members.committee_assignments`](#duckdatadatasenatememberscommittee_assignments) | One row per Senator and committee, in either of the Senate's lists: `committee_code`, `bioguide_id`. | 1,380 | `committee_members`, `senators_lis_committees` |
| [`duckdata.data.senate.members.service_periods`](#duckdatadatasenatemembersservice_periods) | One row per period, in the order Senators came: `service_no`. | 2,195 | `documents`: `chronlist.pdf` |
| [`duckdata.data.senate.members.appointments`](#duckdatadatasenatemembersappointments) | One row per appointment: `bioguide_id`, `appointed_date`. | 209 | `documents`: `AppointedSenators.htm` |
| [`duckdata.data.senate.members.deaths_in_office`](#duckdatadatasenatemembersdeaths_in_office) | One row per death: `senator_name`, `died_date`. | 303 | `documents`: `SenatorsDiedinOffice.htm` |
| [`duckdata.data.senate.members.former_senators`](#duckdatadatasenatemembersformer_senators) | One row per former Senator: `bioguide_id`. | 303 | `documents`: `former_senators_alphabetical.htm`, `necrology.htm` |
| [`duckdata.data.senate.members.party_changes`](#duckdatadatasenatemembersparty_changes) | One row per Senator and party, in turn: `senator_name`, `spell_no`. | 53 | `documents`: `SenatorsWhoChangedPartiesDuringSenateService.htm` |
| [`duckdata.data.senate.members.documents`](#duckdatadatasenatemembersdocuments) | One row per file: `document_id`. | 29 | `documents` |
| [`duckdata.data.senate.members.pages`](#duckdatadatasenatememberspages) | One row per page: `document_id`, `page_no`. | 987 | `documents`, the PDFs |
| [`duckdata.data.senate.members.passages`](#duckdatadatasenatememberspassages) | One row per 50 lines, so that a search reads little: `document_id`, `passage_no`. | 36 | `documents`, the web pages |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages` and `passages` for new files only; the others from one lake snapshot, replaced whole in one transaction. |
| Text | As the source writes it, without spare spaces. No empty string stands for nothing: null does. Only `page_text` of a page without text is `''`. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date` and `dd_sourced_at` end every table and are left out below: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). A row made of several carries the latest of each. |

## `duckdata.data.senate.members.senators`

The Senators of today, from the Senate's two lists of them. One row per Senator; Senators of the past are in service_periods.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key: Bioguide ID. |
| `lis_member_id` | varchar | Always. | ID in the Senate's legislative system, as its roll calls have it: S316. |
| `last_name` | varchar | Always. | Surname, with its accents. |
| `first_names` | varchar | Always. | First name, and a middle one where the Senate gives it. |
| `suffix` | varchar | Null on 99. | Jr., Sr., II and so on; null for none. |
| `courtesy` | varchar | Always. | Mr., Mrs., Ms. |
| `lis_first_name` | varchar | Always. | First name in the legislative system. |
| `lis_last_name` | varchar | Always. | Surname there, without accents. |
| `listed_as` | varchar | Always. | Name, party and State in one: Reed (D-RI). |
| `party` | varchar | Always. | Party as the source codes it: D, R, I. |
| `state` | varchar | Always. | State represented. |
| `senate_class` | tinyint | Always. | Class of the seat, 1 to 3: when its six years end. |
| `state_rank` | tinyint | Always. | 1 the senior, 2 the junior Senator of the State. |
| `leadership_position` | varchar | Null on 95. | Majority Leader and so on; null for none. |
| `home_town` | varchar | Can be null; never is so far. | Town of residence; null where not given. |
| `address` | varchar | Can be null; never is so far. | Office in Washington; null where not given. |
| `office` | varchar | Can be null; never is so far. | The same in short; null where not given. |
| `phone` | varchar | Can be null; never is so far. | Telephone in Washington; null where not given. |
| `contact_url` | varchar | Can be null; never is so far. | Page to write to the Senator; null where not given. |
| `website_url` | varchar | Can be null; never is so far. | The Senator's website; null where not given. |
| `updated_at` | timestamptz | Always. | When the Senate last changed the list. |
| `lis_updated_at` | timestamptz | Always. | When it last changed the one of the legislative system. |

## `duckdata.data.senate.members.committees`

The Senate's and the joint committees with their subcommittees today. One row per committee or subcommittee; who sits is in committee_assignments.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `committee_code` | varchar | Always. | Key: SSAF00 is a committee, SSAF13 a subcommittee of it. |
| `kind` | varchar | Always. | Committee or subcommittee. |
| `committee_name` | varchar | Always. | Name. |
| `parent_committee_code` | varchar | Always. | The committee it belongs to; its own code for a committee. |
| `parent_committee_name` | varchar | Always. | Name of that committee. |
| `majority_party` | varchar | Always. | Party of the majority: R or D. |

## `duckdata.data.senate.members.committee_assignments`

Which Senators sit on which committee and subcommittee today. One row per Senator and committee, in either of the Senate's lists. The lists name Senators by surname and State: bioguide_id is found by those.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `committee_code` | varchar | Always. | Key with bioguide_id; joins committees. |
| `kind` | varchar | Always. | Committee or subcommittee. |
| `committee_name` | varchar | Always. | Name of it. |
| `parent_committee_code` | varchar | Always. | The committee it belongs to; its own code for a committee. |
| `bioguide_id` | varchar | Always. | Key with committee_code: the Senator. |
| `last_name` | varchar | Always. | Surname. |
| `first_names` | varchar | Always. | First names. |
| `state` | varchar | Always. | State represented. |
| `party` | varchar | Always. | D or R, the side the seat is counted to: D for an independent too. |
| `position` | varchar | Always. | Chairman, Ranking, Vice Chairman, Cochairman, Ex Officio, Member. |
| `lis_position` | varchar | Null on 1,332. | Position in the legislative system; null for none or a subcommittee. |
| `list_position` | smallint | Always. | Place in the committee's list: its majority first, by rank. |
| `in_committee_list` | boolean | Always. | Whether the committee's own list has the seat. |
| `in_senator_list` | boolean | Always. | Whether the legislative system has it, which has no subcommittees. |

## `duckdata.data.senate.members.service_periods`

Every period of service of every Senator since 1789, from the Historical Office's list. One row per period, in the order Senators came. bioguide_id is null where no source ties an ID to the name: most before 1900.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `service_no` | integer | Always. | Key: place in the list. |
| `bioguide_id` | varchar | Null on 1,335. | Bioguide ID found by surname, State and time (clean_tables.md); null where no source ties one. |
| `name_as_printed` | varchar | Always. | The name. |
| `last_name` | varchar | Always. | Surname. |
| `first_names` | varchar | Always. | First and middle names. |
| `suffix` | varchar | Null on 2,125. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Null on 2,185. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `party` | varchar | Always. | Codes as printed, several in turn: D, R, F, DR, W, Anti-Admin/Pro-Admin. |
| `state` | varchar | Always. | State represented. |
| `start_date` | date | Null on 1. | First day; null where unknown. |
| `end_date` | date | Null on 111. | Last day; null while serving and where printed without a day. |
| `is_serving` | boolean | Always. | Whether the list gives no end. |
| `start_as_printed` | varchar | Always. | First day in the list's words. |
| `end_as_printed` | varchar | Null on 99. | Last day in the list's words, such as October 1797; null while serving. |
| `other_service` | varchar | Null on 1,864. | Other periods of the Senator: Served again 1857; null for none. |
| `footnote` | varchar | Null on 2,148. | The source's note to the row, in its words; null for none. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.senate.members.appointments`

Who was appointed to a vacant seat in the Senate since 1913, when the people began to elect it. One row per appointment.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key with appointed_date: the Senator. |
| `senator_name` | varchar | Always. | Name, first name first. |
| `last_name` | varchar | Always. | Surname. |
| `party` | varchar | Null on 1. | Party; null in one row. |
| `state` | varchar | Null on 1. | State represented; null in one row. |
| `appointed_date` | date | Always. | Key with bioguide_id: day the appointment took effect, by the page. |
| `oath_date` | date | Null on 6. | Day of the oath; null where none was taken in the Senate. |
| `elected` | varchar | Always. | Whether the Senator then won the seat, in the page's words. |
| `footnote` | varchar | Null on 178. | The source's note to the row, in its words; null for none. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.senate.members.deaths_in_office`

The Senators who died in office since 1790. One row per death.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Null on 34. | Bioguide ID by the page's link or, without one, by name; null where neither tells. |
| `senator_name` | varchar | Always. | Key with died_date: name, surname first. |
| `last_name` | varchar | Always. | Surname. |
| `first_names` | varchar | Always. | First and middle names. |
| `suffix` | varchar | Null on 293. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Null on all 303. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `state` | varchar | Always. | State represented. |
| `congress` | smallint | Always. | Congress of the day. |
| `session` | tinyint | Always. | Session of it, the last one where it had ended. |
| `died_date` | date | Always. | Key with senator_name: day of death. |
| `after_adjournment` | boolean | Always. | Whether the Congress had adjourned for good. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.senate.members.former_senators`

The former Senators alive, and those who died since 2000. One row per former Senator.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key: Bioguide ID by the page's link. |
| `senator_name` | varchar | Always. | Name, surname first. |
| `last_name` | varchar | Always. | Surname. |
| `first_names` | varchar | Always. | First and middle names. |
| `suffix` | varchar | Null on 275. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Null on 290. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `party` | varchar | Always. | Party, IPM the Independence Party of Minnesota among them. |
| `state` | varchar | Always. | State represented. |
| `is_living` | boolean | Always. | Whether on the page of the living. |
| `died_date` | date | Null on 146. | Day of death; null for the living. |
| `service_as_printed` | varchar[] | Null on 146. | Periods served, month/day/year; null for the living: join service_periods. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.senate.members.party_changes`

The Senators who changed party while in the Senate since 1890. One row per Senator and party, in turn.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `senator_name` | varchar | Always. | Key with spell_no: name, first name first. |
| `state` | varchar | Always. | State represented. |
| `bioguide_id` | varchar | Null on 33. | Bioguide ID by name; null where no source tells it. |
| `spell_no` | integer | Always. | Key with senator_name: place in turn, from 1. |
| `party` | varchar | Null on 1. | Party in words; null in the one line that names none. |
| `start_year` | integer | Null on 1. | Year it begins; null in that line. |
| `end_year` | integer | Null on 3. | Year it ends; null for present. |
| `as_printed` | varchar | Always. | The line of the page. |
| `account` | varchar | Always. | The Historical Office's account of the change, the same in each row of a Senator. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.senate.members.documents`

The files kept as served, without their bytes. One row per file; text of a PDF in pages, of a web page or a text in passages.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key: path of the file at its source. |
| `url` | varchar | Always. | Where it was fetched. |
| `media_type` | varchar | Always. | Application/pdf, text/html or text/plain. |
| `bytes` | bigint | Always. | Size. |
| `sha256` | varchar | Always. | SHA-256 of the bytes, which are in the raw table documents. |
| `page_count` | integer | Null on 5. | Pages of a PDF; null for others. |
| `text_page_count` | integer | Null on 5. | Pages that have text; null for others. |
| `text_status` | varchar | Always. | Text, partial, none, unreadable, or not_pdf for what passages has. |

## `duckdata.data.senate.members.pages`

The text of every page of the PDFs, read without OCR. One row per page; '' for a page without text.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key with page_no; joins documents. |
| `page_no` | integer | Always. | Key with document_id: page of the PDF, from 1, not the printed number. |
| `page_text` | varchar | Always. | Text of the page. |

## `duckdata.data.senate.members.passages`

The text of the files that are no PDF: web pages and GPO's texts. One row per 50 lines, so that a search reads little.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key with passage_no; joins documents. |
| `passage_no` | integer | Always. | Key with document_id: its place, from 1. |
| `passage_text` | varchar | Always. | The lines; of a web page a line is a paragraph or a row of a table, its cells parted by \|. |
