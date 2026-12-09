-- The clean FRED series values (docs/knowledge-base/fred/series/clean_tables.md): every published version
-- of every value. Only the leaf schemas: lake.data is V1's. The metadata tables beside it are V19's. Each
-- create is followed by its comments: one line of at most 80 characters per column (why a reader wants it
-- or how to use it safely), then the table's, laid out as a git commit message, as V20 and V21.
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
comment on column lake.data.fred.series.observations.series_id is
'Join key to _series for titles and current units, and to the other _ tables';
comment on column lake.data.fred.series.observations.date is
'Period label, not an event day: months sit on the 1st, fiscal years on their end';
comment on column lake.data.fred.series.observations.units is
'Units as of this vintage; a rebased series mixes units across its rows';
comment on column lake.data.fred.series.observations.seasonal_adjustment_short is
'SA or NSA as of this vintage; it can switch within one series'' history';
comment on column lake.data.fred.series.observations.value is
'Null is FRED''s dot (holiday, unpublished or withdrawn); do not fill with zero';
comment on column lake.data.fred.series.observations.latest is
'Filter true for today''s values, or every past revision double counts';
comment on column lake.data.fred.series.observations.as_at_basis is
'Says if dd_as_at_date is a real publication date or only an upper bound';
comment on column lake.data.fred.series.observations.dd_effective_date is
'Equals date; kept so lineage queries work alike on every lake table';
comment on column lake.data.fred.series.observations.dd_as_at_date is
'Published by then, 00:00 Chicago; bound it so backtests see no later data';
comment on column lake.data.fred.series.observations.dd_sourced_at is
'Which scrape run fetched the value, for audits; not when it was published';
comment on table lake.data.fred.series.observations is
'A FRED series'' values today, or as known on any past day

One row per published version of each value, so revisions are kept, not lost
For today''s numbers filter on latest; for current labels and cadence use _series
As of day D: per date take the last version published on or before D
Rows not dated by a true vintage are upper bounds, so as-of queries miss some
Holds only the series downloaded, not FRED''s catalog; _series lists which ones';
