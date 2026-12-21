-- Every series of FRED's catalog in lake.data.fred.series, flagged by a non-null scraped boolean: a new
-- _catalog, one row per catalog series, and _categories and _sources rebuilt over the whole catalog.
-- series, _releases, _fred_tags and observations stay scraped only, with no flag: a table holds unscraped
-- series exactly when it has a scraped column. scraped is true where observations holds the series.
-- Rows are not migrated: dd-clean fred build series._catalog series._categories series._sources fills
-- the three, so publish only after it.

-- zstd (approved for the lake's parquet) for the schema, before the creates: the catalog's notes and
-- labels are 12.7 MB under zstd against 34.0 MB under snappy. It applies to new writes only, so the
-- tables kept here recompress at their next build.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.fred.series');

-- Dropped and created again, as V14 did: scraped goes after the key, and an added column would land after
-- the lineage, which every table ends with. The drops lose V19's comments, so they are all restated.
drop table lake.data.fred.series._categories;
drop table lake.data.fred.series._sources;

create table lake.data.fred.series._catalog (
    series_id varchar not null,
    scraped boolean not null,
    title varchar not null,
    units varchar not null,
    units_short varchar not null,
    frequency varchar not null,
    frequency_short varchar not null,
    seasonal_adjustment varchar not null,
    seasonal_adjustment_short varchar not null,
    observation_start date not null,
    observation_end date not null,
    last_updated timestamptz not null,
    popularity bigint not null,
    group_popularity bigint not null,
    notes varchar,
    release_id bigint not null,
    release_name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._catalog.series_id is
'Key; joins every _ table, and series and observations only where scraped';
comment on column lake.data.fred.series._catalog.scraped is
'Filter true for series with values in observations; false: labels only';
comment on column lake.data.fred.series._catalog.title is
'Title as of the catalog crawl; series.title is fresher for a scraped series';
comment on column lake.data.fred.series._catalog.units is
'Units as of the crawl; observations carry each vintage''s own units';
comment on column lake.data.fred.series._catalog.units_short is
'Compact units for chart axes, as of the crawl';
comment on column lake.data.fred.series._catalog.frequency is
'Spacing of observation dates as FRED names it, as of the crawl';
comment on column lake.data.fred.series._catalog.frequency_short is
'Code to filter on by spacing (A, Q, M, W, D, ...); not publication cadence';
comment on column lake.data.fred.series._catalog.seasonal_adjustment is
'Compare like with like, SA to SA; as of the crawl';
comment on column lake.data.fred.series._catalog.seasonal_adjustment_short is
'Short SA, NSA, SAAR... code to filter on; as of the crawl';
comment on column lake.data.fred.series._catalog.observation_start is
'FRED''s first observation date as of the crawl';
comment on column lake.data.fred.series._catalog.observation_end is
'FRED''s last observation date as of the crawl; lags series for scraped ones';
comment on column lake.data.fred.series._catalog.last_updated is
'FRED''s last change to the series as of the crawl; spots stale series';
comment on column lake.data.fred.series._catalog.popularity is
'Ranks series by FRED usage, 0 to 100, to pick what to scrape next';
comment on column lake.data.fred.series._catalog.group_popularity is
'Ranks the concept across its SA and NSA variants, 0 to 100';
comment on column lake.data.fred.series._catalog.notes is
'FRED''s notes defining the series and its breaks; null where none';
comment on column lake.data.fred.series._catalog.release_id is
'Release carrying the series today; its history, if scraped, is in _releases';
comment on column lake.data.fred.series._catalog.release_name is
'Name of that release as of the crawl';
comment on column lake.data.fred.series._catalog.dd_effective_date is
'UTC date of dd_as_at_date: the catalog states no period';
comment on column lake.data.fred.series._catalog.dd_as_at_date is
'When FRED generated the release page listing the series; not a vintage';
comment on column lake.data.fred.series._catalog.dd_sourced_at is
'The catalog crawl that listed the series, not a series pull or the build';
comment on table lake.data.fred.series._catalog is
'Browse every FRED series and see which ones the lake holds

One row per series in FRED''s catalog; scraped marks those with values here
Filter scraped for the series of observations; the rest carry labels only
Labels are the crawl''s: for a scraped series, series has the fresher pull''s
Categories and sources of every series are in _categories and _sources
Today''s catalog only, replaced whole by the next crawl; no history';

create table lake.data.fred.series._categories (
    series_id varchar not null,
    id bigint not null,
    scraped boolean not null,
    major varchar not null,
    minor varchar,
    detail_1 varchar,
    detail_2 varchar,
    detail_3 varchar,
    detail_4 varchar,
    detail_5 varchar,
    detail_6 varchar,
    detail_7 varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._categories.series_id is
'Repeats once per category; joins series and observations only where scraped';
comment on column lake.data.fred.series._categories.id is
'Category the series is filed in, FRED''s category id; names repeat, ids never';
comment on column lake.data.fred.series._categories.scraped is
'Filter true for series with values in observations; false: catalog only';
comment on column lake.data.fred.series._categories.major is
'Top of FRED''s tree (Prices, National Accounts...); group topics here';
comment on column lake.data.fred.series._categories.minor is
'Second level; null only where FRED files the series directly under major';
comment on column lake.data.fred.series._categories.detail_1 is
'Third level; null where the path ends above it: the leaf is the last non-null';
comment on column lake.data.fred.series._categories.detail_2 is
'Fourth level; null where the path ends above it';
comment on column lake.data.fred.series._categories.detail_3 is
'Fifth level, mostly places under U.S. Regional Data; null on a shorter path';
comment on column lake.data.fred.series._categories.detail_4 is
'Sixth level; null on a shorter path';
comment on column lake.data.fred.series._categories.detail_5 is
'Seventh level; null on a shorter path';
comment on column lake.data.fred.series._categories.detail_6 is
'Eighth level; null on a shorter path';
comment on column lake.data.fred.series._categories.detail_7 is
'Ninth level, the deepest FRED''s tree goes; null on a shorter path';
comment on column lake.data.fred.series._categories.dd_effective_date is
'UTC date of dd_as_at_date: a catalog states no period, so this is no period';
comment on column lake.data.fred.series._categories.dd_as_at_date is
'When FRED generated the catalog page listing the filing; no history before it';
comment on column lake.data.fred.series._categories.dd_sourced_at is
'Names the catalog crawl that listed the filing, not a series pull or the build';
comment on table lake.data.fred.series._categories is
'Find where FRED files each series in its category tree

One row per catalog series and category it is in; scraped marks the lake''s
The path from the root reads across major, minor, then detail_1 to detail_7
A shorter path leaves the deeper levels null; the leaf is the last non-null one
To find series under a topic filter on a level, not id: id is the leaf only
Today''s filings from the latest catalog crawl; FRED keeps no filing history';

create table lake.data.fred.series._sources (
    series_id varchar not null,
    source_id bigint not null,
    scraped boolean not null,
    source_name varchar not null,
    source_link varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._sources.series_id is
'Repeats per co-source; joins series and observations only where scraped';
comment on column lake.data.fred.series._sources.source_id is
'Source key: group and join on it, not the name; raw.fred.catalog.sources.id';
comment on column lake.data.fred.series._sources.scraped is
'Filter true for series with values in observations; false: catalog only';
comment on column lake.data.fred.series._sources.source_name is
'Publisher to label or cite; some are people, written Last, First';
comment on column lake.data.fred.series._sources.source_link is
'Publisher''s website to read further; null where FRED omits it, never empty';
comment on column lake.data.fred.series._sources.dd_effective_date is
'UTC date of dd_as_at_date, as FRED states no period for a source';
comment on column lake.data.fred.series._sources.dd_as_at_date is
'Later Last-Modified of the catalog pages listing the series and the source';
comment on column lake.data.fred.series._sources.dd_sourced_at is
'The catalog crawl that listed both; never a series pull or the build';
comment on table lake.data.fred.series._sources is
'Find which agencies, firms or people publish a FRED series

One row per catalog series and source of its release; scraped marks the lake''s
A release can have co-sources, and FRED cannot say which one made a series
Count series with count(distinct series_id); join on source_id, never on name
Today''s sources only, from the latest catalog crawl: no history, so not as-of
The release is _catalog.release_id; its history, if scraped, is in _releases';

-- After the create: a table option names an existing table. As V17 for raw.fred.catalog: notes make a
-- default row group (122,880 rows) about 13 MB under snappy, near the Pages limit of 25 MiB once a file
-- overshoots its target by one; at 20,000 rows the largest is 2.2 MB under snappy.
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.fred.series', table_name => '_catalog'
);

comment on table lake.data.fred.series.series is
'Pick and label a FRED series held in the lake

One row per series in observations; values live there, labels and cadence here
Labels are current only: observations rows carry the units of their own vintage
Release history is in _releases; _categories, _sources, _fred_tags hold today''s
Covers scraped series only; _catalog lists all of FRED''s, scraped flags these
Popularity and last_updated are as of the latest pull, unsafe in backtests';
