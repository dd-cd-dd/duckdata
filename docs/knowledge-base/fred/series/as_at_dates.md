# FRED series: effective dates, as-at dates and ALFRED

Every observation in `duckdata.raw.fred.series.observations` has two dates. `date` is the **effective date**, the period the value describes. `realtime_start` is the **as-at date**, the vintage from which that value was the published one. This file says where the as-at date comes from, how to query it and where it is missing or is not a publication date. Columns are in [series_data_dictionary.md](series_data_dictionary.md); the schema is [V16](../../../../incubator/V16__raw_fred_series.sql).

The clean table `duckdata.data.fred.series.observations` turns `realtime_start` into `dd_as_at_date` (the vintage at 00:00 America/Chicago, stored as UTC) and labels each case below with `as_at_basis`: a publication date is `vintage` (backfills included), an observation older than ALFRED's tracking `first_vintage`, a series ALFRED does not hold `last_modified`. How to read and query it: [clean_tables.md](clean_tables.md#reading-the-rows).

Figures are from probes of 23 series on 2026-12-04 (205,434 value versions; the samples were scratch and are not committed), loaded through V16 in a scratch lake. The series are named in the [README](README.md#what-the-schema-was-checked-against).

## ALFRED is where vintages live

[ALFRED](https://alfred.stlouisfed.org/) (ArchivaL Federal Reserve Economic Data) is the St. Louis Fed's archive of every version of a series FRED has replaced ([how FRED updates its database](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database)). The FRED API's `realtime_start` and `realtime_end` parameters ([real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)) read ALFRED: the API's error for a series without vintages is "The series does not exist in ALFRED but may exist in FRED".

| Question | Answer |
|---|---|
| Where to look at one series' vintages | `https://alfred.stlouisfed.org/series?seid=<ID>` ([GDP](https://alfred.stlouisfed.org/series?seid=GDP)); its download form lists the vintage dates |
| Does the ALFRED website hold more than the API | Nothing found: for GDP the form offers the same vintage list (1991-12-04 to 2026-11-25) and the same four output formats as [`series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html). Whether it allows more than the API's 2,000 vintages per download is unverified |
| What a vintage date is | The US Central calendar date of an update, with no time of day: a series updated at 2026-11-05 19:20 `-06` (01:20 UTC on the 6th) has vintage 2026-11-05 (2 of 2 evening updates checked) |
| What neither holds | Any version older than a series' first vintage, any vintage of a series ALFRED does not track, and the time of day of a revision. For those go to the source agency's own archive |

## How a row reads

From the vintage `realtime_start` on, FRED's published value for `date` is `value`. It stayed the published value until the day before the `realtime_start` of the next row of the same (`series_id`, `date`), and it is the current one if there is no later row.

- **FRED's `realtime_end` is not stored**, because it says only that: it equalled the next row's start minus one day, or `9999-12-31` on the last row, on 132,041 of 132,041 rows of the 16 series whose whole realtime range fits one request. Rows of one date never overlap or leave a gap, and consecutive rows never share a value.
- **A missing value is the row `.`**, and it is versioned like a number. GDP for 1946-01-01 reads `199.7` from 1992-12-22, `.` from 1996-01-19, `210.4` from 1997-05-07 and `.` from 1999-10-28: a withdrawn value is a revision to `.`, not a deleted row.
- **The as-at date can precede the effective date**: all 1,955 IORB rows (a rate announced 1 to 6 days ahead). Where it does so for a value that cannot be known ahead, the vintage is not a publication date: see the business-day case below.
- **Units can change between vintages.** CPIAUCSL was `Index 1967=100` until 1988-02-25 (621 value versions) and `Index 1982-1984=100` after (2,743). Read an old vintage with the `series` row whose interval holds its `realtime_start` (query 5).
- **A second row for one (`series_id`, `date`, `realtime_start`)** means FRED changed a value without a new vintage between two pulls. The one to read is the latest by `dd_sourced_at`, which the queries below do. None exists for a series ALFRED holds unless FRED rewrites a vintage; whether it ever does is unverified.

## Where the as-at date is missing or is not a publication date

| Case | How it shows | What it means |
|---|---|---|
| Series ALFRED does not hold (SP500, DJIA) | `realtime_start` is null on every row, in `observations`, `series` and `release` | FRED keeps no vintages: any realtime range is a 400, and a plain request stamps every row with one request or cache date (2026-10-22 and 2026-11-24 came back for two other series on 2026-12-04), which is never stored. The only as-at evidence is the lake's own: the run `dd_sourced_at` was the first to see the row. A revision is caught only if it falls between two pulls, and nothing before the first pull is recoverable |
| Observation older than ALFRED's tracking of its series | `realtime_start` equals the series' first vintage: `min(realtime_start)` of its `series` rows | "Known no later than", not "first published on". 18,624 of 26,453 DFF dates carry 2005-06-28, 2,212 of 3,126 ICSA dates 2009-05-28, 131 of 323 GDP dates 1991-12-04, and every DFEDTAR and M1125AUSM343NNBR date. Revisions before that day are in neither FRED nor ALFRED. A query as of an earlier day returns no rows |
| Backfilled history | A batch of old dates shares a `realtime_start` later than the first vintage | The date FRED added them, not their publication: 288 CPIAUCSL dates carry 1994-02-17, 52 GDP dates 1992-12-22, 145 PAYEMS dates 1961-11-03. The first-vintage test misses them; query 4 does not |
| Rows before the first vintage | `realtime_start` earlier than `min(series.realtime_start)` | DFEDTARU only: 1,933 rows from 2008-12-17 to 2014-04-02, against a first vintage of 2014-04-03. Stored as sent; whether they are true publication dates is unverified |
| Vintage stamped with the observation's business day, not the load date | `realtime_start` equals `date`, or is the business day before a holiday's `date` | Not when the value could be known. VIXCLS: the first value of 3,051 dates (from 2012-03-09 on; 2,201 of the 2,277 dates since 2018) has `realtime_start` equal to `date`, and 33 an earlier one (22 Mondays stamped the Friday before, 6 Thursdays the Wednesday: 2022-05-30 carries 2022-05-27, 2026-11-26 carries 2026-11-25), although a close cannot be published before its trading day; FRED updated the series on 2026-12-04 at 08:37 Central and its latest vintage stayed 2026-12-03. BAMLH0A0HYM2: 786 of 794 rows, the value for 2026-12-03 loaded at 09:21 Central on 2026-12-04. An as-of-D query on these returns D's close, or a following holiday's, before FRED had it; DFF, EFFR, SOFR and DGS10 always lag by a day or more. That the lag-0 days are back-dated is inferred from the holiday stamps and the vintage FRED did not add, no load was watched. Two series measured; how many others behave so is unverified |
| Licence-windowed series ALFRED holds | The earliest `realtime_start` FRED serves moves forward | BAMLH0A0HYM2 serves three years of observations and only those years' vintages (794 rows from 2023-12-05), so what a pull finds is not the series' whole history; `observations` keeps what earlier pulls held. Measured on that one series |
| Observation dated before 1600-01-01 | No row: `min(date)` is `1600-01-01` while `series.observation_start` is earlier | [`series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) has a floor: an `observation_start` before it is a 400 ("Variable observation_start is before min date 1600-01-01") and the default range starts there. Nine of the catalog's 853,468 series start earlier, all on release 389 (Bank of England, "A Millennium of Macroeconomic Data for the UK"): POPENA 1086, CPIUKA and AWEPPUKA 1209, CPIIUKA 1210, AWHWUKA 1260, HPGDPUKA and GDPDNUKA 1270, TVEXPUKA 1280, TVIMPUKA 1560. CPIUKA lands 417 of its 808 annual dates, POPENA 417 of 931. The earlier values are served only by [v2 `release/observations`](https://fred.stlouisfed.org/docs/api/fred/v2/index.html) (`release_id=389`: CPIUKA 1209-01-01 is `0.08`), as today's values with no vintage; if they are ever wanted they land with `realtime_start` null, as for a series ALFRED does not hold |
| Two revisions on one day | One row | Vintages are dates. The only time of day is `series.last_updated` of the latest update |

SP500 and DJIA also serve only a rolling ten years ("FRED and its associated services will include 10 years of daily history", in the series notes), which is why `observations` is insert-only: the lake keeps what FRED stops serving.

## Queries

Queries 1, 2 and 4 have clean-table forms in [clean_tables.md](clean_tables.md#querying-the-tables). On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`. Dates are `YYYY-MM-DD` strings and compare correctly as text. The series queried are in the lake (those of `dd_scrape.fred.included`) and the results quoted were read from it on 2026-12-04; GDP, PAYEMS, UNRATE, CPIAUCSL and DGS10, cited elsewhere in this file, were probed but not landed.

1. The latest value of every observation of one series; this equalled FRED's own plain response on 21 of 21 probed series and, in the lake, on 18 of 18.

```sql
select date, arg_max(value, (realtime_start, dd_sourced_at)) as value
from duckdata.raw.fred.series.observations
where series_id = 'FEDFUNDS'
group by all
order by date;
```

2. The series as known on a day. JTSJOL for 2015-04-01 read `5376` on 2015-06-15 and reads `5598` today; the 173 dates known that day equal FRED's own answer for it (`realtime_start=realtime_end=2015-06-15`).

```sql
select date, arg_max(value, (realtime_start, dd_sourced_at)) as value
from duckdata.raw.fred.series.observations
where series_id = 'JTSJOL' and realtime_start <= '2015-06-15'
group by all
order by date;
```

3. The same for a series ALFRED does not hold, where the only clock is the lake's own and reaches back to the first pull.

```sql
select date, arg_max(value, dd_sourced_at) as value
from duckdata.raw.fred.series.observations
where series_id = 'SP500' and dd_sourced_at <= timestamptz '2026-12-31 00:00:00+00'
group by all
order by date;
```

4. True first releases: the first value of each date that is not left-censored or backfilled. A date counts when it is later than every date first seen in an earlier vintage; the first vintage has none before it, so none of its dates count. This reproduced FRED's `output_type=4` ("initial release only") exactly on 6 of 6 series (GDP 140 dates, PAYEMS 859, UNRATE 801, CPIAUCSL 652, FEDFUNDS 360, JTSJOL 196).

```sql
with first_seen as (
    select date, min(realtime_start) as vintage
    from duckdata.raw.fred.series.observations
    where series_id = 'FEDFUNDS'
    group by all
),

vintages as (
    select
        vintage,
        max(latest_date) over (order by vintage rows between unbounded preceding and 1 preceding) as latest_date_before
    from (select vintage, max(date) as latest_date from first_seen group by all)
)

select date, vintage as first_published
from first_seen inner join vintages using (vintage)
where date > latest_date_before
order by date;
```

5. Every version of one observation with its interval and the units it was published in: `.` under `Percent Change from Year Ago` until 2021-02-09, then `-1.5` under `Percent Change from Feb 01, 2020`. Raw `series` keeps every pull of a series, so `s` keeps only its current pull, as in [clean_tables.md query 10](clean_tables.md#querying-the-tables).

```sql
with s as (
    from duckdata.raw.fred.series.series
    where id = 'IHLCHGUS' and dd_sourced_at = (
        select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
              from duckdata.raw.fred.series.series where id = 'IHLCHGUS' group by all))
)
select
    o.realtime_start,
    coalesce(
        strftime(lead(o.realtime_start::date) over (order by o.realtime_start, o.dd_sourced_at) - 1, '%Y-%m-%d'),
        '9999-12-31'
    ) as realtime_end,
    o.value,
    s.units
from duckdata.raw.fred.series.observations as o
inner join s
    on o.series_id = s.id and o.realtime_start between s.realtime_start and s.realtime_end
where o.series_id = 'IHLCHGUS' and o.date = '2020-02-29'
order by o.realtime_start, o.dd_sourced_at;
```
