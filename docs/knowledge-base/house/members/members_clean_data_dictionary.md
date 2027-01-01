# Members of Congress: clean tables data dictionary (`duckdata.data.house.members.*`)

How they are derived, checked and matched by name: [clean_tables.md](clean_tables.md). Types from [V72](../../../../incubator/V72__data_house_members.sql). Counts are of the build of 2027-01-01; where a column says only that it can be null, its table grows with GPO's records of hearings.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.members`) |
|---|---|---:|---|
| [`duckdata.data.house.members.current_members`](#duckdatadatahousememberscurrent_members) | One row per seat, a vacant one too: `seat`. | 441 | `members`, its rows of `MemberData.xml` |
| [`duckdata.data.house.members.members_elect`](#duckdatadatahousemembersmembers_elect) | One row per list and seat: `filename`, `seat`. | 882 | `members`, its other rows |
| [`duckdata.data.house.members.member_lists`](#duckdatadatahousemembersmember_lists) | One row per file: `filename`. | 3 | `member_files` |
| [`duckdata.data.house.members.committees`](#duckdatadatahousememberscommittees) | One row per committee or subcommittee: `committee_code`. | 136 | `committees`, `subcommittees`, `committee_sheet` |
| [`duckdata.data.house.members.committee_assignments`](#duckdatadatahousememberscommittee_assignments) | One row per Member and committee: `committee_code`, `bioguide_id`. | 2,506 | `committee_assignments` |
| [`duckdata.data.house.members.persons`](#duckdatadatahousememberspersons) | One row per Bioguide ID, both chambers: `bioguide_id`. | 4,163 | Those of `terms`, with `senators_lis` |
| [`duckdata.data.house.members.terms`](#duckdatadatahousemembersterms) | One row per person, Congress and chamber, out of every source that says so: `bioguide_id`, `congress`, `chamber`. | 26,143 | `members`, `directory_members`, `roll_call_members`, `gpo_record_members`, `documents`; of `senate.members`, `senators` and `documents` |
| [`duckdata.data.house.members.name_keys`](#duckdatadatahousemembersname_keys) | One row per person, Congress and chamber: `bioguide_id`, `congress`, `chamber`. | 26,143 | `terms`, `persons` and the names in `roll_call_members` and `gpo_record_members` |
| [`duckdata.data.house.members.service_tenures`](#duckdatadatahousemembersservice_tenures) | One row per Member: `state`, `name_as_printed`. | 437 | `documents`: the Clerk's Terms of Service |
| [`duckdata.data.house.members.biographies`](#duckdatadatahousemembersbiographies) | One row per person, in the book's order: `biography_no`. | 12,184 | `documents`: the Biographical Directory |
| [`duckdata.data.house.members.biography_service`](#duckdatadatahousemembersbiography_service) | One row per span: `biography_no`, `service_no`. | 13,945 | `documents`: the Biographical Directory |
| [`duckdata.data.house.members.directory_editions`](#duckdatadatahousemembersdirectory_editions) | One row per edition: `package_id`. | 239 | `directory_editions` |
| [`duckdata.data.house.members.directory_sections`](#duckdatadatahousemembersdirectory_sections) | One row per section: `package_id`, `granule_id`. | 15,024 | `directory_granules` |
| [`duckdata.data.house.members.directory_members`](#duckdatadatahousemembersdirectory_members) | One row per edition and Member, with the biography printed there: `package_id`, `granule_id`. | 11,646 | `directory_members` |
| [`duckdata.data.house.members.roll_calls`](#duckdatadatahousemembersroll_calls) | One row per roll call: `roll_call_id`. | 438 | `roll_calls` |
| [`duckdata.data.house.members.roll_call_votes`](#duckdatadatahousemembersroll_call_votes) | One row per Member and roll call: `roll_call_id`, `row_no`. | 189,332 | `roll_call_members`; IDs before 2003 by `name_keys` |
| [`duckdata.data.house.members.record_issues`](#duckdatadatahousemembersrecord_issues) | One row per issue, and each Congress's opening day: `package_id`. | 405 | `gpo_records`, collection `CREC` |
| [`duckdata.data.house.members.record_members`](#duckdatadatahousemembersrecord_members) | One row per name and role in an issue: `package_id`, `row_no`. | 234,331 | `gpo_record_members` of `CREC` |
| [`duckdata.data.house.members.bill_histories`](#duckdatadatahousemembersbill_histories) | One row per year: `package_id`. | 44 | `gpo_records`, collection `HOB` |
| [`duckdata.data.house.members.bill_history_members`](#duckdatadatahousemembersbill_history_members) | One row per name and role in a year: `package_id`, `row_no`. | 49,858 | `gpo_record_members` of `HOB` |
| [`duckdata.data.house.members.hearings`](#duckdatadatahousemembershearings) | One row per volume: `package_id`. | 8,551 | `gpo_records`, collection `CHRG` |
| [`duckdata.data.house.members.hearing_members`](#duckdatadatahousemembershearing_members) | One row per name in a record: `package_id`, `row_no`. | 201,182 | `gpo_record_members` of `CHRG` |
| [`duckdata.data.house.members.hearing_committees`](#duckdatadatahousemembershearing_committees) | One row per hearing and committee: `package_id`, `committee_no`. | 8,745 | Its `extension`: `congCommittee` |
| [`duckdata.data.house.members.hearing_references`](#duckdatadatahousemembershearing_references) | One row per thing GPO's record names: `package_id`, `reference_no`. | 14,441 | Its `extension`: nine elements |
| [`duckdata.data.house.members.documents`](#duckdatadatahousemembersdocuments) | One row per file: `document_id`. | 264 | `documents` |
| [`duckdata.data.house.members.pages`](#duckdatadatahousememberspages) | One row per page: `document_id`, `page_no`. | 30,943 | `documents`, the PDFs |
| [`duckdata.data.house.members.passages`](#duckdatadatahousememberspassages) | One row per 50 lines, so that a search reads little: `document_id`, `passage_no`. | 121,661 | `documents`, the others |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages` and `passages` for new files only; the others from one lake snapshot, replaced whole in one transaction. |
| Text | As the source writes it, without spare spaces. No empty string stands for nothing: null does. Only `page_text` of a page without text is `''`. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date` and `dd_sourced_at` end every table and are left out below: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). A row made of several carries the latest of each. |

## `duckdata.data.house.members.current_members`

Who sits in the House today: one row per seat, a vacant one too. 435 seats of Representatives and six of Delegates and the Resident Commissioner. bioguide_id is null where is_vacant; the predecessor_ columns tell who left the seat in this Congress.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The Clerk's file, MemberData.xml. |
| `congress` | smallint | Always. | Congress of the list. |
| `seat` | varchar | Always. | Key: State and district, such as AZ07; 00 is at large. |
| `state` | varchar | Always. | Postal code, AS, DC, GU, MP, PR and VI among them. |
| `state_name` | varchar | Always. | State or territory in words. |
| `district` | smallint | Always. | Number of the district; 0 is at large, a Delegate or the Resident Commissioner. |
| `district_name` | varchar | Always. | As the Clerk says it: 7th, At Large, Delegate, Resident Commissioner. |
| `is_vacant` | boolean | Always. | Whether nobody holds the seat on the day of the list. |
| `bioguide_id` | varchar | Null on 4. | Bioguide ID of the Member; null while the seat is vacant. |
| `last_name` | varchar | Null on 4. | Surname, with its capitals and accents; null while vacant. |
| `first_name` | varchar | Null on 4. | First name; null while vacant. |
| `middle_name` | varchar | Null on 300. | Middle names or initials, less a nickname; null for none. |
| `suffix` | varchar | Null on 425. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Null on 435. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `courtesy` | varchar | Null on 4. | Mr., Mrs., Ms., Miss; null while vacant. |
| `official_name` | varchar | Null on 4. | The whole name as the House writes it; null while vacant. |
| `formal_name` | varchar | Null on 4. | How a Member is called on the floor: Mr. Johnson of Georgia; null while vacant. |
| `list_name` | varchar | Null on 4. | Surname, first name; null while vacant. |
| `sort_name` | varchar | Null on 4. | The same in capitals without accents; null while vacant. |
| `party` | varchar | Null on 4. | D, R or I; null while vacant. |
| `caucus` | varchar | Null on 4. | Party the Member caucuses with: D or R; null while vacant. |
| `prior_congress` | smallint | Null on 77. | Congress before this one in which the Member sat; null for none the Clerk gives. |
| `home_town` | varchar | Null on 4. | Town of residence; null while vacant. |
| `office_building` | varchar | Can be null; never is so far. | CHOB Cannon, LHOB Longworth, RHOB Rayburn; null where none is given. |
| `office_room` | varchar | Can be null; never is so far. | Room number; null where none is given. |
| `office_zip` | varchar | Can be null; never is so far. | ZIP code of the office; null where none is given. |
| `office_zip4` | varchar | Can be null; never is so far. | Its last four digits; null where none is given. |
| `phone` | varchar | Can be null; never is so far. | Telephone of the office in Washington; null where none is given. |
| `elected_date` | date | Null on 4. | Day of the election the Member holds the seat by; null while vacant. |
| `sworn_date` | date | Null on 4. | Day the Member took the oath; null for a Member-elect. |
| `footnote` | varchar | Null on 425. | The Clerk's note on a seat that changed hands; null for none. |
| `predecessor_cause` | varchar | Null on 425. | Why the last holder left in this Congress: D death, R resignation; null if none left. |
| `predecessor_bioguide_id` | varchar | Null on 425. | Bioguide ID of who left; joins persons; null if none left. |
| `predecessor_last_name` | varchar | Null on 425. | Surname of who left; null if none left. |
| `predecessor_first_name` | varchar | Null on 425. | First name of who left; null if none left. |
| `predecessor_middle_name` | varchar | Null on 437. | Middle name of who left; null for none. |
| `predecessor_official_name` | varchar | Null on 425. | Whole name of who left; null if none left. |
| `predecessor_formal_name` | varchar | Null on 425. | How the House called who left; null if none left. |
| `predecessor_title` | varchar | Null on all 441. | Title of who left; the Clerk has left it empty so far. |
| `predecessor_sort_name` | varchar | Null on 425. | Name of who left in capitals; null if none left. |
| `predecessor_party` | varchar | Null on 425. | Party of who left; null if none left. |
| `predecessor_vacate_date` | date | Null on 425. | Day the seat became vacant; null if none left. |
| `predecessor_footnote` | varchar | Null on 427. | The Clerk's note on that; null for none. |

## `duckdata.data.house.members.members_elect`

Who was elected to a House before it met, from the Clerk's unofficial lists. One row per list and seat; the columns are those of current_members. Nobody here has sat by it: for who did, use current_members and terms.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | Key with seat: the list. |
| `congress` | smallint | Always. | Congress of the list. |
| `seat` | varchar | Always. | Key with filename: State and district, such as AZ07; 00 is at large. |
| `state` | varchar | Always. | Postal code, AS, DC, GU, MP, PR and VI among them. |
| `state_name` | varchar | Always. | State or territory in words. |
| `district` | smallint | Always. | Number of the district; 0 is at large, a Delegate or the Resident Commissioner. |
| `district_name` | varchar | Always. | As the Clerk says it: 7th, At Large, Delegate, Resident Commissioner. |
| `is_vacant` | boolean | Always. | Whether nobody holds the seat on the day of the list. |
| `bioguide_id` | varchar | Can be null; never is so far. | Bioguide ID, which a new Member has before the oath; null where not yet given. |
| `last_name` | varchar | Can be null; never is so far. | Surname, with its capitals and accents; null while vacant. |
| `first_name` | varchar | Can be null; never is so far. | First name; null while vacant. |
| `middle_name` | varchar | Null on 607. | Middle names or initials, less a nickname; null for none. |
| `suffix` | varchar | Null on 848. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Null on 872. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `courtesy` | varchar | Can be null; never is so far. | Mr., Mrs., Ms., Miss; null while vacant. |
| `official_name` | varchar | Can be null; never is so far. | The whole name as the House writes it; null while vacant. |
| `formal_name` | varchar | Can be null; never is so far. | How a Member is called on the floor: Mr. Johnson of Georgia; null while vacant. |
| `list_name` | varchar | Can be null; never is so far. | Surname, first name; null while vacant. |
| `sort_name` | varchar | Can be null; never is so far. | The same in capitals without accents; null while vacant. |
| `party` | varchar | Can be null; never is so far. | D, R or I; null while vacant. |
| `caucus` | varchar | Can be null; never is so far. | Party the Member caucuses with: D or R; null while vacant. |
| `prior_congress` | smallint | Null on 172. | Congress before this one in which the Member sat; null for none the Clerk gives. |
| `home_town` | varchar | Can be null; never is so far. | Town of residence; null while vacant. |
| `office_building` | varchar | Can be null; never is so far. | CHOB Cannon, LHOB Longworth, RHOB Rayburn; null where none is given. |
| `office_room` | varchar | Can be null; never is so far. | Room number; null where none is given. |
| `office_zip` | varchar | Can be null; never is so far. | ZIP code of the office; null where none is given. |
| `office_zip4` | varchar | Can be null; never is so far. | Its last four digits; null where none is given. |
| `phone` | varchar | Can be null; never is so far. | Telephone of the office in Washington; null where none is given. |
| `elected_date` | date | Can be null; never is so far. | Day of the election the Member holds the seat by; null while vacant. |
| `sworn_date` | date | Null on all 882. | Empty: nobody on these lists has been sworn by them. |
| `footnote` | varchar | Null on all 882. | The Clerk's note on a seat that changed hands; null for none. |
| `predecessor_cause` | varchar | Null on all 882. | Why the last holder left in this Congress: D death, R resignation; null if none left. |
| `predecessor_bioguide_id` | varchar | Null on all 882. | Bioguide ID of who left; joins persons; null if none left. |
| `predecessor_last_name` | varchar | Null on all 882. | Surname of who left; null if none left. |
| `predecessor_first_name` | varchar | Null on all 882. | First name of who left; null if none left. |
| `predecessor_middle_name` | varchar | Null on all 882. | Middle name of who left; null for none. |
| `predecessor_official_name` | varchar | Null on all 882. | Whole name of who left; null if none left. |
| `predecessor_formal_name` | varchar | Null on all 882. | How the House called who left; null if none left. |
| `predecessor_title` | varchar | Null on all 882. | Title of who left; the Clerk has left it empty so far. |
| `predecessor_sort_name` | varchar | Null on all 882. | Name of who left in capitals; null if none left. |
| `predecessor_party` | varchar | Null on all 882. | Party of who left; null if none left. |
| `predecessor_vacate_date` | date | Null on all 882. | Day the seat became vacant; null if none left. |
| `predecessor_footnote` | varchar | Null on all 882. | The Clerk's note on that; null for none. |

## `duckdata.data.house.members.member_lists`

The Clerk's files of Members: today's list and the unofficial ones of Members-elect. One row per file; joins current_members and members_elect by filename.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | Key: MemberData.xml is today's list. |
| `congress` | smallint | Always. | Congress the list is of. |
| `congress_text` | varchar | Always. | The same in the Clerk's words. |
| `session` | tinyint | Always. | Session of that Congress, 1 or 2. |
| `is_members_elect` | boolean | Always. | Whether it lists who was elected, not who sits. |
| `published_date` | date | Always. | Day the Clerk dates the file. |
| `majority_party` | varchar | Always. | Party of the majority: R or D. |
| `minority_party` | varchar | Always. | Party of the minority. |
| `clerk_name` | varchar | Always. | The Clerk of the House who signs it. |
| `website_url` | varchar | Always. | The Clerk's website. |

## `duckdata.data.house.members.committees`

The House's and the joint committees with their subcommittees, as the Clerk lists them today. One row per committee or subcommittee in his list, in his sheet of addresses or in both; who sits is in committee_assignments. In the first weeks of a Congress the list has none and the rows are of the sheet.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `committee_code` | varchar | Always. | Key: AG00 is a committee, AG14 a subcommittee of it. |
| `kind` | varchar | Always. | Committee or subcommittee. |
| `committee_name` | varchar | Always. | Name. |
| `parent_committee_code` | varchar | Always. | The committee it belongs to; its own code for a committee. |
| `parent_committee_name` | varchar | Always. | Name of that committee. |
| `committee_type` | varchar | Can be null; never is so far. | Standing, select or joint, of the parent; null for a subcommittee of the sheet alone. |
| `in_list` | boolean | Always. | Whether the Clerk's list of Members, MemberData.xml, has it. |
| `in_sheet` | boolean | Always. | Whether the Clerk's Committee Data.xlsx has it. |
| `header_text` | varchar | Null on 126. | The Clerk's remark on who sits ex officio; null for none. |
| `majority_seats` | smallint | Can be null; never is so far. | Seats of the majority; null where in_list is false. |
| `minority_seats` | smallint | Can be null; never is so far. | Seats of the minority; null where in_list is false. |
| `room` | varchar | Can be null; never is so far. | Room number; null where in_list is false. |
| `building` | varchar | Can be null; never is so far. | RHOB, LHOB, CHOB, FHOB Ford, C the Capitol; null where in_list is false. |
| `zip` | varchar | Can be null; never is so far. | ZIP code; null where in_list is false. |
| `zip4` | varchar | Null on 111. | Its last four digits; null where the Clerk gives none. |
| `phone` | varchar | Can be null; never is so far. | Telephone without the area code; null where in_list is false. |
| `sheet_name` | varchar | Can be null; never is so far. | Name in the Clerk's Committee Data.xlsx; null where in_sheet is false, as each of the next five. |
| `sheet_type` | varchar | Can be null; never is so far. | Kind in that sheet. |
| `sheet_address` | varchar | Can be null; never is so far. | Room and building in words, from that sheet. |
| `sheet_city` | varchar | Can be null; never is so far. | City, from that sheet. |
| `sheet_state` | varchar | Can be null; never is so far. | State, from that sheet. |
| `sheet_zip` | varchar | Can be null; never is so far. | ZIP code, from that sheet. |
| `sheet_phone` | varchar | Can be null; never is so far. | Telephone with the area code, from that sheet. |
| `website_url` | varchar | Null on 111. | Website, from that sheet; null for a subcommittee, which has none. |

## `duckdata.data.house.members.committee_assignments`

Who sits on which House committee and subcommittee today. One row per Member and committee; a Member without any has no row. Empty in the first weeks of a Congress, until the House has named its committees.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `committee_code` | varchar | Always. | Key with bioguide_id; joins committees. |
| `kind` | varchar | Always. | Committee or subcommittee. |
| `committee_name` | varchar | Always. | Name of it. |
| `parent_committee_code` | varchar | Always. | The committee it belongs to; its own code for a committee. |
| `parent_committee_name` | varchar | Always. | Name of that committee. |
| `bioguide_id` | varchar | Always. | Key with committee_code: the Member. |
| `seat` | varchar | Always. | The Member's seat; joins current_members. |
| `member_name` | varchar | Always. | The Member's whole name. |
| `state` | varchar | Always. | State of the seat. |
| `district` | smallint | Always. | District of the seat; 0 is at large. |
| `party` | varchar | Always. | Party of the Member. |
| `caucus` | varchar | Always. | Party the Member sits with, whose ranks party_rank counts. |
| `party_rank` | smallint | Always. | Place among the Members of that side, 1 the first. |
| `leadership_position` | varchar | Null on 2,329. | Chairman, Ranking Member and so on; null for none. |

## `duckdata.data.house.members.persons`

Everybody with a Bioguide ID that a source ties to a seat: who they are. One row per Bioguide ID, both chambers; when and where they sat is in terms. The first table to join a name or an ID to.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key: the ID Congress gives a person for good. |
| `name` | varchar | Always. | Surname, first names: as in the latest and best list. |
| `last_name` | varchar | Always. | Surname of that. |
| `first_names` | varchar | Can be null. | First and middle names of that; null for two known by surname alone. |
| `suffix` | varchar | Can be null. | Jr., Sr., II and so on; null for none. |
| `nickname` | varchar | Can be null. | Name in quotation marks or brackets, such as Buddy; null for none. |
| `full_first_names` | varchar | Can be null. | First names in full and suffix by the Biographical Directory; null where not in it. |
| `name_variants` | varchar[] | Always. | Every way the sources write the name. |
| `born_date` | date | Can be null. | Day of birth; null where no source gives it whole. |
| `born_date_from` | varchar | Can be null. | Biographical directory, which goes first, or directory; null without the day. |
| `born` | varchar | Can be null. | Where and when born, in the Biographical Directory's words; null where not in it. |
| `died_date` | date | Can be null. | Day of death; null where none is told, which is not to say alive. |
| `died_date_from` | varchar | Can be null. | Which source tells it, the Senate's lists first; null without the day. |
| `died` | varchar | Can be null. | Where and when died, in the Biographical Directory's words; null where not in it. |
| `relatives` | varchar | Can be null. | Kin in Congress, in the Biographical Directory's words; null for none. |
| `in_house` | boolean | Always. | Whether ever in the House, by terms. |
| `in_senate` | boolean | Always. | Whether ever in the Senate, by terms. |
| `states` | varchar[] | Always. | States represented; empty where no source gives one. |
| `first_congress` | smallint | Can be null. | First Congress in terms; null for who died before the oath, as Luke Letlow. |
| `last_congress` | smallint | Can be null. | Last Congress in terms; null for who died before the oath. |
| `is_current` | boolean | Always. | Whether the person sits today. |
| `lis_member_id` | varchar | Can be null. | ID in the Senate's legislative system, such as S316; null but for Senators of today. |
| `biography_no` | integer | Can be null. | Joins biographies; null where not in the book or not found. |

## `duckdata.data.house.members.terms`

Who sat in which chamber in which Congress. One row per person, Congress and chamber, out of every source that says so; told_by names them. Only who has a Bioguide ID: every Senator since 1789 but one, the House in full since 1983 and in part before (clean_tables.md).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key with congress and chamber; joins persons. |
| `congress` | smallint | Always. | Key with bioguide_id and chamber. |
| `chamber` | varchar | Always. | Key with bioguide_id and congress: house or senate. |
| `state` | varchar | Can be null. | State represented; null in the few rows whose sources give none. |
| `district` | smallint | Can be null. | District last told; 0 is at large; null for Senators and where no source tells, as before 1997. |
| `party` | varchar | Can be null. | Party last told, by the Senate's code: D, R, I, and older ones such as W for Whig (clean_tables.md); null where none is told, where sources of one day differ and where the party has no code, such as the Greenbackers. |
| `party_name` | varchar | Can be null. | The same in words, also of a party without a code; null where party is null for another reason. |
| `parties` | varchar[] | Can be null. | Every party told in that Congress, by code or else by name; more than one for who changed; null where untold. |
| `start_date` | date | Can be null. | First day of service in this Congress; null where no source states it. |
| `start_date_from` | varchar | Can be null. | Which source states it; null without the day. |
| `end_date` | date | Can be null. | Last day, or the day the next Congress begins; null where serving or not stated. |
| `end_date_from` | varchar | Can be null. | Which source states it; null without the day. |
| `first_seen_date` | date | Can be null. | First day a list, a roll call or the Record has the person; null for none. |
| `last_seen_date` | date | Can be null. | Last such day, after end_date where the Record still names who has left; null for none. |
| `is_current` | boolean | Always. | Whether the person sits today. |
| `congress_start_date` | date | Always. | Day the Congress began by law, not the person. |
| `congress_end_date` | date | Always. | Day the next one begins by law. |
| `told_by` | varchar[] | Always. | The sources: senate by state, senate chronology, biographical directory, clerk, directory, roll call, history of bills, record, hearing, senate, terms of service. |

## `duckdata.data.house.members.name_keys`

To find a person by name, State, chamber and day. One row per person, Congress and chamber: a row of terms with every key of the name. How to match, and how often two share a name: clean_tables.md.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Always. | Key with congress and chamber; joins persons. |
| `congress` | smallint | Always. | Key with bioguide_id and chamber. |
| `chamber` | varchar | Always. | Key with bioguide_id and congress: house or senate. |
| `last_name_key` | varchar | Always. | Surname in lower case, letters alone, no accents: oconnor, sanchez. |
| `last_name_keys` | varchar[] | Always. | That of every variant of the surname. |
| `first_name_keys` | varchar[] | Always. | Each first, middle and nickname of every variant, the same way; no initials. |
| `first_initials` | varchar[] | Can be null. | First letters the first names begin with; null for two known by surname alone. |
| `last_name` | varchar | Always. | Surname as persons has it. |
| `suffix` | varchar | Can be null. | Jr., Sr., II and so on; null for none. |
| `nicknames` | varchar[] | Can be null. | Nicknames the sources give; null for none. |
| `state` | varchar | Can be null. | State represented; null in the few rows whose sources give none. |
| `district` | smallint | Can be null. | District; 0 is at large; null for Senators and where untold. |
| `party` | varchar | Can be null. | Party last told, by code; null where untold or without a code. |
| `valid_from` | date | Always. | First day to match from: start_date, else the day the Congress began. |
| `valid_to` | date | Always. | Last day to match to: end_date, else the first day as a Senator of who left the House for the Senate, else the day the next Congress begins. |
| `is_stated` | boolean | Always. | Whether the sources state those days; false where the Congress's stand in. |
| `same_name_in_state` | smallint | Always. | Others of this surname in the chamber for the State in that Congress; 0 is safe. |
| `same_name_in_congress` | smallint | Always. | Others of this surname in either chamber in that Congress. |

## `duckdata.data.house.members.service_tenures`

How long each Member of the House has served, from the Clerk's PDF. One row per Member it lists: those of its date, so that in the first weeks of a Congress it has some who left.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `bioguide_id` | varchar | Can be null; never is so far. | The Member, found by State and name in the Clerk's lists or, for who has left, in GPO's records; null where neither tells. |
| `name_as_printed` | varchar | Always. | Key with state: surname, then first name, as printed. |
| `state` | varchar | Always. | Key with name_as_printed: postal code of the State or territory. |
| `party` | varchar | Always. | Republican, Democrat or Independent. |
| `term_count` | smallint | Always. | Terms served, this one included. |
| `congresses` | smallint[] | Always. | Congresses served in. |
| `congresses_as_printed` | varchar | Always. | The same in the Clerk's words: 105th to 115th; 117th to 119th. |
| `since_date` | date | Always. | Day the present service began. |
| `document_id` | varchar | Always. | The file it was read from; joins documents and pages or passages. |

## `duckdata.data.house.members.biographies`

Every biography of the printed Biographical Directory of the United States Congress, 1774 to 2005. One row per person, in the book's order, also those before Bioguide IDs are told: bioguide_id is null for 86 in 100. Cross references such as BAKER, Nancy Kassebaum are rows too.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `biography_no` | integer | Always. | Key: place in the book. |
| `bioguide_id` | varchar | Null on 8,919. | Bioguide ID found by surname, State and time (clean_tables.md); null where no source tells it. |
| `name_as_printed` | varchar | Always. | The heading, relatives included. |
| `last_name` | varchar | Always. | Surname in the book's capitals. |
| `first_names` | varchar | Always. | First and middle names. |
| `suffix` | varchar | Null on 11,732. | Jr., Sr., II and so on; null for none. |
| `other_names` | varchar | Null on 12,004. | Nicknames, or what tells two apart: of Ohio; null for none. |
| `relatives` | varchar | Null on 10,149. | Kin in Congress, in the book's words; null for none. |
| `offices` | varchar | Always. | What the person was: a Representative and a Senator from Ohio. |
| `see_also` | varchar | Null on 12,171. | The name its biography stands under, of the 13 entries that only refer to it; null for every other. |
| `states` | varchar[] | Always. | States in that, in words. |
| `born_date` | date | Null on 679. | Day of birth; null where the book gives no whole date. |
| `born` | varchar | Null on 38. | Where and when born, in the book's words; null where it does not say. |
| `died_date` | date | Null on 1,719. | Day of death; null where alive in 2005 or not given whole. |
| `died` | varchar | Null on 1,574. | Where and when died, in the book's words; null where it does not say. |
| `biography` | varchar | Always. | The whole text, its lines joined. |
| `bibliography` | varchar | Null on 10,044. | Books on the person; null for none. |
| `document_id` | varchar | Always. | The book; joins documents and, with the page numbers, pages. |
| `first_page_no` | integer | Always. | Page of the PDF it starts on. |
| `last_page_no` | integer | Always. | Page of the PDF it ends on. |

## `duckdata.data.house.members.biography_service`

The spans of service in Congress a biography states with their days. One row per span; also of those without a Bioguide ID. Other offices are left out, as are the spans given in years alone: most of the Continental Congress.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `biography_no` | integer | Always. | Key with service_no; joins biographies. |
| `service_no` | integer | Always. | Key with biography_no: its place in the text. |
| `bioguide_id` | varchar | Null on 9,826. | Bioguide ID of the person; null where no source tells it. |
| `chamber` | varchar | Always. | House, of Delegates too, or senate; continental for the Congress before 1789-03-04. |
| `parties` | varchar[] | Always. | Parties the biography names for the time, in turn and in the book's words; empty for none, as before 1830 often. |
| `start_date` | date | Null on 29. | First day; null where misprinted or where the book gives the last one alone. |
| `end_date` | date | Null on 490. | Last day; null where misprinted, given without a day, or still serving when the book was printed. |
| `is_open` | boolean | Always. | Whether the book says present: serving when it was printed, in 2005. |
| `first_congress` | smallint | Null on 31. | Congress of the first day; null without one and before 1789. |
| `last_congress` | smallint | Null on 12. | Congress of the last day; null without one and before 1789. |
| `dates_as_printed` | varchar | Always. | The dates in the book's words. |
| `passage` | varchar | Null on 42. | The words before them, which say what of; null where the dates open the sentence. |

## `duckdata.data.house.members.directory_editions`

The editions of the Congressional Directory that GPO has, 1869 to today. One row per edition; the 22 since 1997 in parts list their Members in directory_members. The text of every other is in passages or, of those without one, pages.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key: GPO's ID, with the day of the edition. |
| `title` | varchar | Always. | GPO's title. |
| `congress` | smallint | Always. | Congress it was printed for. |
| `congress_years` | varchar | Always. | Its years. |
| `session` | tinyint | Null on 32. | Session it was printed for; null where GPO gives none. |
| `edition` | varchar | Null on 54. | First Edition and so on; null for none. |
| `issued_date` | date | Always. | Day of the edition. |
| `closed_date` | date | Always. | Day its content was closed. |
| `is_digitized` | boolean | Always. | Whether GPO scanned a printed book. |
| `is_interim` | boolean | Always. | Whether it is an interim edition. |
| `is_current_edition` | boolean | Always. | Whether GPO marks it as today's. |
| `listed_members` | integer | Always. | Rows it has in directory_members. |
| `publisher` | varchar | Always. | Who published it. |
| `digital_origin` | varchar | Always. | Born digital or reformatted digital. |
| `extent` | varchar | Always. | Number of pages in words. |
| `sudocs` | varchar | Always. | Superintendent of Documents number. |
| `ils_system_id` | varchar | Always. | ID in GPO's library catalogue. |
| `isbn` | varchar | Null on 227. | ISBN; null for none. |
| `former_package_id` | varchar | Always. | GPO's earlier ID. |
| `preferred_citation` | varchar | Always. | How to cite it. |
| `wais_database_name` | varchar | Null on 217. | Name of GPO's former database; null for none. |
| `ingested_date` | date | Always. | Day GPO took it in. |
| `record_created_date` | date | Always. | Day GPO made its record. |
| `record_changed_date` | date | Always. | Day GPO last changed it. |
| `cong_doc_type` | varchar | Null on 220. | H or S where it is a document of that chamber too; null where not. |
| `cong_doc_congress` | smallint | Null on 220. | Congress of that document; null where none. |
| `cong_doc_number` | varchar | Null on 220. | Number of that document; null where none. |
| `cong_comm_print_chamber` | varchar | Null on 233. | Chamber of the committee print it is too; null where none. |
| `cong_comm_print_congress` | smallint | Null on 233. | Congress of that print; null where none. |
| `cong_comm_print_number` | varchar | Null on 233. | Number of that print; null where none. |
| `pdf_url` | varchar | Always. | Its PDF. |
| `text_url` | varchar | Null on 22. | GPO's text of it; null where there is none. |
| `sitemap_changed_at` | timestamptz | Always. | Last change by GPO's sitemap. |
| `document_id` | varchar | Always. | The file held; joins documents, and passages where it is text, pages where a PDF. |

## `duckdata.data.house.members.directory_sections`

The sections of an edition that GPO describes on their own: a Member, a committee, an office. One row per section; the Member of a section is in directory_members.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with granule_id; joins directory_editions. |
| `granule_id` | varchar | Always. | Key with package_id: GPO's ID of the section. |
| `section_no` | integer | Always. | Its place in the edition, from 1. |
| `title` | varchar | Always. | GPO's title. |
| `part_name` | varchar | Can be null; never is so far. | Part of the book; null for none. |
| `granule_class` | varchar | Always. | Kind: CONGRESSMEMBERSTATE, HOUSECOMMITTEES, TERMSOFSERVICE and so on. |
| `sub_granule_class` | varchar | Null on 2,160. | REPRESENTATIVE, SENATOR, DELEGATE, STATEDELEGATION; null outside the delegations. |
| `state` | varchar | Null on 2,160. | State of a section of a delegation; null for others. |
| `state_type` | varchar | Null on 2,160. | STATE, TERRITORY or DISTRICT; null outside the delegations. |
| `state_population` | bigint | Null on 2,162. | Persons living in the State, as the edition prints it; null outside the delegations. |
| `state_name` | varchar | Null on 2,396. | Name of the State; null outside the delegations. |
| `territory_name` | varchar | Null on 14,788. | Name of the territory; null for States. |
| `graphics_in_pdf` | boolean | Null on 14,176. | Whether GPO says that it has pictures; null where it does not say. |
| `search_title` | varchar | Always. | GPO's title for searching. |
| `former_granule_id` | varchar | Always. | GPO's earlier ID. |
| `preferred_citation` | varchar | Always. | How to cite it. |
| `details_url` | varchar | Always. | GPO's page of it. |
| `pdf_url` | varchar | Always. | Its PDF. |
| `html_url` | varchar | Always. | Its text. |

## `duckdata.data.house.members.directory_members`

Each Senator, Representative, Delegate and Resident Commissioner in the editions of 1997 to 2022. One row per edition and Member, with the biography printed there. 15 rows have no bioguide_id: vacant seats and those GPO did not match.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with granule_id; joins directory_editions. |
| `granule_id` | varchar | Always. | Key with package_id: the Member's section; joins directory_sections. |
| `issued_date` | date | Always. | Day of the edition. |
| `bioguide_id` | varchar | Null on 15. | Bioguide ID by GPO; null for a vacant seat and in a few other rows. |
| `display_name` | varchar | Null on 6. | The name GPO shows; null for some vacant seats. |
| `name_parsed` | varchar | Null on 6. | The name as printed, the surname in capitals; null for some vacant seats. |
| `name_first_last` | varchar | Null on 15. | GPO's standard name, first name first; null where GPO did not match the row. |
| `name_last_first` | varchar | Null on 15. | GPO's standard name, surname first; null where GPO did not match the row. |
| `names_other` | varchar[] | Always. | Other names GPO knows. |
| `chamber` | varchar | Always. | House or senate. |
| `member_type` | varchar | Always. | SENATOR, REPRESENTATIVE, DELEGATE or RESIDENTCOMMISSIONER. |
| `affiliation` | varchar | Always. | The chamber in words. |
| `congress` | smallint | Always. | Congress the Member is listed in. |
| `party` | varchar | Null on 1. | D, R, I, ID or L as GPO codes it; null in one row. |
| `state` | varchar | Always. | Postal code of the State or territory. |
| `district` | smallint | Null on 2,302. | Number of the district; 0 is at large; null for a Senator. |
| `biography` | varchar | Null on 6. | The Directory's biography, with its line breaks; null where there is none. |
| `born_date` | date | Null on 289. | Day of birth that biography gives; null where it gives no whole date. |
| `zip_codes` | varchar[] | Null on 2,198. | ZIP codes of the district; null for a Senator and where not printed. |
| `constituents` | bigint | Null on 2,444. | Persons living in the district; null for a Senator and where not printed. |
| `constituents_text` | varchar | Null on 11,628. | What the edition prints there where it is not a whole number, or one too short to be a count; null otherwise. |
| `constituents_year` | smallint | Null on 2,453. | Year of that count; null for a Senator and where not printed. |
| `online_urls` | varchar[] | Always. | Websites and mail addresses. |

## `duckdata.data.house.members.roll_calls`

The House's roll calls read for their rosters: the first of each month and the last of each year since 1990. One row per roll call; the votes are in roll_call_votes. A sample to know who sat when, not every vote of the House.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `roll_call_id` | varchar | Always. | Key: the Clerk's file, with year and number. |
| `congress` | smallint | Always. | Number of the Congress: the 119th sat from 2025-01-03. |
| `session` | tinyint | Always. | Session of the Congress. |
| `roll_call_no` | smallint | Always. | Number in its year. |
| `voted_at` | timestamptz | Always. | When the vote was, from the House's time in Washington. |
| `voted_date` | date | Always. | Day of it in Washington. |
| `majority_party` | varchar | Always. | Party of the majority. |
| `sitting_as` | varchar | Always. | The House, or the Committee of the Whole that voted. |
| `in_committee` | boolean | Always. | Whether it was the Committee of the Whole. |
| `measure` | varchar | Can be null; never is so far. | Bill or resolution, such as H R 5110; null for none. |
| `vote_question` | varchar | Null on 1. | What was asked: On Passage; null in one. |
| `vote_type` | varchar | Always. | YEA-AND-NAY, RECORDED VOTE, 2/3 YEA-AND-NAY, QUORUM. |
| `vote_result` | varchar | Always. | Passed, Agreed to, Failed. |
| `description` | varchar | Null on 98. | Title of the measure or what the vote was on; null where the Clerk gives none. |
| `amendment_no` | integer | Null on 406. | Number of the amendment; null where none was voted on. |
| `amendment_author` | varchar | Null on 406. | Who offered it; null where none was voted on. |
| `yeas` | smallint | Can be null; never is so far. | Yea and Aye votes, by the Clerk; null where a person was voted for. |
| `nays` | smallint | Can be null; never is so far. | Nay and No votes; null likewise. |
| `present` | smallint | Can be null; never is so far. | Members who voted Present; null likewise. |
| `not_voting` | smallint | Can be null; never is so far. | Members who did not vote; null likewise. |

## `duckdata.data.house.members.roll_call_votes`

How each Member voted in the roll calls of roll_calls. One row per Member and roll call.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `roll_call_id` | varchar | Always. | Key with row_no; joins roll_calls. |
| `row_no` | smallint | Always. | Key with roll_call_id: place in the Clerk's list. |
| `congress` | smallint | Always. | Number of the Congress: the 119th sat from 2025-01-03. |
| `bioguide_id` | varchar | Null on 12. | Bioguide ID: the Clerk's since 2003, before that found by name; null where not found. |
| `bioguide_id_from` | varchar | Null on 12. | Source or name; null where not found. |
| `name` | varchar | Always. | Name in the list, such as Davis (VA). |
| `unaccented_name` | varchar | Null on 65,808. | The same without accents; null before 2003. |
| `sort_name` | varchar | Null on 65,808. | The same for sorting; null before 2003. |
| `party` | varchar | Always. | Party as the source codes it: D, R, I. |
| `state` | varchar | Null on 26. | Postal code; null for 26 votes of Delegates the Clerk gives as XX. |
| `role` | varchar | Always. | Legislator. |
| `vote` | varchar | Always. | Yea, Nay, Aye, No, Present, Not Voting, or the person voted for. |

## `duckdata.data.house.members.record_issues`

The days of the Congressional Record read for who spoke and voted: one a month since 1994. One row per issue, and each Congress's opening day; who is in record_members.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key: GPO's ID, with the day. |
| `issued_date` | date | Always. | Day of the issue. |
| `title` | varchar | Always. | GPO's title. |
| `part_number` | varchar | Can be null; never is so far. | Volume and number in words; null where not given. |
| `volume` | smallint | Always. | Volume. |
| `issue` | smallint | Always. | Number in the volume. |
| `congress` | smallint | Always. | Number of the Congress: the 119th sat from 2025-01-03. |
| `session` | tinyint | Can be null; never is so far. | Session of the Congress; null where not given. |
| `book_count` | smallint | Always. | Books it was bound in. |
| `append_id` | varchar | Null on 398. | GPO's mark of a second issue of a day; null for none. |
| `pages` | varchar | Can be null; never is so far. | Number of pages in words; null where not given. |
| `wais_database_name` | varchar | Always. | Name of GPO's former database. |
| `ingested_date` | date | Always. | Day GPO took it in. |
| `pdf_url` | varchar | Null on 12. | Its PDF, not held here; null for none. |
| `sitemap_changed_at` | timestamptz | Always. | Last change by GPO's sitemap. |
| `other_elements` | varchar | Null on all 405. | JSON of what else GPO's record says; null for nothing. |

## `duckdata.data.house.members.record_members`

The Members an issue of the Congressional Record names, and what they did there. One row per name and role in an issue.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with row_no; joins record_issues. |
| `row_no` | integer | Always. | Key with package_id: place in GPO's record. |
| `issued_date` | date | Always. | Day of the issue. |
| `bioguide_id` | varchar | Null on 861. | Bioguide ID by GPO; null where not matched. |
| `name_parsed` | varchar | Always. | Name as printed. |
| `name_first_last` | varchar | Null on 861. | GPO's standard name; null where not matched. |
| `name_last_first` | varchar | Null on 861. | The same, surname first; null where not matched. |
| `names_other` | varchar[] | Always. | Other names GPO knows. |
| `chamber` | varchar | Can be null; never is so far. | House or senate; null where not matched. |
| `congress` | smallint | Always. | Congress of the issue. |
| `congress_as_sent` | smallint | Always. | Congress beside the name, which can be another by mistake. |
| `party` | varchar | Null on 861. | D, R, I, ID or L as GPO codes it; null where not given. |
| `state` | varchar | Null on 775. | Postal code; null where not given. |
| `role` | varchar | Null on 2. | SPEAKING, VOTED YES, VOTED NO, VOTED PRESENT, NOT VOTING - NV; null in two rows. |
| `gpo_authority_id` | varchar | Null on 204,123. | GPO's number of the person; null for none. |
| `gpo_id` | varchar | Null on 213,913. | GPO's other number; null for none. |
| `ids_other` | varchar | Null on 204,123. | JSON of every ID GPO gives; null for none. |
| `mentions` | integer | Always. | Times the record says the same. |

## `duckdata.data.house.members.bill_histories`

GPO's yearly History of Bills since 1983, read for who sponsored or cosponsored one. One row per year; who is in bill_history_members.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key: GPO's ID, with the year. |
| `year` | smallint | Always. | Year of the bills. |
| `title` | varchar | Always. | GPO's title. |
| `volume` | smallint | Always. | Volume of the Congressional Record it indexes. |
| `congress` | smallint | Always. | Number of the Congress: the 119th sat from 2025-01-03. |
| `session` | tinyint | Can be null; never is so far. | Session of the Congress; null where not given. |
| `pages` | varchar | Null on all 44. | Number of pages in words; null where not given. |
| `wais_database_name` | varchar | Always. | Name of GPO's former database. |
| `ingested_date` | date | Always. | Day GPO took it in. |
| `pdf_url` | varchar | Null on all 44. | Its PDF, not held here; null for none. |
| `sitemap_changed_at` | timestamptz | Always. | Last change by GPO's sitemap. |
| `other_elements` | varchar | Null on all 44. | JSON of what else GPO's record says; null for nothing. |

## `duckdata.data.house.members.bill_history_members`

The Members a year's History of Bills names, nearly everybody who sat. One row per name and role in a year; mentions counts the bills.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with row_no; joins bill_histories. |
| `row_no` | integer | Always. | Key with package_id: place in GPO's record. |
| `issued_date` | date | Always. | Day GPO files the year under. |
| `bioguide_id` | varchar | Null on 1,361. | Bioguide ID by GPO; null where not matched. |
| `name_parsed` | varchar | Always. | Name as printed. |
| `name_first_last` | varchar | Null on 1,361. | GPO's standard name; null where not matched. |
| `name_last_first` | varchar | Null on 1,361. | The same, surname first; null where not matched. |
| `names_other` | varchar[] | Always. | Other names GPO knows. |
| `chamber` | varchar | Can be null; never is so far. | House or senate; null where not matched. |
| `congress` | smallint | Always. | Congress of the bills. |
| `congress_as_sent` | smallint | Always. | Congress beside the name, which can be another by mistake. |
| `party` | varchar | Null on 1,361. | D, R, I, ID or L as GPO codes it; null where not given. |
| `state` | varchar | Null on 1,263. | Postal code; null where not given. |
| `role` | varchar | Can be null; never is so far. | SPONSOR or COSPONSOR. |
| `gpo_authority_id` | varchar | Null on all 49,858. | GPO's number of the person; null for none. |
| `gpo_id` | varchar | Null on all 49,858. | GPO's other number; null for none. |
| `ids_other` | varchar | Null on all 49,858. | JSON of every ID GPO gives; null for none. |
| `mentions` | integer | Always. | Times the record says the same. |

## `duckdata.data.house.members.hearings`

GPO's records of committee hearings of both chambers to 1994. One row per volume; who sat on the committee is in hearing_members. Read for who was in Congress: hearings since 1994 are not here.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key: GPO's ID. |
| `title` | varchar | Always. | Title on the cover. |
| `doc_class` | varchar | Always. | HHRG House, SHRG Senate, JHRG joint. |
| `chamber` | varchar | Always. | House, senate or joint. |
| `congress` | smallint | Always. | Congress of the hearing by GPO. |
| `session` | tinyint | Can be null. | Session of it; null where not given. |
| `issued_date` | date | Always. | Day GPO files it under, mostly the first day held: a day made up where is_day_known is false. |
| `held_dates` | date[] | Always. | Days it was held; empty where GPO gives none; repeats issued_date where is_day_known is false. |
| `is_day_known` | boolean | Always. | Whether issued_date and held_dates are days of a hearing: false for December 31 and January 1, which stand for a year alone, and for a day outside the Congress. |
| `hearing_type` | varchar | Can be null. | GPO's letter: G general, AP appropriations, AU authorization, N nomination, O oversight, F field, T treaty; null where GPO does not say. |
| `is_appropriation` | boolean | Can be null. | Whether GPO marks it as of appropriations; null where GPO does not say. |
| `is_nomination` | boolean | Can be null. | Whether GPO marks it as of a nomination; null where GPO does not say. |
| `is_errata` | boolean | Can be null. | Whether it corrects another volume; null where GPO does not say. |
| `fiscal_year` | varchar | Can be null. | Fiscal year it is of; null for none. |
| `heading` | varchar | Can be null. | Heading of a part; null for none. |
| `part` | varchar | Can be null. | Number of the part; null for a whole. |
| `volume` | varchar | Can be null. | Number of the volume; null for none. |
| `book` | varchar | Can be null. | Number of the book; null for none. |
| `document_no` | varchar | Can be null. | Number of a Senate hearing: 1084 of S. Hrg. 102-1084; null for others. |
| `preferred_citation` | varchar | Can be null. | How to cite it; null for none. |
| `jacket_id` | varchar | Can be null. | GPO's printing job; null where GPO does not say. |
| `sudocs` | varchar | Can be null. | Superintendent of Documents number; null for none. |
| `serial_nos` | varchar[] | Always. | The committee's serial numbers, as Congress-number. |
| `hasc_no` | varchar | Can be null. | Number of the House Armed Services Committee, as Congress-number; null for none. |
| `other_hosts` | varchar[] | Always. | Who else held it, in words. |
| `witnesses` | varchar[] | Always. | Who testified, where GPO lists them: one volume so far. |
| `pages` | varchar | Can be null. | Number of pages in words; null where not given. |
| `search_title` | varchar | Can be null. | GPO's title for searching; null where GPO does not say. |
| `granule_class` | varchar | Can be null. | GPO's kind of part; null where GPO does not say. |
| `submitted_metadata` | varchar | Can be null. | Historical where GPO scanned it; null for others. |
| `wais_database_name` | varchar | Can be null. | Name of GPO's former database; null for none. |
| `graphics_in_pdf` | boolean | Can be null. | Whether GPO says that it has pictures; null where it does not say. |
| `text_in_pdf` | boolean | Can be null. | Whether GPO says that the PDF has text; null where it does not say. |
| `ingested_date` | date | Can be null. | Day GPO took it in; null where GPO does not say. |
| `pdf_url` | varchar | Can be null. | Its PDF, not held here; null for none. |
| `details_url` | varchar | Always. | GPO's page of it. |
| `sitemap_changed_at` | timestamptz | Always. | Last change by GPO's sitemap. |
| `other_elements` | varchar | Can be null. | JSON of what else GPO's record says; null for nothing. |

## `duckdata.data.house.members.hearing_members`

The Members GPO names as on the committee of a hearing. One row per name in a record. Chamber and party can be those of a later career: join terms for who sat where.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with row_no; joins hearings. |
| `row_no` | integer | Always. | Key with package_id: place in GPO's record. |
| `issued_date` | date | Always. | Day GPO files the hearing under (hearings). |
| `bioguide_id` | varchar | Can be null. | Bioguide ID by GPO; null where not matched. |
| `name_parsed` | varchar | Can be null. | Name as printed; null where GPO matched it. |
| `name_first_last` | varchar | Can be null. | GPO's standard name; null where not matched. |
| `name_last_first` | varchar | Can be null. | The same, surname first; null where not matched. |
| `names_other` | varchar[] | Always. | Other names GPO knows. |
| `chamber` | varchar | Always. | House or senate as GPO says, which it has wrong for some of 1979 and 1980. |
| `congress` | smallint | Always. | Congress of the hearing. |
| `congress_as_sent` | smallint | Always. | Congress beside the name, which can be another by mistake. |
| `party` | varchar | Can be null. | D, R, I as GPO codes it; null where not given. |
| `state` | varchar | Can be null. | Postal code; null where not given. |
| `role` | varchar | Always. | COMMMEMBER. |
| `gpo_authority_id` | varchar | Can be null. | GPO's number of the person; null for none. |
| `gpo_id` | varchar | Can be null. | GPO's other number; null for none. |
| `ids_other` | varchar | Can be null. | JSON of every ID GPO gives; null for none. |
| `mentions` | integer | Always. | Times the record says the same. |

## `duckdata.data.house.members.hearing_committees`

Which committees held a hearing. One row per hearing and committee.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with committee_no; joins hearings. |
| `committee_no` | smallint | Always. | Key with package_id: place in GPO's record. |
| `gpo_authority_id` | varchar | Can be null. | GPO's code of the committee, such as hsii00; null where not matched. |
| `chamber` | varchar | Always. | House, senate or joint. |
| `congress` | smallint | Always. | Congress GPO gives the committee. |
| `committee_type` | varchar | Can be null. | GPO's letter: S standing, O other and so on; null where not matched. |
| `committee_name` | varchar | Always. | Standard name, or the printed one where not matched. |
| `short_name` | varchar | Can be null. | Short name; null where not matched. |
| `subcommittees` | varchar[] | Always. | Subcommittees named with it. |

## `duckdata.data.house.members.hearing_references`

What a hearing was on: bills, laws, agencies, nominees, sections of law. One row per thing GPO's record names.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | Key with reference_no; joins hearings. |
| `reference_no` | smallint | Always. | Key with package_id: place in GPO's record. |
| `element` | varchar | Always. | Bill, law, agency, nominee, USCode, statuteAtLarge, congDoc, cfr or congCommPrint. |
| `document_type` | varchar | Can be null. | Of a bill HR, S, HRES and so on, of a law PUBLIC or PRIVATE; null for others. |
| `congress` | smallint | Can be null. | Congress of the bill, law, document or print; null for others. |
| `number` | varchar | Can be null. | Number of it, or the title or volume of a code; null for a name. |
| `context` | varchar | Can be null. | Where a bill is named: COVER or BODY; null for others. |
| `chamber` | varchar | Can be null. | Letter of the chamber of a committee print; null for others. |
| `state` | varchar | Can be null. | State a nominee is of; null where not given. |
| `name` | varchar | Can be null. | Name of the agency or nominee; null for others. |
| `position` | varchar | Can be null. | What the nominee was named for; null for others. |
| `places` | varchar[] | Always. | Chapter, section, part or pages of it, such as section 1395; empty for none. |

## `duckdata.data.house.members.documents`

The files kept as served, without their bytes. One row per file; text of a PDF in pages, of a web page or a text in passages.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key: path of the file at its source. |
| `url` | varchar | Always. | Where it was fetched. |
| `media_type` | varchar | Always. | Application/pdf, text/html or text/plain. |
| `bytes` | bigint | Always. | Size. |
| `sha256` | varchar | Always. | SHA-256 of the bytes, which are in the raw table documents. |
| `page_count` | integer | Null on 219. | Pages of a PDF; null for others. |
| `text_page_count` | integer | Null on 219. | Pages that have text; null for others. |
| `text_status` | varchar | Always. | Text, partial, none, unreadable, or not_pdf for what passages has. |

## `duckdata.data.house.members.pages`

The text of every page of the PDFs, read without OCR. One row per page; '' for a page without text.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key with page_no; joins documents. |
| `page_no` | integer | Always. | Key with document_id: page of the PDF, from 1, not the printed number. |
| `page_text` | varchar | Always. | Text of the page. |

## `duckdata.data.house.members.passages`

The text of the files that are no PDF: web pages and GPO's texts. One row per 50 lines, so that a search reads little.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key with passage_no; joins documents. |
| `passage_no` | integer | Always. | Key with document_id: its place, from 1. |
| `passage_text` | varchar | Always. | The lines; of a web page a line is a paragraph or a row of a table, its cells parted by \|. |
