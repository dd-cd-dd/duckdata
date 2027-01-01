# Documents

`duckdata.raw.house.members.documents` has 264 files as their publishers serve them, in parts. They hold what the raw tables lack: names before the IDs, committees of the past, terms of service. In clean their text is in `pages` and `passages`, and the Biographical Directory and the terms of service are tables. Read on 2027-01-01.

| `document_id` starts | Files | Size | What |
|---|---:|---:|---|
| `directory/`, `.txt` | 217 | 454 MB | [Congressional Directories](congressional_directory.md#the-volumes) of 1869 to 1995, 2024 and 2026 |
| `directory/`, `.pdf` | 22 | 180 MB | Those of 1997 to 2022 |
| `biographical_directory/` | 1 | 12 MB | [Biographical Directory](#the-biographical-directory), 1774 to 2005 |
| `member_info/` | 20 | 4 MB | [The Clerk's lists](#the-clerks-lists) |
| `committee_info/` | 2 | 0.4 MB | Committees of the 119th Congress |
| `Members/` | 2 | 46 KB | Web pages on vacancies and oaths |

## The Biographical Directory

`biographical_directory/GPO-CDOC-108hdoc222.pdf` is House Document 108-222, [Biographical Directory of the United States Congress, 1774-2005](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222): 2,225 pages.

| Part | Holds |
|---|---|
| Executive officers | Cabinets of each administration |
| Delegates to the Continental Congress | By State |
| Apportionment | Seats of each State after each census |
| The 1st to 108th Congresses | Officers and Members of each, with notes on vacancies, contests and resignations |
| Biographies, from page 535 | Everyone who served to the start of 2005 |

- **The same work as the online directory, before the ID.** Its foreword sends readers to bioguide.congress.gov, which carries the texts on. No ID is printed.
- **It is a table too.** The clean `biographies` has an entry a row, with birth, death and, where it is known, the Bioguide ID; `biography_service` the days of each service, with the party. [How](clean_tables.md#biographies).
- The PDF has a text layer in two columns; extract by column, not by line.

## The Clerk's lists

| `document_id` | Title | Says, beyond the XML |
|---|---|---|
| `member_info/olm-116.pdf` to `olm-119.pdf` | Official list of Members by State | Residence; totals by party. Each as of the end of its Congress |
| `member_info/UOLM-119.pdf`, `UOLM-120.pdf` | The same of Members-elect | |
| `member_info/TTD-116.pdf` to `TTD-119.pdf` | Telephone directory | Members who left, in brackets; how a room number tells the building |
| `member_info/UTTD-119.pdf`, `UTTD-120.pdf` | The same of Members-elect | |
| `member_info/duplicate-names-116.pdf` to `-119.pdf` | Members of similar names | How each is called; who left, in brackets |
| `member_info/Terms_of_Service.pdf` | Terms of service | **Each Member's number of terms, the Congresses served in and the day the present service began** |
| `committee_info/oal.pdf` | Members with their committees | |
| `committee_info/scsoal.pdf` | Committees and subcommittees with their Members | Both sides in order |
| `member_info/electionInfo/2026/120-nominations.pdf` | Nominees of the election of 2026 | Candidates of all parties; `*` is an incumbent |
| `member_info/electionInfo/2024/statistics2024.pdf` | Statistics of the election of 2024 | Votes by candidate |
| `member_info/MemberData_UserGuide.pdf` | The guide to the XML | |

- **The series of `116` to `118` are rosters of Congresses that have ended,** with no ID. `TTD` and `duplicate-names` show who left before the end.
- **The address stays and the file changes.** `Terms_of_Service.pdf` and `scsoal.pdf` are of the current Congress; a later landing holds the next.
- The printed [House Manual](https://www.govinfo.gov/content/pkg/HMAN-118/pdf/HMAN-118.pdf) explains why names alike matter: Members are called by surname, with the State added where two are the same (Rule XX, clause 3).

## Putting a file together

A file is cut in parts, in `part_no` order from 1 to `parts`; `bytes` and `sha256` are of the whole. Of each file take the newest landing:

```sql
with current_file as (
    select *
    from duckdata.raw.house.members.documents
    where document_id = 'member_info/Terms_of_Service.pdf'
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by document_id)
)
select document_id, any_value(media_type) as media_type, any_value(bytes) as bytes, any_value(sha256) as sha256,
    sum(octet_length(content)) = any_value(bytes) as whole
from current_file
group by document_id;
```

In Python, `b"".join` the `content` of the rows in order and write it to a file. Filter on `document_id` first: reading `content` of all files fetches 650 MB.
