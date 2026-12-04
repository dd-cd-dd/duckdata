-- Where `dd-scrape fred catalog fetch` lands FRED's catalog: one table per endpoint swept, one row
-- per item of its response lists, replaced together in one transaction. Columns are the item's
-- fields under FRED's names, in response order and JSON types (dates stay the strings FRED sent),
-- led by the id the request asked for where the endpoint takes one, then the three lineage
-- columns; they must match dd_scrape.fred.catalog.SWEEPS[<table>].columns exactly. `link` and
-- `notes` are null where FRED omits the key (it never sends them empty); every other column is
-- NOT NULL. A key FRED adds to an item is not read until it is declared here and in SWEEPS: it
-- stays in the run's held responses. `dd_as_at_date` is the `Last-Modified` of the response that
-- carried the row (when FRED generated it: hours before the run for a cached list, during it for
-- a series page, so it can be later than `dd_sourced_at`) and `dd_effective_date` its UTC date.
create schema lake.raw.fred;
create schema lake.raw.fred.catalog;

-- `releases`: every release.
create table lake.raw.fred.catalog.releases (
    id bigint not null,
    realtime_start varchar not null,
    realtime_end varchar not null,
    name varchar not null,
    press_release boolean not null,
    link varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `sources`: every source.
create table lake.raw.fred.catalog.sources (
    id bigint not null,
    realtime_start varchar not null,
    realtime_end varchar not null,
    name varchar not null,
    link varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `source/releases?source_id=`: the releases of each source.
create table lake.raw.fred.catalog.source_releases (
    source_id bigint not null,
    id bigint not null,
    realtime_start varchar not null,
    realtime_end varchar not null,
    name varchar not null,
    press_release boolean not null,
    link varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `release/series?release_id=`: the series of each release (every series is on exactly one).
create table lake.raw.fred.catalog.release_series (
    release_id bigint not null,
    id varchar not null,
    realtime_start varchar not null,
    realtime_end varchar not null,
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
    group_popularity bigint not null,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `category/children?category_id=`: the children of each category, from the root (0) down. The
-- root itself is no response's item, so it has no row.
create table lake.raw.fred.catalog.category_children (
    category_id bigint not null,
    id bigint not null,
    name varchar not null,
    parent_id bigint not null,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `category/series?category_id=`: the series filed directly under each category but the root.
create table lake.raw.fred.catalog.category_series (
    category_id bigint not null,
    id varchar not null,
    realtime_start varchar not null,
    realtime_end varchar not null,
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
    group_popularity bigint not null,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
