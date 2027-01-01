# Members of Congress by Bioguide ID

Found on the Clerk's [Members page](https://clerk.house.gov/Members) and
[roll call votes](https://clerk.house.gov/Votes), and in govinfo's
[Congressional Directory](https://www.govinfo.gov/app/collection/cdir),
[hearings](https://www.govinfo.gov/app/collection/chrg),
[Congressional Record](https://www.govinfo.gov/app/collection/crec) and
[History of Bills](https://www.govinfo.gov/app/collection/hob).

Raw lake tables: 14 in `duckdata.raw.house.members`, each ending with the three [lineage columns](#lineage-columns)
([Raw tables](#raw-tables), [V70](../../../incubator/V70__raw_house_members.sql)). What they mean: the
[knowledge base](../../knowledge-base/house/members/README.md),
[every column](../../knowledge-base/house/members/members_data_dictionary.md).

**Modes:** `--from-scratch` and `--if-changed`, for all five parts or those named:
`just scrape --if-changed house members [lists directory roll_calls documents records]`
([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). `--resume` goes on with a run that stopped.

| Part | Lands |
|---|---|
| `lists` | `member_files`, `members`, `committee_assignments`, `committees`, `subcommittees`, `committee_sheet` |
| `directory` | `directory_editions`, `directory_granules`, `directory_members` |
| `roll_calls` | `roll_calls`, `roll_call_members` |
| `documents` | `documents` |
| `records` | `gpo_records`, `gpo_record_members` |

## Raw tables

| Table | A row is | Unit | From |
|---|---|---|---|
| `member_files` | a list of Members | `filename` | the Clerk's XML |
| `members` | a seat, vacant ones included | `filename` | the same |
| `committee_assignments` | a Member's place on a committee or subcommittee | `filename` | the same |
| `committees`, `subcommittees` | a committee, a subcommittee | `filename` | the same |
| `committee_sheet` | a committee or subcommittee, with its website | `filename` | the Clerk's Excel sheet |
| `directory_editions` | an edition of the Directory, 1869 to 2026 | `package_id` | govinfo's MODS records |
| `directory_granules` | a section of an edition | `package_id` | the same |
| `directory_members` | a Member of either chamber in an edition | `package_id` | the same |
| `roll_calls` | a House roll call | `filename` | the Clerk's roll call XML |
| `roll_call_members` | a Member in a roll call, with the vote | `filename` | the same |
| `gpo_records` | a committee hearing to 1994, or a day's Congressional Record since | `package_id` | govinfo's MODS records |
| `gpo_record_members` | a Member named in one, with the role | `package_id` | the same |
| `documents` | a part of a file kept as served | `document_id` | the Clerk's PDFs and pages, both Directories' volumes |

The Members of the current Congress, from the landing of a list read last:

```sql
with head as (
    select filename, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.member_files
    where filename = 'MemberData.xml'
    group by filename
)
select m.statedistrict, m.bioguide_id, m.official_name, m.party, m.caucus
from duckdata.raw.house.members.members as m
join head using (filename, dd_sourced_at)
where m.bioguide_id <> ''
order by m.statedistrict;
```

## Coverage

The Bioguide ID is the official identifier of a person who served in Congress. Where it comes from,
by period:

| Period | Chambers | Source of the ID |
|---|---|---|
| since 1789 | Senate | [the Senate's page of each State](../senate/MEM_member_lists.md#documents) |
| 1961 to 1981 | both | the committee named in the record of a hearing |
| since 1983 | both | the History of Bills, by year: who sponsored or cosponsored one |
| since 1994 | both | the Congressional Record, one issue a month |
| 1997 to 2022 | both | 22 editions of the Congressional Directory |
| since 2003 | House | roll call rosters |
| today | House | the Clerk's XML; Senators are in [the Senate's lists](../senate/MEM_member_lists.md) |

That is every Senator but one, every Representative since 1983 but one and nearly all since 1973: 4,273
IDs on 2027-01-01, with 8,551 of the 11,057 hearings landed. Who left the House before 1973 mostly has no
ID here, but a name, State and days in the
[Biographical Directory](#the-biographical-directory). [Shares by Congress](../../knowledge-base/house/members/bioguide_ids.md#coverage-by-period).

## The Biographical Directory

- [bioguide.congress.gov](https://bioguide.congress.gov/) is the ID's own source and goes back to
  1774. Its [robots.txt](https://bioguide.congress.gov/robots.txt) disallows everything except to
  named search engines, its front page answered a plain request with 403 and a browser challenge
  (2026-12-31), and no policy was found that allows automated access. So it is not asked, and there
  is no `house.bioguide`. history.house.gov has the same robots.txt.
- Its printed edition, the
  [Biographical Directory of the United States Congress, 1774-2005](https://www.govinfo.gov/app/details/GPO-CDOC-108hdoc222),
  is in `documents` as `biographical_directory/GPO-CDOC-108hdoc222.pdf`: 2,225 pages with a text
  layer, a biography of every Member to 2005 with birth, death, party and dates of service, and the
  Members of each Congress. It has no Bioguide IDs: match by name, state and dates.
- The Library of Congress serves the fuller list, with every term and party of each Member, at
  [api.congress.gov](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/MemberEndpoint.md):
  2,697 Members on 2027-01-01, some of whom left in the 1970s, so few that this dataset lacks. It needs a
  [free key](https://api.congress.gov/sign-up/), which this project does not have, so it is not
  collected.

## The Clerk's lists

| File | Holds | Last modified |
|---|---|---|
| [`MemberData.xml`](https://clerk.house.gov/xml/lists/MemberData.xml) | the 119th Congress: 441 seats, 27 committees, 109 subcommittees | 2026-12-28 |
| [`unofficial-120-member-elect-data.xml`](https://clerk.house.gov/xml/lists/unofficial-120-member-elect-data.xml) | the 441 Members-elect of the 120th, without committees | 2026-12-17 |
| [`unofficial-119-member-elect-data.xml`](https://clerk.house.gov/xml/lists/unofficial-119-member-elect-data.xml) | the same for the 119th; no longer linked | 2024-12-30 |
| [`/Committees/ExcelCommitteeData`](https://clerk.house.gov/Committees/ExcelCommitteeData) | the 136 committees and subcommittees, with websites | not sent |

- The [user guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) defines every
  element of the XML. An element or attribute it does not know stops the scrape.
- 441 seats are 435 Representatives, five Delegates and the Resident Commissioner. A vacant seat has
  an empty `bioguide_id`; on 2026-12-31 four did (CA34, CO04, FL20, TX23). Of the voting Members 217
  are Republicans, 213 Democrats and one an Independent, as the Clerk's own
  [official list](https://clerk.house.gov/member_info/olm-119.pdf) counts them.
- A Member with no committee has one `committee_assignments` row with a null `code`.
- `/Members/ExcelMemberData` has nothing that the XML lacks, so it is not landed.
- The XML shows one state only. Its history is the landings, one for each version that a scrape met.

## The Congressional Directory

- The [sitemap index](https://www.govinfo.gov/sitemap/CDIR_sitemap_index.xml) leads to 239 editions.
  Each has a record at `https://www.govinfo.gov/metadata/pkg/{package_id}/mods.xml`.
- The records of the 22 editions from `CDIR-1997-06-04` to `CDIR-2022-10-26` have a section per
  Member: 11,646 entries, all but 15 with a Bioguide ID, and 1,428 people. The 15 are vacant seats
  and a few names that GPO did not match.
- Four of the 22 leave Members out, so absence from one does not mean that somebody did not serve.
  The volume itself has them. The other 18 have 432 to 441 House entries and 98 to 100 Senators.

  | Edition | House entries | Senate entries |
  |---|---|---|
  | `CDIR-1997-06-04` | 427 | 98 |
  | `CDIR-1999-06-15` | 395 | 96 |
  | `CDIR-2000-02-01` | 395 | 96 |
  | `CDIR-2000-10-01` | 396 | 96 |

- The records of the other 217 editions, 1869 to 1995, 2024 and 2026, name nobody.
- Every volume is in `documents`: GPO's text of those 217 as `directory/{package_id}.txt`, and the
  PDF of the 22, which have no such text, as `directory/{package_id}.pdf`. They hold the committees
  and their staff, terms of service and the departments, which the records do not. The text of the
  scanned volumes is machine-read, with errors. Their PDFs are not collected: four sampled had 99 to
  196 MB each.

## Roll call rosters

- `https://clerk.house.gov/evslegacy/{year}/index.asp`, and the `ROLL_{n}00.asp` pages it links, list
  the roll calls since 1990. `https://clerk.house.gov/evs/{year}/roll{nnn}.xml` has one, with every
  Member entitled to vote.
- Landed are the first roll call of each month and the last of each year, 438 in all. They show who
  held a seat between two editions of the Directory and since October 2022. A Member who served for
  less than a month can be missing.
- Bioguide IDs (`name_id`) start in 2003. Before that there is a surname, party and state.
- A vote for Speaker has totals by candidate and none of yeas and nays. None is among those landed: a
  Congress's first roll call is a quorum call.
- Until the first roll call of a year, the Clerk answers for it with the list of the year before. The
  scraper reads the year off the list and goes without.
- The Clerk lists rolls 1000 to 1186 of 2007 but answers 404 for their files, so November and
  December 2007 are missing.
- The first roll call of a Congress may name Members-elect who had not yet been sworn in.

## Hearings, the Congressional Record and the History of Bills

- `https://www.govinfo.gov/metadata/pkg/{package_id}/mods.xml` has GPO's record of each. The sitemaps
  of [hearings](https://www.govinfo.gov/sitemap/CHRG_sitemap_index.xml), of
  [the Record](https://www.govinfo.gov/sitemap/CREC_sitemap_index.xml) and of the
  [History of Bills](https://www.govinfo.gov/sitemap/HOB_sitemap_index.xml) list them by year.
- **Hearings** (`collection` `CHRG`): all 11,057 that the sitemaps date to 1994 or before, nearly all
  of 1961 to 1981. A record names the members of the committee or subcommittee, with `role`
  `COMMMEMBER`, chamber, party and state. Of 87 sampled from the 84th to the 97th Congress
  (1955-1982), 78 do; of the 188 from the 103rd (1993-1994), none. Later hearings, over 1,000 a year, are
  not collected: other sources have those IDs.
- **The Record** (`CREC`, from 1994-01-25): the middle issue of each month and the opening day of each
  Congress, 405 of 6,066 issues. A record names whoever spoke or voted that day, in either chamber,
  with `role` `SPEAKING`, `VOTED YES`, `VOTED NO`, `VOTED PRESENT` or `NOT VOTING - NV`. They name
  1,782 people. 25 other issues, picked at random, named 1,588 and not one new.
- **The History of Bills** (`HOB`): all 44 years from 1983 on, each record 50 MB or so, 1 to 7 compressed. A record has a year's bills
  with their sponsors and cosponsors; only who they are is landed, with `role` `SPONSOR` or `COSPONSOR`: 2,126
  people of both chambers, in each Congress nearly the whole House.
- A day of two issues has two IDs, told apart by number or volume: `CREC-2023-01-03-v168` closes the
  117th Congress and `CREC-2023-01-03-v169` opens the 118th.
- `gpo_record_members` has a row per distinct entry of a record, `mentions` the number of times it is
  there. A name that GPO did not match has `name_parsed` and no ID: 861 of the 234,331 rows of the
  Record. `ids_other` has GPO's own numbers for the person.
- A date can be wrong: `CHRG-109shrg26254`, a hearing of 2005, is dated 1936.
- Of a hearing everything but the Members is in `extension`, as JSON: dates held, committees, bills,
  agencies, nominees. The titles of an issue's articles are not landed.

## Documents

Besides the volumes above, the Clerk's:

- PDFs under `member_info/` and `committee_info/`: official lists by state, telephone lists, terms of
  service, similar names, committee lists, the user guide, the statistics of the 2024 election and the
  nominees of 2026. Those of the 116th to 118th Congresses are still served but no longer linked; the
  113th to 115th answer 404.
- two pages, `Members/ViewVacancies` and `Members/ViewMemberOaths`: how each seat fell vacant and was
  filled in this Congress, and the days on which Members swore the oaths of office and of secrecy.

## Format

| Source | Format | Notes |
|---|---|---|
| Lists of Members | XML, UTF-8 | [Schema and DTD](https://xml.house.gov/) |
| Committee sheet | xlsx, one sheet | The same rows as the XML, and websites |
| Roll calls | XML | One file each. Accents only since 2003 |
| govinfo's records | [MODS](https://www.govinfo.gov/help/mods) XML | GPO's own elements in `extension` |
| Documents | PDF, text, HTML | Kept as served |

An empty element is `''` in the tables, an absent one null. Nothing is trimmed or converted.

## Access

**Policy:** the Clerk places "no restrictions on re-use of the information in the Member data set"
([user guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf)). clerk.house.gov has no
robots.txt, and that of www.govinfo.gov allows these paths.

**Keys and accounts:** none, and no proxy.

**Rate:** neither site states a limit; the scraper sends at most one request a second. A full run is
about 13,300 requests and four to five hours, three quarters of it hearings.

### Not collected

| What | Why |
|---|---|
| bioguide.congress.gov, history.house.gov | Their robots.txt refuses ([above](#the-biographical-directory)) |
| api.congress.gov | Needs a key |
| Hearings after 1994 | Other sources have those IDs |
| [Congressional Record Index](https://www.govinfo.gov/app/collection/cri), [House Journal](https://www.govinfo.gov/app/collection/hjournal) | They name the Members of the years that the History of Bills covers; the index of 1985 has 496 IDs, one of them new (Catherine Long, `L000411`), the journal of 1992 none |
| Bound [Congressional Record](https://www.govinfo.gov/app/collection/crecb) | Its records name Members since 1999 only, whom the daily edition has |
| The titles and steps of bills in the History of Bills | Another dataset; the sitemap above leads to them |
| The other 5,661 issues of the Record | 25 tried at random named nobody new |
| The other House roll calls | Rosters change little within a month |
| PDFs of the scanned Directories | 99 to 196 MB each; their text is kept |
| `/Members/ExcelMemberData` | Nothing that the XML lacks |

## Landing

The tables of one kind of file land in one transaction, per file: `member_files`, `directory_editions`,
`roll_calls` and `gpo_records` head their landings. A file can have no rows in a detail table, as the
Members-elect have no committees. So read a detail table at the current landing of its head, not at
the detail table's own latest. GPO's records land 500 at a time and `--resume` goes on from the last;
documents land after the rest, one that is new or whose `sha256` changed. An element or attribute that
the scraper does not know stops it.

## Lineage columns

| Column | Clerk's XML | Committee sheet | Directory, hearings, Record, History of Bills | Roll calls | Documents |
|---|---|---|---|---|---|
| `dd_effective_date` | its `publish-date` | the day it was served | the date of issue, of a hearing its first day | the day of the vote | the edition's date, else `Last-Modified`, else the day of the run |
| `dd_as_at_date` | `Last-Modified` | `Date` | `Last-Modified` | `Date` | `Last-Modified`, else `Date` |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | `MemberData.xml` when a seat or an assignment changes; a new Congress starts 2027-01-03. The Directory about every two years. Roll calls on the day of the vote |
| Revised in place | Yes, `MemberData.xml` and the PDFs. GPO also reissues old Directory records: most were last modified in July 2026 |
| Vintages | None published for the Clerk's lists; the landings are the only history |
| Change detection | `--if-changed` lands an XML whose rows differ from the current landing, a govinfo record whose sitemap date moved, roll calls not held, and documents whose `Last-Modified` and bytes changed. A roll call corrected after it landed is noticed until a run has read its year after the session ended; later only by `--from-scratch` |
