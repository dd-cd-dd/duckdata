# House lobbying disclosures: registrations, reports and contributions

Found through the House Clerk's [lobbying disclosure site](https://lobbyingdisclosure.house.gov/), whose search moved to a [page of ZIPs](https://disclosurespreview.house.gov/). Since 2026-07-31 that page offers the ZIPs alone and sends searchers to [LDA.gov](https://lda.gov/).

Raw lake tables: six in `duckdata.raw.house.lobbying_disclosures`, one per form, and the lists, ZIPs and unreadable files beside them, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V62__raw_house_lobbying_disclosures.sql`). What the clean tables make of them: [how they are derived](../../knowledge-base/house/lobbying_disclosures/clean_tables.md). What the filings mean: [knowledge base](../../knowledge-base/house/lobbying_disclosures/README.md).

**Modes:** `--from-scratch` and `--if-changed`, for all ZIPs, a folder (`LD`, `LC`), years or ZIPs by name: `just scrape --if-changed house lobbying_disclosures [LD 2026]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). `--resume` goes on with a run that stopped.

One filing is an XML file, a ZIP holds the filings of one period, and a period's ZIP is replaced as filings come in.

| Form | Table | ZIPs | Periods | Filings |
|---|---|---|---|---:|
| LD-1, registration | `registrations` | `LD/<year>_Registrations_XML.zip` | Years 2002 to 2026 | 67,481 |
| LD-2, activity report | `reports` | `LD/<year>_<period>_XML.zip` | Half-years 2002 to 2007, quarters 2008 to 2026, without the second of 2025 | 1,130,873 |
| LD-203, contribution report | `contribution_reports` | `LC/<year>_<period>_XML.zip` | Half-years 2008 to 2026 | 664,654 |

Measured 2026-12-31, unless dated otherwise.

**LD-1 and LD-2 are nearly empty before the last quarter of 2012.** LD-203 is full from its start in 2008. [Year by year](../../knowledge-base/house/lobbying_disclosures/coverage_and_comparability.md#filings-by-year). The Senate has the same filings from 1999: [its page](../senate/LDA_lobbying_disclosure.md).

## Links

| Link | Why |
|---|---|
| [Download page](https://disclosurespreview.house.gov/) | The ZIPs by year, and the notice of the move; contact data-requests@clerk.house.gov |
| [LD list](https://disclosurespreview.house.gov/data/LD/LdSearchPastFilings.json), [LC list](https://disclosurespreview.house.gov/data/LC/LcSearchPastFilings.json) | Every ZIP on offer, as JSON |
| `https://disclosurespreview.house.gov/data/{LD,LC}/{file}` | A ZIP, by the `file` of the list: [2026_4thQuarter_XML.zip](https://disclosurespreview.house.gov/data/LD/2026_4thQuarter_XML.zip) |
| [Clerk's lobbying site](https://lobbyingdisclosure.house.gov/) | Law, notices, deadlines, changes of forms |
| [Guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf) | What each line must state, revised 2025-02-28 |
| [Contribution report FAQ](https://lobbyingdisclosure.house.gov/FAQ_CR.html) | Who files an LD-203 |
| [LDA.gov API](https://lda.gov/api/redoc/v1/) | The Senate's copy: codes and field meanings that the House does not document |

No schema or description of the XML was found. The filing system's help, `lda.congress.gov`, answers 403 to scripts and was not read.

## Access

- **The lists** hold a `name` and a `file` for each ZIP: `2026 3rdQuarter XML (12/24/2026 11:33:03 AM)`. The time is that of the ZIP's newest file, New York time.
- **The lists lag.** On 2026-12-31 the ZIPs of the periods still filling held filings of up to seven days after the time in the list. The scraper reads the ZIP, not the list, for what is new.
- **`Last-Modified`** is when the House built the ZIP: on 2026-12-31, 27 December for 146 of the 150 and 31 December for four. ZIPs that nothing was added to are rebuilt too.
- **A missing file answers 500,** not 404, with a page of 75 bytes. So does `LD/2025_2ndQuarter_XML.zip`, which no list names: [the gap](../../knowledge-base/house/lobbying_disclosures/coverage_and_comparability.md#the-second-quarter-of-2025-is-missing).
- **Three ZIPs are empty,** 22 bytes: LD 2002 mid-year, 2002 year-end and 2003 year-end. Any other without a file is refused.
- **Pace:** the scraper waits a second before each request and downloads one ZIP at a time. The House publishes no limit.

### Policy

[House website privacy policy](https://www.house.gov/privacy-policy), the only terms linked from the download page. It sets no condition on using the data. `disclosurespreview.house.gov/robots.txt` gets the 500 of 75 bytes that this host gives for every file it does not have, so there is none; `lobbyingdisclosure.house.gov/robots.txt` answers 404. The law has the Clerk offer the filings online, free to search, sort and download ([2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/)).

### Keys and accounts

None needed.

### Not collected

- **LDA.gov**, the Senate's copy, with a `filing_uuid` and IDs for lobbyists: [its page](../senate/LDA_lobbying_disclosure.md), and [how the two match](../../knowledge-base/house/lobbying_disclosures/identifiers_and_matching.md#matching-the-senates-copy).
- **The filings as printed.** The House gives XML alone, no PDF. LDA.gov has a print of each.
- **Contact details and lobbyist IDs:** [left out of the files](../../knowledge-base/house/lobbying_disclosures/reading_the_fields.md#contact-details-are-withheld) by the House.

## Format

A ZIP holds one XML file per filing, `<House document ID>.xml`, in no folder. Its root says the form: `LOBBYINGDISCLOSURE1`, `LOBBYINGDISCLOSURE2` or `CONTRIBUTIONDISCLOSURE`.

- **UTF-8,** some with a byte order mark, some with no declared encoding.
- **Blank lines of the form are there as empty elements:** nine issue areas, nine lobbyists per issue, two foreign entities. Raw keeps them.
- **Elements vary with the years:** convictions since 2019, agencies in three parts in files for before 2008, contacts in several layouts. Raw has a column for each, null where the file lacks it.
- **Misnamed items:** 336 filings have an item of a list under the name `error`, or a text outside the element it belongs in. It is kept in its place and its path is in `error_elements`.
- **One file twice:** `LC/2008_YearEnd_XML.zip` has `700074665.xml` two times, the same to the byte. It lands once.
- **Not XML:** 20 files, 19 with a control character that XML forbids and one of zero bytes. They are in `unreadable`, byte for byte: [how to recover them](../../knowledge-base/house/lobbying_disclosures/reading_the_fields.md#files-that-are-not-valid-xml).

## Raw tables

Every form column is the text as sent, named as its element in snake case; a list of elements is a list column. [Every column](../../knowledge-base/house/lobbying_disclosures/lobbying_disclosures_data_dictionary.md).

| Table | One row per | Rows |
|---|---|---:|
| `listings` | ZIP that a list names | 150 |
| `archives` | ZIP, with size, hashes and number of files | 150 |
| `registrations` | LD-1 | 67,481 |
| `reports` | LD-2 | 1,130,873 |
| `contribution_reports` | LD-203 | 664,654 |
| `unreadable` | File that is not valid XML | 20 |

- **`filename`** is the ZIP's path, `LD/2026_3rdQuarter_XML.zip`, and the unit of a landing.
- **`member_name`** is the filing's file, `301904235.xml`. With `filename` it is the key: [20 numbers are in two ZIPs](../../knowledge-base/house/lobbying_disclosures/identifiers_and_matching.md#member_name).
- **A filing with an unknown element is not guessed at:** it goes to `unreadable` with the reason. More than ten, or 1% of a ZIP if that is more, and the ZIP is refused.

A ZIP's [current landing](../../dev/ARCHITECTURE.md#landings) is its latest, and `archives` has a row for every one. The other tables are read through it: a ZIP whose files have all become readable leaves no newer row in `unreadable`.

```sql
with archives as (
    from duckdata.raw.house.lobbying_disclosures.archives
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
)
select r.organization_name, r.client_name, r.report_type, r.income, r.signed_date
from duckdata.raw.house.lobbying_disclosures.reports r
join archives using (filename, dd_sourced_at)
where filename = 'LD/2026_4thQuarter_XML.zip'
order by r.member_name;
```

### Landing

- **One ZIP, one landing:** a ZIP lands whole in one transaction, its filings, its unreadable files and its row in `archives`, or not at all. One that fails leaves the others alone, and the run ends with their names.
- **Complete:** `files` in `archives` equals the rows in the three form tables and `unreadable`. A ZIP that comes with fewer files than the last time lands with a warning.
- **One build:** all rows of a landing are of one download, checked against its `Content-Length` and the ZIP's own checksums.
- **Across ZIPs** a run is not one instant. When all are done the lists are read again, and a ZIP rebuilt meanwhile is named in a warning; the next `--if-changed` lands it.
- **`--if-changed`** leaves a ZIP out if the time in the list is that of its newest file and `Content-Length` is that of the current landing. Otherwise it downloads and compares `contents_sha256`, a hash of its files' names, checksums, sizes and times, so a rebuild without a new filing lands nothing.
- **After a fix to the parser** the same ZIP must be landed again: `just scrape --from-scratch house lobbying_disclosures LD/2020_1stQuarter_XML.zip`.
- **Cost:** 154 requests, 2.7 GB of ZIPs. From scratch it takes about an hour (2026-12-31, on a busy machine); with nothing new under three minutes (estimated, a request a second).

### Lineage columns

| Column | Filings and `unreadable` | `archives` | `listings` |
|---|---|---|---|
| `dd_effective_date` | The day the filing was signed, by `signed_date`; the day of its file, New York time, where it states none or a later one, or the file cannot be read | The UTC date of `dd_as_at_date` | The same |
| `dd_as_at_date` | The time of the filing's own file in the ZIP | The time of its newest file; of an empty ZIP, its `Last-Modified` | The list's `Last-Modified` |
| `dd_sourced_at` | The run's start, whole UTC seconds | The same | The same |

- **The file's time** is New York time, in even seconds. That it is New York's is measured, not stated: read so, files are written a median of 35 seconds after `signed_date`.
- **It is the last write.** The House rewrites a few files long after filing, and `dd_as_at_date` is then the later time: 1,083 reports are more than a day later than their signature.
- **The period** a filing is for is in `report_year` and `report_type`, not in the lineage.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Not stated. On 2026-12-31 the four ZIPs of the periods still filling were hours old, the other 146 four days |
| Publication lag | Filings are due 20 days after the quarter (LD-2), 30 days after the half-year (LD-203) and 45 days after the first contact (LD-1): [deadlines](../../knowledge-base/house/lobbying_disclosures/law_and_forms.md#who-files-what). They are in the ZIP within days |
| Revised | An amendment is a filing of its own beside the one it replaces. Old periods still gain late filings and amendments: 64 of the 137 ZIPs for years before 2025 have a file written in 2026 |
| Revised in place | Files are rewritten under the same name, rarely; what changes in them is unverified |
| Removed | Unverified. A ZIP with fewer files than before lands with a warning, and the older landing keeps what it had. The LD list named 113 ZIPs on 2026-12-20 and 112 on 2026-12-31; the one gone is most likely the second quarter of 2025 (inference) |
| Change detection | `--if-changed`: the list's time and `Content-Length`, then the hash of the contents ([Landing](#landing)) |
| Vintages | None at the source. The lake keeps every landing |
| `dd_effective_date` | The day of signature ([Lineage columns](#lineage-columns)) |
