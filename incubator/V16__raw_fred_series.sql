-- Where the FRED series scrape lands what FRED holds about each series it is asked for: its
-- observations with every revision FRED kept, the versions of its metadata, the release that
-- carried it over time, and its tags. One schema for every series, whatever its frequency, units
-- or source: one table per `series` endpoint that tells something the lake does not hold already,
-- one row per item of its response list. As in `lake.raw.fred.catalog` (V15), columns are the
-- item's fields under FRED's names, in response order and JSON types (dates stay the strings FRED
-- sent, which sort and compare correctly as text; `value` stays its string), led by the
-- `series_id` asked for where the item does not carry it, then the three lineage columns. The
-- catalog holds every series' current metadata, release and categories as of its last crawl; this
-- dataset holds, for the series scraped, what the catalog cannot: the values, their revisions,
-- the metadata and release history, and the tags. `series.id` and every `series_id` here are
-- `lake.raw.fred.catalog.release_series.id` and `category_series.id`.
--
-- Two dates per observation. `date` is the EFFECTIVE date: the period the value describes, as
-- FRED dates it (the day; the first day of a month, quarter or year; the stated day of a week).
-- `realtime_start` is the AS-AT date: the vintage, a US Central calendar date with no time of day,
-- from which ALFRED (alfred.stlouisfed.org, the archive behind FRED's `realtime_*` parameters)
-- held the row as the published one. It is read only from requests over a realtime range, the
-- only ones that state it: without one FRED echoes a request or cache date in both realtime
-- fields, and that date is never stored.
--
-- THE GAP: the realtime columns are NULL on every row of a series ALFRED does not hold (SP500,
-- DJIA: any realtime range is a 400 "does not exist in ALFRED"). FRED then serves today's values
-- only and no as-at date exists anywhere; all the lake knows is its own lineage: the run
-- `dd_sourced_at` was the first to see the row. Where `realtime_start` is not null it is what
-- ALFRED recorded, which is the date of first publication only for a value published after ALFRED
-- began to track the series, the lowest `series.realtime_start` of its id:
-- docs/knowledge-base/fred/series/as_at_dates.md.
--
-- Two more limits of what FRED serves, stored as sent. `series/observations` returns no date
-- before 1600-01-01, so the nine series that start earlier (release 389, the Bank of England's
-- "A Millennium of Macroeconomic Data for the UK": POPENA from 1086) land from 1600 on while
-- `series.observation_start` states their true start; the earlier values are served only by v2
-- `release/observations`, as today's values with no vintage. And on some daily series FRED stamps
-- a vintage with the observation's business day, not with the day it loaded the value (VIXCLS,
-- BAMLH0A0HYM2): there `realtime_start` is earlier than the day the value could be known.
--
-- `observations` is insert-only. FRED stops serving the old observations of a licence-windowed
-- series, vintages and all (SP500 keeps a rolling ten years; BAMLH0A0HYM2, which ALFRED holds,
-- three), so the table comes to hold more than FRED does and a pull never deletes from it. Hence
-- no `realtime_end` there: it is the one field of a row that FRED changes afterwards, and it says
-- only what the next row says. `series`, `release` and `tags` are FRED's current answer about a
-- series: a pull replaces the series' rows in each, so they keep `realtime_end` as sent.
--
-- Not landed, because the lake holds it or it adds nothing: `series/categories` (no history:
-- `lake.raw.fred.catalog.category_series`); `series/vintagedates` (the distinct `realtime_start`
-- of the series' observations from its lowest `series.realtime_start` on: asked only to cut the
-- realtime range into requests); a tag's `series_count` (a count over FRED's whole catalog that
-- differs between identical calls minutes apart); and whatever FRED computes on request
-- (`units=`, `frequency=`, `aggregation_method=`, `output_type` 2 to 4).
--
-- Nullable: the realtime columns (above); `link` and a series' or release's `notes`, null where
-- FRED omits the key; a tag's `notes`, which FRED sends as null or ''. Every other column is NOT
-- NULL. A missing value is the string `.`, as sent, and is a row like any other: a value FRED
-- withdraws is revised to `.`. `dd_as_at_date` is the `Last-Modified` of the response that carried
-- the row: on `series` and `observations`, as a rule, the instant FRED last updated the series; on
-- `release` and `tags` about when FRED generated the response (so it can be later than
-- `dd_sourced_at`, as in V15). It is per response, never the vintage of a row.
-- `dd_effective_date` is `date` as a date on `observations` and, on the other three, whose rows
-- state no period, the UTC date of `dd_as_at_date`.
create schema lake.raw.fred.series;

-- `series/observations?series_id=`: one row per value an observation has held. From the vintage
-- `realtime_start` on, FRED's published value for `date` is `value`: until the day before the
-- `realtime_start` of the next row of the same (`series_id`, `date`), and still if there is none.
-- A request for part of the realtime range clips `realtime_start` to it; rows land with the start
-- FRED states over the whole range. A pull inserts a fetched row unless the row most recently
-- sourced for its (`series_id`, `date`, `realtime_start`) has the same `value`, so a value FRED
-- changes without a new vintage (every change, where `realtime_start` is null) is a second row,
-- and the one to read is the latest by `dd_sourced_at`. The series as known on day D: per `date`,
-- the row of the greatest `realtime_start <= D`.
create table lake.raw.fred.series.observations (
    series_id varchar not null,
    realtime_start varchar,
    date varchar not null,
    value varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `series?series_id=`: every version of the series' metadata, one row per realtime interval,
-- both ends inclusive, `9999-12-31` for the current one (title, units, seasonal adjustment and
-- notes change between versions, so an old vintage is read with the version that held then).
-- `observation_end` and `last_updated` are as they stood when the version ended and `popularity`
-- is today's on every row. One row, both realtime columns null, for a series ALFRED does not
-- hold. The item of `lake.raw.fred.catalog.release_series` without `group_popularity`, which
-- this endpoint does not send.
create table lake.raw.fred.series.series (
    id varchar not null,
    realtime_start varchar,
    realtime_end varchar,
    title varchar not null,
    observation_start varchar not null,
    observation_end varchar not null,
    frequency varchar not null,
    frequency_short varchar not null,
    units varchar not null,
    units_short varchar not null,
    seasonal_adjustment varchar not null,
    seasonal_adjustment_short varchar not null,
    last_updated varchar not null,
    popularity bigint not null,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `series/release?series_id=`: the release that carried the series over each realtime interval,
-- with the release's fields as they were then (FEDFUNDS: G.13, id 131, until 2002-02-03, then
-- H.15, id 18); `lake.raw.fred.catalog.release_series.release_id` is only today's. One row, both
-- realtime columns null, for a series ALFRED does not hold. The item of
-- `lake.raw.fred.catalog.releases`.
create table lake.raw.fred.series.release (
    series_id varchar not null,
    id bigint not null,
    realtime_start varchar,
    realtime_end varchar,
    name varchar not null,
    press_release boolean not null,
    link varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `series/tags?series_id=`: the series' tags today; FRED keeps no history of them. A tag has no
-- id: `name` is its key. The `cc` group is the series' licence class, which the catalog lacks.
create table lake.raw.fred.series.tags (
    series_id varchar not null,
    name varchar not null,
    group_id varchar not null,
    notes varchar,
    created varchar not null,
    popularity bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
