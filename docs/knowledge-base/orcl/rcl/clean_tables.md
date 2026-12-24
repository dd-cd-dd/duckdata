# Register of Consultant Lobbyists: how the clean tables are derived

Why `duckdata.data.orcl.rcl` is thirteen tables, the rules that turn raw into them, how to query them safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](rcl_clean_data_dictionary.md); what a return means is in [what_a_return_says.md](what_a_return_says.md). The DDL and comments are [V32](../../../../incubator/V32__data_orcl_rcl.sql), the build is [`dd_clean/orcl/rcl`](../../../../packages/dd_clean/src/dd_clean/orcl/rcl/), the raw tables are in the [sourcing file](../../../sourcing/orcl/RCL_register_of_consultant_lobbyists.md#raw-tables). Counts are of the crawl of 2026-12-21. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

## One table per publication

The Registrar tells of the same quarter in three places: the firm's profile, the client's page and a bulk file. They differ, so each has a table of its own and none blends two.

| Table | Question | Published in | Rows |
|---|---|---|---:|
| `registrants` | Which firm is this? | Profiles; bulk files for lost firms | 352 |
| `officers` | Who runs it now? | Profiles | 7,344 |
| `returns` | Who filed, with clients or nil? | Profiles | 6,599 |
| **`return_clients`** | **Who lobbied for whom? Start here** | Profiles | 31,275 |
| `clients` | Which client record is this? | Client pages and the search | 6,237 |
| `client_page_registrants` | Which firms does a client's page name? | Client pages | 29,865 |
| `quarterly_file_clients` | What did the files say, lost firms included? | Quarterly files, 2023 Q1 on | 9,958 |
| `register_editions` | Who was on the register, under which name? | Yearly and current files | 963 |
| `bulk_files` | Which files exist, and how full are they? | The index of files | 56 |
| `accounts_years` | How many registrants, notices, penalties, pounds? | Statements of accounts | 12 |
| `civil_penalties` | Which firms were fined? | Statements of accounts | 16 |
| `accounts_documents` | Where is the statement? | GOV.UK | 18 |
| `accounts_pages` | What does it say? | Statements of accounts | 418 |

`return_clients`, `client_page_registrants` and `quarterly_file_clients` are three views of the same declarations. Never add two of them whole.

## Querying the tables

### Join on ids

`registrant_id` joins every table that names a firm. A return and its clients join on `registrant_id`, `quarter_start` **and** `return_no`: seven firms show a quarter twice, and without `return_no` their rows multiply. Which firms with a nil in 2026 Q3 named clients the quarter before? 14, led by Grasshopper Communications Limited with 16 clients.

```sql
select r.registrant_name, p.clients_named as clients_in_q2
from duckdata.data.orcl.rcl.returns as r
inner join duckdata.data.orcl.rcl.returns as p
    on r.registrant_id = p.registrant_id and p.quarter_start = r.quarter_start - interval 3 month
where r.quarter_start = '2026-07-01' and r.outcome = 'nil' and p.outcome = 'clients'
order by clients_in_q2 desc, r.registrant_name;
```

### Every declaration the lake holds

The returns on profiles, plus the rows of the files for which no profile has a return: 31,423 rows, 148 of them from the files.

```sql
with declared as (
    select quarter_start, registrant_id, registrant_name, client_name, 'return' as source
    from duckdata.data.orcl.rcl.return_clients
    union all
    select quarter_start, registrant_id, name_in_file, client_name, 'file' as source
    from duckdata.data.orcl.rcl.quarterly_file_clients
    where return_shows in ('no_return', 'no_profile')
)
select quarter_start,
    count(*) as client_rows,
    count(distinct registrant_id) as firms,
    count(distinct registrant_id) filter (where source = 'return') as firms_on_profiles
from declared
group by quarter_start
order by quarter_start;
```

| Quarter | Rows | Firms | Firms on profiles |
|---|---:|---:|---:|
| 2022 Q4 | 903 | 118 | 118 |
| 2023 Q1 | 950 | 148 | 128 |
| 2023 Q2 | 10 | 4 | 0 |
| 2023 Q3 | 996 | 143 | 141 |
| 2023 Q4 | 1,058 | 153 | 136 |

**Not for trends.** The files start in 2023, so lost firms appear from then on and not before: the step from 118 to 148 is a change of source. For anything over time use `return_clients` alone, and remember that it [loses leavers](coverage_and_comparability.md#profiles-are-survivors).

The sum leaves out the file rows that disagree with a return: 11 whose return says nil, and 38 `other_clients` rows that are no respelling.

### What changed since a file was made

Clients a file names for a firm whose return, as it stands now, does not name them. 118 rows; most are respellings, so read before counting.

```sql
select quarter_start, name_in_file, client_name, return_shows
from duckdata.data.orcl.rcl.quarterly_file_clients
where return_shows in ('other_clients', 'nil')
order by quarter_start, name_in_file, client_name;
```

### Clients gained and lost

Compare two quarters by name, never across 2023 Q2. From 2026 Q2 to Q3: 744 pairs of firm and client kept, 613 gained, 429 lost. A client renamed on one return counts as one lost and one gained.

```sql
with pairs as (
    select registrant_id, client_name,
        bool_or(quarter_start = '2026-04-01') as before,
        bool_or(quarter_start = '2026-07-01') as after
    from duckdata.data.orcl.rcl.return_clients
    where quarter_start in ('2026-04-01', '2026-07-01')
    group by all
)
select count(*) filter (where before and after) as kept,
    count(*) filter (where after and not before) as gained,
    count(*) filter (where before and not after) as lost
from pairs;
```

### A firm's former names

```sql
select distinct r.registrant_name as name_now, e.registrant_name as name_then, e.edition, e.registrant_match
from duckdata.data.orcl.rcl.register_editions as e
inner join duckdata.data.orcl.rcl.registrants as r on e.registrant_id = r.registrant_id
where e.registrant_match in ('record', 'registration_date', 'settled')
order by name_now, e.edition;
```

31 rows. Not all are renames: the records of Instinctif, The Good Faith Partnership LLP and Hill & Knowlton Limited now stand under the name of [another company](names_and_identifiers.md#names-are-overwritten).

### Traps

| Query | Goes wrong because | Instead |
|---|---|---|
| `ceased_on is null` for today's register | `no_profile` entries have no date either: 292, not 256 | `status = 'current'` |
| `count(*)` as volume of lobbying | A row is a client of a quarter, whatever was done | Count firms or clients |
| Counting rows of `register_editions` | A firm is in every file it was listed in | Filter one `edition` |
| Counting firms in a quarterly file | Four files are fragments | `where not partial_file` |
| Clients per year up to 2018 | Policy Connect began to list hundreds in 2017 Q3 | [Leave it out](coverage_and_comparability.md#one-firm-policy-connect) or count firms |
| Splitting `funded_by` on commas | No fixed separator; some texts are sentences | Search it with `ilike` |
| Summing notices, investigations and penalties | One case can be in all | Read one column |

## Which raw row lands where

| Raw table | Clean table | Rule |
|---|---|---|
| `public_profile` | `registrants` | Every row |
| `yearly_report`, `currentregister` | `register_editions` | Every row; a record without a profile also makes a `registrants` row |
| `quarter` | `quarterly_file_clients` | Lines of one file, firm and folded client name merged: 9,976 to 9,958. A firm no entry has been named as also makes a `registrants` row |
| `public_profile_officers` | `officers` | Every row |
| `public_profile_returns` | `returns` | Every row |
| `public_profile_clients` | `return_clients` | Lines of one list and folded client name merged: 31,314 to 31,275 |
| `search_clients`, `client_profile`, `client_profile_withheld` | `clients` | Every listed record, with its page where it opens |
| `client_profile_lobbyists`, `client_profile_quarters` | `client_page_registrants` | Equal lines merged: 29,904 to 29,865 |
| `annual_returns_downloads` | `bulk_files` | Every row |
| `accounts_content` | `accounts_documents` | One row per attachment |
| `accounts_media` | `accounts_pages` | Every page with text of one PDF a statement |
| `search_lobbyists`, `accounts_search` | none | Repeat what other tables hold; the build checks that they do |
| `search` | none | Its counters [count more than the pages list](coverage_and_comparability.md#the-search-counts-more-than-it-lists) |

Merged rows keep the number of lines in `times_listed`.

## Finding the entry

A profile shows today's name only and a file the name of its day, without an id. The build finds the entry in four steps.

1. **Records.** `created_date` in a register file marks one record: it is the same in every file and survives a rename. A record's last name is that of the latest file.
2. **A record's profile.** The profile named in `SETTLED_NAMES`, if a person has settled the record's last name; else the profile of exactly that name, unless it registered a month or more after the last file that has the record (then the firm is back under a new entry, and the old one stays `files:`); else, for a ceased profile without a record, the record made on the day the profile registered, if each is the only one left that day. The last is `registration_date`, and Swan FS Limited (once Swan Global Services Limited) is its only case.
3. **An entry's names.** Its present name, and every name its record has had.
4. **A quarterly file's firm.** The entry that has had the name, ignoring case and spacing, less:
   - an entry the same file also lists under another name, if this name is its present one: WPP Brands beside Hill & Knowlton were two firms then
   - a profile registered after the quarter, with no return for it: Kreab, registered in 2026, named in files of 2023

   If several are left, a profile goes first, then one with a return for that quarter.

A name no profile has had makes an entry of its own, `files:<name>`, with `status = 'no_profile'`. `registrant_match` says how each was found:

| `registrant_match` | Means | Quarterly rows |
|---|---|---:|
| `name` | It is the entry's name now | 9,545 |
| `record` | It is another name on the entry's record | 267 |
| `registration_date` | Its record was tied by its date | 2 |
| `settled` | A person tied it | 5 |
| `none` | No profile | 139 |
| `short_name` | `civil_penalties` only: equal once a closing Limited, Ltd, LLP or plc is dropped | |

**Limits no check can see.** A firm that filed only nil returns, was renamed and then ceased shows twice: as a ceased profile and as a `files:` entry. So can a firm whose profile is removed after a rename that no register file joins. And a record can [pass to another company](names_and_identifiers.md#names-are-overwritten).

## Client names

- **One spelling per name.** Spellings that differ only in case and spacing become one `client_name`: the client record's, else the one on most lines, else the first in byte order. `client_name_as_listed` keeps the source's.
- **Nothing else is folded:** no punctuation, no Ltd for Limited, no matching of words.
- **`client_id`** is the record listed under exactly this text, else the only record of the folded name, else null.

## `return_shows`

Sets a row of a file or client page against the firm's own returns for that quarter.

| Value | Means | Files | Client pages |
|---|---|---:|---:|
| `this_client` | A return names this client | 9,692 | 29,801 |
| `other_clients` | A return names clients, none under this name. Often the same one respelt: 69 of 107, and 22 of 22, judged by eye | 107 | 22 |
| `nil` | The return says nil | 11 | 42 |
| `blank` | The return shows neither | 0 | 0 |
| `no_return` | The profile has no return for the quarter | 9 | 0 |
| `no_profile` | The firm has no profile | 139 | |

`other_clients` is no denial. The build matches no words, so a respelling stays in it.

## `partial_file`

True where a quarterly file names fewer than half as many firms as name clients on profiles for that quarter, or for the quarter before it that has the most, if more. 2023 Q2 is on no profile, so it is held against an earlier quarter; were the rule to stop at the quarter itself, one return misdated to it would make its file of 4 firms pass for whole. A rule, not a list, so a new fragment is marked on arrival.

## Other rules

- **Text** stays as typed. Empty text is null. Words of the page that are no value are dropped: `http://none`, a lone `.` in `notes`.
- **`outcome`** is `nil` where the page has the nil sentence, `blank` for `No records to display`, else `clients`.
- **`registrant_type`** is read from the heading of the officer list: Directors is Company, Partners Partnership, Executives Other, no heading Individual.
- **Lineage** is raw's. `dd_effective_date` of a quarter's rows is the day after it. The accounts tables carry the day GOV.UK published the statement. Merged lines carry the latest as-at and sourced-at.

## How it is written

All thirteen tables are built from one lake snapshot, checked, then replaced whole in one transaction. A failed check holds back what it could have spoiled:

- **The register's ten tables change together.** They share `registrant_id` and count each other's rows, so naming one builds all ten, and if one fails all ten stay as they were. Only `civil_penalties` fails alone: nothing hangs off it.
- **`accounts_years`, `accounts_documents` and `accounts_pages` depend on nothing else.** Each is written whatever fails beside it: a new statement not yet read holds back `accounts_years` and no other.

Scrape, then build; the build takes about 10 s:

```sh
just scrape --from-scratch orcl rcl
just build orcl rcl                 # all thirteen
just build orcl rcl.accounts_years  # after reading a new statement
```

It prints the rows of each table written, logs each failed check and exits 1 with a line such as `1 of 13 tables failed: rcl.accounts_years` or `3 of 13 tables failed: ...; 7 held back, as the register's tables change together: ...`. A second build of the same crawl writes the same rows.

A build reads each raw table's current crawl, the one of its last `dd_sourced_at` ([landings](../../../dev/ARCHITECTURE.md#landings)). An entry the Registrar removes, or a file the index stops linking, so leaves these tables too, and its rows stay in raw. A crawl that finds nothing for a table adds no rows to it: the table's previous crawl stays its current one.

## What a person does when a check refuses

The message names the rows. These checks need a decision, and are logged as `UndecidedError`, first. A `CheckError` beside one probably follows from it, so it is only named; on its own it is a fault to find in the build or in an assumption about raw.

| The check says | What to do |
|---|---|
| A lost firm's whole client list is on the return of a profile that file lacks | Probably a rename. Compare, then [settle the name](#settling-a-name) |
| A profile prints a lost firm's name among its trading names or notes, and no file has the two side by side | Compare the client lists, then [settle the name](#settling-a-name) |
| A record was tied to a profile by its date alone, and no quarterly file has a client in common with its returns, or there is no file or return to compare | Look the two up at Companies House, then [settle the name](#settling-a-name) |
| One file has an entry under two names | They are two firms: settle one of the names |
| Two profiles have had the name and both filed for the quarter | Settle the name |
| Two profiles have the same name now | Client pages and files give a name only: write a rule for which one a quarter means |
| A client page names a firm without a profile; the current register or the search differs from the profiles | The register changed while the crawl ran: crawl again |
| A new kind of registrant, a list that is neither clients, nil nor blank, a nil sentence in other words, or a new kind of attachment | Read the page, then give it a word in the build and in the column's comment |
| A profile lacks its type, date, address or code answer | Read the page, then the parser |
| A link of the index cannot be read | Teach the build the wording |
| The current crawl holds a file that its index links under another name | Find out which link, then teach the build the name |
| A statement has no PDF, or its figures have not been read | [Read it](#a-new-statement-of-accounts) |
| A figure, firm, day or amount is not in its quote, or the quote not on its page | Read the page again: one of them is mistyped |

### Settling a name

Add the name, exactly as the files have it, to `SETTLED_NAMES` in [`_shared.py`](../../../../packages/dd_clean/src/dd_clean/orcl/rcl/_shared.py): with the profile's id if they are one firm, with `None` if they are two. Say why beside it. One is settled today:

| Name | Entry | Evidence |
|---|---|---|
| Taso Advisory Ltd | Milltown Partners GBR Limited, `0014J000008kw6XQAQ` | The profile's trading-name text is that name; its 2023 Q3 return names the five clients that quarter's file gives Taso, Adobe spelt otherwise; the file lacks Milltown |

A trading name alone is no proof. Cavendish Advocacy Limited is printed by Cavendish Consulting Limited, and Tulchan Communications LLP by Teneo Strategy Limited, but a file lists each beside the other: they stay entries of their own.

### A new statement of accounts

The Registrar publishes a statement each year, as a rule in July or August. Until it is read, the build refuses `accounts_years`. In [`_accounts_figures.py`](../../../../packages/dd_clean/src/dd_clean/orcl/rcl/_accounts_figures.py):

1. Add each figure the statement gives, with the asset id of its PDF, the page of the PDF and the words it stands in.
2. Compare the statement's column for the year before with what is held. If it differs, add `fee_income_restated_gbp` or `operating_cost_restated_gbp` to **that** year; do not change the first figure.
3. Add each penalty that names a firm, with its page and sentence.
4. A dash, "nil", "£0" or a sentence that there were none is 0. What the statement does not give is left out, and is null.
5. Add the new rows to [statements_of_accounts.md](statements_of_accounts.md).

The build then finds every figure twice. Its quote must print the value: with commas, from 100 up perhaps with a footnote mark fused to its end, or up to ten in words. And its page must hold the quote or, for a value of 100 or more, the number. A penalty's sentence must be on its page and hold the firm, the day and the amount. It cannot tell two figures of one quote swapped: check those by eye.

## Decisions

Three designs were built on the same raw tables and compared: **one table per publication** (chosen), **one blended table** of declarations, and **one table of engagements** with a status on each.

| Question | Decision | Why |
|---|---|---|
| Blend profiles and files into one table of declarations? | No | Unfiltered, the count of firms steps from 118 to 148 at 2023 Q1 where the profiles go to 128. A firm renamed and then ceased would be counted twice in the main table, unseen |
| One table of engagements with a status? | No | Every count needs a filter to be right. It rested on matching words and splitting funders, and gave 22 rows the id of another client record |
| Lost firms | A row in `registrants` with an id of ours and `status = 'no_profile'` | With a null id, a join or a count would lose them |
| How sure is the match of a firm? | `registrant_match` on each row | A match by date or by hand must not look like one by name |
| Merge client names that look alike? | No: case and spacing only | Anything more is a judgement that the reader could not undo |
| Say that a return contradicts a file? | No: `return_shows` says what the return shows | Most differences are respellings |
| Two returns for one quarter | Kept apart by `return_no` | They are different lists; merged, 2020-21 clients would stand in 2015 |
| Accounts figures: a row per figure, or a column? | A column each, one row a year | A sum over rows of pounds and counts means nothing. The page and quote of each figure are in [statements_of_accounts.md](statements_of_accounts.md) |
| Restated figures | Beside the first ones | Both were published |
| Fragments among the files | Marked by a rule | A list of four files would go stale |

## Deliberately left out

- **A table of funders.** The text has no fixed separator, and some of it is sentences: search `funded_by`.
- **A key for similar client names.** Useful as a lead, wrong as a key: the name to search with `ilike`.
- **The PDFs.** Raw `accounts_media` has the bytes, `accounts_documents.url` opens the file.
- **Counts that a query gives,** such as clients per firm.
- **The search's counters,** which do not match what it lists.
- **The workbooks of 2015 to 2022,** which answer 403.

## Reference figures

Of the crawl of 2026-12-21. A later crawl moves them; no check holds them.

| Figure | Value |
|---|---|
| Rows of each table | [above](#one-table-per-publication) |
| `registrants.status` | `current` 256, `ceased` 60, `no_profile` 36 |
| `returns.outcome` | `clients` 4,604, `nil` 1,983, `blank` 12 |
| `returns`: firms; quarters; `return_no = 2` | 304; 46, 2015 Q1 to 2026 Q3 without 2023 Q2; 7 |
| `return_clients`: firms; `client_name`; null `client_id`; `funded_by` not null | 266; 6,776; 1,353; 792 |
| `register_editions` by file | 213, 243, 251, 256 |
| `register_editions.registrant_match` | `name` 907, `record` 30, `registration_date` 1, `none` 25 |
| `civil_penalties.registrant_match` | `name` 5, `short_name` 3, `none` 8 |
| Returns and file-only rows together | 31,423 |
