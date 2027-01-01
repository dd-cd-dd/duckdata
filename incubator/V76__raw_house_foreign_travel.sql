-- The House's reports of official foreign travel, as the Clerk offers them file by file and as they stand in the
-- Congressional Record at the Government Publishing Office (docs/sourcing/house/FTR_foreign_travel_reports.md).
create schema lake.raw.house.foreign_travel;

-- One row per year and quarter of the Clerk's form: the search made of it and how many reports it lists. A landing is the
-- whole form.
create table lake.raw.house.foreign_travel.searches (
    year varchar not null,
    quarter varchar not null,
    quarter_name varchar not null,
    message varchar not null,
    reports integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per report those searches list. A landing is all of them.
create table lake.raw.house.foreign_travel.search_results (
    year varchar not null,
    quarter varchar not null,
    row_no integer not null,
    report_date varchar not null,
    pdf_href varchar,
    txt_href varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per section of the Congressional Record that a search of govinfo found. A landing is every year's searches.
create table lake.raw.house.foreign_travel.record_sections (
    search varchar not null,
    year varchar not null,
    title varchar not null,
    package_id varchar not null,
    granule_id varchar,
    collection_code varchar not null,
    line1 varchar not null,
    line2 varchar not null,
    url varchar not null,
    pdf_file varchar,
    pdf_size varchar,
    html_file varchar,
    html_size varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per text file, whole. A landing is a file, `filename`.
create table lake.raw.house.foreign_travel.report_texts (
    filename varchar not null,
    url varchar not null,
    media_type varchar not null,
    encoding varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    content varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.foreign_travel');
create table lake.raw.house.foreign_travel.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.foreign_travel', table_name => 'documents'
);

comment on table lake.raw.house.foreign_travel.searches is
'Every year and quarter the Clerk''s foreign travel form offers, and its search

One row per year and quarter in which reports were printed, not travelled in.
reports is how many rows of search_results the search has; where 0, message is
what the page says instead.
A landing is the whole form, read oldest quarter first, the last two years
twice; it lands with search_results.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.house.foreign_travel.search_results is
'Every foreign travel report the Clerk offers, and the links to its files

One row per day on which the Congressional Record printed such reports.
pdf_href and txt_href are relative to https://disclosures-clerk.house.gov/ and
end in documents.document_id and report_texts.filename: null where the page
says Not available, '''' where its link leads nowhere.
Days are missing: record_sections has reports that the Clerk does not list.
Every landing kept: read the last dd_sourced_at';
comment on table lake.raw.house.foreign_travel.record_sections is
'Sections of the Congressional Record with House foreign travel reports

One row per section that a search of govinfo.gov found, of the year searched.
search: daily is the daily edition, from 1994; bound the scanned bound one, 1959
to 1995, where a section is a whole day, a day of the House, the Senate or the
Extensions of Remarks, an index or, with no granule_id, a volume.
Only House of Representatives: <day> of the bound edition is landed as a file. A
section may hold the words and no report: some bound ones do.
line1 and line2 are the citation and the date of issue as the site shows them; of
the bound edition that is the last day of the volume. pdf_file and html_file are
null where there is no such file, and end in documents.document_id and
report_texts.filename.
Every landing kept: read the last dd_sourced_at';
comment on table lake.raw.house.foreign_travel.report_texts is
'The text of each foreign travel report, as served, a file to a row

2025q1jan15.txt is the Clerk''s copy of a day''s reports, and
CREC-2025-01-15-pt1-PgH181-2.htm the Record''s own, HTML around plain text.
The Clerk''s copies of some years are cut at a column: prefer the Record''s.
content encoded again in encoding is the file byte for byte, as sha256 and bytes
are of it, line ends and any byte order mark included.
A file lands once, and again only where its bytes change.
Read the last dd_sourced_at of each filename';
comment on table lake.raw.house.foreign_travel.documents is
'The PDFs of the foreign travel reports, byte for byte, in parts of 4 MiB

One row per part: join the content of a document_id in the order of part_no.
2025q1jan15.pdf is the Clerk''s, CREC-... the daily Record''s pages and
GPO-CRECB-... a whole day of the House scanned from the bound Record, the only
copy of the reports of 1959 to 1993.
A PDF lands once, and again only where its bytes change.
Read the last dd_sourced_at of each document_id';
