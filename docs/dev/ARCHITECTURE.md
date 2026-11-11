# Architecture

## Conceptual

```mermaid
flowchart LR
    src(["source<br/>one publisher, many datasets"])
    cache[/".cache/"/]

    subgraph lake["lake"]
        subgraph source["schema lake.&lt;source&gt;"]
            subgraph raw["nested schema lake.&lt;source&gt;.raw"]
                raw_a[("&lt;dataset a&gt;<br/>tables as published")]
                raw_b[("&lt;dataset b&gt;<br/>tables as published")]
                raw_n[("...")]
            end
            subgraph data["nested schema lake.&lt;source&gt;.data"]
                data_a[("&lt;dataset a&gt;<br/>analysis-ready tables")]
                data_b[("&lt;dataset b&gt;<br/>analysis-ready tables")]
                data_n[("...")]
            end
        end
    end

    src -- "dd-scrape" --> cache
    cache --> raw_a
    cache --> raw_b
    cache --> raw_n
    raw_a -- "dd-clean" --> data_a
    raw_b -- "dd-clean" --> data_b
    raw_n -- "dd-clean" --> data_n
```

## Materialized

```mermaid
flowchart LR
    bls_src(["bls.gov"])
    hmda_src(["files.ffiec.cfpb.gov"])
    cache[/".cache/"/]

    subgraph lake["lake · DuckLake (duckdata/catalog.sqlite + parquet)"]
        subgraph bls["bls"]
            subgraph bls_raw["bls.raw"]
                raw_oews[("oews<br/>oe_*")]
                raw_ces[("ces<br/>ce_*")]
                raw_sae[("sae<br/>sm_*")]
                raw_qcew[("qcew<br/>qcew_*")]
            end
            subgraph bls_data["bls.data"]
                data_oews[("oews<br/>oews_national · oews_geo")]
                data_ces[("ces<br/>ces_monthly · ces_annual")]
                data_qcew[("qcew<br/>qcew_quarterly · qcew_annual")]
            end
        end
        subgraph hmda["hmda"]
            subgraph hmda_raw["hmda.raw"]
                raw_hmda[("hmda<br/>lar · ts")]
            end
        end
    end

    bls_src -- "dd-scrape" --> cache
    hmda_src -- "dd-scrape" --> cache
    cache --> raw_oews
    cache --> raw_ces
    cache --> raw_sae
    cache --> raw_qcew
    cache --> raw_hmda
    raw_oews -- "dd-clean" --> data_oews
    raw_ces -- "dd-clean" --> data_ces
    raw_qcew -- "dd-clean" --> data_qcew
```

## Lineage

Every raw and every data table ends with the same three columns, in this order, all never null.
This section is the canonical description; the sourcing files and data dictionaries give each
dataset's values and link here.

| Order | Column | DuckDB type | polars dtype | Grain |
|---|---|---|---|---|
| 1 | `dd_effective_date` | `date` | `pl.Date` | per row |
| 2 | `dd_as_at_date` | `timestamptz` | `pl.Datetime("us", "UTC")` | per source file (per `filename` partition, or per quarter after a `--quarter` sink) |
| 3 | `dd_sourced_at` | `timestamptz` | `pl.Datetime("us", "UTC")` | per run that actually downloaded the rows |

- **`dd_effective_date`**: according to the source, when the datapoint was meant to be available.
  A May publication date maps to a May effective date, even if the data was really published in
  June or revised in July.
- **`dd_as_at_date`**: according to the source, when the data was last modified: the server's
  `Last-Modified` of the file that delivered the row (for a zipped file, of the zip). It is a
  timestamp despite its name: change detection compares it for equality, to the second, with the
  `Last-Modified` a HEAD returns, and a `date` would miss a same-day re-upload.
- **`dd_sourced_at`**: when we started to fetch the batch: the start of the run that downloaded
  the row, whole UTC seconds, which is also the stamp of the run's cache directory. A file skipped
  as unchanged keeps the `dd_sourced_at` of the run that downloaded it. It is never a build's own
  clock.

The names are defined once, in `duckdata` (`EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, and
`LINEAGE`, the three in order); the frame dtypes (`LINEAGE_SCHEMA`) and the one function that
appends the columns (`stamp`) are in `dd_scrape._lineage`. Every sink calls `stamp`, and nothing
else spells the strings.

Never null is a constraint, not a convention. Tables declared in a migration (QCEW raw, HMDA raw,
every data table) declare the three `not null`. Tables the sink creates with `create or replace
table ... as` (every OEWS, CES and SAE raw table) get `alter table ... alter column ... set not
null` for each of the three in the same transaction, straight after the CTAS, on every sink (the
constraint does not survive the next replace). A null in any of them fails the sink and rolls it
back.

### Effective date

`dd_effective_date` is the first day of the month in which the source schedules the first release
of the datapoint: its reference period plus one documented lag per dataset. OEWS May 2025 is
`2026-04-01` although it really came out on 2026-05-15, whatever is revised later. A row the source
labels with no period (a code list, a series catalogue, a title file) is defined as available when
the source posted the file: the UTC calendar date of its own `dd_as_at_date`.

| Dataset | Rule | Example | Source of the rule |
|---|---|---|---|
| CES, SAE | reference month + 1 month; the annual average `M13` of year Y is January Y+1 (it first exists with December's release) | `(2026, M10)` -> `2026-11-01`; `(2025, M13)` -> `2026-01-01` | Employment Situation / State Employment releases, the month after the reference month |
| OEWS | May of year Y -> April Y+1 | `(2025, A01)` -> `2026-04-01`; workbook `oe.oesm24all` -> `2025-04-01` | BLS FAQ: "generally released in late March or early April" |
| QCEW | Q1 -> August Y, Q2 -> December Y, Q3 -> March Y+1, Q4 and the annual file -> June Y+1 | `(2026, 1)` -> `2026-08-01`; `(2025, 4)` -> `2026-06-01` | the QCEW sourcing file's update-frequency table |
| HMDA | activity year Y -> March 1, Y+1, snapshot and dynamic alike | `hmda.snapshot_2025_lar` and `hmda.dynamic_2025_lar` -> `2026-03-01` | the filing deadline, 12 CFR 1003.5(a) |
| any file with no period | the UTC date of `dd_as_at_date` | `ce.period` -> `2019-11-01` | by definition |

One function derives it for every BLS file, `dd_scrape.bls.effective_date(name, as_at)`, from the
shape of the file name; HMDA's sink passes the constant for the file's year. What follows is the
same for every dataset:

- It is computed from the row's period columns or the file name plus the one constant rule above.
  No release calendar is scraped or hand-kept; slips (the 2025 lapse), holidays and older schedules
  are deliberately ignored, so the value is nominal, not historical.
- For a period-labelled row, a revision or a re-upload never moves it: that moves `dd_as_at_date`,
  and a refetch moves `dd_sourced_at`. It varies per row and sorts in period order; an annual row
  sorts with the last period it summarises (`M13` with `M12`, the QCEW annual file with Q4).
- For a row with no period it is the as-at date, so it moves with every re-upload and sibling
  tables disagree (`ce.period` `2019-11-01`, `ce.industry` `2026-11-10`). That is by definition:
  the source gives nothing better for a code list.
- The mapping is strict. An unknown period code raises in polars, a file name of no known shape is
  a `ValueError` (nothing falls through to the as-at date), and a null year or period becomes a
  null date, which the `not null` constraint rejects.
- Invariants: `dd_as_at_date <= dd_sourced_at` on every row; on a no-period table
  `dd_effective_date = (dd_as_at_date at time zone 'UTC')::date` (always spelled with `at time zone
  'UTC'`: a bare `::date` uses the session zone); on period rows `day(dd_effective_date) = 1`.
  Nothing relates a period row's effective date to its as-at date: QCEW zips are stamped a week
  before their release, and old files are restamped years later.

Two alternatives were rejected. The first day of the reference period itself (`2025-05-01` for
OEWS May 2025) restates the `year` and `period` columns and is not when anything was meant to be
available. The actual scheduled day from the source's release calendars is in no file we fetch,
is undocumented before about 2021, and would be a hand-kept table.

### Clean tables

- Lineage comes from the fact rows only. Joined label tables (CES industry and supersector, QCEW
  titles) contribute none: a title re-upload must not mask the data's vintage.
- A row-preserving build (QCEW) carries the three through unchanged; an aggregating build (OEWS,
  CES) takes the `max` of each over the rows it merges.
- Each table's checks include `effective_matches_period`, which asserts the rule above against the
  built row's own period columns.

### What `dd_as_at_date` does and does not say

It is an upper bound on when a row last changed, not a per-row revision date, because sources
restamp files without changing them:

- all fifteen OEWS workbooks `oesm11all` to `oesm25all` read 2026-05-15 13:07 to 13:23 (BLS
  re-posts every older zip at each release), so 2011 data reads as modified in 2026;
- the HMDA snapshots for 2018 to 2024 all read 2025-11-21 (a re-upload with no content change);
- every CES file is restamped on Real Earnings day as well as Employment Situation day, whether or
  not payroll values changed.

HMDA also publishes a snapshot "published date" and a data-cut date outside the files we fetch;
they are not used.

### Change detection

Only `dd_as_at_date` takes part. Before downloading a file, `fetch` reads the `dd_as_at_date` the
lake holds for it (the file's table for OEWS, CES and SAE; its `filename` partition for QCEW and
HMDA) and issues one HEAD. If the two are the same instant the file is `unchanged`: no download,
no sink. It is an equality test, not "newer", so a rolled-back upload is sunk again. Because the
no-period effective date is a pure function of `dd_as_at_date`, a file skipped as unchanged can
never hold a stale effective date. The cache directory is never consulted.
