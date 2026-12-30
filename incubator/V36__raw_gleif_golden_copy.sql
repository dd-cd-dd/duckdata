-- GLEIF is a new source: its raw parent, and the Golden Copy: the three files GLEIF cuts together three times a day.
create schema lake.raw.gleif;
create schema lake.raw.gleif.golden_copy;
-- A publish is 0.76 GB of zstd at level 12, against 0.96 GB at the default. A lei2 row is 4.5 KB of JSON, so a row group of
-- the default 122,880 rows would pass the 25 MiB a published file may have. Before the creates, as V25 does.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.gleif.golden_copy');
call lake.set_option('parquet_compression_level', '12', schema => 'raw.gleif.golden_copy');
call lake.set_option('parquet_row_group_size', '20000', schema => 'raw.gleif.golden_copy');

-- One column per top-level member of the record, lowercased. A member that is one text is that text, any other its JSON as
-- published, where text is {"$": "..."} and an attribute "@name". Null: the record has no such member.
create table lake.raw.gleif.golden_copy.lei2 (
    lei varchar not null,
    entity json not null,
    registration json not null,
    extension json,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.golden_copy.rr (
    relationship json not null,
    registration json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.golden_copy.repex (
    lei varchar not null,
    exceptioncategory varchar not null,
    exceptionreason json not null,
    exceptionreference json,
    extension json,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.gleif.golden_copy.lei2 is
'Level 1: every LEI and the entity it names, as published

One row per LEI, whatever its status, in its latest version.
entity->>''/LegalName/$'' is a legal name.
A landing is one publish, with rr and repex of the same
Every one kept: last dd_sourced_at of the latest dd_as_at_date';
comment on table lake.raw.gleif.golden_copy.rr is
'Level 2: who consolidates, manages or feeds whom

One row per child, parent and relationship type, all three in
relationship; registration is the record''s own status and dates.
A landing is one publish, with lei2 and repex of the same
Every one kept: last dd_sourced_at of the latest dd_as_at_date';
comment on table lake.raw.gleif.golden_copy.repex is
'Level 2: why an entity reports no parent, as published

One row per LEI and exceptioncategory (direct or ultimate).
The source gives an exception no date and no status.
A landing is one publish, with lei2 and rr of the same
Every one kept: last dd_sourced_at of the latest dd_as_at_date';
