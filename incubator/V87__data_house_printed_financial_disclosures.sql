-- The printed volumes of Members' financial disclosure reports, 1982 to 1991, cleaned: what
-- `dd-clean house build printed_financial_disclosures` writes from raw.house.printed_financial_disclosures. The tables
-- are those of V86. See docs/knowledge-base/house/printed_financial_disclosures/clean_tables.md.
create schema lake.data.house.printed_financial_disclosures;

call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.printed_financial_disclosures');

create table lake.data.house.printed_financial_disclosures.volumes (
    package_id varchar not null,
    collection_code varchar not null,
    title varchar not null,
    volume_no integer,
    volume_count integer,
    period_start date not null,
    period_end date not null,
    period_basis varchar not null,
    period_source varchar not null,
    congress integer not null,
    session integer not null,
    citation varchar not null,
    document_kind_code varchar not null,
    document_kind_name varchar not null,
    document_no integer not null,
    serial_set_no varchar not null,
    serial_set_title varchar not null,
    committee_name varchar,
    issue_date date not null,
    issue_date_basis varchar not null,
    title_date date,
    page_count integer not null,
    pdf_page_count integer,
    is_listed boolean not null,
    is_pdf_landed boolean not null,
    are_page_texts_landed boolean not null,
    page_texts_landed integer not null,
    text_page_share double,
    garbled_word_share double,
    mean_confidence double,
    pdf_document_id varchar not null,
    pdf_url varchar not null,
    pdf_bytes bigint not null,
    details_url varchar not null,
    ingested_date date not null,
    record_changed_date date not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.volumes is
'Volumes of Members'' financial disclosure reports, 1982-1991

One row per volume scanned: package_id. Its text is in pages.
Which Member a page is of has to be read on the page.
There are gaps: no 1983, 1986 or 1990, and only one volume each of
1987 to 1989 and of 1991.
Read garbled_word_share before a search.';
comment on column lake.data.house.printed_financial_disclosures.volumes.package_id is
'govinfo package; joins every other table here';
comment on column lake.data.house.printed_financial_disclosures.volumes.collection_code is
'SERIALSET: the Congressional Serial Set';
comment on column lake.data.house.printed_financial_disclosures.volumes.title is
'As GPO catalogues it, with what the House did with it';
comment on column lake.data.house.printed_financial_disclosures.volumes.volume_no is
'Which volume of the year''s, by the title. Null where it does not say';
comment on column lake.data.house.printed_financial_disclosures.volumes.volume_count is
'Volumes the title says the year has. Null where it does not say';
comment on column lake.data.house.printed_financial_disclosures.volumes.period_start is
'First day the reports are of';
comment on column lake.data.house.printed_financial_disclosures.volumes.period_end is
'Last day the reports are of';
comment on column lake.data.house.printed_financial_disclosures.volumes.period_basis is
'How the period is stated: dates, both days';
comment on column lake.data.house.printed_financial_disclosures.volumes.period_source is
'title, or catalogue: GPO''s contents list of the bound volume';
comment on column lake.data.house.printed_financial_disclosures.volumes.congress is
'Congress it was printed for';
comment on column lake.data.house.printed_financial_disclosures.volumes.session is
'Session of the Congress';
comment on column lake.data.house.printed_financial_disclosures.volumes.citation is
'H. Doc. 99-76; two volumes of a year share it';
comment on column lake.data.house.printed_financial_disclosures.volumes.document_kind_code is
'HDOC';
comment on column lake.data.house.printed_financial_disclosures.volumes.document_kind_name is
'House Document';
comment on column lake.data.house.printed_financial_disclosures.volumes.document_no is
'Number of the House Document in its Congress';
comment on column lake.data.house.printed_financial_disclosures.volumes.serial_set_no is
'Bound volume of the Serial Set';
comment on column lake.data.house.printed_financial_disclosures.volumes.serial_set_title is
'That volume''s name';
comment on column lake.data.house.printed_financial_disclosures.volumes.committee_name is
'Committee it was referred to. Null where GPO names none';
comment on column lake.data.house.printed_financial_disclosures.volumes.issue_date is
'GPO''s date of issue: see issue_date_basis';
comment on column lake.data.house.printed_financial_disclosures.volumes.issue_date_basis is
'day; year: only the year is known, the date is January 1';
comment on column lake.data.house.printed_financial_disclosures.volumes.title_date is
'Day the House took it up, in the title. Null where it has none';
comment on column lake.data.house.printed_financial_disclosures.volumes.page_count is
'Pages, as the catalogue and the page texts agree';
comment on column lake.data.house.printed_financial_disclosures.volumes.pdf_page_count is
'Pages in the PDF, which should be as many. Null until it lands';
comment on column lake.data.house.printed_financial_disclosures.volumes.is_listed is
'Whether GPO''s list still has it';
comment on column lake.data.house.printed_financial_disclosures.volumes.is_pdf_landed is
'Whether the lake has the PDF, as GPO now records it: pages has its text';
comment on column lake.data.house.printed_financial_disclosures.volumes.are_page_texts_landed is
'Whether scanned_pages has every page';
comment on column lake.data.house.printed_financial_disclosures.volumes.page_texts_landed is
'Pages that scanned_pages has: 0 to page_count';
comment on column lake.data.house.printed_financial_disclosures.volumes.text_page_share is
'Share of the PDF''s pages with any text. Null until it lands';
comment on column lake.data.house.printed_financial_disclosures.volumes.garbled_word_share is
'Share of its words no one would write. Null until it lands or without words';
comment on column lake.data.house.printed_financial_disclosures.volumes.mean_confidence is
'How sure GPO''s program was of its words, 0 to 1. Null until page texts land';
comment on column lake.data.house.printed_financial_disclosures.volumes.pdf_document_id is
'File name of the PDF; joins documents and pages';
comment on column lake.data.house.printed_financial_disclosures.volumes.pdf_url is
'The PDF on govinfo';
comment on column lake.data.house.printed_financial_disclosures.volumes.pdf_bytes is
'Size of the PDF';
comment on column lake.data.house.printed_financial_disclosures.volumes.details_url is
'Its page on govinfo';
comment on column lake.data.house.printed_financial_disclosures.volumes.ingested_date is
'Day GPO took the scan in';
comment on column lake.data.house.printed_financial_disclosures.volumes.record_changed_date is
'Day GPO last changed the record, as the record says';
comment on column lake.data.house.printed_financial_disclosures.volumes.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.volumes.dd_as_at_date is
'When GPO last changed the package''s catalogue record';
comment on column lake.data.house.printed_financial_disclosures.volumes.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.files (
    document_id varchar not null,
    package_id varchar not null,
    file_kind varchar not null,
    page_no integer,
    volume_image_no integer,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    is_landed boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.files is
'Every file GPO has of the volumes, with size and hash

One row per file: document_id. The PDF of each package, and of each page
its machine-read text and a thumbnail.
For where a file is and whether the lake has it.
Thumbnails are never landed: open url.';
comment on column lake.data.house.printed_financial_disclosures.files.document_id is
'File name, unique on govinfo';
comment on column lake.data.house.printed_financial_disclosures.files.package_id is
'govinfo package it is in';
comment on column lake.data.house.printed_financial_disclosures.files.file_kind is
'pdf, page text or page thumbnail';
comment on column lake.data.house.printed_financial_disclosures.files.page_no is
'Page of the PDF, from 1. Null for a PDF';
comment on column lake.data.house.printed_financial_disclosures.files.volume_image_no is
'Number of the page''s image in the bound volume. Null for a PDF';
comment on column lake.data.house.printed_financial_disclosures.files.url is
'The file on govinfo';
comment on column lake.data.house.printed_financial_disclosures.files.media_type is
'application/pdf, text/xml or image/gif';
comment on column lake.data.house.printed_financial_disclosures.files.bytes is
'Size of the file';
comment on column lake.data.house.printed_financial_disclosures.files.sha256 is
'Hash of the file, as GPO states it';
comment on column lake.data.house.printed_financial_disclosures.files.is_landed is
'Whether the lake has the file, as GPO now records it';
comment on column lake.data.house.printed_financial_disclosures.files.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.files.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.files.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.listing (
    package_id varchar not null,
    title varchar not null,
    browse_line1 varchar not null,
    browse_line2 varchar not null,
    publish_date date not null,
    pdf_url varchar not null,
    pdf_mib double not null,
    browse_path varchar not null,
    browse_row_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.listing is
'GPO''s list of the volumes, as its browse page words it

One row per package: package_id. volumes has the same from the catalogue
record, and is the one to read.
For the heading and caption GPO shows, and where in its tree they are.';
comment on column lake.data.house.printed_financial_disclosures.listing.package_id is
'govinfo package; joins volumes';
comment on column lake.data.house.printed_financial_disclosures.listing.title is
'As listed: ends with the Serial Set volume, after a semicolon';
comment on column lake.data.house.printed_financial_disclosures.listing.browse_line1 is
'Heading shown: citation and title, cut at about 200 characters';
comment on column lake.data.house.printed_financial_disclosures.listing.browse_line2 is
'Caption shown: Serial Set volume, committee, date';
comment on column lake.data.house.printed_financial_disclosures.listing.publish_date is
'GPO''s date of issue: issue_date in volumes';
comment on column lake.data.house.printed_financial_disclosures.listing.pdf_url is
'The PDF on govinfo';
comment on column lake.data.house.printed_financial_disclosures.listing.pdf_mib is
'Size of the PDF in MiB, as listed: rounded to a tenth of its unit';
comment on column lake.data.house.printed_financial_disclosures.listing.browse_path is
'Where GPO''s list has it: Congress, kind, range of numbers';
comment on column lake.data.house.printed_financial_disclosures.listing.browse_row_no is
'Its place there, from 1';
comment on column lake.data.house.printed_financial_disclosures.listing.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.listing.dd_as_at_date is
'When GPO''s list was read: it says no more';
comment on column lake.data.house.printed_financial_disclosures.listing.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.catalogue_fields (
    package_id varchar not null,
    field_no integer not null,
    field_path varchar not null,
    field_position varchar not null,
    attribute varchar,
    value varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.catalogue_fields is
'GPO''s catalogue record of every package, field by field

One row per value of the MODS XML: (package_id, field_no).
For what volumes leaves out: subjects, notes, library identifiers,
other titles. Filter field_path and attribute.';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.package_id is
'govinfo package; joins volumes';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.field_no is
'Place of the value in the record, from 1';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.field_path is
'Element below mods, by name: relatedItem/titleInfo/title';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.field_position is
'The same numbered, to tell repeats: relatedItem[3]/titleInfo[1]/title[1]';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.attribute is
'Attribute the value is of. Null for the element''s text';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.value is
'As sent, without the spaces around it';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.dd_as_at_date is
'When GPO last changed the package''s catalogue record';
comment on column lake.data.house.printed_financial_disclosures.catalogue_fields.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.scanned_pages (
    document_id varchar not null,
    package_id varchar not null,
    pdf_document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    word_count integer not null,
    mean_confidence double,
    width_px integer not null,
    height_px integer not null,
    ocr_software varchar not null,
    ocr_date date,
    image_file varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.scanned_pages is
'The machine-read text of each page, where it has landed

One row per page: (package_id, page_no) or document_id.
pages has the same reading out of the PDF, which as a rule lands sooner.
For how sure the program was, and for columns of figures: scanned_words.';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.document_id is
'File the text is from; joins files and scanned_words';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.package_id is
'govinfo package; joins volumes';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.pdf_document_id is
'PDF of the scan; joins, with page_no, pages';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.page_no is
'Page of the PDF, from 1';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.page_text is
'A line per line read, a blank one between blocks; '''' if nothing was read';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.word_count is
'Words read; 0 for a blank page or one taken for a picture';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.mean_confidence is
'Mean of scanned_words.confidence, 0 to 1. Null where no word was read';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.width_px is
'Width of the page image';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.height_px is
'Height of the page image';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.ocr_software is
'What read the page, with its version';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.ocr_date is
'Day it was read. Null where the file does not say';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.image_file is
'Image it was read from, as the file names it. Null where it does not';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.scanned_pages.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.scanned_words (
    document_id varchar not null,
    package_id varchar not null,
    page_no integer not null,
    word_no integer not null,
    line_box_no integer not null,
    word varchar not null,
    left_px integer not null,
    top_px integer not null,
    width_px integer not null,
    height_px integer not null,
    confidence double not null,
    style varchar,
    hyphen_part integer,
    whole_word varchar,
    has_hyphen boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.scanned_words is
'Each word of the pages, with its place on the page

One row per word: (document_id, word_no). Filter package_id and page_no.
To put the columns of a table together again: words of one printed row
have about the same top_px, those of one column the same left_px.';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.document_id is
'File the word is from; joins scanned_pages';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.package_id is
'govinfo package; joins volumes';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.page_no is
'Page of the PDF, from 1';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.word_no is
'Place of the word in the file, from 1: block by block, not row by row';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.line_box_no is
'Line it is in: box_no in scanned_layout';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.word is
'As read, marks included';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.left_px is
'Left edge, from the left of the page';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.top_px is
'Top edge, from the top of the page';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.width_px is
'Width of the word';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.height_px is
'Height of the word';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.confidence is
'How sure the software was, 0 to 1';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.style is
'subscript, superscript and the like. Null for plain';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.hyphen_part is
'1 or 2: half of a word broken over two lines. Null for a whole word';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.whole_word is
'The broken word put together. Null for a whole word';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.has_hyphen is
'Whether a hyphen follows at the line''s end; word is without it';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.scanned_words.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.scanned_layout (
    document_id varchar not null,
    package_id varchar not null,
    page_no integer not null,
    box_no integer not null,
    parent_box_no integer,
    box_kind varchar not null,
    block_type varchar,
    language varchar,
    is_corrected boolean not null,
    left_px integer not null,
    top_px integer not null,
    width_px integer not null,
    height_px integer not null,
    polygon varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.scanned_layout is
'The boxes of the pages: blocks, lines, rules

One row per box: (document_id, box_no). Filter package_id and page_no.
For the parts of a page that are no word: a graphic is mostly a rule
between columns or rows, an illustration often a page not read as text.';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.document_id is
'File the box is from; joins scanned_pages';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.package_id is
'govinfo package; joins volumes';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.page_no is
'Page of the PDF, from 1';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.box_no is
'Place of the box in the file, from 1; a box comes before those in it';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.parent_box_no is
'Box it is in. Null for the margins and the print space';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.box_kind is
'As ALTO names it: PrintSpace, TextBlock, TextLine, GraphicalElement ...';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.block_type is
'As sent: container, table, separatorsBox. Null where not said';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.language is
'Language a block was read in. Null where the file does not say';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.is_corrected is
'Whether the file marks the box as corrected by hand (CS)';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.left_px is
'Left edge, from the left of the page';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.top_px is
'Top edge, from the top of the page';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.width_px is
'Width of the box';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.height_px is
'Height of the box';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.polygon is
'Corners of a block that is no rectangle, as sent. Null for the others';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.scanned_layout.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    page_count integer,
    text_page_count integer,
    text_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.printed_financial_disclosures.documents is
'Every file landed, and whether its text could be read

One row per file: document_id. Written as files land, so not yet all.
text_status is of PDFs: not_pdf are the machine-read texts of single
pages, which are in scanned_pages.';
comment on column lake.data.house.printed_financial_disclosures.documents.document_id is
'File name on govinfo; joins files';
comment on column lake.data.house.printed_financial_disclosures.documents.url is
'Where the file is served';
comment on column lake.data.house.printed_financial_disclosures.documents.media_type is
'application/pdf or text/xml';
comment on column lake.data.house.printed_financial_disclosures.documents.bytes is
'Size of the file';
comment on column lake.data.house.printed_financial_disclosures.documents.sha256 is
'Hash of the file';
comment on column lake.data.house.printed_financial_disclosures.documents.page_count is
'Pages of the PDF. Null if it is no PDF';
comment on column lake.data.house.printed_financial_disclosures.documents.text_page_count is
'Those with text. Null if it is no PDF';
comment on column lake.data.house.printed_financial_disclosures.documents.text_status is
'text: every page has some; partial; none; unreadable; not_pdf';
comment on column lake.data.house.printed_financial_disclosures.documents.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.documents.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.documents.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.house.printed_financial_disclosures.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.printed_financial_disclosures', table_name => 'pages'
);
comment on table lake.data.house.printed_financial_disclosures.pages is
'The text of each page of the volumes'' PDFs

One row per page: (document_id, page_no). Join volumes on
document_id = pdf_document_id. A machine''s reading of a scan, often poor:
garbled_word_share in volumes says how poor.';
comment on column lake.data.house.printed_financial_disclosures.pages.document_id is
'PDF the page is of; pdf_document_id in volumes';
comment on column lake.data.house.printed_financial_disclosures.pages.page_no is
'Page of the PDF, from 1; not the number printed on it';
comment on column lake.data.house.printed_financial_disclosures.pages.page_text is
'In the order of the file; '''' for a page without text';
comment on column lake.data.house.printed_financial_disclosures.pages.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.house.printed_financial_disclosures.pages.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.house.printed_financial_disclosures.pages.dd_sourced_at is
'Start of the scrape that landed the row';

alter table lake.data.house.printed_financial_disclosures.volumes set sorted by (issue_date, package_id);
alter table lake.data.house.printed_financial_disclosures.files set sorted by (document_id);
alter table lake.data.house.printed_financial_disclosures.listing set sorted by (package_id);
alter table lake.data.house.printed_financial_disclosures.catalogue_fields set sorted by (package_id, field_no);
alter table lake.data.house.printed_financial_disclosures.scanned_pages set sorted by (document_id);
alter table lake.data.house.printed_financial_disclosures.scanned_words set sorted by (document_id, word_no);
alter table lake.data.house.printed_financial_disclosures.scanned_layout set sorted by (document_id, box_no);
alter table lake.data.house.printed_financial_disclosures.documents set sorted by (document_id);
alter table lake.data.house.printed_financial_disclosures.pages set sorted by (document_id, page_no);
