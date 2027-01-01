# Senators and their committees

Found on the Senate's [XML sources page](https://www.senate.gov/general/XML.htm), its
[committee membership page](https://www.senate.gov/committees/membership.htm) and its
[lists of Senators](https://www.senate.gov/senators/index.htm).

Raw lake tables: six in `duckdata.raw.senate.members`, each ending with the three [lineage columns](#lineage-columns)
([V71](../../../incubator/V71__raw_senate_members.sql)). What they mean: the
[knowledge base](../../knowledge-base/senate/members/README.md),
[every column](../../knowledge-base/senate/members/members_data_dictionary.md).

**Modes:** `--from-scratch` and `--if-changed`, for both parts or one:
`just scrape --if-changed senate members [lists documents]`
([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). `lists` is the five tables of the snapshot.

## Raw tables

| Table | A row is |
|---|---|
| `senators` | a Senator in the contact list |
| `senators_lis` | a Senator in the list of the Legislative Information System (LIS) |
| `senators_lis_committees` | a committee that `senators_lis` gives for a Senator |
| `committees` | a committee or subcommittee |
| `committee_members` | a Senator's seat on a committee or subcommittee |
| `documents` | a part of a file kept as served |

The Senators of the current snapshot, with both identifiers:

```sql
with snapshot as (
    select max(dd_sourced_at) as dd_sourced_at from duckdata.raw.senate.members.senators
)
select s.bioguide_id, l.lis_member_id, s.member_full, s.class
from duckdata.raw.senate.members.senators as s
join snapshot using (dd_sourced_at)
join duckdata.raw.senate.members.senators_lis as l using (bioguide_id, dd_sourced_at)
order by s.row_no;
```

## Coverage

Every Senator since 1789 with the Bioguide ID, in the pages of `documents`; today's 100 in tables, with
the LIS IDs that Senate roll call votes use, and the members of the 27 committees that have a file.

## Files

| File | Rows on 2026-12-31 | Last written |
|---|---|---|
| [`senators_cfm.xml`](https://www.senate.gov/general/contact_information/senators_cfm.xml) | 100 Senators | when a Senator changes; `last_updated` is 2026-12-15 |
| [`cvc_member_data.xml`](https://www.senate.gov/legislative/LIS_MEMBER/cvc_member_data.xml) | 100 Senators, 445 committee places | every morning, about 05:00 Washington time |
| `https://www.senate.gov/general/committee_membership/committee_memberships_{code}.xml`, 27 files | 97 committees and subcommittees, 1,380 places | every morning, about 05:15 |

- The codes come from the menu of the membership page, and from the LIS list for a committee that has
  ended: `JSIK`, the inaugural ceremonies of 2024, was last written on 2026-09-03. Joint committees list their Senators only.
- `committee_members` has no ID, only a first name, last name, state and party.
  `senators_lis_committees` has the IDs, for full committees and not subcommittees.
- The two agree on all 445 places on a full committee (2026-12-31). Every scrape compares them and logs
  a place that one alone has.
- The files are one snapshot and land in one transaction, or none does. The scrape stops and keeps
  nothing if a committee in the menu has a file of another day, in Washington, than
  `cvc_member_data.xml`, or if the `Last-Modified` of any file moved while they were read. Either can
  happen between 05:00 and 05:20 there: scrape again later.
- The two lists of Senators are kept by different offices. A Senator in one alone is logged, not
  refused: after a change one can be ahead of the other.

## Documents

| Files | Hold |
|---|---|
| [`chronlist.pdf`](https://www.senate.gov/artandhistory/history/resources/pdf/chronlist.pdf) | every Senator since 1789, 2,021 by its own count, with dates, party and state but no ID; its key explains the parties' codes |
| [`senators_phone_list.pdf`](https://www.senate.gov/general/resources/pdf/senators_phone_list.pdf) | today's Senators |
| 22 PDFs from the [committee assignments page](https://www.senate.gov/committees/committee_assignments.htm), 20 of them on govinfo.gov | booklets of committee assignments of past Congresses |
| [`states/{code}/senators.htm`](https://www.senate.gov/states/OH/senators.htm), 50 pages | every Senator of the State since 1789 by class of seat, with dates, party, how each left, and a link with the **Bioguide ID** |
| Five pages under `/senators/` | Senators appointed, dead in office, or who changed party; former Senators; their deaths |

The pages send no `Last-Modified`, so every scrape reads them and lands one only when its bytes
changed.

## Format

The lists are XML in UTF-8, each of its own shape; the scraper refuses an element it does not know.
Documents are PDF and HTML, kept as served. Spaces inside and after names are the Senate's own and are kept.

## Access

**Policy:** the site's information "is considered public information and may be distributed or copied
unless otherwise specified" ([privacy page](https://www.senate.gov/general/privacy.htm)). www.senate.gov
has no robots.txt: the request is redirected to a not-found page.

**Keys and accounts:** none. Apart from `senators_cfm.xml` the site refuses connections from outside the
United States, so requests go through the [US proxy](../../../infra/README.md).

**Rate:** none stated; the scraper sends at most one request a second. A full run is about 220 requests
and six minutes. A missing file answers with a redirect, which the scraper refuses.

### Not collected

| What | Why |
|---|---|
| Roll call votes | Another dataset; `senators_lis` has the ID that joins them |
| House members of joint committees | The Senate's files leave them out; the House's has them |
| Hearings, schedules and nominations of the XML page | Not about who the Senators are |

## Landing

The five tables of the lists land in one transaction, or none does; the last `dd_sourced_at` is the
current snapshot for all five. A document lands when it is new or its `sha256` changed, and is read at
its own last `dd_sourced_at`.

## Lineage columns

| Column | `senators` | `senators_lis`, `senators_lis_committees` | `committees`, `committee_members` | `documents` |
|---|---|---|---|---|
| `dd_effective_date` | the date of `last_updated` | the date of `lastUpdate` | the day of `Last-Modified` | the day of `Last-Modified`, else of the run |
| `dd_as_at_date` | `Last-Modified` | `Last-Modified` | `Last-Modified` | `Last-Modified`, else `Date` |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | The LIS and committee files are written daily, mostly unchanged. The contact list changes with the Senate |
| Revised in place | Yes: each file shows one day's state |
| Vintages | None published; the landings are the only history |
| Change detection | `--if-changed` compares the rows of all five tables with the current snapshot, without the time each file was written, and lands all five when any differs |
