create schema lake.raw.fred;
create schema lake.raw.fred.catalog;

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
