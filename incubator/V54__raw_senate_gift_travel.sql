-- Travel paid for by others that Senators and Senate staff disclose under Senate Rule 35: the Secretary of the
-- Senate's index of it, and the filed forms as PDFs. A landing of filings is the whole index as it was on one day, for
-- the Senate drops a filing four years after it was received: what an earlier landing lists and a later one does not is
-- gone from the source.
create schema lake.raw.senate.gift_travel;

create table lake.raw.senate.gift_travel.filings (
    document_id varchar not null,
    last_name varchar not null,
    first_name varchar not null,
    office_name varchar not null,
    reporting_year integer not null,
    begin_travel_date date not null,
    end_travel_date date not null,
    date_received date not null,
    transaction_date date not null,
    pages integer not null,
    report_title varchar not null,
    doc_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.gift_travel');
create table lake.raw.senate.gift_travel.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.senate.gift_travel', table_name => 'documents'
);

comment on table lake.raw.senate.gift_travel.filings is
'Travel paid by others that Senators and Senate staff disclosed under Rule 35

One row per filing, a PDF: who travelled, for which office and when.
Neither sponsor, destination nor cost: they are in the PDF only.
A landing is the Senate''s whole index, giftrule.xml, as it was one day.
The Senate drops a filing four years after receipt: see older landings.
Every one kept: read the last dd_sourced_at';
comment on column lake.raw.senate.gift_travel.filings.document_id is
'doc_url between /media/ and .pdf; the key of documents';
comment on table lake.raw.senate.gift_travel.documents is
'The PDF of each filing as served, in parts of at most 4 MiB, a row each

Put content together in the order of part_no; sha256 is of the whole.
A document stays when the Senate drops its filing.
Read the last dd_sourced_at of each document_id';
