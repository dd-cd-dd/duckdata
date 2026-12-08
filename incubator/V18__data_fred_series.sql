create schema lake.data.fred;
create schema lake.data.fred.series;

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
