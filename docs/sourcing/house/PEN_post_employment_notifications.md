# House post-employment notifications

Found through the Clerk's [Post-Employment Notifications page](https://disclosures-clerk.house.gov/PostEmploymentNotification), under "Download Post-Employment Notifications".

Raw lake tables: `notifications_txt` and `notifications_xml` in `duckdata.raw.house.post_employment`, each ending with the three [lineage columns](#lineage-columns) (`incubator/V80__raw_house_post_employment.sql`).

**Modes:** `--from-scratch` and `--if-changed`, both with `--resume`: `just scrape --if-changed house post_employment` ([what each does here](#landing)).

One record is one person leaving one House office: the day they left, and the day from which they may lobby it. [Section 103 of Public Law 110-81](https://disclosures-clerk.house.gov/public_disc/PLAW-110publ81.txt) has the Clerk tell departing Members, officers and senior staff when the restrictions of 18 U.S.C. 207(e) begin and end, and post that online. The Senate's counterpart is the [Senate post-employment reports](../senate/PEN_post_employment_reports.md).

Measured 2027-01-01: 5,291 records, left from 2007-11-26 to 2026-12-03. 382 are named `The Honorable`.

## Access

| What | Address | Result |
|---|---|---|
| The list, all years | [PostEmployment.zip](https://disclosures-clerk.house.gov/public_disc/post-employment/PostEmployment.zip) | 200, 197,794 bytes, no proxy. `Last-Modified` and `ETag` |
| Page | [PostEmploymentNotification](https://disclosures-clerk.house.gov/PostEmploymentNotification), its content at `/PostEmploymentNotification/ViewReport` | 200. Links the ZIP as "All Years", and no other file |
| Search | POST to `/PostEmploymentNotification/ViewSearchResult`, with the token of the form at `/ViewSearch` | 200. Left blank, it returns all 5,291 records |

One request is a whole scrape. The host is shared with the Clerk's other disclosures: [access rules](README.md).

### Policy

No `robots.txt` (404). [Clerk website policy](https://clerk.house.gov/PrivacyPolicy): the information "may be distributed or copied unless otherwise specified", with the citation given on the page.

### Keys and accounts

None needed.

### Not collected

| What | Why |
|---|---|
| The search | Compared row by row, it has the ZIP's records and no other (2027-01-01). It writes names `FIRST LAST` and leaves out the middle initial |
| Earlier states of the list | The Clerk serves only today's. The lake keeps every list landed |

## Format

A ZIP of two files, written at the same minute, with the same rows in the same order:

| File | Form |
|---|---|
| `PostEmployment.txt` | UTF-8, tab-delimited, CRLF, a header. Quotes are part of a name (`PICKERING,CHARLES W. "CHIP"`), not of the format |
| `PostEmployment.xml` | UTF-8 with a byte order mark; an `Employee` element per row |

- **Four fields, always filled:** `EmployeeName`, `OfficeName`, `TerminationDate`, `LobbyingEligibilityDate`. There is no id.
- **The files differ by one space.** The text has `DARWELL,WENDY, D`, the XML `DARWELL, WENDY, D`.
- **A Member's name** has `The Honorable` before the first name from 2017 on, seldom before.
- **Dates** are `MM/DD/YYYY`; one row has `1/14/2008`. Eligibility is a year after termination on every row.
- **The order is not by date or name.** It looks like the order of entry (unverified).

## Landing

- **The whole list, both files, in one transaction.** The two must be the same list but for that space.
- **`--if-changed`** downloads the ZIP and lands it if a row differs from those last landed. Its date does not decide, as the ZIP may be written anew with the same rows.
- **`--resume`** reads the ZIP that the latest run holds. To replay a run's cache into another lake, resume it in the mode it was run in: an `--if-changed` run that had nothing to land then lands nothing.
- **Refused:** other files in the ZIP, other fields, a termination date that is none, two lists that differ, no rows. Nothing lands then.

The source states no totals to check against.

### Lineage columns

| Column | Value |
|---|---|
| `dd_effective_date` | `termination_date`: the Clerk is to notify once a person has left, and the source does not say when it did |
| `dd_as_at_date` | `Last-Modified` of the ZIP |
| `dd_sourced_at` | The run's start, whole UTC seconds |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Not stated. The ZIP was stamped 2026-12-31 15:11 UTC the day it was first seen |
| Revised in place | Possible and not marked: compare two landings |
| Removed | Not known to happen |
| Change detection | The rows |
| Vintages | None at the source |
