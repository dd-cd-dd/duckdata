# Members of Congress by Bioguide ID: raw tables data dictionary (`duckdata.raw.house.members.*`)

Types from [V70](../../../../incubator/V70__raw_house_members.sql). How each table is fetched and landed: [sourcing](../../../sourcing/house/MEM_member_lists.md#raw-tables). Counts are of the landing of 2026-12-31, read on 2027-01-01, with 8,551 of 11,057 hearings landed. Raw keeps every landing: read details at the landing of their [head](README.md#reading-the-current-landing); the keys below hold within one. Every value is the source's text, dates and numbers too. `''` is an element sent empty, null one not sent.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.members.member_files`](#duckdatarawhousemembersmember_files) | List of Members | `filename` | 3 |
| [`duckdata.raw.house.members.members`](#duckdatarawhousemembersmembers) | Seat in a list | `filename`, `statedistrict` | 1,323 |
| [`duckdata.raw.house.members.committee_assignments`](#duckdatarawhousememberscommittee_assignments) | Member's place on a committee or subcommittee | `filename`, `row_no` | 3,398 |
| [`duckdata.raw.house.members.committees`](#duckdatarawhousememberscommittees) | Committee | `filename`, `comcode` | 27 |
| [`duckdata.raw.house.members.subcommittees`](#duckdatarawhousememberssubcommittees) | Subcommittee | `filename`, `subcomcode` | 109 |
| [`duckdata.raw.house.members.committee_sheet`](#duckdatarawhousememberscommittee_sheet) | Committee or subcommittee | `committee_code` | 136 |
| [`duckdata.raw.house.members.directory_editions`](#duckdatarawhousemembersdirectory_editions) | Edition of the Directory | `package_id` | 239 |
| [`duckdata.raw.house.members.directory_granules`](#duckdatarawhousemembersdirectory_granules) | Section of an edition | `granule_id` | 15,024 |
| [`duckdata.raw.house.members.directory_members`](#duckdatarawhousemembersdirectory_members) | Member in an edition | `granule_id` | 11,646 |
| [`duckdata.raw.house.members.roll_calls`](#duckdatarawhousemembersroll_calls) | Roll call | `filename` | 438 |
| [`duckdata.raw.house.members.roll_call_members`](#duckdatarawhousemembersroll_call_members) | Member in a roll call | `filename`, `row_no` | 189,332 |
| [`duckdata.raw.house.members.gpo_records`](#duckdatarawhousemembersgpo_records) | Hearing, day's Record, or year's History of Bills | `package_id` | 9,000 |
| [`duckdata.raw.house.members.gpo_record_members`](#duckdatarawhousemembersgpo_record_members) | Distinct entry of a Member in one | `package_id`, `row_no` | 485,371 |
| [`duckdata.raw.house.members.documents`](#duckdatarawhousemembersdocuments) | Part of a file | `document_id`, `part_no` | 264 files |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | The Clerk's XML: its `publish_date`. `committee_sheet`: the day it was served. Directory and GPO records: `date_issued`, which for some hearings is [wrong](hearings_and_record.md#dates). Roll calls: the day of the vote. `documents`: the edition's date, else the day of `Last-Modified`, else of the run. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified`; where a source sends none (`committee_sheet`, roll calls, the two pages), when it was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run, one value for all its rows. |

## `duckdata.raw.house.members.member_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `MemberData.xml`, `unofficial-119-member-elect-data.xml`, `unofficial-120-member-elect-data.xml`. |
| `publish_date` | varchar | Always. | Date of the Clerk's printed list: `December 22, 2026`. |
| `congress_num` | varchar | Always. | `119` or `120`. |
| `congress_text` | varchar | Always. | `One Hundred Nineteenth Congress`; of the 120th with `Unofficial` before it. |
| `session` | varchar | Always. | `1` or `2`. `2` in the file of the 120th, which has not begun. |
| `majority` | varchar | Always. | `R` or `D`. |
| `minority` | varchar | Always. | The other one. |
| `clerk` | varchar | Always. | The Clerk's name. |
| `weburl` | varchar | Always. | `https://clerk.house.gov`. |

## `duckdata.raw.house.members.members`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The [list](seats_vacancies_and_parties.md#three-files), 441 rows each. |
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `statedistrict` | varchar | Always. | Seat: state and two digits, `CA12`. `00`: at large, Delegate, Resident Commissioner. American Samoa is `AQ00`. |
| `namelist` | varchar | `''` for a vacant seat. | `Adams, Alma`. |
| `bioguide_id` | varchar | `''` for a vacant seat, 4 in `MemberData.xml`. | [Bioguide ID](bioguide_ids.md). |
| `lastname` | varchar | As above. | Surname as filed: `Perez` for Marie Gluesenkamp Perez. |
| `firstname` | varchar | As above. | First name. |
| `middlename` | varchar | `''` on 907. | Middle name or initial. |
| `sort_name` | varchar | `''` for a vacant seat. | `HERNANDEZ,PABLO`: capitals without accents or spaces. |
| `suffix` | varchar | `''` on 1,273. | `Jr.`, `Sr.`, `II`, `III`, `IV`. |
| `courtesy` | varchar | `''` for a vacant seat. | `Mr.`, `Mrs.`, `Ms.`; `Miss` is allowed. |
| `prior_congress` | varchar | Always. | Last Congress before this one in which the person sat; `0` never. |
| `official_name` | varchar | `''` for a vacant seat. | Name as the Member signs. |
| `formal_name` | varchar | As above. | Name as read on the floor, `Mr. Smith of New Jersey`. |
| `party` | varchar | As above. | `R`, `D`, `I`. |
| `caucus` | varchar | As above. | Party the Member sits with: `R`, `D`. [Party and caucus](seats_vacancies_and_parties.md#party-and-caucus). |
| `state_postal_code` | varchar | Always. | 50 States and six others; `AQ` is American Samoa. |
| `state_fullname` | varchar | Always. | Name of the state. |
| `district` | varchar | Always. | `1st` to `52nd`, `At Large`, `Delegate`, `Resident Commissioner`. |
| `townname` | varchar | `''` for a vacant seat. | Hometown the Member gives. |
| `office_building` | varchar | Always. | `RHOB` Rayburn, `LHOB` Longworth, `CHOB` Cannon. |
| `office_room` | varchar | Always. | Room. Unique with the building but for `CHOB` 451, of OK01 and WI07. |
| `office_zip` | varchar | Always. | `20515`. |
| `office_zip_suffix` | varchar | Always. | Four digits, the seat's own. |
| `phone` | varchar | Always. | `(202) 225-0123`; the seat's. |
| `elected_date` | varchar | `''` for a vacant seat. | `YYYYMMDD`, the election to this term; a run-off where there was one. |
| `elected_date_text` | varchar | As above. | The same in words, one-digit days after two spaces. |
| `sworn_date` | varchar | `''` for a vacant seat and for all Members-elect, 886. | `YYYYMMDD`, the oath in this Congress. |
| `sworn_date_text` | varchar | As above. | The same in words. |
| `footnote_ref` | varchar | The 16 seats that changed hands or fell vacant, else null. | `0`. |
| `footnote` | varchar | As above. | How the seat was filled, or why it is vacant. |
| `predecessor_cause` | varchar | As above. | `R` resigned (11), `D` died (5); `E` expelled is allowed. |
| `predecessor_lastname` | varchar | As above. | Who left: surname. |
| `predecessor_firstname` | varchar | As above. | First name. |
| `predecessor_middlename` | varchar | As above; `''` on 12. | Middle name. |
| `predecessor_official_name` | varchar | As above. | Full name. |
| `predecessor_formal_name` | varchar | As above. | Name on the floor. |
| `predecessor_title` | varchar | As above; always `''`. | Not used. |
| `predecessor_memindex` | varchar | As above. | Bioguide ID of who left. |
| `predecessor_sort_name` | varchar | As above. | Sort form. |
| `predecessor_party` | varchar | As above. | `R` or `D`. |
| `predecessor_vacate_date` | varchar | As above. | `YYYYMMDD`, when the seat fell vacant. |
| `predecessor_vacate_date_text` | varchar | As above. | The same in words. |
| `predecessor_footnote_ref` | varchar | As above. | `0`. |
| `predecessor_footnote` | varchar | As above; `''` for AZ07 and VA11. | Why the seat fell vacant. |

## `duckdata.raw.house.members.committee_assignments`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The list: 2,516 rows of `MemberData.xml`, 441 without a committee of each list of Members-elect. |
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `statedistrict` | varchar | Always. | The seat; joins `members`. |
| `bioguide_id` | varchar | `''` for a vacant seat. | The Member. |
| `kind` | varchar | Always. | `committee` or `subcommittee`. |
| `code` | varchar | Null for a seat without a committee, 892. | `comcode` or `subcomcode`. |
| `rank` | varchar | `''` where `code` is null. | Place among the Members of the same side, from 1. [Traps](house_committees.md#traps). |
| `leadership` | varchar | 177 rows, else null. | `Chair`, `Chairman`, `Chairwoman`, `Vice Chair`, `Vice Chairman`, `Vice Chairwoman`. No ranking member. |

## `duckdata.raw.house.members.committees`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `MemberData.xml`; the other lists have no committees. |
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `comcode` | varchar | Always. | Two letters and `00`. [All codes](house_committees.md#what-there-is). |
| `type` | varchar | Always. | `standing` 20, `joint` 4, `select` 3. |
| `fullname` | varchar | Always. | Name; that of `ZS00` has a double space. |
| `header_text` | varchar | 10 have text, 7 `''`, 10 null. | On the chair and ranking member in subcommittees. |
| `room` | varchar | Always. | Room. |
| `zip` | varchar | Always. | `20515`; `20510`, the Senate's, for one joint committee. |
| `zip_suffix` | varchar | Always; `0` for two. | Four digits; `0` is none. |
| `building_code` | varchar | Always. | `RHOB`, `LHOB`, `CHOB`, `FHOB` Ford, `C` Capitol, `DSOB` Dirksen. |
| `phone` | varchar | Always. | `225-2171`, without area code 202. |
| `ratio_majority` | varchar | Always; `0` for three joint ones. | Seats the majority is entitled to. |
| `ratio_minority` | varchar | As above. | Those of the minority. |

## `duckdata.raw.house.members.subcommittees`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `MemberData.xml`. |
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `comcode` | varchar | Always. | Its committee, one of 19. |
| `subcomcode` | varchar | Always. | The two letters and its number: `AP02`. Good for one Congress. |
| `fullname` | varchar | Always. | Name; five names are shared by two or more. |
| `room` | varchar | Always. | Room, mostly the committee's. |
| `zip` | varchar | Always. | `20515`. |
| `zip_suffix` | varchar | Always. | `0`: none. |
| `building_code` | varchar | Always. | As in `committees`. |
| `phone` | varchar | Always. | Without area code. |
| `ratio_majority` | varchar | Always. | Seats of the majority. |
| `ratio_minority` | varchar | Always. | Seats of the minority. |

## `duckdata.raw.house.members.committee_sheet`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `Committee Data.xlsx`. |
| `row_no` | bigint | Always. | Row of the sheet, from 1 after the heading. |
| `committee_name` | varchar | Always. | As in the XML. |
| `committee_code` | varchar | Always. | `comcode` or `subcomcode`. |
| `committee_type` | varchar | Always. | `Standing`, `Joint`, `Select`, `Subcommittee` (109). |
| `parent_committee` | varchar | `''` for the 27 committees. | `comcode` of a subcommittee's committee. |
| `address` | varchar | Always. | `2138 Rayburn House Office Building`. |
| `city` | varchar | Always. | `Washington`. |
| `state` | varchar | Always. | `DC`. |
| `zip_code` | varchar | Always. | `20515`, for committees with four digits more. |
| `telephone` | varchar | Always. | `(202) 225-2171`. |
| `website` | varchar | 25 committees; `''` for two and all subcommittees. | Address. Nowhere else in the tables. |

## `duckdata.raw.house.members.directory_editions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | GPO's ID, `CDIR-2022-10-26`. |
| `title` | varchar | Always. | Title with Congress, years and date. |
| `congress` | varchar | Always. | `41` to `119`. |
| `congress_years` | varchar | Always. | `1893-1895`. |
| `session` | varchar | Null on 32. | `1` to `4`; `0` on five. |
| `edition` | varchar | Null on 52, `''` on 2. | `First Edition`, `Second Edition`, `Special Edition` and others. |
| `date_issued` | varchar | Always. | Date of the edition. |
| `close_date` | varchar | Always. | Day the text was [closed](congressional_directory.md#two-dates). |
| `is_digitized` | varchar | Always. | `true` for 216 scanned editions. `false` for that of 2024 too. |
| `is_interim` | varchar | Always. | `true` for 9. |
| `is_current_edition` | varchar | Always. | `true` for one. |
| `publisher` | varchar | Always. | GPO, under its two names. |
| `digital_origin` | varchar | Always. | `born digital` for the 22 with Members, else `reformatted digital`. |
| `extent` | varchar | Always. | `458 digital object pages`. |
| `sudocs` | varchar | Always. | SuDocs number, `Y 4.P 93/1:1`. |
| `ils_system_id` | varchar | Always. | Number in GPO's library catalogue. |
| `isbn` | varchar | 12 editions. | ISBN; interim editions share one. |
| `former_package_id` | varchar | Always. | GPO's older file name. |
| `preferred_citation` | varchar | Always. | `Cong. Dir. 53rd Congress`. |
| `wais_database_name` | varchar | The 22. | Name in GPO's former system. |
| `date_ingested` | varchar | Always. | When GPO took it in. |
| `record_creation_date` | varchar | Always. | When the record was made. |
| `record_change_date` | varchar | Always. | `2026-07-14` for all but one. |
| `cong_doc_type` | varchar | 19 editions. | `S` or `H`: also printed as a document of that chamber. |
| `cong_doc_congress` | varchar | The same. | Its Congress. |
| `cong_doc_number` | varchar | The same. | Its number. |
| `cong_comm_print_chamber` | varchar | 6 editions, 99th to 104th Congress. | `S` or `H`: also a committee print. |
| `cong_comm_print_congress` | varchar | The same. | Its Congress. |
| `cong_comm_print_number` | varchar | The same. | Its number. |
| `pdf_url` | varchar | Always. | The volume as PDF. |
| `text_url` | varchar | Null for the 22. | The volume as text. |
| `sitemap_lastmod` | varchar | Always. | Change date in GPO's sitemap; what `--if-changed` compares. |

## `duckdata.raw.house.members.directory_granules`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | The edition, one of 22. |
| `row_no` | bigint | Always. | Place in the record, from 1. |
| `granule_id` | varchar | Always. | `CDIR-1997-06-04-AK-H-0`: edition, state, chamber, district. Of `CDIR-2018-10-01` they start with `CDIR-2018-10-29`. |
| `title` | varchar | Always. | `Representative Mike Rogers, Biography`. |
| `part_name` | varchar | Always here. | Part of the volume: `Congressional Biographies`, one of 19. |
| `granule_class` | varchar | Always. | Kind of section, [19 values](congressional_directory.md#sections). |
| `sub_granule_class` | varchar | `CONGRESSMEMBERSTATE` only. | `REPRESENTATIVE`, `SENATOR`, `DELEGATE`, `RESIDENTCOMMISSIONER`, `STATEDELEGATION`. |
| `state` | varchar | As above. | Postal code, `AS` for American Samoa. |
| `state_type` | varchar | As above. | `STATE`, `TERRITORY`, `DISTRICT`. |
| `state_population` | varchar | As above, but 2. | Population as the volume has it. |
| `state_name` | varchar | `state_type` `STATE`. | Name of the State. |
| `territory_name` | varchar | Territories and the District of Columbia. | Name. |
| `graphics_in_pdf` | varchar | 848 rows. | `true`: has images in the PDF, as maps do. |
| `search_title` | varchar | Always. | Words for GPO's search, with its line breaks. |
| `former_granule_id` | varchar | Always. | ID in the former system; not unique. |
| `preferred_citation` | varchar | Always. | That of the edition. |
| `details_url` | varchar | Always. | Page of the section. |
| `pdf_url` | varchar | Always. | The section as PDF. |
| `html_url` | varchar | Always. | The section as text in HTML. |

## `duckdata.raw.house.members.directory_members`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | The edition. |
| `row_no` | bigint | Always. | Place among its Members, from 1. |
| `granule_id` | varchar | Always. | The section; joins `directory_granules`. |
| `bioguide_id` | varchar | Null on [15](congressional_directory.md#party). | Bioguide ID. |
| `authority_id` | varchar | Never filled: `''` on 14, else null. | Meant for GPO's number of the person. |
| `chamber` | varchar | Always. | `H` or `S`. |
| `congress` | varchar | Always. | `105` to `117`. |
| `party` | varchar | Null on 1. | `R`, `D`, `I`, `ID`, `L`. `I` also where GPO matched nobody. |
| `state` | varchar | Always. | Postal code, `AS` for American Samoa. |
| `member_type` | varchar | Always. | `REPRESENTATIVE`, `SENATOR`, `DELEGATE`, `RESIDENTCOMMISSIONER`. |
| `display_name` | varchar | `''` on 6. | Name; `VACANT` and counties for a vacant seat. |
| `affiliation` | varchar | Always. | The chamber in words. |
| `name_parsed` | varchar | `''` on 6. | Name as printed, mostly in capitals. |
| `name_first_last` | varchar | Where there is an ID. | GPO's form; one for each ID. |
| `name_last_first` | varchar | As above. | `Aderholt, Robert B.`. |
| `names_other` | varchar | Always; `[]` on 5,619. | JSON array of other forms. |
| `online` | varchar | Always; `[]` on 1,558. | JSON array of `{href, text}`: sites the entry prints. |
| `biography` | varchar | Null on 6. | [Text of the entry](congressional_directory.md#biographies), with line breaks. |
| `district` | varchar | Representatives only; null on 2,302. | `0` at large; `-1` once. |
| `zipcodes` | varchar | Most House entries; null on 2,198. | ZIP codes of the district, apart by spaces. |
| `constituents` | varchar | Most House entries; null on 2,435. | Population of the district. |
| `constituents_year` | varchar | Null on 2,453. | Year of that figure: `1990`, `2000`, `2010` and 13 others. |

## `duckdata.raw.house.members.roll_calls`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `evs/2026/roll001.xml`. |
| `majority` | varchar | Always. | Majority of the House: `R` or `D`. |
| `congress` | varchar | Always. | `101` to `119`. |
| `session` | varchar | Always. | `1st` or `2nd`. |
| `chamber` | varchar | Null on 10. | `U.S. House of Representatives`. |
| `committee` | varchar | On those 10. | The same words: the Committee of the Whole. |
| `rollcall_num` | varchar | Always. | Number in the year, from 1. |
| `legis_num` | varchar | Always here. | `H R 1234`, or `QUORUM`, `MOTION`, `JOURNAL`, `ADJOURN`. |
| `vote_question` | varchar | `''` on 1. | `On Motion to Suspend the Rules and Pass`; 60 wordings. |
| `amendment_num` | varchar | 32 votes on amendments. | Number of the amendment. |
| `amendment_author` | varchar | The same. | `Bonamici of Oregon Amendment No. 8`. |
| `vote_type` | varchar | Always. | [Six values](roll_call_rosters.md#what-a-vote-says). |
| `vote_result` | varchar | Always. | `Passed`, `Failed`, `Agreed to`. |
| `action_date` | varchar | Always. | `6-Jan-2026`. |
| `action_time` | varchar | Always. | `6:58 PM`, Washington time. |
| `time_etz` | varchar | Always. | `18:58`, the same. |
| `vote_desc` | varchar | `''` on 98. | Short title of the bill. |
| `yea_total` | varchar | Always here; null for an election of a Speaker. | `Yea` and `Aye`. |
| `nay_total` | varchar | As above. | `Nay` and `No`. |
| `present_total` | varchar | As above. | `Present`. |
| `not_voting_total` | varchar | As above. | `Not Voting`. |

## `duckdata.raw.house.members.roll_call_members`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The roll call. |
| `row_no` | bigint | Always. | Place in it, by name, from 1. |
| `name_id` | varchar | From 2003-01-07; null on 65,808. | Bioguide ID. |
| `sort_field` | varchar | As above. | Name to sort by. |
| `unaccented_name` | varchar | As above. | Name without accents. |
| `party` | varchar | Always. | `R`, `D`, `I` on the day. |
| `state` | varchar | Always. | Postal code; `XX` for Delegates and the Resident Commissioner. |
| `role` | varchar | Always. | `legislator`, or `speaker` on 69. |
| `name` | varchar | Always. | Surname, with more where others share it: `Smith (NJ)`. |
| `vote` | varchar | Always. | `Yea`, `Nay`, `Aye`, `No`, `Present`, `Not Voting`. |

## `duckdata.raw.house.members.gpo_records`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | [GPO's ID](hearings_and_record.md#identifiers-of-a-record). |
| `collection` | varchar | Always. | `CHRG` hearings, `CREC` Congressional Record (405), `HOB` History of Bills (44). |
| `title` | varchar | Always. | Title of the hearing; `Congressional Record`; `History of Bills, Volume 172 (2026)`. |
| `part_number` | varchar | `CREC` only. | `Vol. 140, no. 114`. |
| `date_issued` | varchar | Always. | Day of the issue; first day of the hearing, or [31 December](hearings_and_record.md#dates); of `HOB` the last day it covers. |
| `doc_class` | varchar | Always. | `HHRG`, `SHRG`, `JHRG`, `CREC`, `HOB`. |
| `chamber` | varchar | Null on `CREC`. | `HOUSE`, `SENATE`, `JOINT`; `JOINT` on `HOB`. |
| `congress` | varchar | Always here. | Congress. |
| `session` | varchar | Always here. | `1` or `2`. |
| `pages` | varchar | Null on `HOB`. | `64 p.`. |
| `pdf_url` | varchar | Null on `HOB`, 12 issues of `CREC` and a few hearings. | The document. |
| `extension` | varchar | Always. | JSON array of [all else in the record](hearings_and_record.md#what-else-a-hearings-record-has). |
| `sitemap_lastmod` | varchar | Always. | Change date in GPO's sitemap. |

## `duckdata.raw.house.members.gpo_record_members`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | The record. |
| `row_no` | bigint | Always. | Place among its distinct entries, from 1. |
| `bioguide_id` | varchar | Null on 861 of `CREC`, 1,361 of `HOB`, 40 of `CHRG`. | Bioguide ID. |
| `chamber` | varchar | Always here. | `H` or `S`; of a hearing it can be the person's [later](hearings_and_record.md#hearings-say-who-a-person-became) one. |
| `congress` | varchar | Always here. | The record's, with few exceptions. |
| `party` | varchar | Null where there is no ID, and on some of `CHRG`. | `R`, `D`, `I`, `ID`, `L`; of a hearing it can be a later one. |
| `state` | varchar | Null on most entries without an ID, and on some of `CHRG`. | Postal code, `AS` for American Samoa. |
| `role` | varchar | Null on 2. | [Eight values](hearings_and_record.md#what-a-role-says). |
| `name_parsed` | varchar | `CREC`, `HOB`, and entries of `CHRG` without an ID. | Name as printed. |
| `name_first_last` | varchar | Where there is an ID. | `Steny H. Hoyer`. |
| `name_last_first` | varchar | As above. | `Hoyer, Steny H.`. |
| `names_other` | varchar | Always; often `[]`. | JSON array of other forms. |
| `ids_other` | varchar | Always; `{}` for all of `HOB` and most others. | JSON object of `authorityId`, `gpoId`, `houseRefId`, `chamberIdCode`. |
| `mentions` | bigint | Always. | Times the record has the entry. 1 for nearly all hearings. |

## `duckdata.raw.house.members.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Path of ours: `directory/CDIR-1869-01-01.txt`, `member_info/olm-119.pdf`. [What each is](documents.md). |
| `url` | varchar | Always. | Where it was fetched. |
| `media_type` | varchar | Always. | `application/pdf` 45, `text/plain` 217, `text/html` 2. |
| `bytes` | bigint | Always. | Size of the whole file. |
| `sha256` | varchar | Always. | Hash of the whole file. |
| `part_no` | integer | Always. | Part, from 1. |
| `parts` | integer | Always. | Number of parts. |
| `content` | blob | Always. | Bytes of the part. |
