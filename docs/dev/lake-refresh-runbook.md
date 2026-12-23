# Lake refresh runbook

How to bring every dataset in the lake up to date with its source: `just migrate`, then `just refresh <dataset>` in
parallel lanes, the out-of-band merge of the QCEW and HMDA `filers` tables, then the checks. Publishing
(`just publish-lake`, [ARCHITECTURE.md](ARCHITECTURE.md#publishing)) is a separate step. Figures are from the refresh
of 2026-12-18 on 16 threads and 31 GB, a run where only SAE, CES, HMDA's dynamic files and FRED had anything new.

SQL here runs on a `duckdata.open_lake()` connection (`uv run --env-file .env python <script>`), so tables are
`lake.<layer>.<source>.<dataset>.<table>`. Catalog queries also need DuckLake's own metadata tables, attached
read-only beside it: `attach '' as cat (type postgres, read_only)` (libpq takes `PGSERVICE` from `.env`).

## Before

1. **No other writer.** `ps aux | grep -E 'dd-scrape|dd-clean|incubate|harlequin|dd-flock'` shows nothing. Two
   writers of one table conflict ([concurrency.md](concurrency.md)).
2. **`.env` holds what each dataset needs.** `just refresh` checks the FRED and Fannie Mae keys before it starts
   and exits 2 without them.

   | Key | Needed by |
   |---|---|
   | `PGSERVICEFILE`, `PGSERVICE` | Every dataset: the catalog on Neon |
   | `FRED_API_KEY` | `fred-catalog`, `fred-series` |
   | `FANNIE_MAE_CLIENT_ID`, `FANNIE_MAE_CLIENT_SECRET` | `fanniemae` |
   | `FANNIE_MAE_PROXY` | `fanniemae`, outside the US only ([sourcing](../sourcing/fanniemae/README.md)) |
   | `DD_SCRAPE_CONTACT` | Optional: the contact in the User-Agent sent to BLS and FFIEC, whose edge 403s a generic agent. The code has a default |

3. **`just migrate`, alone.** `incubate` holds `duckdata/incubator.duckdb` exclusively, so a refresh beside it fails.
   With nothing pending it takes 2 s and logs `applied 0 migration(s)`.
4. **Record a baseline.** Note the snapshot the run starts from, `select max(snapshot_id) from lake.snapshots()`,
   and per table `count(*)`, the latest period and `max(dd_sourced_at)`. Over all 111 tables that took 99 s. Set
   `enable_progress_bar = false` first (DuckDB's bar floods a log on big scans), and take Fannie Mae's latest period
   as `max(right(monthly_reporting_period, 4) || '-' || left(monthly_reporting_period, 2))`: the column is `MMYYYY`
   text, and a plain `max` gave `122025` for `2026-06`. The time-travel checks below compare against the baseline
   snapshot, which works as long as no snapshot is expired.

## Lanes

One shell per lane, each `just refresh ... 2>&1 | tee <lane>.log`. All five ran at once with no conflict, and with
at most 11 GB of 31 GB in use. End to end about 5 h 15 min; the FRED lane (5 h 13 min) and QCEW (4 h 54 min, then
its merge) are the critical paths.

| Lane | Command | Why it is a lane of its own |
|---|---|---|
| BLS, small | `just refresh oews ces sae` | Three short refreshes in order; the recipe stops at the first failure and says which did not run |
| QCEW | `just refresh qcew`, then [the merge](#merge-after-qcew-and-hmda) | Hours of build |
| HMDA | `just refresh hmda`, then the merge of `filers` | About an hour, gigabytes of downloads |
| FRED | `just refresh fred-catalog fred-series`, in that order | Both spend one key's 120 requests a minute, and each process paces itself to 118 ([requests.md](../sourcing/fred/requests.md)): two at once would exceed it together. `fred-series`' build reads `raw.fred.catalog` for `series`, `_catalog`, `_categories` and `_sources` |
| Fannie Mae | `just refresh fanniemae` | An hour of API pacing even with nothing new |
| Electoral Commission | `just refresh ukec-pef` | About 10 min at 4 requests at a time, all of it every run: the source sends no `Last-Modified` ([PEF](../sourcing/ukec/PEF_political_finance.md#raw-tables)) |
| RCL | `just refresh rcl` | A crawl of the UK lobbying register, 8 profiles at a time, on a host of its own, then a build of seconds |

Never two writers on one dataset: no dataset twice at once, none split across processes, no merge of a table while
its dataset's build runs. A merge of one dataset beside another dataset's build is fine (both merges ran so).

## What each dataset takes

A BLS, HMDA or Fannie Mae file whose upload the lake already holds, the latest or an older one, is `unchanged`: one
HEAD (or a ranged GET), nothing written, logged as `<file>  unchanged  <Last-Modified>  0 B  0 rows -> lake.raw...`. A
file that downloads lands beside the uploads raw holds and deletes none, so raw grows by a whole copy of it each time
(HMDA's weekly `dynamic_*`, a CES or SAE restamp, a Fannie Mae release). The build that follows a
fetch exiting 0 runs regardless, and the QCEW, HMDA and OEWS builds replace every period raw holds
([known issues](#known-issues)), so for them a refresh with nothing new costs nearly as much as one with something.

| Dataset | Wall time, 2026-12-18 | Where the time goes | Nothing new looks like |
|---|---|---|---|
| `oews` | 13 min | Fetch 2 min, then the build replaces every year 2011-2025 | 26 files `unchanged`; every year still printed `lake.data.bls.oews.<table> <year> <n> rows` |
| `ces` | 1.6 min | 6 files downloaded | Every file `unchanged`. A Real Earnings day restamp downloads files and adds rows (296 in raw) with no new month |
| `sae` | 4.3 min | 8 files downloaded, a new month | Every file `unchanged` |
| `qcew` | 4 h 54 min | Fetch 5.5 min (78 files, all `unchanged`), then the build replaces all 1,092 periods (146 quarters and 36 years, six tables each), one transaction each | 78 `unchanged`, then every period printed. `preliminary reset` and `deleted` lines appear only when rows change |
| `hmda` | 55 min | Fetch 5 min, then the build replaces 8 tables x 8 years | Every `snapshot_*` file `unchanged`. The `dynamic_*` files are republished weekly, so they download (2 GB) whatever the clean tables, built from the snapshot only ([clean_tables.md](../knowledge-base/ffiec/hmda/clean_tables.md#snapshot-and-dynamic)) |
| `fred-catalog` | 1 h 43 min | About 12,000 requests at 115-125 a minute | No such state: the crawl asks for its whole plan and replaces the six tables whole. Compare counts with the baseline |
| `fred-series` | 3 h 30 min | About 22,500 requests for 4,904 series; the build under a minute | No `unchanged` lines: the crawl asks for everything again. The `observations` line counts only the rows the lake lacked (`lake.raw.fred.series.observations 56,729 rows`); `series` counts the pulls of series updated since, and `release` and `tags` a new pull of nearly every series, as their `Last-Modified` is when FRED answered |
| `fanniemae` | 64.5 min | One API request per 36 s: 106 quarters plus the two after the last held | Every quarter `unchanged`, ending `lake holds 106 quarters 2000Q1..2026Q2, uploads <first> to <last>` |
| `ukec-pef` | about 10 min, estimated from live samples (2026-12-21, not part of the run of 2026-12-18; 2 h 46 min when requests went a second apart) | 6,764 requests, 4 at a time; the landing of all sixteen tables about 6 s | No such state: every file downloads and the sixteen tables are replaced whole in one snapshot. Compare counts with the baseline |
| `rcl` | Not timed whole: 5.3 h one request at a time, about 25 min estimated for 8 at a time (2026-12-21, not part of that refresh) | 13,577 requests, then 33 s to read the run and replace the 18 tables, and 10.4 s to build the 13 clean ones (2026-12-23), both on a test lake | No such state: no page states when it changed, so the crawl asks for everything and the 18 raw and 13 clean table lines print every run. Compare counts with the baseline ([landing](../sourcing/orcl/RCL_register_of_consultant_lobbyists.md#landing)) |

## Failures

The `refresh` recipe's comment in the `justfile` holds the retry rules, and the recipe prints the one that applies
when a dataset fails: in short, BLS and HMDA rerun the same refresh after 30, 60 then 120 s, a dead FRED fetch
continues with `--resume`, a failed FRED or RCL build is rerun alone, Fannie Mae is not rerun after a 4xx until the cause
is fixed, and a 403 is never retried. Never `--force`. No dataset failed on 2026-12-18; what follows is what the
logs held instead.

- **FRED 429s and 5xxs are not failures.** The crawl retries them in-process (`dd_scrape.fred._api`): a 429 waits
  for the next UTC minute and spends no retry; a 502, FRED's generic 500, a timeout or a reset is retried 5 times,
  1 s doubling (62 s in all); anything else ends the run. They come in bursts about :00 and :30 past the hour
  (429s at 21:01:59, 21:31:59 and 22:01:59; 502s at 21:30, 22:00-22:01 and 22:30). The catalog logged 9 429s, 1
  500 and 8 502s; the series 14 429s, 13 5xxs, an HTTP/3 `ConnectionError` and an `SSLError`, all held on retry.
  `--resume` is needed only once the process has exited non-zero.
- **rcl stops at its first final failure and continues with `--resume`.** A cut page, a reset, a timeout, a 408, a
  429 or any 5xx is asked for 4 times, about 5, 10 and 20 s apart, in-process; a 403, or a 429 that lasts, ends the
  run, and it is not resumed until the cause is known. `--resume` always takes the latest run directory, so start no other rcl run
  in between: a run that died among its bulk files asks for them again, any other continues where it stopped.
  A Ctrl-C prints the same `continue ... with --resume` line.
- **An rcl build that fails may be asking, not broken.** `dd-clean orcl build` logs what a person should do and which
  tables were not written, and a rerun alone changes nothing. A new statement of accounts, once a year, fails
  `rcl.accounts_years` and no other table until its figures are read; a firm's name to settle holds back the ten register
  tables, which keep their previous rows ([what to do](../knowledge-base/orcl/rcl/clean_tables.md#what-a-person-does-when-a-check-refuses)).
- **Grep `HTTP 403`, not `403`.** A bare `403` matches millisecond timestamps (`21:55:11.403`); every match in the
  Fannie Mae log was one. For real failures: `grep -E 'HTTP 403|ERROR|Traceback| failed' <lane>.log`.
- **A 502's body is multi-line HTML.** The `WARNING ... HTTP 502 <html>` line continues as unprefixed lines
  (`<head><title>502 Bad Gateway</title></head>` ... `</html>`, then `; again in 2 s`), so `grep -v INFO` shows them.
  They are the retried warning, not an error of their own.

## Merge after QCEW and HMDA

The builds write the merged tables as small files, a period at a time; nothing merges them back but this step. Run
it once the dataset's refresh has exited 0: on the ten QCEW tables other than `county_*`
([layout](../knowledge-base/bls/qcew/clean_tables.md#layout)) and on HMDA `filers`
([layout](../knowledge-base/ffiec/hmda/clean_tables.md#layout)). The calls, per table, rewrite first and merge until
a call returns no rows:

```python
from duckdata import open_lake

QCEW = [f"{g}_{p}" for g in ("national", "state", "msa", "microsa", "csa") for p in ("quarterly", "annual")]
with open_lake("write") as con:
    for schema, table in [*(("data.bls.qcew", t) for t in QCEW), ("data.ffiec.hmda", "filers")]:
        con.execute("call ducklake_rewrite_data_files('lake', ?, schema => ?, delete_threshold => 0)", [table, schema])
        while con.execute("call ducklake_merge_adjacent_files('lake', ?, schema => ?)", [table, schema]).fetchall():
            pass
```

The ten QCEW tables took 49 s and `filers` 3 s, in 2 or 3 merge passes each; `state_quarterly` went from 1,314 files
to 22, `msa_quarterly` from 1,282 to 40, the `national_*`, `csa_*` and `microsa_*` tables to one file each, every
count unchanged. The rewrite found nothing to do, and `ducklake_list_files` (its column is `delete_file`) showed no
delete files afterwards; that does not mean there are none ([known issues](#known-issues)).

## Verification

Read-only, against the baseline snapshot `<before>`. Times are for the whole lake, 2026-12-19.

| Check | How | Time |
|---|---|---|
| Completeness | Every table present, non-empty, `count(*)` against the baseline; differences only where a fetch downloaded something | 99-107 s for the counts and latest periods of 111 tables |
| No duplicate key | Per `lake.data` table, `group by <key> having count(*) > 1` returns nothing and no key column holds a null. The key is the table's `.key` in `dd_clean` (47 tables), which the build's `unique_key` check asserts. Chunk tables over 30M rows by `year` or `activity_year`; for HMDA also check that no two years' `loan_id` ranges overlap | 144 s (`county_quarterly` 19 s) |
| Rebuilds replaced, merges lost nothing | `select count(*), sum(hash(t)::hugeint) from lake.<table> t` now against `... t at (version => <before>)`, and for a merged table against the snapshot just before its merge too. Where a rebuild only moved lineage, `select * exclude (dd_effective_date, dd_as_at_date, dd_sourced_at)` on both sides | 1-4 s a table (`county_quarterly`, 318M rows: 3.6 s); about 90 s for 40 tables |
| Snapshots of the run | Every snapshot after `<before>` traces to an expected writer, and none touches a dataset whose fetch was all `unchanged` but its build. Expected: a raw sink per downloaded file, a build per table (OEWS, QCEW and HMDA per period), a merge per pass that returned rows. 1,309 on 2026-12-18, QCEW's 1,092 the bulk | About 1 s |
| Files on disk | Every live data and delete file in the catalog exists under `duckdata/` at the catalog's `file_size_bytes` | 1.3 s for 4,335 files |
| Latest period against the source | Each dataset's latest period against its release calendar; for QCEW also the 2026 file's `Last-Modified` (a HEAD on `data.bls.gov`) against `max(dd_as_at_date)`; for FRED, `fred/series` (`observation_end`, `last_updated`) against `data.fred.series.series` for a few series | Seconds |

Not every source can be checked by hand. `download.bls.gov` (OEWS, CES, SAE) and `files.ffiec.cfpb.gov` (HMDA)
answer a generic User-Agent with 403, and Fannie Mae's API needs the project's credentials; for those, the fetch log's
`unchanged` lines are the evidence. BLS's calendars are at `https://www.bls.gov/schedule/news_release/<release>.htm`
(`empsit`, `laus` for SAE), QCEW's at `https://www.bls.gov/cew/release-calendar.htm` (`cewqtr.htm` is a 404).

Commits per dataset in the run, by schema. Anchor the table id: a plain `like '%:61%'` also matches 610.

```sql
select s.schema_name, count(distinct c.snapshot_id) commits
from cat.ducklake_snapshot_changes c
join cat.ducklake_table t on t.end_snapshot is null
  and regexp_matches(c.changes_made, 'inserted_into_table:' || t.table_id || '(,|$)')
join cat.ducklake_schema s on s.schema_id = t.schema_id and s.end_snapshot is null
where c.snapshot_id > <before> group by 1 order by 1;
```

Live delete files whose data file has ended (expected: none; see below), and the live delete files at the baseline:

```sql
select d.table_id, count(*) files, sum(d.file_size_bytes) bytes, min(d.begin_snapshot), max(f.end_snapshot)
from cat.ducklake_delete_file d join cat.ducklake_data_file f using (data_file_id)
where d.end_snapshot is null and f.end_snapshot is not null
group by 1 order by 1;

select count(*) from cat.ducklake_delete_file
where begin_snapshot <= <before> and (end_snapshot is null or end_snapshot > <before>);
```

Catalog traps: a schema's parent is `ducklake_schema.parent_schema_id`; `cat.ducklake_snapshot_changes.changes_made`
is a flat string (`inserted_into_table:61,deleted_from_table:61`) where `lake.snapshots().changes` is a struct;
time travel takes its alias first, `from lake.<table> t at (version => n)` (`at (...) t` and `at (...) as t` are
parser errors), or wrap it: `(from lake.<table> at (version => n)) t`.

Rows that differ and should:

- `data.fred.series.observations`: a row present at `<before>` and gone now has the same `(series_id, date,
  dd_as_at_date)` with `latest` turned false, because a newer vintage arrived (53,927 on 2026-12-18). Exactly one row
  per `(series_id, date)` is `latest`.
- `data.fred.series._releases.realtime_start` is null on 57 rows: series ALFRED holds no vintage for.
- An observation dated after the run is possible: IORB had 2026-12-20 and 2026-12-21 on a 2026-12-19 check, and FRED's
  own `observation_end` agreed.
- QCEW `msa_*` has 393 rows a period from 2025 Q3: MSA industry detail ends with 2025 Q2
  ([comparability](../knowledge-base/bls/qcew/methodology_and_comparability.md)).
- CES `monthly` can change values with no new month: a Real Earnings day upload fills `real_avg_hourly_earnings` for
  the latest month (76 rows on 2026-12-18) ([dictionary](../knowledge-base/bls/ces/ces_clean_data_dictionary.md)).

## Known issues

Found by the verification of 2026-12-18; neither is fixed.

**Orphaned delete files on the merged tables after a full rebuild.** The 2026-12-11 merge had left files holding
many periods. The first period the build replaced in such a file wrote a delete file; each later period added to it;
when the last was replaced DuckLake ended the data file but left its delete file live. 95 delete files, 378,394,907
bytes, on the ten merged QCEW tables (`msa_quarterly` 40, `state_quarterly` 22, `msa_annual` 15, `state_annual` 11,
one each on the six `national_*`, `csa_*` and `microsa_*`) and HMDA `filers` (1), against 0 at the start of the run.
They change no query result: counts and hashes are right. `ducklake_list_files` lists only live data files, so it
shows none of them and `ducklake_rewrite_data_files` has nothing to rewrite; the query above finds them.
`dd_flock.lakes.prune` selects every delete file with no `end_snapshot` after expiring its copy, so they may be
published (not tested). Not established: whether this is a DuckLake bug (a delete file should end with its data
file) or intended, and how `ducklake_expire_snapshots` and `ducklake_cleanup_old_files` treat these files. Both
need settling before the process changes.

**Full rebuilds when nothing changed upstream.** `just refresh` runs the build after every fetch that exits 0 and
passes no `--year` (`dd-clean bls build` and `dd-clean ffiec build` take one), and no build checks whether its raw
input changed. On 2026-12-18 every source file of QCEW and OEWS and every HMDA snapshot partition was unchanged, yet
QCEW made 1,092 commits in about 4 h 49 min, HMDA 64 in about 50 min and OEWS 98 in about 11 min, all to write
identical rows (count and hash equal on all 28 tables). The cost: 849 data files ended (11.18 GB kept for time
travel: QCEW 5.37 GB, HMDA 5.21 GB, OEWS 0.30 GB), 1,254 snapshots, the merged layouts undone (hence the merge
step) and the orphaned delete files above. Proposed by the verification, not done: skip the build when the fetch
reports every file `unchanged`, or pass `--year` for the periods whose raw partition changed; for HMDA, rebuild
only when a `snapshot_*` partition changed.
