# Senators and their committees

Found on the Senate's [XML sources page](https://www.senate.gov/general/XML.htm), its
[committee membership page](https://www.senate.gov/committees/membership.htm) and its
[lists of Senators](https://www.senate.gov/senators/index.htm).

Raw tables, in `duckdata.raw.senate.members`, scraped by `just scrape --from-scratch senate members`:

| Table | A row is |
|---|---|
| `senators` | a Senator in the contact list |
| `senators_lis` | a Senator in the list of the Legislative Information System (LIS) |
| `senators_lis_committees` | a committee that `senators_lis` gives for a Senator |
| `committees` | a committee or subcommittee |
| `committee_members` | a Senator's seat on a committee or subcommittee |
| `documents` | a part of a file kept as served |

Today's 100 Senators with their Bioguide IDs, the LIS IDs that Senate roll call votes use, and the
members of the 27 committees that have a file. The IDs of past
Senators are in [`house.members`](../house/MEM_member_lists.md), from GPO's records of both chambers.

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
- Spaces inside and after names are the Senate's own and are kept.
- The files are one snapshot and land in one transaction, or none does. The scrape stops and keeps
  nothing if a committee in the menu has a file of another day, in Washington, than
  `cvc_member_data.xml`, or if the `Last-Modified` of any file moved while they were read. Either can
  happen between 05:00 and 05:20 there: scrape again later.
- The two lists of Senators are kept by different offices. A Senator in one alone is logged, not
  refused: after a change one can be ahead of the other.

## Documents

| Files | Hold |
|---|---|
| [`chronlist.pdf`](https://www.senate.gov/artandhistory/history/resources/pdf/chronlist.pdf) | every Senator since 1789, 2,021 by its own count, with dates, party and state but no ID |
| [`senators_phone_list.pdf`](https://www.senate.gov/general/resources/pdf/senators_phone_list.pdf) | today's Senators |
| 22 PDFs from the [committee assignments page](https://www.senate.gov/committees/committee_assignments.htm), 20 of them on govinfo.gov | booklets of committee assignments of past Congresses |
| Five pages under `/senators/` | Senators appointed, dead in office, or who changed party; former Senators; their deaths |

The pages send no `Last-Modified`, so every scrape reads them and lands one only when its bytes
changed.

## Access

www.senate.gov has no robots.txt: the request is redirected to a not-found page. Its
[privacy page](https://www.senate.gov/general/privacy.htm) says that the site's information "is
considered public information and may be distributed or copied unless otherwise specified". Apart from `senators_cfm.xml` the site refuses connections from outside the United States,
so requests go through the [US proxy](../../../infra/README.md). A missing file answers with a redirect, which
the scraper refuses. The scraper sends at most one request a second; a full run is about 120
requests and four minutes.

## Lineage

| Column | `senators` | `senators_lis`, `senators_lis_committees` | `committees`, `committee_members` | `documents` |
|---|---|---|---|---|
| `dd_effective_date` | the date of `last_updated` | the date of `lastUpdate` | the day of `Last-Modified` | the day of `Last-Modified`, else of the run |
| `dd_as_at_date` | `Last-Modified` | `Last-Modified` | `Last-Modified` | `Last-Modified`, else `Date` |

The latest `dd_sourced_at` is the current snapshot for all five tables.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | The LIS and committee files are written daily, mostly unchanged. The contact list changes with the Senate |
| Revised in place | Yes: each file shows one day's state |
| Vintages | None published; the landings are the only history |
| Change detection | `--if-changed` compares the rows of all five tables with the current snapshot, without the time each file was written, and lands all five when any differs |
