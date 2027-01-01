-- The House's printed reports of what it paid and to whom, 1823 to 1994, that GPO has scanned: those of the Clerk and the
-- other officers, in the Congressional Serial Set, and the committee prints of fiscal 1962 to 1969
-- (docs/sourcing/house/SDS_disbursement_scans.md).
create schema lake.raw.house.disbursement_scans;

-- The packages of the series in the pages of GPO's browse tree, text as sent and '' where GPO gives none. A landing is the
-- whole list. `browse_path` is the branch and `row_no` the place in it, from 1.
create table lake.raw.house.disbursement_scans.listing (
    browse_path varchar not null,
    row_no integer not null,
    package_id varchar not null,
    title varchar not null,
    browse_line1 varchar not null,
    browse_line2 varchar not null,
    publish_date varchar not null,
    pdf_file varchar not null,
    pdf_size varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The MODS record of each package, whole in `mods`, and the fields every record has. A landing is a package.
create table lake.raw.house.disbursement_scans.packages (
    package_id varchar not null,
    collection_code varchar not null,
    doc_class varchar not null,
    title varchar not null,
    date_issued date not null,
    page_extent varchar not null,
    date_ingested date not null,
    record_change_date date not null,
    mods varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Each file GPO serves of a package, from its PREMIS record: the PDF, and for each page its text and, in the Serial Set, a
-- thumbnail. A landing is a package's.
create table lake.raw.house.disbursement_scans.files (
    package_id varchar not null,
    file_name varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.disbursement_scans');
create table lake.raw.house.disbursement_scans.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.disbursement_scans', table_name => 'documents'
);

comment on table lake.raw.house.disbursement_scans.listing is
'GPO''s list of the House''s printed disbursement reports

One row per package, the scan of one printed report.
pdf_size is as GPO writes it, with a D before a size of 200 MB and more.
A landing is the whole list, landed again only when it has changed.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.house.disbursement_scans.packages is
'GPO''s catalogue record of each scanned report, one row per package

mods is the MODS XML as sent; the other columns are taken from it.
date_issued is as GPO dates the report: January 1 for some of which it
knows the year alone, and for a committee print the first day of the period
it covers; dd_effective_date is then the day after that period.
dd_as_at_date is the record''s Last-Modified.
A landing is one package, landed again only when GPO has changed it.
Every one kept: read the last dd_sourced_at of each package_id';
comment on table lake.raw.house.disbursement_scans.files is
'Every file GPO serves of each scanned report, with its size and SHA-256

One row per file, from the package''s PREMIS record. file_name is the
document_id of documents, which holds all but the thumbnails (image/gif).
The n-th text/xml file by name is the text of the n-th page of the PDF.
A landing is one package''s files, with its row of packages.
Every one kept: read the last dd_sourced_at of each package_id';
comment on table lake.raw.house.disbursement_scans.documents is
'The PDF of each scanned report and GPO''s text of each page, as served

document_id is the file''s name, as in files.file_name.
A PDF holds the page images and their text; a text/xml is one page''s text in
ALTO, each word with its place and how sure the recognition was of it.
A package''s page texts land together, often after its PDF. Those in files
and not here by document_id and sha256 are still to come.
One row per part of 4 MiB: join the content of a document_id by part_no.
bytes and sha256 are of the whole file, and are those GPO states.
It lands once, and again only if GPO replaces it.
Read the last dd_sourced_at of each document_id';
