# Senate post-employment reports

Found through the Senate's [Post Employment page](https://www.senate.gov/legislative/Public_Disclosure/post-employment.htm) (needs the [US proxy](../../../infra/README.md)).

Raw lake tables: `reports`, the list of files, `separations`, the people in them, and `pages`, their HTML as sent, in `duckdata.raw.senate.post_employment`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V81__raw_senate_post_employment.sql`). `just build senate post_employment` turns them into the four tables of `duckdata.data.senate.post_employment` (`incubator/V83__data_senate_post_employment.sql`): [how they are derived](../../knowledge-base/senate/post_employment/clean_tables.md), [every column](../../knowledge-base/senate/post_employment/post_employment_clean_data_dictionary.md). What the data means: [knowledge base](../../knowledge-base/senate/post_employment/README.md).

**Modes:** `--from-scratch` and `--if-changed`, both with `--resume`: `just scrape --if-changed senate post_employment` ([what each does here](#landing)).

One record is one person leaving one Senate office, and the period in which they may not lobby it: a year for staff, two for Senators. [Section 103 of Public Law 110-81](https://disclosures-clerk.house.gov/public_disc/PLAW-110publ81.txt) has the Secretary of the Senate tell them the dates and post them online. The House's counterpart is the [House post-employment notifications](../house/PEN_post_employment_notifications.md).

Measured 2027-01-01: 22 files with 5,072 rows, 4,283 of them distinct, for periods that began from 2007-11-20 to 2026-12-15: [by year](../../knowledge-base/senate/post_employment/reports_and_coverage.md#separations-by-year).

## Access

All addresses are on `https://www.senate.gov`, which answers 403 without the US proxy.

| What | Path | Result |
|---|---|---|
| Front page | `/legislative/Public_Disclosure/post-employment.htm` | 200. Links `report2026.htm` down to `report2008.htm` below |
| Running report | `/legislative/termination_disclosure/report{year}.htm` and `.xml` | 200 for 2023 to 2026. The links for 2008 to 2022 are dead |
| Archive | `/legislative/termination_disclosure/{year}/report{year}.htm` and `.xml` | 200 for 2008 to 2025. Linked from the pages of the running reports, not from the front page |

- **A missing file is no 404.** The site answers 302 to `/pagelayout/general/one_item_and_teasers/file_not_found.htm`.
- **Refusals that pass:** the gateway (Akamai) answers some requests with a 403, for some seconds on end: 29 of 71 requests two seconds apart, 9 of 326 five seconds apart. The scraper waits five seconds between requests, and 20 or more after a 403.
- **Change signals:** the XML has `Last-Modified` and answers `If-Modified-Since` with 304. The pages have neither, and differ on every download by a token of the gateway's.

A scrape is 83 requests, some 8 minutes.

### Policy

No `robots.txt`: the request is redirected to the not-found page. The [senate.gov privacy policy](https://www.senate.gov/general/privacy.htm): "Information presented on this site is considered public information and may be distributed or copied unless otherwise specified", with credit requested.

### Keys and accounts

None needed.

### Not collected

| What | Why |
|---|---|
| The XML as files | `separations` gives each back byte for byte; its SHA-256 is in `reports` |
| Earlier states of a report | The Senate serves only the last. The lake keeps every one landed |

## Format

A page and an XML file with the same people in the same order. The XML:

```xml
<previous_employee>
  <name><first>Steven</first><middle>W</middle><last>Abbott</last></name>
  <office_name>SENATOR COLLINS</office_name>
  <restriction_period><begin_date>07/11/2026</begin_date><end_date>07/10/2027</end_date></restriction_period>
</previous_employee>
```

- **No id.** `middle` is missing for some people, and a space for 102.
- **Only the page has the mark:** a `*` after two names, Biden in 2017 and Pence in 2021, for the footnote "Notification was not required by statute."
- **Dates** are `MM/DD/YYYY`, and not always right: one period ends on `02/29/2009`, which was no day.
- **A running report outlives its year.** In January the next year's first people are added to it, and then it stays where it is. So `report2025.xml` has the 541 people of `2025/report2025.xml` and 19 of January 2026, and `report2023.xml`, left as it was on 2024-01-18, has 5 of 2023 and 21 of 2024.
- **Two people are in a running report alone,** in no archive nor in the report of 2026: Guzman (`report2023.xml`) and Victoria Kelley (`report2024.xml`).
- **Dates are corrected without a mark.** Lastre, one departure, begins on 01/30/2026 in `report2025.xml`, left as it was in February 2026, and on 02/02/2026 in `report2026.xml`.
- **An archive is not strictly of its year:** 28 people of `2008/report2008.xml` left in 2007, and 26 in the other archives in the year before or after.

## Raw tables

Every column: [data dictionary](../../knowledge-base/senate/post_employment/post_employment_data_dictionary.md). `separations` and `pages` are current by `filename`, `reports` as a whole. The running reports repeat the archives, so take distinct people:

```sql
with separations as (
    select *
    from duckdata.raw.senate.post_employment.separations
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
)
select distinct first, middle, last, office_name, begin_date, end_date
from separations
where office_name like 'SENATOR COLLINS%'
order by last, first;
```

The reports there are, and what became of each link:

```sql
select filename, label, served, people, last_modified
from duckdata.raw.senate.post_employment.reports
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.post_employment.reports)
order by row_no;
```

### Landing

- **Every report that the pages link,** found by following the links from the front page. All are read, page and XML, before any lands.
- **`reports`** lands whole: a row per link, dead ones with `served` false, with the XML's `Last-Modified`, size and SHA-256. An empty report is there with 0 `people`. A landing is what the Senate offered in that run.
- **`separations`** lands by file, in the same transaction. To see a run's state, take the latest landing up to then of each file it lists as `served` with `people` above 0.
- **`pages`** lands in the same transaction: the front page with `reports`, and a report's page with its `separations`. A page is another on every download, so its bytes never decide: a change to its other text alone is not landed. `filename` is the report's with `.htm` for `.xml`, or `post-employment.htm`.
- **`--if-changed`** lands the files whose rows, mark or footnote differ from those last landed, and the list. Files stamped anew with the same rows, as all archives were on 2026-09-02, add to the list alone. Where nothing differs, nothing lands.
- **Read as one:** the front page and every XML are read again once all have been read. If the front page's links or any XML have changed, its `Last-Modified` included, the run ends and nothing lands, as people may have moved from one file to another. So all files of a run stood together at one moment, in a resumed run too. The reports' pages are not read again: each is checked against its XML.
- **`--resume`** goes on from the responses that the latest run holds. To replay a run's cache into another lake, resume it in the mode it was run in: an `--if-changed` run that had nothing to land then lands nothing.
- **Refused:** a page and XML with other people, an element not above, a link of another form, a start date that is none, a page without the table, reports without anybody in any of them. Nothing lands then.

The source states no totals. Each page's rows are checked against its XML's instead.

### Lineage columns

| Column | `separations` | `reports` and `pages` |
|---|---|---|
| `dd_effective_date` | `begin_date`: the Secretary is to notify once a person has left, and the source does not say when it did | The day of `dd_as_at_date` |
| `dd_as_at_date` | `Last-Modified` of the XML | The `Date` of the page, in `reports` of the front page: after the run's start |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | "Updated twice a month (every pay period)", the pages say |
| Lag | About two weeks: the report of 2026, last changed on 2026-12-31, goes up to a period that begins on 2026-12-15 |
| Revised in place | Yes: the running report is replaced, and [dates are corrected](#format). 372 of the 377 people of 2023 are in its archive alone |
| Removed | The running reports of 2008 to 2022 are gone, their archives are not. Two people of a running report are in no later list |
| Change detection | The rows; `Last-Modified` and SHA-256 of each XML are in `reports` |
| Vintages | None at the source, but for what the running reports of past years still show |
