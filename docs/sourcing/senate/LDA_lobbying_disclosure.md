# Lobbying Disclosure Act filings from LDA.gov

Found through the [LDA.gov API page](https://lda.gov/api/) of the Senate Office of Public Records, which the [Senate's page on lobbying disclosure](https://www.senate.gov/legislative/lobbyingdisc.htm) links.

Raw lake tables: nine in `duckdata.raw.senate.lobbying_disclosures`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V66__raw_senate_lobbying_disclosures.sql`). What the clean tables make of them: [how they are derived](../../knowledge-base/senate/lobbying_disclosures/clean_tables.md). What the filings mean: [knowledge base](../../knowledge-base/senate/lobbying_disclosures/README.md).

**Modes:** `--from-scratch` and `--if-changed`, for all parts or those named: `just scrape --if-changed senate lobbying_disclosures [constants filings_2026]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)). `--resume` goes on with a run that stopped. A whole landing takes about 118,000 requests, six days without a key.

Lobbying firms, organisations with lobbyists of their own, and the lobbyists themselves file with the Senate and the House at once. This is the Senate's copy, as its API serves it.

| Table | One record is | Parts (subset) | Records |
|---|---|---|---:|
| `filings` | A registration (LD-1) or activity report (LD-2) | `filings_1999` to `filings_2026`, by the year the filing is for | 2,005,784 |
| `contributions` | A contribution report (LD-203) | `contributions_2008` to `contributions_2026` | 677,794 |
| `registrants` | A firm or organisation that files | `registrants`, `registrants_named` | 17,622 |
| `clients` | One registrant's client | `clients`, `clients_named` | 138,005 |
| `lobbyists` | One registrant's lobbyist | `lobbyists`, `lobbyists_named` | 89,248 |
| `constants` | A code and its name | `constants` | 731 |

Records are what the API counted on 2026-12-31. `listings`, `unlisted` and `documents` are [beside them](#raw-tables).

## Coverage

- **In:** paid lobbying of Congress and of covered executive branch officials, above the [thresholds](../../knowledge-base/senate/lobbying_disclosures/law_and_forms.md#from-what-amount).
- **Out:** state lobbying, but for some expense totals; agents of foreign governments and parties ([FARA](../doj/FARA_foreign_agents_registration.md)); advisers who lobby under 20% of their time.
- **From 1999.** The law dates from 1996 and filings of 1998 were [once online](https://www.everycrsreport.com/reports/RS20725.html), but the API refuses `filing_year=1998`, and `2007` for contributions, whose form began in 2008.
- **Filings by year,** what old ones lack and what changed between: [coverage](../../knowledge-base/senate/lobbying_disclosures/coverage_and_comparability.md).

## Links

| Link | What it is |
|---|---|
| [API documentation](https://lda.gov/api/redoc/v1/) | Every endpoint and field, change log, limits, known caveats |
| [OpenAPI file](https://lda.gov/api/openapi/v1/) | The same as YAML, 242 KB |
| [API page](https://lda.gov/api/) | What the API is for, and contacts of both offices |
| [Filing search](https://lda.gov/filings/public/filing/search/), [contribution search](https://lda.gov/filings/public/contribution/search/) | The same records for people |
| [Registrant and client ID lookup](https://lda.gov/registrants/public/registrant-client/lookup/) | Senate and House numbers by name |
| [Senate Office of Public Records](https://www.senate.gov/legislative/opr.htm) | Who keeps the filings, and since when |
| [Guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf) | What each line must state, revised 2025-02-28 |

What the law and the forms say, with their sources: [law and forms](../../knowledge-base/senate/lobbying_disclosures/law_and_forms.md).

## Access

| Endpoint | Address after `https://lda.gov/api/v1/` |
|---|---|
| Filings, contributions | `filings/?filing_year={year}&filing_dt_posted_after={day}&filing_dt_posted_before={day}T23:59:59.999999&ordering=dt_posted&page={n}`, and the same of `contributions/` |
| IDs | `registrants/?ordering=id&page={n}`, and the same of `clients/` and `lobbyists/` |
| One ID | `clients/?id={id}`, and so on |
| Codes | `constants/{list}/`, such as [constants/filing/filingtypes/](https://lda.gov/api/v1/constants/filing/filingtypes/) |

- **25 records a page,** whatever `page_size` asks. `count` on each page is the size of the whole listing. A page past the end answers 404.
- **Paging needs a filter** on filings and contributions, or the API answers 400. `filing_year` is enough.
- **The order is not stable on wide listings.** Filings can be sorted by `dt_posted` alone, and those of one instant come in another order at each request, so pages repeat some and lose others. Within one filing year and one month of posting it has held still. Nothing promises that, so the scraper counts distinct records against `count`.
- **Dates in a filter are Eastern days,** both included. A day alone as `_before` stops at its midnight; with `T23:59:59.999999` it takes the whole day.
- **Limits:** [15 requests a minute without a key, 120 with one](https://lda.gov/api/redoc/v1/), and a 429 with `Retry-After` beyond. [`robots.txt`](https://lda.gov/robots.txt) says the same, 4 seconds a request, for `/api/v1/`. The scraper waits 4.25 seconds, or 0.55 with a key. [Neither limit counts](https://lda.gov/api/redoc/v1/#section/Request-Throttling) the codes or the filings' documents.
- **`lda.senate.gov` is gone.** The API moved to `lda.gov`; the old address was to close on [2026-07-31](https://lda.gov/api/redoc/v1/) and has no host any more.
- **`www.senate.gov`** refuses this network with a 403 and answers through the [US proxy](../../../infra/README.md). No data is taken from it.

### Policy

[LDA.gov API terms of service](https://lda.gov/api/tos/): cite the date of access and carry the Senate's disclaimer. Both are in the [knowledge base](../../knowledge-base/senate/lobbying_disclosures/README.md#terms).

### Keys and accounts

None needed. One optional key:

| What | Where | Cost | Asks for | Unlocks |
|---|---|---|---|---|
| LDA.gov API key, `LDA_API_KEY` in `.env` | [Register](https://lda.gov/api/register/) | Free | Email, name, user name, password, reCAPTCHA, agreement to the terms; organisation optional | 120 requests a minute in place of 15: a whole landing in under a day |

### Not collected

- **The filings' documents,** at `https://lda.gov/filings/public/filing/{filing_uuid}/print/` and `.../public/contribution/{filing_uuid}/print/`. `documents` is there for them and empty. That is our choice: the API's limits [do not count them](https://lda.gov/api/redoc/v1/#section/Request-Throttling). But they are 2.68 million files, and take four months at the 4 seconds a request that we keep for the whole host. 84 old PDFs were 100 KB each on average; the size of the HTML is not measured. What is lost:
  - HTML documents repeat the record, and add the [lines of the LD-2 that the API leaves out](../../knowledge-base/senate/lobbying_disclosures/law_and_forms.md#what-the-api-leaves-out): lobbyists, issues and entities removed.
  - PDFs are page images of old filings. At least about 30,500 activity reports have no amount in their record, and some of those for 2003 to 2007 have one on the page: [what a sample shows](../../knowledge-base/senate/lobbying_disclosures/amounts.md#amounts-that-are-only-in-the-document). They alone, about 3 GB, would take a day and a half, and need reading by OCR. They are the ones to fetch first.
- **The House Clerk's copy** comes as ZIPs of XML and is [a dataset of its own](../house/LD_lobbying_disclosures.md): quicker to get and with the lines above, but nearly empty before the fourth quarter of 2012. [How the two match](../../knowledge-base/senate/lobbying_disclosures/identifiers_and_matching.md#matching-the-houses-copy).
- **The Senate's former bulk files:** its [download page](https://www.senate.gov/legislative/Public_Disclosure/database_download.htm) still lists quarterly ZIPs of XML from 1999 to the first quarter of 2022, all on a host that is gone.

## Format

JSON, UTF-8. A page is `count`, `next`, `previous` and `results`, a list of records. Every key is on every record; one without a value is null.

- **Objects inside records:** the registrant, the client and, on an LD-203, the lobbyist are written out in full in each filing, **as they stand today** and not as filed: [what that means](../../knowledge-base/senate/lobbying_disclosures/identifiers_and_matching.md#the-registrant-and-client-are-todays).
- **Amounts are text:** `"20000.00"`. `dt_posted` has its offset: `2016-04-20T12:05:59.117000-04:00`.
- **Codes come with their names:** `filing_type` and `filing_type_display`. Countries of filings are names alone.
- **Lists are empty, not null,** where there is nothing.
- **`client_id` is a number or the text `"New"`,** on [clients without a number yet](../../knowledge-base/senate/lobbying_disclosures/identifiers_and_matching.md#two-numbers-for-a-client). So its column is text.

## Raw tables

A key of a record is a column of its name; an object or a list is a `json` column, its text as sent. [Every column](../../knowledge-base/senate/lobbying_disclosures/lobbying_disclosures_data_dictionary.md). An unknown key, or one that is missing, stops the scrape.

| Table | Unit of landing | Holds |
|---|---|---|
| `filings`, `contributions` | `filing_uuid` | Versions of a filing |
| `registrants`, `clients`, `lobbyists` | `id` | Versions of an entry |
| `constants` | `list` | The eight code lists |
| `listings` | `listing` | What was asked, what the API counted and what was read. A row of kind `total` closes a part: one where `count` equals `records` is complete. `constants`, which lands whole or not at all, has none |
| `unlisted` | `endpoint`, `id` | Records that the API no longer lists |
| `documents` | `document_id` | None yet |

```sql
-- what one organisation filed for 2016, its current versions
select filing_type_display, dt_posted, expenses, client ->> 'name' as client, filing_document_url
from duckdata.raw.senate.lobbying_disclosures.filings
where filing_year = 2016
    and (registrant ->> 'id')::bigint = 401049961
qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
order by dt_posted;
```

Whether a year is complete in the lake:

```sql
select part, count as api_count, records as held, dd_as_at_date
from duckdata.raw.senate.lobbying_disclosures.listings
where kind = 'total'
qualify dd_sourced_at = max(dd_sourced_at) over (partition by part)
order by part;
```

### Landing

- **A record lands where it is new or changed.** The tables only grow: the last landed of an id is current, and the ones before are its history. A registrant or client inside a filing counts by its id, so a firm that moves does not land all its filings again.
- **In batches** of some 500 responses, each a transaction with the `listings` it completes. A run that stops keeps what it landed, and `--resume` reads the rest under the same `dd_sourced_at`.
- **A listing is read to its count.** One by date ends on the day before the run began, so it is closed. It is read again, up to three times, if its count moves, and by halves of its days if the distinct records do not add up.
- **The order:** codes, registrants, clients, lobbyists, filings from the newest year back, contributions likewise, then `*_named`: IDs that filings name and the lists lacked.
- **One snapshot, read over days.** All reports are those posted up to the eve of the run. IDs are as of the hour they were read, and so is a registrant inside a filing: `dd_as_at_date` has it.
- **`--if-changed`** takes the filings posted and registrants updated since the last day covered, and new IDs, about 100 requests and what is new. New lobbyists have the highest IDs. New clients do not: theirs count up from 44,400 and are below [the old ones', which begin at 100,000](../../knowledge-base/senate/lobbying_disclosures/identifiers_and_matching.md#two-numbers-for-a-client), so their list is read from the last new one held up to there. It does not see an old filing, client or lobbyist edited in place; only `--from-scratch` does. The totals at the end show a removal.

### Lineage columns

| Column | Filings, contributions | Registrants | The others |
|---|---|---|---|
| `dd_effective_date` | The Eastern day of `dt_posted` | The Eastern day of `dt_updated` | The UTC date of `dd_as_at_date` ([rule](../../dev/ARCHITECTURE.md#effective-date)) |
| `dd_as_at_date` | The `Date` of the response the record came in | The same | The same |
| `dd_sourced_at` | The run's start, whole UTC seconds, kept by `--resume` | The same | The same |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Continuous: a filing is there when it is sent |
| Publication lag | LD-2 is [due 20 days after the quarter](https://www.senate.gov/legislative/Public_Disclosure/filing_deadlines.htm), LD-203 30 days after the half-year, or the next business day. 88% of the reports for 2016 were in by the day due |
| Revised by | Amendments, which are filings of their own (`1A`, `RA`) beside the first: [which to count](../../knowledge-base/senate/lobbying_disclosures/amounts.md#amendments-stand-beside) |
| Late filings | For years: 12 for 2016 came in 2022 and six in 2026 |
| Edited in place | Registrants, with a new `dt_updated`. Clients too, without a date. The Senate has also corrected old filings in bulk: [the API's change log](https://lda.gov/api/redoc/v1/) names two cases of 2022 |
| Removed | Unverified whether filings are. A whole reading lands what is gone in `unlisted` |
| Change detection | `--if-changed`: [Landing](#landing) |
| Vintages | None at the source. The lake keeps every version landed |
| `dd_effective_date` | The Eastern day a filing was posted ([Lineage columns](#lineage-columns)) |
