# Members of Congress by Bioguide ID

Found on the Clerk's [Members page](https://clerk.house.gov/Members), govinfo's
[Congressional Directory](https://www.govinfo.gov/app/collection/cdir) and the Clerk's
[roll call votes](https://clerk.house.gov/Votes).

Raw tables, in `duckdata.raw.house.members`, scraped by `just scrape --from-scratch house members`:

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
| `documents` | a part of a file kept as served | `document_id` | the Clerk's PDFs, the Directory's texts |

The Bioguide ID is the official identifier of a person who served in Congress. The Clerk's XML gives
it for today's Members, the Directory for Members of both chambers in 22 editions from June 1997 to
October 2022, and the rosters for whoever voted in the House since 2003. Together they hold 1,720
IDs. Today's Senators are in [the Senate's lists](../senate/MEM_member_lists.md).

## The Biographical Directory is not used

[bioguide.congress.gov](https://bioguide.congress.gov/) is the ID's own source and goes back to 1774.
Its [robots.txt](https://bioguide.congress.gov/robots.txt) disallows everything except to named
search engines, its front page answered a plain request with 403 and a browser challenge
(2026-12-31), and no policy was found that allows automated access. So it is not asked, and there is
no `house.bioguide`. history.house.gov has the same robots.txt.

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
- The records of the 22 editions from `CDIR-1997-06-04` to `CDIR-2022-10-26` have one section per
  Member: 11,646 entries, all but 15 with a Bioguide ID, and 1,428 people. The 15 are vacant seats
  and a few names that GPO did not match.
- The records of the other 217 editions name nobody. For those, 1869 to 1995,
  2024 and 2026, GPO's text of the volume is kept in `documents` as `directory/{package_id}.txt`. It
  has no IDs, and that of the scanned volumes is machine-read, with errors. The PDFs are not
  collected: four scanned volumes sampled had 99 to 196 MB each.

## Roll call rosters

- `https://clerk.house.gov/evslegacy/{year}/index.asp`, and the `ROLL_{n}00.asp` pages it links, list
  the roll calls since 1990. `https://clerk.house.gov/evs/{year}/roll{nnn}.xml` has one, with every
  Member entitled to vote.
- Landed are the first roll call of each month and the last of each year, 438 in all. They show who
  held a seat between two editions of the Directory and since October 2022. A Member who served for
  less than a month can be missing.
- Bioguide IDs (`name_id`) start in 2003. Before that there is a surname, party and state.
- A vote for Speaker has totals by candidate and none of yeas and nays.
- The Clerk lists rolls 1000 to 1186 of 2007 but answers 404 for their files, so November and
  December 2007 are missing.
- The first roll call of a Congress may name Members-elect who had not yet been sworn in.

## Documents

The Clerk's PDFs under `member_info/` and `committee_info/`: official lists by state, telephone lists,
terms of service, similar names, committee lists and the user guide. Those of the 116th to 118th
Congresses are still served but no longer linked; the 113th to 115th answer 404.

## Access

| Host | Rule |
|---|---|
| clerk.house.gov | No robots.txt (404). The [user guide](https://clerk.house.gov/member_info/MemberData_UserGuide.pdf) places "no restrictions on re-use of the information in the Member data set" |
| www.govinfo.gov | [robots.txt](https://www.govinfo.gov/robots.txt) allows these paths |

Neither states a rate limit; the scraper sends at most one request a second. No account or proxy is
needed. A full run is about 1,600 requests and 35 minutes.

## Lineage

| Column | Clerk's XML | Committee sheet | Directory | Roll calls | Documents |
|---|---|---|---|---|---|
| `dd_effective_date` | its `publish-date` | the day it was served | the edition's date | the day of the vote | the edition's date, else `Last-Modified`, else the day of the run |
| `dd_as_at_date` | `Last-Modified` | `Date` | `Last-Modified` | `Date` | `Last-Modified`, else `Date` |

The tables of one kind of file land in one transaction. A file can have no rows in a detail table, as
the Members-elect have no committees. So read a detail table at the current landing of its head
(`member_files`, `directory_editions` or `roll_calls`), not at the detail table's own latest.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | `MemberData.xml` when a seat or an assignment changes; a new Congress starts 2027-01-03. The Directory about every two years. Roll calls on the day of the vote |
| Revised in place | Yes, `MemberData.xml` and the PDFs. GPO also reissues old Directory records: most were last modified in July 2026 |
| Vintages | None published for the Clerk's lists; the landings are the only history |
| Change detection | `--if-changed` lands an XML whose rows differ from the current landing, a Directory edition whose sitemap date moved, roll calls not held, and documents whose `Last-Modified` and bytes changed. A roll call corrected after it landed is not noticed |
