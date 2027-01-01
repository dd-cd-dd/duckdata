# Scrape and build runbook

How to bring datasets up to date with their sources, check the result and publish it. The words *unit*, *landing*,
*crawl* and *current*, and the two modes, are defined in [ARCHITECTURE.md](ARCHITECTURE.md#landings).

| Command | What it does |
|---|---|
| `just scrape --if-changed SOURCE [DATASET [SUBSET...]]` | Asks the source, and lands in `lake.raw` what the lake does not hold already. Needs the dataset's raw files here |
| `just scrape --from-scratch SOURCE [DATASET [SUBSET...]]` | Lands everything asked for. Needs no lake file here |
| `just build SOURCE [DATASET or TABLE...]` | Builds `lake.data` from the current landings. `--year YYYY` limits it for OEWS, QCEW and HMDA |
| `just pull raw\|clean SOURCE [DATASET]` | Downloads the lake files this machine lacks |
| `just publish-lake` | Puts the lake online ([below](#publish)) |

`just scrape --help` lists the datasets, their modes and how a subset is spelled. With no DATASET a command takes all of
the source's, QCEW included.

A whole update of one dataset, and the same with every transaction staged on Cloudflare before it commits, so that any
machine can publish what is committed even if this one dies:

```
just scrape --if-changed bls ces && just build bls ces && just publish-lake
just staged scrape --if-changed bls ces && just staged build bls ces && just publish-lake
```

Skip the build when every line of the scrape reads `nothing new`: it would write the same rows again, which for QCEW
takes hours.

The workflow [`update_bls`](../../packages/duckflow/README.md) does the scrape and the publish of one BLS dataset, if
BLS has uploaded anything. It does not build: where it returned files, run `just build bls DATASET && just publish-lake`
too, although a scrape after it reads `nothing new`.

## Before

1. **`.env` holds what the dataset needs.** A scrape whose dataset lacks its key exits 2 before any request.

   | Key | Needed by |
   |---|---|
   | `PGSERVICEFILE`, `PGSERVICE` | Everything: the catalog on Neon |
   | `FRED_API_KEY` | `fred` |
   | `FANNIE_MAE_CLIENT_ID`, `FANNIE_MAE_CLIENT_SECRET` | `fanniemae` |
   | `US_PROXY` | Outside the US only: `fanniemae` ([sourcing](../sourcing/fanniemae/README.md)) and what is scraped of most Senate hosts. Its first name, `FANNIE_MAE_PROXY`, is still read |
   | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | `just staged`, `just publish-lake` |
   | `LDA_API_KEY` | Optional: `senate lobbying_disclosures` at 120 requests a minute in place of 15 ([register](https://lda.gov/api/register/)) |
   | `DD_SCRAPE_CONTACT` | Optional: the contact in the User-Agent sent to BLS and FFIEC, whose edge 403s a generic agent. The code has a default |

2. **`just migrate`, alone**, on the machine whose `duckdata/incubator.duckdb` records the lake's migrations: it locks
   that file. With nothing pending it takes 2 s. On any other machine it stops without changing the lake; pull, scrape
   and build do not need it there.
3. **The files are here.** `--if-changed` reads the dataset's raw files, and a build reads its raw and clean ones; each
   names the `just pull` to run when some are missing. On a machine with no lake files, `just scrape --from-scratch X`
   works as it is; a build, or a query through `duckdata.current`, then needs `just pull raw X`, and a build
   `just pull clean X` too. A table [no publish carries](ARCHITECTURE.md#publishing) cannot be pulled: copy its files from
   the machine that landed them. So publish, or stage, before leaving
   a machine: until its files are up no other can pull or build that dataset or scrape it `--if-changed`, and no
   command drops from the lake a file that is lost.
4. **A baseline, to verify against.** Note `select max(snapshot_id) from lake.snapshots()`.

**On more than one machine, write with `just staged`**, scrape and build alike. A file written without it is on that
machine alone until it publishes, and a publish needs every file: once two machines each hold some that are not up,
neither can publish, nor pull the other's. The way out is to copy the files between them, each to the same path under
`duckdata/`. After another machine lands in a dataset, pull before reading it here.

**In parallel.** Different datasets may be scraped and built side by side, in a shell each; five at once used at most
11 GB of 31 GB. One process at a time scrapes, builds or merges a given dataset. `fred catalog` and `fred series` share
one key's 120 requests a minute, so run them one after the other. A `gleif golden_copy` scrape takes 9 GB by itself
and its build 8 GB, so run each alone. `gleif` without a dataset is both of GLEIF's, for scrape and build alike.
`house financial_disclosures` and `house gift_travel` ask the same host: each keeps its own pace, and the two together
stay at about one request a second, so never run either twice at once. `house post_employment` asks it too, once a run, and
`house foreign_travel` every 8 seconds. `house foreign_travel`, `house disbursement_scans`, `house
printed_financial_disclosures`, `house members` and `senate disbursements` all ask `www.govinfo.gov`: one of them at a time. `senate
lobbying_disclosures` needs `lda.gov` to itself, as its limit is per address.

## Datasets

Times are from 2026-12-18 on 16 threads and 31 GB unless marked.

| Dataset | Modes | Scrape | Build |
|---|---|---|---|
| `bls oews` | both | 2 min for 26 files, nothing new | 11 min for every year |
| `bls ces` | both | With the build, 1.6 min for 6 new files | Seconds |
| `bls sae` | both | With the build, 4.3 min for 8 new files | 20 s |
| `bls qcew` | both | 5.5 min for 78 files, nothing new; 11 GB of zips from scratch | 4 h 49 min for all 1,092 periods, so name the years that landed: `just build bls qcew --year 2026`. Then [merge](#merge-after-qcew-and-hmda) |
| `ffiec hmda` | both | 5 min. The `dynamic` files are uploaded weekly, about 2 GB, and no clean table reads them: the subset `snapshot` leaves them out | 50 min for 8 tables of 8 years, only when a `snapshot` file landed. Then merge `filers` |
| `fanniemae sflp` | both | 64.5 min with nothing new, at one request per 36 s; 65 GB of zips for a release. `just scrape --if-changed fanniemae sflp 2000Q1` tells quickly whether there is one, as a release uploads every quarter again | None: raw only |
| `fred series` | both | From scratch 3 h 30 min, about 24,600 requests. If changed, about 209 requests for the listings (computed, 2026-12-24), then about 5 for each changed series. A series outside the included list is scraped only when named | Under a minute. Reads the catalog too: scrape it once first, and again after adding a series or when a check names it |
| `fred catalog` | from scratch | 1 h 43 min, about 12,000 requests | With `fred series` |
| `gleif golden_copy` | both | 8 min, 2 of them the download, 1.3 GB of zips (2026-12-30). Once a month: every landing is a full copy. A subset is one publish, by its UTC cut-off, and a run takes one: `just scrape --from-scratch gleif golden_copy 20261201-0000`. A backfill leaves out the publishes of 2023-07-31 to 2023-08-10, whose relationships are short at the source: take `20230730-1600` or `20230811-0000` instead ([coverage](../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#coverage-and-limitations)) | 101 s for all nine tables, which are built together (2026-12-31) |
| `gleif code_lists` | both | Under 90 s, 58 requests; one list, such as `roles`, a few seconds (2026-12-31). A subset is lists by name: `just scrape --if-changed gleif code_lists roles issuers`. GLEIF keeps no old version, so a version not scraped while current is missed | 1 s for all eight tables (2026-12-31) |
| `house disbursement_scans` | both | List and records 73 min, PDFs about 20 h for 61 GB, one request per 3 s, then the page texts, up to four days where GPO builds no zip (2027-01-01). Go on after a stop with `--from-scratch ... --resume` | 3 s with nothing new; 3 to 4 h for all pages (computed) |
| `house disbursements` | both | From scratch 8 min, 320 requests, about 1 GB of memory; with nothing new 3 min, about 160 requests (2026-12-31). The House publishes within 60 days of a quarter's end | 33 min with all 73 books to read, 7 min with none (2027-01-01) |
| `house financial_disclosures` | both | If changed, some minutes: 25 requests for the lists, then the new PDFs at 40 a minute. From scratch about 18 h for 43,314 PDFs, 6 GB (estimated), in one process only; `--resume` goes on. To find PDFs the Clerk has replaced, ask a folder's year again: `just scrape --from-scratch house financial_disclosures financial-pdfs/2020` | 3 s with nothing new. Only new PDFs are read: 6 min 19 s for 5,378 (2027-01-01), so about 50 min for all (computed) |
| `house foreign_travel` | both | 6 to 9 h from scratch (estimate), for about 1,900 files at one request per 8 s to the Clerk's host, which other House datasets share, and 267 scans of 8.5 GB from GPO. A replay of the whole cache: 1 min (2027-01-01) | 23 min with all 1,223 PDFs to read, 1 min without the scans (2027-01-01) |
| `house gift_travel` | both | First crawl about 7 h: 10,004 PDFs, 43 GB, a request every 2.5 s; 6 min replayed from a cache. If changed, 21 requests and the new PDFs. From scratch asks of every PDF held, as long as the first. A subset is filing years or `DocID`s: `just scrape --if-changed house gift_travel 2020`. The Clerk removes a filing after six years, so one not scraped by then is missed | Reads the new PDFs first: 87 min for all, 2 GB of memory, on a busy machine (2027-01-01). 4 s with none new |
| `house lobbying_disclosures` | both | 61 min from scratch on a busy machine, 154 requests, 2.7 GB of ZIPs (2026-12-31); with nothing new about 3 min, a request a second (estimated from 10 ZIPs in 18 s, 2027-01-01). A subset is `LD`, `LC`, years or ZIPs: `just scrape --if-changed house lobbying_disclosures LD 2026` | 80 s and 4.4 GB for all 12 tables, which are built together; 3 min 38 s on a busy machine (2027-01-01) |
| `house members` | both | Four to five hours from scratch, about 13,300 requests, one a second, three quarters of them hearings of 1961 to 1981, which hardly change (2026-12-31). If changed, some minutes. `--resume` goes on from the last 500 records. A subset is `lists`, `directory`, `roll_calls`, `documents` or `records`. Scrape before and after a Congress begins: the Clerk's file holds the sitting House only | 30 s, the first time three minutes for the PDFs (2027-01-01). Reads `senate members` too: scrape both first |
| `house post_employment` | both | Seconds, 1 request (2027-01-01) | 2 s |
| `house printed_financial_disclosures` | both | List and records 8 min, PDFs about 2 h for 8 files (2027-01-01) | 3 s with nothing new; 33 min for all pages on a busy machine (2027-01-01) |
| `orcl rcl` | from scratch | 24 min, 13,577 requests at no more than 10 starts a second (2026-12-21); the scraper sets no such cap | 10 s (2026-12-23) |
| `senate disbursements` | both | If changed, about 30 min and 600 requests with nothing new (estimated). From scratch about 1 h for the lists and records, 9 h for 25.6 GB of PDFs, and the page texts as GPO builds its zips: 8 min to over 100 min each (2027-01-01). Needs `US_PROXY` outside the US for one page. Go on after a stop with `--from-scratch ... --resume`. A subset is package ids: `just scrape --if-changed senate disbursements GPO-CDOC-119sdoc8` | 3 s with nothing new; 16 min to read the lines of all 31 reports; about 1 h 35 min for everything (computed, 2027-01-01) |
| `senate financial_disclosures` | both | From scratch some 6 h: the list 310 requests and 11 min, 5,745 pages two seconds apart, over 7,400 page images and attachments. If changed, the list, then what is new. Needs `US_PROXY` outside the US. Reports are taken off eFD: scrape before the January after an election, when Senators' six years end | 16 s for all 21 tables (2027-01-01) |
| `senate gift_travel` | both | 80 min for 1,992 PDFs, 90.8 GB, two downloads at a time (2026-12-31); 9 min replayed from a cache. Seconds with nothing new. From scratch also asks for the date of every PDF held, about 35 min (computed) | 21 to 29 min for all PDFs with two processes, 4 s with none new (2027-01-01) |
| `senate lobbying_disclosures` | both | From scratch about 118,000 requests, 6 days without a key, under a day with `LDA_API_KEY` (computed); goes on with `--resume`. If changed about 100 requests and what is new. The limit is per IP address: run nothing else against lda.gov meanwhile. A subset is parts: `just scrape --if-changed senate lobbying_disclosures filings_2026` | 10 s, 1.8 GB for 103,691 filings (2027-01-01); with 15 times as many the selects alone took 38 s and 4.1 GB |
| `senate members` | both | 6 min, about 220 requests, needs `US_PROXY` outside the US (2027-01-01). Not between 05:00 and 05:20 in Washington, when the files are written. A subset is `lists` or `documents` | 15 s (2027-01-01). Reads `house members` too |
| `senate post_employment` | both | 8 min, 83 requests five seconds apart, in either mode; 2 s replayed from a cache (2027-01-01). Needs `US_PROXY` outside the US. The gateway's passing 403s are asked again | 2 s. It warns on each build of one end date that is no day |
| `ukec pef` | from scratch | 16 min, 6,764 requests (2026-12-21) | None: raw only |

A scrape prints a line per table it landed in, `ce.series   1,234 rows -> lake.raw.bls.ces.series`, or `ce.series
nothing new`; the rest is a log on stderr. A crawl from scratch always lands: compare its counts with the baseline.

**Members first.** The House and Senate builds find the Bioguide IDs of names in `house members`, so build that and `senate members` before them, as `just build` does, and again with them after an election
([why](../knowledge-base/house/members/clean_tables.md#which-datasets-have-the-id)). A name that is not in it stops nothing: the row has no ID and a warning names it.

**HMDA years are built whole.** A clean `loan_id` is the raw row's id, so a year that lands again is renumbered, and all
its tables must be built, `loans` first, before anything is published. `just build ffiec hmda` does that and exits 1 if
one fails: run it again until it exits 0.

**Growth.** Every landing adds its full size, here and online, and none is deleted. One landing of all of SFLP is 1,788
files and 28 GB, of QCEW 924 and 16 GB, of HMDA 744 and 14 GB, of the Golden Copy 47 and 0.8 GB, of the House's lobbying
filings 314 and 0.3 GB; any other dataset without documents is under 80 files and 0.4 GB. Documents land once each, but
are the largest: Senate gift travel some 4,450 files and 88 GB, House gift travel some 2,100 and 40 GB, House
financial disclosures some 330 and 6 GB (all estimated, at the [17 MB](lake-patterns.md#storage) of `V94`), House
disbursements 32 and 0.6 GB, both chambers' Members some 20 and 0.3 GB, House foreign travel 425 and 8.4 GB, Senate disbursements
some 1,550 and 31 GB (estimated). The two sets of GPO's
scans, 77 GB, are [not published](ARCHITECTURE.md#publishing). A year of the Golden Copy is then 560 files and 9 GB landed monthly, 280 GB landed daily. The published lake holds 4,467 files and 69 GB (2027-01-01), before any of the House and the
Senate, of the 20,000 files a Pages deployment takes: [count them](#publish) before a large landing goes online.

## Failures

A scrape exits 0 when everything landed or was nothing new, 1 when something failed, 130 after Ctrl-C, and 2 when it asked no source
anything (a wrong argument, a missing key or file, a lake not migrated). What landed stays, whole. After a failure it
prints the command for what is left, which is the one typed with `--if-changed` or where nothing landed, and otherwise
names the files:

```
failed; what is left:
  just scrape --from-scratch bls ces ce.data.0.AllCESSeries
```

- **A file that failed** does not stop the others, except at Fannie Mae. For a passing fault run the printed command
  after 30 s, then 60 s, then 120 s.
- **A refusal** (a 403, or a 429 that lasts) ends the whole run. Find the cause before asking that source again. The
  same goes for any 4xx from Fannie Mae, whose first failure ends its run.
- **A crawl** that dies has landed nothing, or of documents and report pages the batches it has committed, and its
  responses are kept: the printed command ends in `--resume`, which
  asks only for the rest. `--resume` always continues the dataset's newest run, so resume a dead crawl before starting
  any other scrape of that dataset.
- **`Transaction conflict`**: another process landed in the same table meanwhile. Run it again; where that process
  scraped the same files, `--if-changed` finds them landed, and the printed `--from-scratch` lands them once more.
- **A killed process** prints no command. Each line it printed has landed, and nothing else. Parquet it was writing
  may stay under `duckdata/`: no table names it, so it is never read or published.
- **A build** that fails keeps the previous rows of what it could not write: run it again. An RCL build may be asking a
  person something no rerun answers, such as a new statement of accounts to read or a firm's name to settle
  ([what to do](../knowledge-base/orcl/rcl/clean_tables.md#what-a-person-does-when-a-check-refuses)), and a GLEIF build
  what a new code means (what to do: [Golden Copy](../knowledge-base/gleif/golden_copy/clean_tables.md#what-a-person-does-when-a-check-refuses),
  [code lists](../knowledge-base/gleif/code_lists/clean_tables.md#what-a-person-does-when-a-check-refuses)). The builds
  of the House and the Senate stop at what they do not know, such as a new filing type, code or layout, and at
  a total that is off: the
  `clean_tables.md` of each dataset ([House](../knowledge-base/house/README.md), [Senate](../knowledge-base/senate/README.md)) has the same section.

FRED's 429s and 5xxs in the log are retried and are not failures. They come in bursts about :00 and :30 past the hour,
and a 502's body is several lines of HTML. To find real failures, grep `HTTP 403|ERROR|Traceback`: a bare `403` matches
timestamps.

## Merge after QCEW and HMDA

These builds write small files, a period at a time. Once the build has exited 0, merge the QCEW tables other than
`county_*` ([layout](../knowledge-base/bls/qcew/clean_tables.md#layout)) and HMDA's `filers`
([layout](../knowledge-base/ffiec/hmda/clean_tables.md#layout)), about a minute in all:

```python
from duckdata import open_lake

QCEW = [f"{g}_{p}" for g in ("national", "state", "msa", "microsa", "csa") for p in ("quarterly", "annual")]
with open_lake("write") as con:
    for schema, table in [*(("data.bls.qcew", t) for t in QCEW), ("data.ffiec.hmda", "filers")]:
        con.execute("call ducklake_rewrite_data_files('lake', ?, schema => ?, delete_threshold => 0)", [table, schema])
        while con.execute("call ducklake_merge_adjacent_files('lake', ?, schema => ?)", [table, schema]).fetchall():
            pass
```

## Publish

`just publish-lake` sends the files written since the last publish and deploys the catalog; `--verify` then compares the
two lakes, which downloads every table whose files are here. One publish at a time from a checkout.

1. **Count first**, where much has landed: `just publish-lake --dry-run` writes the catalog and the manifest, hashes the
   new files and sends nothing. It says how many files the deployment would have and how many GB are new, warns from
   18,000 files and exits 1 above 20,000, or if a file is over 25 MiB. A publish makes the same checks before it uploads.
2. **The tables left out** are in `UNPUBLISHED` of `packages/dd_flock/src/dd_flock/lakes.py`, each with its reason
   ([list](ARCHITECTURE.md#publishing)). To add or remove one, change it there, and the dataset's pages with it. When the
   count comes near 20,000, take the largest documents table that its source still serves.
3. **A large table in two steps**, so that the rest is online first and a failure costs only the large one:

   ```
   just publish-lake --verify --without=lake.raw.senate.gift_travel.documents
   just publish-lake --verify
   ```

   Nothing else may publish in between, or it sends the table too. At the 4.3 to 5.8 MB/s
   [measured](lake-patterns.md#publishing), 1 GB takes 3 to 4 minutes.
4. **After a failure**, run the same command again: what went up stays up, and the lake served is the old one until the
   deploy. A deployment not up within 5 minutes is reported as failed, and may still come up: look before the rerun.

## Verification

The builds check their own keys, labels and reconciliation with raw before they write. What follows checks a whole update
from outside. SQL runs on a `duckdata.open_lake()` connection (`uv run --env-file .env python <script>`), so a table is
`lake.<layer>.<source>.<dataset>.<table>`; `<before>` is the baseline snapshot. Set `enable_progress_bar = false`.

What landed, for a table of files (leave `filename` out where the table is one file or a crawl):

```sql
select filename, dd_as_at_date, dd_sourced_at, count(*) from lake.raw.ffiec.hmda.lar group by all order by all;
```

| Check | How |
|---|---|
| Nothing lost | `count(*)` of each table against `at (version => <before>)`: raw only grows, and clean tables differ only where something landed |
| A rebuild or merge changed nothing it should not | `select count(*), sum(hash(t)::hugeint) from lake.<table> t`, now and at `<before>`. Where only lineage moved, `select * exclude (dd_effective_date, dd_as_at_date, dd_sourced_at)` on both sides. 1 to 4 s a table |
| The latest period is the source's | Against the release calendar: `https://www.bls.gov/schedule/news_release/<release>.htm` (`empsit`, `laus` for SAE), `https://www.bls.gov/cew/release-calendar.htm`; for FRED, `fred/series` against `data.fred.series.series` for a few series. SFLP's period is `MMYYYY` text: take `max(right(monthly_reporting_period, 4) \|\| left(monthly_reporting_period, 2))` |
| The published lake is this one | `just publish-lake --verify` |

Commits since the baseline, by dataset. The catalog's own tables are attached beside the lake with
`attach '' as cat (type postgres, read_only)`. Anchor the table id: a plain `like '%:61%'` also matches 610.

```sql
select s.schema_name, count(distinct c.snapshot_id) commits
from cat.ducklake_snapshot_changes c
join cat.ducklake_table t on t.end_snapshot is null
  and regexp_matches(c.changes_made, 'inserted_into_table:' || t.table_id || '(,|$)')
join cat.ducklake_schema s on s.schema_id = t.schema_id and s.end_snapshot is null
where c.snapshot_id > <before> group by 1 order by 1;
```

Time travel takes its alias first: `from lake.<table> t at (version => n)`.

Rows that differ and should:

- `data.fred.series.observations`: `latest` turns false on a row when a newer vintage arrives. Exactly one row per
  `(series_id, date)` is `latest`.
- `data.fred.series._releases.realtime_start` is null on the 57 series ALFRED holds no vintage for.
- An observation can be dated after the run: on 2026-12-19 IORB had 2026-12-20 and 2026-12-21.
- QCEW `msa_*` has 393 rows a period from 2025 Q3: MSA industry detail ends with 2025 Q2
  ([comparability](../knowledge-base/bls/qcew/methodology_and_comparability.md)).
- CES `monthly` can change values with no new month: a Real Earnings day upload fills `real_avg_hourly_earnings` for the
  latest month ([dictionary](../knowledge-base/bls/ces/ces_clean_data_dictionary.md)).
