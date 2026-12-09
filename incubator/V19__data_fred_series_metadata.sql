-- The FRED series metadata tables beside V18's observations (docs/knowledge-base/fred/series/clean_tables.md),
-- flat and keyed by series_id first, each named with a leading underscore: _series one row per series,
-- _releases one per release interval, _categories one per category filing (its path from the root over
-- fixed level columns), _sources one per source of the current release, _fred_tags one per FRED tag.
-- Each create is followed by its comments, as V18's.
-- Inlining off before the creates: _series.dd_tags is a varchar[], dd_flock cannot publish an inlined
-- LIST column, and a table-level option set after the create still leaves an inlined table
-- (lake-patterns.md)
call lake.set_option('data_inlining_row_limit', 0, schema => 'data.fred.series');

create table lake.data.fred.series._series (
    series_id varchar not null,
    title varchar not null,
    units varchar not null,
    units_short varchar not null,
    frequency varchar not null,
    frequency_short varchar not null,
    seasonal_adjustment varchar not null,
    seasonal_adjustment_short varchar not null,
    observation_start date not null,
    observation_end date not null,
    first_date date not null,
    last_date date not null,
    latest_values bigint not null,
    publications bigint not null,
    last_publication date,
    publication_periodicity varchar not null,
    last_updated timestamptz not null,
    popularity bigint not null,
    group_popularity bigint not null,
    notes varchar,
    dd_tags varchar[] not null,
    as_at_basis varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._series.series_id is
'Join key to observations and every _ table; unique here, the build asserts it';
comment on column lake.data.fred.series._series.title is
'Current title only; DISCONTINUED in it is FRED''s own word, not a lake flag';
comment on column lake.data.fred.series._series.units is
'Current units only; older observations may be in others, see their units';
comment on column lake.data.fred.series._series.units_short is
'Compact current units for chart axes; older observations may differ';
comment on column lake.data.fred.series._series.frequency is
'Spacing of observation dates; how often data lands: publication_periodicity';
comment on column lake.data.fred.series._series.frequency_short is
'Code to filter on by spacing; not how often new values are published';
comment on column lake.data.fred.series._series.seasonal_adjustment is
'Compare like with like, SA to SA; current only, older rows may differ';
comment on column lake.data.fred.series._series.seasonal_adjustment_short is
'Short SA or NSA code to filter on; current only, older rows may differ';
comment on column lake.data.fred.series._series.observation_start is
'FRED''s start; earlier than first_date where the leading values are null';
comment on column lake.data.fred.series._series.observation_end is
'FRED''s end as of the pull; a gap from last_date flags drift';
comment on column lake.data.fred.series._series.first_date is
'Start of usable history in the lake: the first latest non-null value';
comment on column lake.data.fred.series._series.last_date is
'Last period with a value today; ends early where FRED withdrew the tail';
comment on column lake.data.fred.series._series.latest_values is
'Non-null latest values; size a series or spot gaps without scanning rows';
comment on column lake.data.fred.series._series.publications is
'Days a vintage landed after ALFRED''s first; 0 if none; not rows of _releases';
comment on column lake.data.fred.series._series.last_publication is
'Last such day, a Chicago date; null if none: use dd_as_at_date to spot dead';
comment on column lake.data.fred.series._series.publication_periodicity is
'Publication cadence, not observation spacing; a heuristic, none under two';
comment on column lake.data.fred.series._series.last_updated is
'Spots stale series; FRED''s stamp as of the pull, unsafe in backtests';
comment on column lake.data.fred.series._series.popularity is
'Ranks series by FRED usage, 0 to 100, to pick headline ones; as of the pull';
comment on column lake.data.fred.series._series.group_popularity is
'Ranks the concept across its SA and NSA variants; as of the catalog crawl';
comment on column lake.data.fred.series._series.notes is
'FRED''s current notes, defining the series and its breaks; null where none';
comment on column lake.data.fred.series._series.dd_tags is
'Our own tags, always [] for now; a tag written by hand is erased by a build';
comment on column lake.data.fred.series._series.as_at_basis is
'Says if dd_as_at_date is a true vintage or only an upper bound; check it';
comment on column lake.data.fred.series._series.dd_effective_date is
'Last period FRED dates; past last_date where the last value was withdrawn';
comment on column lake.data.fred.series._series.dd_as_at_date is
'Latest publication of any value; bound it so backtests see no later data';
comment on column lake.data.fred.series._series.dd_sourced_at is
'Last scrape run that downloaded a value; not the later metadata pull';
comment on table lake.data.fred.series._series is
'Pick and label a FRED series held in the lake

One row per series in observations; values live there, labels and cadence here
Labels are current only: observations rows carry the units of their own vintage
Release history is in _releases; _categories, _sources, _fred_tags hold today''s
Covers only series scraped, not FRED''s catalog; browse raw.fred.catalog for more
Popularity and last_updated are as of the latest pull, unsafe in backtests';

create table lake.data.fred.series._releases (
    series_id varchar not null,
    realtime_start date,
    realtime_end date,
    current boolean not null,
    release_id bigint not null,
    release_name varchar not null,
    release_link varchar,
    release_notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._releases.series_id is
'Series the release carried; joins observations and the other _ tables';
comment on column lake.data.fred.series._releases.realtime_start is
'First day the release carried it; null only where ALFRED lacks the series';
comment on column lake.data.fred.series._releases.realtime_end is
'Last day, inclusive; 9999-12-31 or null on today''s row, so filter current';
comment on column lake.data.fred.series._releases.current is
'Filter true for today''s release: one row per series, the build asserts it';
comment on column lake.data.fred.series._releases.release_id is
'FRED''s release id; joins raw.fred.catalog.releases.id, which is today''s only';
comment on column lake.data.fred.series._releases.release_name is
'Name as it was then; a rename starts a new row for the same release_id';
comment on column lake.data.fred.series._releases.release_link is
'Release page as it was over the interval; null where FRED omits it';
comment on column lake.data.fred.series._releases.release_notes is
'Release notes as they were then; a change starts a new row, null if omitted';
comment on column lake.data.fred.series._releases.dd_effective_date is
'Only the UTC day of dd_as_at_date: rows date no period; use realtime_start';
comment on column lake.data.fred.series._releases.dd_as_at_date is
'When FRED generated the release response; never a vintage, so no as-of use';
comment on column lake.data.fred.series._releases.dd_sourced_at is
'The pull that wrote these rows; each pull replaces them, so it shows staleness';
comment on table lake.data.fred.series._releases is
'Which FRED release carried a series, today and before

One row per series and realtime interval; a rename or new notes adds a row
Filter current for today''s release: exactly one row per series, dated or not
As of day D take realtime_start <= D <= realtime_end; else the earliest row
Series ALFRED lacks have one row with null realtime dates, still current
Lineage is the metadata pull''s, never a vintage: bound backtests by realtime';

create table lake.data.fred.series._categories (
    series_id varchar not null,
    id bigint not null,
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
'Join key to observations and the other _ tables; repeats once per category';
comment on column lake.data.fred.series._categories.id is
'Category the series is filed in, FRED''s category id; names repeat, ids never';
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

One row per series and category it is filed in directly; a series can have many
The path from the root reads across major, minor, then detail_1 to detail_7
A shorter path leaves the deeper levels null; the leaf is the last non-null one
To find series under a topic filter on a level, not id: id is the leaf only
Today''s filings from the latest catalog crawl; FRED keeps no filing history';

create table lake.data.fred.series._sources (
    series_id varchar not null,
    source_id bigint not null,
    source_name varchar not null,
    source_link varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._sources.series_id is
'Series key: joins observations and the other _ tables; repeats per co-source';
comment on column lake.data.fred.series._sources.source_id is
'Source key: group and join on it, not the name; raw.fred.catalog.sources.id';
comment on column lake.data.fred.series._sources.source_name is
'Publisher to label or cite; some are people, written Last, First';
comment on column lake.data.fred.series._sources.source_link is
'Publisher''s website to read further; null where FRED omits it, never empty';
comment on column lake.data.fred.series._sources.dd_effective_date is
'UTC date of dd_as_at_date, as FRED states no period for a source';
comment on column lake.data.fred.series._sources.dd_as_at_date is
'Later Last-Modified of the release pull and catalog page linking the source';
comment on column lake.data.fred.series._sources.dd_sourced_at is
'Later run start of the two pulls joined: catalog crawl or series release pull';
comment on table lake.data.fred.series._sources is
'Find which agencies, firms or people publish a FRED series

One row per series and source of its current release; most series have one
A release can have co-sources, and FRED cannot say which one made a series
Count series with count(distinct series_id); join on source_id, never on name
Today''s sources only, from the latest catalog crawl: no history, so not as-of
The release itself is the current row of _releases, by series_id';

create table lake.data.fred.series._fred_tags (
    series_id varchar not null,
    group_id varchar not null,
    name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.fred.series._fred_tags.series_id is
'Join key to _series and observations; a series has several tags here';
comment on column lake.data.fred.series._fred_tags.group_id is
'Kind of tag: freq gen geo geot rls seas src; cc is the licence class';
comment on column lake.data.fred.series._fred_tags.name is
'The tag, lowercase, unique per series; match whole names, e.g. discontinued';
comment on column lake.data.fred.series._fred_tags.dd_effective_date is
'Only the UTC day of dd_as_at_date, as tags name no period of their own';
comment on column lake.data.fred.series._fred_tags.dd_as_at_date is
'When FRED served the tags; it keeps no tag history, so none known before';
comment on column lake.data.fred.series._fred_tags.dd_sourced_at is
'The pull that fetched the tags; each pull replaces them, so it shows staleness';
comment on table lake.data.fred.series._fred_tags is
'Find FRED series by place, source, topic or licence

FRED''s own tags: one row per tag of a series, several each
group_id is the kind; the cc tag is the licence: at most one, absent on some
Filter to the tags wanted before joining on series_id, or rows multiply
Today''s tags only: FRED keeps no history, so an as-of query finds none earlier
Tags of our own are dd_tags in _series';
