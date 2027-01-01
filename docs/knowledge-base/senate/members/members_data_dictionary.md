# Senators and their committees: raw tables data dictionary (`duckdata.raw.senate.members.*`)

Types from [V71](../../../../incubator/V71__raw_senate_members.sql). How each table is fetched and landed: [sourcing](../../../sourcing/senate/MEM_member_lists.md). Counts are of the snapshot of 2027-01-01. Raw keeps every snapshot: read the rows of the [last `dd_sourced_at`](README.md#reading-the-current-snapshot); the keys below hold within one. Every value is the source's text, with its white space. `''` is an element sent empty, null one not sent.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.senate.members.senators`](#duckdatarawsenatememberssenators) | Senator in the contact list | `bioguide_id` | 100 |
| [`duckdata.raw.senate.members.senators_lis`](#duckdatarawsenatememberssenators_lis) | Senator in the LIS list | `lis_member_id`; `bioguide_id` | 100 |
| [`duckdata.raw.senate.members.senators_lis_committees`](#duckdatarawsenatememberssenators_lis_committees) | Senator's place on a full committee | `bioguide_id`, `code` | 445 |
| [`duckdata.raw.senate.members.committees`](#duckdatarawsenatememberscommittees) | Committee or subcommittee | `committee_code`, `subcommittee_code` | 97 |
| [`duckdata.raw.senate.members.committee_members`](#duckdatarawsenatememberscommittee_members) | Senator's place on one | `row_no` | 1,380 |
| [`duckdata.raw.senate.members.documents`](#duckdatarawsenatemembersdocuments) | Part of a file | `document_id`, `part_no` | 79 files |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | `senators`: the date of `last_updated`. `senators_lis` and its committees: that of `last_update_date`. `committees`, `committee_members`: the day of `Last-Modified`, `2026-09-03` for `JSIK00`. `documents`: the day of `Last-Modified`, else of the run. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified`; for the web pages, when they were served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run, one value for all its rows. |

## `duckdata.raw.senate.members.senators`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place in the file, by surname, from 1. |
| `member_full` | varchar | Always. | `Alsobrooks (D-MD)`. |
| `last_name` | varchar | Always. | Surname with accents. Two are `Scott`. |
| `first_name` | varchar | Always. | First name as used. |
| `party` | varchar | Always. | `R` 52, `D` 46, `I` 2. |
| `state` | varchar | Always. | Postal code, two Senators each. |
| `address` | varchar | Always. | `104 Hart Senate Office Building Washington DC 20510`. |
| `phone` | varchar | Always. | `(202) 224-2023`. |
| `email` | varchar | Always. | Web address of the contact form. |
| `website` | varchar | Always. | The Senator's site. |
| `class` | varchar | Always. | `Class I`, `Class II`, `Class III`: [end of the term](classes_terms_and_seats.md#classes). |
| `bioguide_id` | varchar | Always. | [Bioguide ID](identifiers_and_joins.md#two-identifiers). |
| `leadership_position` | varchar | 5 Senators, else null. | [Office in the Senate](classes_terms_and_seats.md#leaders). |
| `last_updated` | varchar | Always. | When the file was last changed, `2026-12-15T10:08-05:00`; the same on all rows. |

## `duckdata.raw.senate.members.senators_lis`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `lis_member_id` | varchar | Always. | `S428`: the ID in the Senate's roll calls. |
| `bioguide_id` | varchar | Always. | Bioguide ID. |
| `prefix` | varchar | Always. | `Mr.` 73, `Ms.` 18, `Mrs.` 9. |
| `first` | varchar | Always. | First name; 59 end in spaces. |
| `last` | varchar | Always. | Surname; `Lujan` without accent. |
| `suffix` | varchar | `Jr.` for Angus King; white space for the rest. | Suffix of the name. |
| `party` | varchar | Always. | As in `senators`. |
| `state` | varchar | Always. | Postal code. |
| `home_town` | varchar | Always. | Town the Senator gives. |
| `state_rank` | varchar | Always. | `1` senior, `2` junior Senator of the State. |
| `office` | varchar | Always. | `104 Hart `, with a space at the end. |
| `leadership_position` | varchar | 5 Senators, else null. | As in `senators`. |
| `last_update_date` | varchar | Always. | `Thursday, December 31, 2026`; the same on all rows. |
| `last_update_time` | varchar | Always. | `5:00:13 AM EST`. |

## `duckdata.raw.senate.members.senators_lis_committees`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place in the file, from 1. |
| `lis_member_id` | varchar | Always; 99 Senators. | The Senator. |
| `bioguide_id` | varchar | Always. | The same. |
| `code` | varchar | Always. | [Committee code](committees_and_codes.md#all-27), 27 values. |
| `position` | varchar | 48 rows, else null. | `Chairman` 25, `Ranking` 18, `Vice Chairman` 5. |
| `name` | varchar | Always. | Name of the committee. |

## `duckdata.raw.senate.members.committees`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place among all files, from 1. |
| `committee_code` | varchar | Always. | `SSAF00`; 27 values. |
| `committee_name` | varchar | Always. | Name of the committee. |
| `majority_party` | varchar | Always. | `R` on all. |
| `subcommittee_code` | varchar | 70 subcommittees; null on the 27 committees. | `SSAF13`. |
| `subcommittee_name` | varchar | As above. | Name, with `Subcommittee on`. |

## `duckdata.raw.senate.members.committee_members`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | Place among all files, from 1; within a committee, the order of the source. |
| `committee_code` | varchar | Always. | The committee. |
| `subcommittee_code` | varchar | Null on the 445 places on a full committee. | The subcommittee. |
| `first` | varchar | Always. | First name. |
| `last` | varchar | Always. | Surname; `Lujan`. [How to join](identifiers_and_joins.md#joining-committee-places). |
| `state` | varchar | Always. | Postal code. |
| `party` | varchar | Always. | `R` or `D`: the side. The two independents are `D`. |
| `position` | varchar | Always. | [Six values](committees_and_codes.md#positions). |

## `duckdata.raw.senate.members.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Path on senate.gov, or `committee_assignments/` and GPO's ID. [What each is](historical_lists.md). |
| `url` | varchar | Always. | Where it was fetched. |
| `media_type` | varchar | Always. | `application/pdf` 24, `text/html` 55. |
| `bytes` | bigint | Always. | Size of the whole file. |
| `sha256` | varchar | Always. | Hash of the whole file. |
| `part_no` | integer | Always. | Part, from 1. |
| `parts` | integer | Always. | Number of parts. |
| `content` | blob | Always. | Bytes of the part. |
