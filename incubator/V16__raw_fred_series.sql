create schema lake.raw.fred.series;

create table lake.raw.fred.series.observations (
    series_id varchar not null,
    realtime_start varchar,
    date varchar not null,
    value varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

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
