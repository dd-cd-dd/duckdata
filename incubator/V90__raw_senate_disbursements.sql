-- The Report of the Secretary of the Senate: the Senate's receipts and expenditures since 1823. Four tables say what is
-- published, and land together: the Secretary's page of the reports since 2011, GPO's list of the Senate documents it has
-- scanned, with the older reports among them, and the record of each report's govinfo package and of its files. The files
-- are in documents: PDFs, the OCR of each scanned page, and a few cover pages.
create schema lake.raw.senate.disbursements;

create table lake.raw.senate.disbursements.report_files (
    package_id varchar not null,
    period varchar not null,
    details_url varchar not null,
    file_label varchar not null,
    url varchar not null,
    file_size varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.disbursements.senate_documents (
    browse_path varchar not null,
    row_no integer not null,
    package_id varchar not null,
    title varchar not null,
    document varchar not null,
    publish_date varchar not null,
    pdf_file varchar not null,
    pdf_size varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.disbursements.packages (
    package_id varchar not null,
    url varchar not null,
    mods varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.disbursements.package_files (
    package_id varchar not null,
    file_name varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    format_key varchar not null,
    format_note varchar not null,
    signer varchar,
    object_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.disbursements');
create table lake.raw.senate.disbursements.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.senate.disbursements', table_name => 'documents'
);

comment on table lake.raw.senate.disbursements.report_files is
'The reports since April 2011, as www.senate.gov lists them

One row per PDF: a report whole, and in its two printed parts.
A landing is the whole page, and lands when its rows change.
Older reports are not on the page: see senate_documents.
Read the last dd_sourced_at';
comment on column lake.raw.senate.disbursements.report_files.package_id is
'The govinfo package in url; the key of packages';
comment on column lake.raw.senate.disbursements.report_files.period is
'As written: April 1, 2026 to September 30, 2026';
comment on column lake.raw.senate.disbursements.report_files.file_label is
'As written: Full Report, Part I or Part II';
comment on column lake.raw.senate.disbursements.report_files.file_size is
'As written, rounded: 12 MB. The bytes are in package_files';
comment on table lake.raw.senate.disbursements.senate_documents is
'All numbered Senate documents on govinfo since 1817, as GPO lists them

One row per PDF, which is a package, or a part of a recent one: documents,
miscellaneous and executive documents.
The Secretary''s reports are the rows whose package_id is in packages.
The others are kept so that a report under another title can be found.
A landing is the whole list, and lands when it changes.
Read the last dd_sourced_at';
comment on column lake.raw.senate.disbursements.senate_documents.browse_path is
'Where the list has it: Congress, kind (SDOC, SMDOC, SEDOC), numbers';
comment on column lake.raw.senate.disbursements.senate_documents.row_no is
'Its place in browse_path, from 1';
comment on column lake.raw.senate.disbursements.senate_documents.package_id is
'SERIALSET- for a scan, CDOC- for a document made digital; the key of packages';
comment on column lake.raw.senate.disbursements.senate_documents.title is
'As written: for a scan the title, a semicolon, and the volume';
comment on column lake.raw.senate.disbursements.senate_documents.document is
'As written: the document number and the title, S. Doc. 98-28 - Report of ...';
comment on column lake.raw.senate.disbursements.senate_documents.publish_date is
'As written: March 31, 1984';
comment on column lake.raw.senate.disbursements.senate_documents.pdf_file is
'Unique here; below https://www.govinfo.gov/content/pkg/';
comment on column lake.raw.senate.disbursements.senate_documents.pdf_size is
'As written, rounded, some with a D before the number';
comment on table lake.raw.senate.disbursements.packages is
'Each report on govinfo: one package, its MODS record as sent

GPO-CDOC-: the signed report, since 2011.
CDOC-: the same document in the series of Congress, for some.
SERIALSET-: scans of the bound volumes, 1823 to 1994.
Read the last dd_sourced_at of each package_id';
comment on column lake.raw.senate.disbursements.packages.mods is
'XML: title with the period, document number, dates, pages, part titles';
comment on table lake.raw.senate.disbursements.package_files is
'Every file of each package, with its size and SHA-256

One row per file, from the PREMIS record: the PDF, and of a scan also
the OCR (ALTO XML) and a thumbnail (GIF) of each page.
All but the thumbnails are in documents.
Read the last dd_sourced_at of each package_id';
comment on column lake.raw.senate.disbursements.package_files.file_name is
'Unique in govinfo; also the document_id in documents';
comment on column lake.raw.senate.disbursements.package_files.sha256 is
'As GPO states it; a file is in documents only if it has this hash';
comment on column lake.raw.senate.disbursements.package_files.format_key is
'PRONOM key: fmt/276 is PDF 1.7';
comment on column lake.raw.senate.disbursements.package_files.signer is
'Who signed the file; null for a file without a signature';
comment on column lake.raw.senate.disbursements.package_files.object_id is
'GPO''s id of this version of the file';
comment on table lake.raw.senate.disbursements.documents is
'The files as served, in parts of at most 4 MiB, a row each

Put content together in the order of part_no; sha256 is of the whole.
document_id is a file_name of package_files, or report_secsen.htm,
the page that report_files is read from.
text/xml is the OCR of one page of a scan, in ALTO, with the place and
the confidence of each word. The numbers in the names are of the
volume''s images, without a gap: the first is that of page 1 of the PDF.
Read the last dd_sourced_at of each document_id';
