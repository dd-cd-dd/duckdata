-- The Report of the Secretary of the Senate, cleaned: what `dd-clean senate build disbursements` writes from
-- raw.senate.disbursements. The reports and their PDFs, GPO's records of them, and the text and layout of their
-- pages. See docs/knowledge-base/senate/disbursements/clean_tables.md.
create schema lake.data.senate.disbursements;

call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.disbursements');

create table lake.data.senate.disbursements.reports (
    report_id varchar not null,
    citation varchar not null,
    congress integer not null,
    session integer not null,
    document_kind_code varchar not null,
    document_kind_name varchar not null,
    document_no integer not null,
    title varchar not null,
    report_kind varchar not null,
    has_property boolean not null,
    period_start date,
    period_end date,
    period_basis varchar,
    period_source varchar,
    period_page_no integer,
    issue_date date not null,
    issue_date_basis varchar not null,
    page_count integer,
    package_count integer not null,
    details_url varchar not null,
    senate_period varchar,
    senate_details_url varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.reports is
'The Secretary of the Senate''s reports: what each one covers

One row per report, however many packages and PDFs hold it: report_id.
Its PDFs are in report_parts, their text in pages.
report_kind tells full accounts from the lists of staff and property beside
them. Half years since 1964; before, mostly whole years to June 30.';
comment on column lake.data.senate.disbursements.reports.report_id is
'govinfo package to read it in; package_id of its first counted part';
comment on column lake.data.senate.disbursements.reports.citation is
'S. Doc. 119-8. To 1905 two sessions of a Congress can share one';
comment on column lake.data.senate.disbursements.reports.congress is
'Congress it was sent to';
comment on column lake.data.senate.disbursements.reports.session is
'Session of the Congress; 0 is a special session of the Senate';
comment on column lake.data.senate.disbursements.reports.document_kind_code is
'SDOC, SMDOC, SEDOC or SRPT';
comment on column lake.data.senate.disbursements.reports.document_kind_name is
'Senate Document, Senate Miscellaneous Document and so on';
comment on column lake.data.senate.disbursements.reports.document_no is
'Number in its series, which began anew each session to 1905 at least';
comment on column lake.data.senate.disbursements.reports.title is
'As GPO catalogues it; long for scans, with what the Senate did with it';
comment on column lake.data.senate.disbursements.reports.report_kind is
'receipts_and_expenditures, contingent_fund, staff_list, property, index or other';
comment on column lake.data.senate.disbursements.reports.has_property is
'Whether the title names a list of the property in the Secretary''s hands';
comment on column lake.data.senate.disbursements.reports.period_start is
'First day covered. Null where neither title nor report says';
comment on column lake.data.senate.disbursements.reports.period_end is
'Last day covered; the day itself for a list of property';
comment on column lake.data.senate.disbursements.reports.period_basis is
'How stated: dates, year_ending (then the start is ours), year, month or day';
comment on column lake.data.senate.disbursements.reports.period_source is
'title, or page: read by a person in the report, where the title lacks it';
comment on column lake.data.senate.disbursements.reports.period_page_no is
'Page of the PDF that says so, from 1. Null where the title does';
comment on column lake.data.senate.disbursements.reports.issue_date is
'GPO''s date of issue: see issue_date_basis';
comment on column lake.data.senate.disbursements.reports.issue_date_basis is
'day; year: only the year is known; period_end: may stand in for the day';
comment on column lake.data.senate.disbursements.reports.page_count is
'Pages of its counted PDFs. Null until they land, if it is no scan';
comment on column lake.data.senate.disbursements.reports.package_count is
'govinfo packages that hold it or a part; 2 for 8 reports';
comment on column lake.data.senate.disbursements.reports.details_url is
'Its page on govinfo';
comment on column lake.data.senate.disbursements.reports.senate_period is
'Period as the Senate''s page writes it. Null for reports before 2011';
comment on column lake.data.senate.disbursements.reports.senate_details_url is
'Link of the Senate''s page to govinfo. Null for reports before 2011';
comment on column lake.data.senate.disbursements.reports.dd_effective_date is
'issue_date: of the edition to read';
comment on column lake.data.senate.disbursements.reports.dd_as_at_date is
'When GPO last changed the package''s catalogue record';
comment on column lake.data.senate.disbursements.reports.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.report_parts (
    document_id varchar not null,
    report_id varchar not null,
    package_id varchar not null,
    edition varchar not null,
    part_no integer,
    is_counted boolean not null,
    page_count integer,
    pdf_page_count integer,
    is_pdf_landed boolean not null,
    are_page_texts_landed boolean,
    page_texts_landed integer,
    text_status varchar,
    text_page_share double,
    garbled_word_share double,
    mean_confidence double,
    pdf_url varchar not null,
    pdf_bytes bigint not null,
    pdf_sha256 varchar not null,
    serial_set_no varchar,
    serial_set_title varchar,
    package_title varchar not null,
    package_issue_date date not null,
    senate_label varchar,
    senate_file_size varchar,
    cover_document_id varchar,
    cover_text varchar,
    catalogue_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.report_parts is
'The PDFs of the reports, and which of them to count

One row per PDF: document_id, which joins documents and pages.
Filter is_counted to read each report once: the recent ones are there
whole and in two parts, and seven again in a second edition.
Only is_pdf_landed rows have pages yet.';
comment on column lake.data.senate.disbursements.report_parts.document_id is
'File name of the PDF; joins documents, pages and files';
comment on column lake.data.senate.disbursements.report_parts.report_id is
'Joins reports';
comment on column lake.data.senate.disbursements.report_parts.package_id is
'govinfo package the file is in; joins files and catalogue_fields';
comment on column lake.data.senate.disbursements.report_parts.edition is
'signed_report, congressional_series or scan';
comment on column lake.data.senate.disbursements.report_parts.part_no is
'As GPO names it, 1 or 2; null for the whole. A scan''s lone Part 1 is both';
comment on column lake.data.senate.disbursements.report_parts.is_counted is
'True for the PDFs that together hold the report once';
comment on column lake.data.senate.disbursements.report_parts.page_count is
'Pages: of a scan as GPO has texts of them, else of the PDF. Null until it lands';
comment on column lake.data.senate.disbursements.report_parts.pdf_page_count is
'Pages in the PDF, for a scan as many as page_count. Null until it lands';
comment on column lake.data.senate.disbursements.report_parts.is_pdf_landed is
'Whether the lake has the PDF, as GPO now records it: pages has its text';
comment on column lake.data.senate.disbursements.report_parts.are_page_texts_landed is
'Whether scanned_pages has every page. Null if it is no scan';
comment on column lake.data.senate.disbursements.report_parts.page_texts_landed is
'Pages that scanned_pages has: 0 to page_count. Null if it is no scan';
comment on column lake.data.senate.disbursements.report_parts.text_status is
'Whether the PDF has text, as in documents. Null until it lands';
comment on column lake.data.senate.disbursements.report_parts.text_page_share is
'Share of the PDF''s pages with any text. Null until it lands';
comment on column lake.data.senate.disbursements.report_parts.garbled_word_share is
'Share of its words no one would write. Null until it lands or without words';
comment on column lake.data.senate.disbursements.report_parts.mean_confidence is
'How sure GPO''s program was of its words, 0 to 1. Null until page texts land';
comment on column lake.data.senate.disbursements.report_parts.pdf_url is
'The PDF on govinfo';
comment on column lake.data.senate.disbursements.report_parts.pdf_bytes is
'Size of the PDF';
comment on column lake.data.senate.disbursements.report_parts.pdf_sha256 is
'Hash of the PDF, by GPO''s record';
comment on column lake.data.senate.disbursements.report_parts.serial_set_no is
'Volume of the Congressional Serial Set scanned: 12670-2. Null if no scan';
comment on column lake.data.senate.disbursements.report_parts.serial_set_title is
'That volume''s title. Null if it is no scan';
comment on column lake.data.senate.disbursements.report_parts.package_title is
'Title of the package; of reports.title where it is another edition''s';
comment on column lake.data.senate.disbursements.report_parts.package_issue_date is
'GPO''s date of issue of this edition';
comment on column lake.data.senate.disbursements.report_parts.senate_label is
'Link on the Senate''s page: Full Report, Part I or Part II';
comment on column lake.data.senate.disbursements.report_parts.senate_file_size is
'Size as that page writes it: 6.3 MB. The bytes are in bytes';
comment on column lake.data.senate.disbursements.report_parts.cover_document_id is
'GPO''s web page for the PDF, in files. For the congressional series only';
comment on column lake.data.senate.disbursements.report_parts.cover_text is
'What that page says: title page, period, day tabled. Not the report';
comment on column lake.data.senate.disbursements.report_parts.catalogue_url is
'The package''s catalogue record (MODS), all in catalogue_fields';
comment on column lake.data.senate.disbursements.report_parts.dd_effective_date is
'package_issue_date';
comment on column lake.data.senate.disbursements.report_parts.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.report_parts.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.files (
    document_id varchar not null,
    package_id varchar not null,
    file_kind varchar not null,
    page_no integer,
    volume_image_no integer,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    format_code varchar not null,
    format_name varchar not null,
    signer varchar,
    gpo_object_id varchar not null,
    is_landed boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.files is
'Every file GPO has of the reports, with size and hash

One row per file: document_id. PDFs, cover pages, and of each scanned page
its machine-read text and a thumbnail.
For where a file is and whether the lake has it. The PDFs are described
in report_parts. Thumbnails are never landed: open url.';
comment on column lake.data.senate.disbursements.files.document_id is
'File name, unique on govinfo';
comment on column lake.data.senate.disbursements.files.package_id is
'govinfo package it is in';
comment on column lake.data.senate.disbursements.files.file_kind is
'pdf, cover_page, page_text or page_thumbnail';
comment on column lake.data.senate.disbursements.files.page_no is
'Page of the PDF, from 1. Null for a PDF and a cover page';
comment on column lake.data.senate.disbursements.files.volume_image_no is
'Number of the page''s image in the bound volume. Null as page_no is';
comment on column lake.data.senate.disbursements.files.url is
'The file on govinfo';
comment on column lake.data.senate.disbursements.files.media_type is
'application/pdf, text/html, text/xml or image/gif';
comment on column lake.data.senate.disbursements.files.bytes is
'Size of the file';
comment on column lake.data.senate.disbursements.files.sha256 is
'Hash of the file, as GPO states it';
comment on column lake.data.senate.disbursements.files.format_code is
'PRONOM key of the format: fmt/276 is PDF 1.7';
comment on column lake.data.senate.disbursements.files.format_name is
'The format in words';
comment on column lake.data.senate.disbursements.files.signer is
'Who signed the file. Null for a file without a signature, all but PDFs';
comment on column lake.data.senate.disbursements.files.gpo_object_id is
'GPO''s id of this version of the file';
comment on column lake.data.senate.disbursements.files.is_landed is
'Whether the lake has the file, as GPO now records it';
comment on column lake.data.senate.disbursements.files.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.files.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.files.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.catalogue_fields (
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
comment on table lake.data.senate.disbursements.catalogue_fields is
'GPO''s catalogue record of every package, field by field

One row per value of the MODS XML: (package_id, field_no).
For what reports leaves out: subjects, notes, laws and statutes cited,
library identifiers, other titles. Filter field_path and attribute.';
comment on column lake.data.senate.disbursements.catalogue_fields.package_id is
'govinfo package; joins report_parts and files';
comment on column lake.data.senate.disbursements.catalogue_fields.field_no is
'Place of the value in the record, from 1';
comment on column lake.data.senate.disbursements.catalogue_fields.field_path is
'Element below mods, by name: relatedItem/titleInfo/title';
comment on column lake.data.senate.disbursements.catalogue_fields.field_position is
'The same numbered, to tell repeats: relatedItem[3]/titleInfo[1]/title[1]';
comment on column lake.data.senate.disbursements.catalogue_fields.attribute is
'Attribute the value is of. Null for the element''s text';
comment on column lake.data.senate.disbursements.catalogue_fields.value is
'As sent, without the spaces around it';
comment on column lake.data.senate.disbursements.catalogue_fields.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.catalogue_fields.dd_as_at_date is
'When GPO last changed the record';
comment on column lake.data.senate.disbursements.catalogue_fields.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.senate_documents (
    pdf_url varchar not null,
    package_id varchar not null,
    report_id varchar,
    citation varchar,
    part varchar,
    title varchar not null,
    serial_set_volume varchar,
    congress integer not null,
    congress_start_year integer not null,
    congress_end_year integer not null,
    document_kind_code varchar not null,
    document_kind_name varchar not null,
    publish_date date not null,
    pdf_mib double not null,
    browse_path varchar not null,
    browse_row_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.senate_documents is
'All numbered Senate documents on govinfo since 1817

One row per PDF: pdf_url. 26,000 documents by many senders, the reports
among them (report_id is not null).
For a statement of the Secretary''s under another title. Only the
reports'' files are in the lake: open pdf_url for the others.';
comment on column lake.data.senate.disbursements.senate_documents.pdf_url is
'The PDF on govinfo';
comment on column lake.data.senate.disbursements.senate_documents.package_id is
'govinfo package; recent ones have a PDF per part';
comment on column lake.data.senate.disbursements.senate_documents.report_id is
'Joins reports. Null for a document that is none of them';
comment on column lake.data.senate.disbursements.senate_documents.citation is
'S. Doc. 98-28. Null for front matter and indexes, which have no number';
comment on column lake.data.senate.disbursements.senate_documents.part is
'Volume 10 Part 3, Part II: of a document in several PDFs. Null for others';
comment on column lake.data.senate.disbursements.senate_documents.title is
'As GPO lists it, without the number and the volume of the Serial Set';
comment on column lake.data.senate.disbursements.senate_documents.serial_set_volume is
'Bound volume scanned, number and title. Null if made digital';
comment on column lake.data.senate.disbursements.senate_documents.congress is
'Congress it is listed under';
comment on column lake.data.senate.disbursements.senate_documents.congress_start_year is
'Year that Congress began, as listed';
comment on column lake.data.senate.disbursements.senate_documents.congress_end_year is
'Year it ended, as listed';
comment on column lake.data.senate.disbursements.senate_documents.document_kind_code is
'SDOC, SMDOC or SEDOC';
comment on column lake.data.senate.disbursements.senate_documents.document_kind_name is
'Senate Document, Senate Miscellaneous or Executive Document';
comment on column lake.data.senate.disbursements.senate_documents.publish_date is
'GPO''s date; January 1 or a period''s end where the day is not known';
comment on column lake.data.senate.disbursements.senate_documents.pdf_mib is
'Size of the PDF in MiB, as listed: rounded to a tenth of its unit';
comment on column lake.data.senate.disbursements.senate_documents.browse_path is
'Where GPO''s list has it: Congress, kind, range of numbers';
comment on column lake.data.senate.disbursements.senate_documents.browse_row_no is
'Its place there, from 1';
comment on column lake.data.senate.disbursements.senate_documents.dd_effective_date is
'publish_date';
comment on column lake.data.senate.disbursements.senate_documents.dd_as_at_date is
'When GPO''s list was read: it says no more';
comment on column lake.data.senate.disbursements.senate_documents.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.scanned_pages (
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
comment on table lake.data.senate.disbursements.scanned_pages is
'The machine-read text of each scanned page, 1823 to 1994

One row per page landed: (package_id, page_no) or document_id.
pages has a text of the same page out of the PDF: read both, as either
can be the better. For columns of figures use scanned_words.
report_parts says how many pages are still to land.';
comment on column lake.data.senate.disbursements.scanned_pages.document_id is
'File the text is from; joins files and scanned_words';
comment on column lake.data.senate.disbursements.scanned_pages.package_id is
'govinfo package of the scan';
comment on column lake.data.senate.disbursements.scanned_pages.pdf_document_id is
'PDF of the scan; joins, with page_no, pages, and report_parts';
comment on column lake.data.senate.disbursements.scanned_pages.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.scanned_pages.page_text is
'A line per line read, a blank one between blocks; '''' if nothing was read';
comment on column lake.data.senate.disbursements.scanned_pages.word_count is
'Words read; 0 for a blank page or one taken for a picture';
comment on column lake.data.senate.disbursements.scanned_pages.mean_confidence is
'Mean of scanned_words.confidence, 0 to 1. Null where no word was read';
comment on column lake.data.senate.disbursements.scanned_pages.width_px is
'Width of the page image';
comment on column lake.data.senate.disbursements.scanned_pages.height_px is
'Height of the page image';
comment on column lake.data.senate.disbursements.scanned_pages.ocr_software is
'What read the page, with its version';
comment on column lake.data.senate.disbursements.scanned_pages.ocr_date is
'Day it was read. Null where the file does not say';
comment on column lake.data.senate.disbursements.scanned_pages.image_file is
'Image it was read from, as the file names it. Null where it does not';
comment on column lake.data.senate.disbursements.scanned_pages.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.scanned_pages.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.scanned_pages.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.scanned_words (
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
comment on table lake.data.senate.disbursements.scanned_words is
'Each word of the scanned pages, with its place on the page

One row per word: (document_id, word_no). Filter package_id and page_no.
To put the columns of a table together again: words of one printed row
have about the same top_px, those of one column the same left_px.';
comment on column lake.data.senate.disbursements.scanned_words.document_id is
'File the word is from; joins scanned_pages';
comment on column lake.data.senate.disbursements.scanned_words.package_id is
'govinfo package of the scan';
comment on column lake.data.senate.disbursements.scanned_words.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.scanned_words.word_no is
'Place of the word in the file, from 1: block by block, not row by row';
comment on column lake.data.senate.disbursements.scanned_words.line_box_no is
'Line it is in: box_no in scanned_layout';
comment on column lake.data.senate.disbursements.scanned_words.word is
'As read, marks included';
comment on column lake.data.senate.disbursements.scanned_words.left_px is
'Left edge, from the left of the page';
comment on column lake.data.senate.disbursements.scanned_words.top_px is
'Top edge, from the top of the page';
comment on column lake.data.senate.disbursements.scanned_words.width_px is
'Width of the word';
comment on column lake.data.senate.disbursements.scanned_words.height_px is
'Height of the word';
comment on column lake.data.senate.disbursements.scanned_words.confidence is
'How sure the software was, 0 to 1';
comment on column lake.data.senate.disbursements.scanned_words.style is
'subscript, superscript and the like. Null for plain';
comment on column lake.data.senate.disbursements.scanned_words.hyphen_part is
'1 or 2: half of a word broken over two lines. Null for a whole word';
comment on column lake.data.senate.disbursements.scanned_words.whole_word is
'The broken word put together. Null for a whole word';
comment on column lake.data.senate.disbursements.scanned_words.has_hyphen is
'Whether a hyphen follows at the line''s end; word is without it';
comment on column lake.data.senate.disbursements.scanned_words.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.scanned_words.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.scanned_words.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.scanned_layout (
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
comment on table lake.data.senate.disbursements.scanned_layout is
'The boxes of the scanned pages: blocks, lines, rules

One row per box: (document_id, box_no). Filter package_id and page_no.
For the parts of a page that are no word: a graphic is mostly a rule
between columns or rows, an illustration often a page not read as text.';
comment on column lake.data.senate.disbursements.scanned_layout.document_id is
'File the box is from; joins scanned_pages';
comment on column lake.data.senate.disbursements.scanned_layout.package_id is
'govinfo package of the scan';
comment on column lake.data.senate.disbursements.scanned_layout.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.scanned_layout.box_no is
'Place of the box in the file, from 1; a box comes before those in it';
comment on column lake.data.senate.disbursements.scanned_layout.parent_box_no is
'Box it is in. Null for the margins and the print space';
comment on column lake.data.senate.disbursements.scanned_layout.box_kind is
'As ALTO names it: PrintSpace, TextBlock, TextLine, GraphicalElement ...';
comment on column lake.data.senate.disbursements.scanned_layout.block_type is
'As sent: container, table, separatorsBox. Null where not said';
comment on column lake.data.senate.disbursements.scanned_layout.language is
'Language a block was read in, en-US. Null where the file does not say';
comment on column lake.data.senate.disbursements.scanned_layout.is_corrected is
'Whether the file marks the box as corrected by hand (CS)';
comment on column lake.data.senate.disbursements.scanned_layout.left_px is
'Left edge, from the left of the page';
comment on column lake.data.senate.disbursements.scanned_layout.top_px is
'Top edge, from the top of the page';
comment on column lake.data.senate.disbursements.scanned_layout.width_px is
'Width of the box';
comment on column lake.data.senate.disbursements.scanned_layout.height_px is
'Height of the box';
comment on column lake.data.senate.disbursements.scanned_layout.polygon is
'Corners of a block that is no rectangle, as sent. Null for the others';
comment on column lake.data.senate.disbursements.scanned_layout.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.scanned_layout.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.scanned_layout.dd_sourced_at is
'Start of the scrape that landed the row';

create table lake.data.senate.disbursements.documents (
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
create table lake.data.senate.disbursements.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.disbursements', table_name => 'pages'
);
comment on table lake.data.senate.disbursements.documents is
'Every file landed, and whether its text could be read

One row per file: document_id. Written as files land, so not yet all.
text_status is of PDFs: not_pdf are the machine-read texts, which are in
scanned_pages, the cover pages, and the Senate''s own page.
Which PDF is which report: report_parts.';
comment on column lake.data.senate.disbursements.documents.document_id is
'File name on govinfo, or report_secsen.htm, the Senate''s page';
comment on column lake.data.senate.disbursements.documents.url is
'Where the file is served';
comment on column lake.data.senate.disbursements.documents.media_type is
'application/pdf, text/xml or text/html';
comment on column lake.data.senate.disbursements.documents.bytes is
'Size of the file';
comment on column lake.data.senate.disbursements.documents.sha256 is
'Hash of the file';
comment on column lake.data.senate.disbursements.documents.page_count is
'Pages of the PDF. Null if it is none';
comment on column lake.data.senate.disbursements.documents.text_page_count is
'Those with text. Null if it is no PDF';
comment on column lake.data.senate.disbursements.documents.text_status is
'text: every page has some; partial; none; unreadable; not_pdf';
comment on column lake.data.senate.disbursements.documents.dd_effective_date is
'GPO''s date of issue; the day read for the Senate''s page';
comment on column lake.data.senate.disbursements.documents.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.documents.dd_sourced_at is
'Start of the scrape that landed the file';
comment on table lake.data.senate.disbursements.pages is
'The text of each page of the reports'' PDFs

One row per page: (document_id, page_no). Join report_parts on
document_id and filter is_counted, or a page counts up to three times.
A scan''s text is a machine''s reading, often poor: see scanned_pages.';
comment on column lake.data.senate.disbursements.pages.document_id is
'PDF the page is of; joins report_parts';
comment on column lake.data.senate.disbursements.pages.page_no is
'Page of the PDF, from 1; not the number printed on it';
comment on column lake.data.senate.disbursements.pages.page_text is
'In the order of the file; '''' for a page without text';
comment on column lake.data.senate.disbursements.pages.dd_effective_date is
'GPO''s date of issue of the package';
comment on column lake.data.senate.disbursements.pages.dd_as_at_date is
'When GPO last changed the record the file is in';
comment on column lake.data.senate.disbursements.pages.dd_sourced_at is
'Start of the scrape that landed the file';

alter table lake.data.senate.disbursements.reports set sorted by (period_end, report_id);
alter table lake.data.senate.disbursements.report_parts set sorted by (document_id);
alter table lake.data.senate.disbursements.files set sorted by (document_id);
alter table lake.data.senate.disbursements.catalogue_fields set sorted by (package_id, field_no);
alter table lake.data.senate.disbursements.senate_documents set sorted by (congress, pdf_url);
alter table lake.data.senate.disbursements.scanned_pages set sorted by (document_id);
alter table lake.data.senate.disbursements.scanned_words set sorted by (document_id, word_no);
alter table lake.data.senate.disbursements.scanned_layout set sorted by (document_id, box_no);
alter table lake.data.senate.disbursements.documents set sorted by (document_id);
alter table lake.data.senate.disbursements.pages set sorted by (document_id, page_no);
