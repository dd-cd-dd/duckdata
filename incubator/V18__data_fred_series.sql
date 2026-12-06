-- `lake.data.fred.series` from `lake.raw.fred.series` (V16): the values of every series the FRED
-- series scrape holds, typed, labelled and dated by the data's own dates. The design:
-- docs/knowledge-base/fred/series/clean_tables.md. The schema in
-- dd_clean.fred.OBSERVATIONS must match these columns exactly (names, order, types).
--
-- Conventions:
-- * No primary key, unique or check: DuckLake does not support them. The key is stated below and
--   asserted by the build (`unique_key`).
-- * No `comment on`: DuckDB 2.0 cannot address a table in a nested schema there ("Too many
--   qualifications found"; docs/dev/lake-patterns.md), so the comments are in this file.
-- * The table is replaced whole at each build, from one lake snapshot.
create schema lake.data.fred;
create schema lake.data.fred.series;

-- One row per published version of a value. Key (`series_id`, `date`, `dd_as_at_date`): every
-- vintage FRED kept of a value is a row, so filter `latest`, or take
-- `arg_max(value, dd_as_at_date)` per (`series_id`, `date`) under an as-at bound, or values
-- double count.
--
-- Lineage is the data's own dates: `dd_as_at_date` is re-derived from the vintage, the other two
-- are carried from raw:
-- * `dd_effective_date` = `date`: FRED's own period label (the first day of a month, quarter,
--   half or year, but the last day of the year's last month for an `Annual, Fiscal Year` series
--   such as FYFSD: 1976-06-30, 2025-09-30; the stated day of a day, week or biweek), as raw
--   already holds it.
-- * `dd_as_at_date` is the value's publication date: its ALFRED vintage (`realtime_start`, a US
--   Central calendar date) at 00:00 America/Chicago, stored as UTC (06:00, or 05:00 under
--   daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` is the
--   vintage. Where ALFRED holds no vintage (SP500, DJIA: raw `realtime_start` is null) it is
--   FRED's `Last-Modified` of the response that carried the value, as raw holds it. Raw rows of
--   one (`series_id`, `date`, `dd_as_at_date`) collapse to those last sourced.
-- * `dd_sourced_at` is carried from raw: the dd-scrape run that downloaded the row. It may be
--   earlier than `dd_as_at_date`: a run, and a `--resume` of it, keeps its start for values
--   fetched hours or days later, and raw never restamps a held value. `dd_as_at_date` is no
--   later than the commit of the raw snapshot the build read.
--
-- `as_at_basis` says what `dd_as_at_date` is: `vintage` (the ALFRED vintage the value was
-- published in), `first_vintage` (the series' earliest ALFRED vintage: ALFRED began to track the
-- series then, so the value was published no later than that date) or `last_modified` (no
-- vintage; FRED's Last-Modified of the pull). docs/knowledge-base/fred/series/as_at_dates.md.
--
-- `units` and `seasonal_adjustment_short` are the labels of the `raw.fred.series.series` version
-- in force at the row's vintage (a series rebased since is in its old units on its old rows). A
-- null `value` is FRED's `.`: no value, or one FRED withdrew, which is a revision like any other.
-- `latest` is true on the row of the greatest `dd_as_at_date` of its (`series_id`, `date`).
create table lake.data.fred.series.observations (
    series_id varchar not null,
    date date not null,
    units varchar not null,
    seasonal_adjustment_short varchar not null,
    value double,
    latest boolean not null,
    as_at_basis varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
