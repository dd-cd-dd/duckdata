-- The House's gift travel filings as the Clerk serves them: the yearly index files, the search page's result and the PDF
-- of each filing (docs/sourcing/house/GTF_gift_travel_filings.md). A cell is text, untrimmed, and '' where it is empty,
-- so no column is null.
create schema lake.raw.house.gift_travel;

-- `{year}Travel.xml` of each `{year}Travel.zip`, its elements in snake case; the TXT beside it says the same. A landing is
-- a file, `filename`, and `row_no` a row's place in it from 1.
create table lake.raw.house.gift_travel.yearly_index (
    filename varchar not null,
    row_no integer not null,
    doc_id varchar not null,
    filer_name varchar not null,
    member_name varchar not null,
    state varchar not null,
    district varchar not null,
    year varchar not null,
    destination varchar not null,
    filing_type varchar not null,
    departure_date varchar not null,
    return_date varchar not null,
    travel_sponsor varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The result of the search with no criteria, sorted by `doc_id`: the page's own order changes from one request to the
-- next. A landing is the whole result.
create table lake.raw.house.gift_travel.search_results (
    doc_id varchar not null,
    pdf_path varchar not null,
    member_name varchar not null,
    is_amendment boolean not null,
    filer_name varchar not null,
    destinations varchar[] not null,
    travel_dates varchar not null,
    travel_dates_sort varchar not null,
    sponsor varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.gift_travel');
create table lake.raw.house.gift_travel.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    part_no integer not null,
    parts integer not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.gift_travel', table_name => 'documents'
);

comment on table lake.raw.house.gift_travel.yearly_index is
'The Clerk''s yearly index files of gift travel filings, as published

One row per filing, but in the 2018 and 2019 files one per destination.
A withdrawn filing keeps a row, most of it '''', and has no PDF.
A landing is one file, landed again only when its rows have changed.
A filing over six years old leaves the file: older landings still have it.
A file the Clerk no longer offers stays current: search_results says what is.
Every one kept: read the last dd_sourced_at of each filename';
comment on table lake.raw.house.gift_travel.search_results is
'Every gift travel filing the Clerk''s search page lists

One row per filing; doc_id is that of yearly_index and documents.document_id.
pdf_path is gtimages/, ST (staff) or MT (mostly Members), the year and the PDF.
destinations are in the page''s order; yearly_index sorts and joins them.
A landing is the whole result, landed again only when it has changed.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.house.gift_travel.documents is
'The PDF of each gift travel filing, byte for byte, in parts of 4 MiB

One row per part: join the content of a document_id in the order of part_no.
bytes and sha256 are of the whole PDF; dd_as_at_date is its Last-Modified.
It lands once, and again only if the Clerk replaces it.
A PDF the Clerk has since removed stays here.
The run that landed it read the list in the last search_results by then: that
has an earlier dd_sourced_at where the list was unchanged, so join on doc_id.
Read the last dd_sourced_at of each document_id';
