-- `lake.data.fred.series.meta`: one row of everything the lake knows about each cleaned FRED
-- series, from `lake.raw.fred.series` (V16), `lake.raw.fred.catalog` (V15) and
-- `lake.data.fred.series.observations` (V18). The design:
-- docs/knowledge-base/fred/series/clean_tables.md. The schema in dd_clean.fred.META must match
-- these columns exactly (names, order, types). V18's conventions hold: no primary key, unique or
-- check (DuckLake has none); no `comment on` (DuckDB 2.0 cannot address a table in a nested
-- schema there); replaced whole at each build, from one lake snapshot.
--
-- One row per `series_id` of `data.fred.series.observations` at the build's snapshot: the series
-- downloaded and cleaned. Key (`series_id`), asserted by the build (`unique_key`); the build also
-- requires the ids to be exactly raw observations' (`lineage_reconcile`), so a stale
-- `observations` fails it.
--
-- Lineage, aggregated as every aggregating clean build's: the max of each lineage column over the
-- series' rows in `observations`. Metadata, tags and catalog are labels and move none of them.
-- * `dd_as_at_date`: the series' latest publication (its latest ALFRED vintage at 00:00
--   America/Chicago, FRED's Last-Modified for SP500 and DJIA); `as_at_basis` is that of the rows
--   at it: `vintage` (two vintages or more), `first_vintage` (one) or `last_modified` (none).
-- * `dd_effective_date`: the last period FRED dates for the series, max `date` over all its
--   values. It follows `last_date` where the latest value of the last date was withdrawn (`.`).
-- * `dd_sourced_at`: the last dd-scrape run that downloaded one of its values; never the build's
--   clock, nor the later pull of its metadata.
--
-- Coverage: `first_date`, `last_date` and `latest_values` are the min, max and count of `date`
-- over the series' `latest` non-null values in the lake (`last_date` may be in the future, IORB's
-- rate is set ahead). `observation_start` and `observation_end` are FRED's own, of the current
-- metadata version: equal today, they drift apart as FRED trims licence-windowed history the
-- insert-only raw keeps.
--
-- Releases: a release is a distinct America/Chicago date of the series' `as_at_basis = 'vintage'`
-- rows (a `first_vintage` is when ALFRED began to track it, a Last-Modified our pull).
-- `releases` counts them all; `recent_releases` are the last 13, ascending (12 gaps: a year of a
-- monthly series, 12 of an annual; relative to its own last release, so a discontinued series is
-- measured over its final ones); `release_periodicity` bands the lower median gap in days
-- (`quantile_disc(gap, 0.5)`): `none` under two releases, then the first of daily <= 3,
-- weekly <= 10, biweekly <= 20, monthly <= 45, quarterly <= 135, semiannual <= 250,
-- annual <= 450, else multiyear. A heuristic: `daily` covers business-day and 7-day series alike.
-- The gaps: `list_transform(range(1, len(r)), lambda i: r[i + 1] - r[i])` over `recent_releases`.
--
-- Nested columns (the lake's first): every column is NOT NULL, but NOT NULL does not reach list
-- elements or struct fields, so the build asserts them (`nulls_where_documented`). Inside, a null
-- is only where FRED states nothing: `realtime_start`/`realtime_end` of `versions`, `notes` and
-- `release_history` exactly where `as_at_basis` is `last_modified` (ALFRED holds no interval for
-- SP500 or DJIA); a release's or source's `link` and `notes` where FRED omits them ('' is read as
-- null). `9999-12-31` is FRED's own "still current", kept as given.
-- * `versions`: consecutive metadata versions with equal labels merged into one interval; they
--   tile realtime to 9999-12-31 (`intervals_contiguous`).
-- * `notes`: the same over the notes text; intervals without notes are left out, so a gap means
--   "no notes then", and `[]` no notes ever.
-- * `release_history`: every release row, ascending, as FRED gives it.
-- * `sources`: the sources of the current release (catalog `source_releases`, `sources`).
-- * `categories`: every category FRED files the series in (catalog `category_series`), with its
--   `path` of names from the root's child down to it (`category_children`).
-- * `fred_tags`: FRED's own tags, (`group_id`, `name`); `licence` is the one `cc` tag's name.
-- * `tags`: always `[]`, a placeholder for tags of our own. The table is rebuilt whole, so a tag
--   written here by hand is erased by the next build: filling it needs a tag source the build
--   joins.
--
-- Requires `lake.raw.fred.catalog` (`uv run --env-file .env dd-scrape fred catalog fetch`): a
-- series the crawl does not list fails the build (`catalog_found`).
--
-- Data inlining is off for the schema, set before the create: a table's inlined-data table is made
-- with it, so a table-level option set after the create still leaves one, and dd_flock cannot
-- publish an inlined LIST or STRUCT column (docs/dev/lake-patterns.md). It covers any later table
-- of `data.fred.series`; `observations` keeps its inlined table, harmless for scalars.
call lake.set_option('data_inlining_row_limit', 0, schema => 'data.fred.series');

create table lake.data.fred.series.meta (
    series_id varchar not null,
    title varchar not null,
    units varchar not null,
    units_short varchar not null,
    frequency varchar not null,
    frequency_short varchar not null,
    seasonal_adjustment varchar not null,
    seasonal_adjustment_short varchar not null,
    last_updated timestamptz not null,
    popularity bigint not null,
    group_popularity bigint not null,
    licence varchar not null,
    release_id bigint not null,
    release_name varchar not null,
    first_date date not null,
    last_date date not null,
    latest_values bigint not null,
    observation_start date not null,
    observation_end date not null,
    releases bigint not null,
    recent_releases date[] not null,
    release_periodicity varchar not null,
    versions struct(
        realtime_start date,
        realtime_end date,
        title varchar,
        units varchar,
        units_short varchar,
        frequency varchar,
        seasonal_adjustment varchar,
        seasonal_adjustment_short varchar
    )[] not null,
    notes struct(realtime_start date, realtime_end date, text varchar)[] not null,
    release_history struct(
        realtime_start date,
        realtime_end date,
        id bigint,
        name varchar,
        press_release boolean,
        link varchar,
        notes varchar
    )[] not null,
    sources struct(id bigint, name varchar, link varchar, notes varchar)[] not null,
    categories struct(id bigint, path varchar[])[] not null,
    fred_tags struct(group_id varchar, name varchar)[] not null,
    tags varchar[] not null,
    as_at_basis varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
