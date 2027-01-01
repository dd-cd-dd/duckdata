-- The Senate's financial disclosure reports (eFD), one row each with what its page says, the files they show and the
-- words of those filed online. dd-clean senate build financial_disclosures reads the files landed since the last build
-- and replaces the other tables together (docs/knowledge-base/senate/financial_disclosures/clean_tables.md).
create schema lake.data.senate.financial_disclosures;

create table lake.data.senate.financial_disclosures.reports (
    report_id varchar not null,
    report_kind varchar not null,
    title varchar not null,
    is_paper boolean not null,
    is_amendment boolean not null,
    amendment_no bigint,
    amends_report_id varchar,
    amended_by_report_id varchar,
    is_superseded boolean,
    report_year bigint,
    report_date date,
    filing_date date not null,
    filed_at timestamp,
    filer_name varchar not null,
    first_name varchar not null,
    last_name varchar not null,
    name_suffix varchar,
    bioguide_id varchar,
    filer_type_code varchar not null,
    filer_type_name varchar not null,
    state_code varchar,
    state_name varchar,
    office varchar not null,
    listed_name varchar not null,
    name_on_page varchar,
    office_on_page varchar,
    candidacy_state_code varchar,
    candidacy_date date,
    report_type_code varchar not null,
    report_type_name varchar not null,
    filing_certified boolean,
    filing_cannot_be_edited boolean,
    filing_omitted_assets boolean,
    filer_comments varchar,
    page_image_count bigint,
    attachment_count bigint,
    url varchar not null,
    page_status varchar not null,
    not_opened_answer varchar,
    is_listed boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.reports is
'Every financial disclosure report in the Senate''s eFD, filed since 2012

One row per report: a Senator''s, former Senator''s or Senate candidate''s
Count reports as they stand now with is_superseded is not true
A former Senator''s reports leave the site six years after: is_listed';
comment on column lake.data.senate.financial_disclosures.reports.report_id is
'Key: the id in the report''s address, its case as sent; joins all tables';
comment on column lake.data.senate.financial_disclosures.reports.report_kind is
'annual, candidate, new_filer, termination, ptr, extension, blind_trust, ...';
comment on column lake.data.senate.financial_disclosures.reports.title is
'As listed: Periodic Transaction Report for 05/20/2015 (Amendment 1)';
comment on column lake.data.senate.financial_disclosures.reports.is_paper is
'Filed on paper: page images only, in report_files, and no text';
comment on column lake.data.senate.financial_disclosures.reports.is_amendment is
'Its title says so. Online it restates the whole report, on paper maybe part';
comment on column lake.data.senate.financial_disclosures.reports.amendment_no is
'1 for the first amendment; null if none, or on paper, which has no number';
comment on column lake.data.senate.financial_disclosures.reports.amends_report_id is
'The version before it, by filer, kind and period; null if unlisted or unclear';
comment on column lake.data.senate.financial_disclosures.reports.amended_by_report_id is
'The version after it; null if there is none or it is unclear which';
comment on column lake.data.senate.financial_disclosures.reports.is_superseded is
'A later version is listed; null if unclear. Later fixes on paper do not count';
comment on column lake.data.senate.financial_disclosures.reports.report_year is
'Calendar year covered, or the eFD''s for the report; null for PTRs and paper';
comment on column lake.data.senate.financial_disclosures.reports.report_date is
'Of a PTR the day of its first filing; else when a term began or ended';
comment on column lake.data.senate.financial_disclosures.reports.filing_date is
'Day it was filed online, or received on paper';
comment on column lake.data.senate.financial_disclosures.reports.filed_at is
'When it was filed, by the clock of the page (Washington); online only';
comment on column lake.data.senate.financial_disclosures.reports.filer_name is
'First name, last name and suffix as listed; capitals on paper reports';
comment on column lake.data.senate.financial_disclosures.reports.first_name is
'With middle names or initials, as listed';
comment on column lake.data.senate.financial_disclosures.reports.last_name is
'As listed, without what follows a comma';
comment on column lake.data.senate.financial_disclosures.reports.name_suffix is
'As listed: Jr, JR., III; null if none';
comment on column lake.data.senate.financial_disclosures.reports.bioguide_id is
'Of who sits or sat in Congress, matched by name; null for other candidates';
comment on column lake.data.senate.financial_disclosures.reports.filer_type_code is
'1 Senator, 4 candidate, 5 former Senator';
comment on column lake.data.senate.financial_disclosures.reports.filer_type_name is
'What the filer is today, not what they were when they filed';
comment on column lake.data.senate.financial_disclosures.reports.state_code is
'State whose filter lists the report; null where none does';
comment on column lake.data.senate.financial_disclosures.reports.state_name is
'state_code in words';
comment on column lake.data.senate.financial_disclosures.reports.office is
'As listed: Senator, Candidate (Candidate), or Toomey, Pat (Senator)';
comment on column lake.data.senate.financial_disclosures.reports.listed_name is
'Last and first name as listed, with what filer_name leaves out';
comment on column lake.data.senate.financial_disclosures.reports.name_on_page is
'As the report has it: The Honorable Patrick J Toomey; null on paper';
comment on column lake.data.senate.financial_disclosures.reports.office_on_page is
'In parentheses after that name: Former Senator; null if none';
comment on column lake.data.senate.financial_disclosures.reports.candidacy_state_code is
'State of the candidacy; candidates'' reports only';
comment on column lake.data.senate.financial_disclosures.reports.candidacy_date is
'When the candidacy began, by the report; many leave it empty';
comment on column lake.data.senate.financial_disclosures.reports.report_type_code is
'The site''s filter: 7, 10, 11, 14, 15; search_filters has the names';
comment on column lake.data.senate.financial_disclosures.reports.report_type_name is
'Annual (candidates'' reports too), Periodic Transactions, ...';
comment on column lake.data.senate.financial_disclosures.reports.filing_certified is
'Box: the statements are true, complete and correct; null on paper';
comment on column lake.data.senate.financial_disclosures.reports.filing_cannot_be_edited is
'Box: the report cannot be edited once filed; null on paper';
comment on column lake.data.senate.financial_disclosures.reports.filing_omitted_assets is
'Box: assets left out as exempt by the three-part test; annual parts only';
comment on column lake.data.senate.financial_disclosures.reports.filer_comments is
'Comments at the end of an annual report, as one line; null if none';
comment on column lake.data.senate.financial_disclosures.reports.page_image_count is
'Images its page shows: the pages of a scan; null if its page is not held';
comment on column lake.data.senate.financial_disclosures.reports.attachment_count is
'Attachments its page lists; null if its page is not held';
comment on column lake.data.senate.financial_disclosures.reports.url is
'Address of the report; the site asks to agree to its terms first';
comment on column lake.data.senate.financial_disclosures.reports.page_status is
'held; not_opened: listed, but gone; not_fetched: not yet asked for';
comment on column lake.data.senate.financial_disclosures.reports.not_opened_answer is
'What the site answered if it ever did not open: 302 /search/';
comment on column lake.data.senate.financial_disclosures.reports.is_listed is
'In the site''s list at the last scrape';
comment on column lake.data.senate.financial_disclosures.reports.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.reports.dd_as_at_date is
'When the site last gave its place in the list, its page or its refusal';
comment on column lake.data.senate.financial_disclosures.reports.dd_sourced_at is
'Start of the last scrape that landed either';

create table lake.data.senate.financial_disclosures.extension_notices (
    report_id varchar not null,
    extended_report_kind varchar not null,
    report_year bigint not null,
    extension_no bigint not null,
    extension_days bigint not null,
    new_due_date date not null,
    filing_date date not null,
    is_amendment boolean not null,
    amendment_no bigint,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    notice_form varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.extension_notices is
'Notices that the due date of a report was extended, 2014 onward

One row per notice made online; report_id joins reports
Those on paper are in reports alone: report_kind extension and is_paper';
comment on column lake.data.senate.financial_disclosures.extension_notices.report_id is
'Key: joins reports';
comment on column lake.data.senate.financial_disclosures.extension_notices.extended_report_kind is
'Report it is for: annual, candidate, new_filer or termination';
comment on column lake.data.senate.financial_disclosures.extension_notices.report_year is
'Year of that report, as in its report_year';
comment on column lake.data.senate.financial_disclosures.extension_notices.extension_no is
'1 for the first extension of that report';
comment on column lake.data.senate.financial_disclosures.extension_notices.extension_days is
'Days granted, as the notice has them';
comment on column lake.data.senate.financial_disclosures.extension_notices.new_due_date is
'When the report is now due';
comment on column lake.data.senate.financial_disclosures.extension_notices.filing_date is
'Day of the notice';
comment on column lake.data.senate.financial_disclosures.extension_notices.is_amendment is
'The list calls it an amendment; the notice does not';
comment on column lake.data.senate.financial_disclosures.extension_notices.amendment_no is
'1 for the first amendment; null if none';
comment on column lake.data.senate.financial_disclosures.extension_notices.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.extension_notices.bioguide_id is
'As in reports; null for most candidates';
comment on column lake.data.senate.financial_disclosures.extension_notices.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.extension_notices.notice_form is
'regular or, on a few, generic: from its address; they say the same';
comment on column lake.data.senate.financial_disclosures.extension_notices.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.extension_notices.dd_as_at_date is
'When the site served the notice';
comment on column lake.data.senate.financial_disclosures.extension_notices.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.senate.financial_disclosures.report_files (
    document_id varchar not null,
    report_id varchar not null,
    file_kind varchar not null,
    file_no bigint not null,
    file_title varchar,
    added_at timestamp,
    url varchar not null,
    is_held boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.report_files is
'The files a report shows: page images of a scan, or attachments

One row per file; report_id joins reports, document_id joins documents
Order the pages of a paper report by file_no';
comment on column lake.data.senate.financial_disclosures.report_files.document_id is
'Key: paper/<report_id>/<page> or attachment/<report_id>/<file>';
comment on column lake.data.senate.financial_disclosures.report_files.report_id is
'Report that shows it';
comment on column lake.data.senate.financial_disclosures.report_files.file_kind is
'page_image, of a paper report; attachment, of one filed online';
comment on column lake.data.senate.financial_disclosures.report_files.file_no is
'Place in the report, from 1: the page of a scan';
comment on column lake.data.senate.financial_disclosures.report_files.file_title is
'Name the filer gave an attachment; null for an image';
comment on column lake.data.senate.financial_disclosures.report_files.added_at is
'When an attachment was added, by the page''s clock; null for an image';
comment on column lake.data.senate.financial_disclosures.report_files.url is
'Address; an attachment''s opens only with a signature the site makes';
comment on column lake.data.senate.financial_disclosures.report_files.is_held is
'It is in documents; if not, it has not landed or the site lacks it';
comment on column lake.data.senate.financial_disclosures.report_files.dd_effective_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.report_files.dd_as_at_date is
'When the site served the page that shows it';
comment on column lake.data.senate.financial_disclosures.report_files.dd_sourced_at is
'Start of the scrape that landed that page';

create table lake.data.senate.financial_disclosures.report_texts (
    report_id varchar not null,
    report_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.report_texts is
'The words of each report filed online, for searching

One row per annual report, PTR or notice whose page is held; no scans
A line per paragraph and table row, tabs between cells, [x] for a ticked box';
comment on column lake.data.senate.financial_disclosures.report_texts.report_id is
'Key: joins reports';
comment on column lake.data.senate.financial_disclosures.report_texts.report_text is
'All the page says, heading to comments, without the site''s menus';
comment on column lake.data.senate.financial_disclosures.report_texts.dd_effective_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.report_texts.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.report_texts.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.search_filters (
    facet varchar not null,
    code varchar not null,
    name varchar not null,
    report_count bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.search_filters is
'The values of the eFD search''s filters, and how many reports each has

One row per value of a filter, and one for the whole list
What the codes in reports stand for';
comment on column lake.data.senate.financial_disclosures.search_filters.facet is
'filer_type, report_type or state; all for the whole list';
comment on column lake.data.senate.financial_disclosures.search_filters.code is
'Value of the filter; empty for the whole list; key with facet';
comment on column lake.data.senate.financial_disclosures.search_filters.name is
'As the search form has it; empty for the whole list';
comment on column lake.data.senate.financial_disclosures.search_filters.report_count is
'Reports the site says it has';
comment on column lake.data.senate.financial_disclosures.search_filters.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.senate.financial_disclosures.search_filters.dd_as_at_date is
'When the site answered the search';
comment on column lake.data.senate.financial_disclosures.search_filters.dd_sourced_at is
'Start of the scrape';

-- The rest is dd_clean._documents.DDL, with comments.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.financial_disclosures');
create table lake.data.senate.financial_disclosures.documents (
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
create table lake.data.senate.financial_disclosures.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.documents is
'The files of report_files that are held: size, hash and whether they have text

One row per file, its last version; document_id joins report_files
Images are not_pdf: nobody has run OCR on them
The bytes are in raw.senate.financial_disclosures.documents, in parts';
comment on column lake.data.senate.financial_disclosures.documents.document_id is
'Key: joins report_files and pages';
comment on column lake.data.senate.financial_disclosures.documents.url is
'Address it was read from, without the signature of an attachment';
comment on column lake.data.senate.financial_disclosures.documents.media_type is
'As served: image/gif for a page of a scan, application/pdf';
comment on column lake.data.senate.financial_disclosures.documents.bytes is
'Size of the file';
comment on column lake.data.senate.financial_disclosures.documents.sha256 is
'Of the file as served';
comment on column lake.data.senate.financial_disclosures.documents.page_count is
'Pages of a PDF; null for an image or a file that cannot be read';
comment on column lake.data.senate.financial_disclosures.documents.text_page_count is
'Pages with any text; null where page_count is';
comment on column lake.data.senate.financial_disclosures.documents.text_status is
'text, partial or none, by its pages; unreadable; not_pdf: an image';
comment on column lake.data.senate.financial_disclosures.documents.dd_effective_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.documents.dd_as_at_date is
'When the file was last changed at the source (Last-Modified)';
comment on column lake.data.senate.financial_disclosures.documents.dd_sourced_at is
'Start of the scrape that landed this version';

comment on table lake.data.senate.financial_disclosures.pages is
'The text of each attached PDF, page by page

One row per page of a PDF in documents; images have none';
comment on column lake.data.senate.financial_disclosures.pages.document_id is
'The PDF; joins report_files and documents';
comment on column lake.data.senate.financial_disclosures.pages.page_no is
'From 1; key with document_id';
comment on column lake.data.senate.financial_disclosures.pages.page_text is
'Text in the order the file draws it; empty for a page without';
comment on column lake.data.senate.financial_disclosures.pages.dd_effective_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.pages.dd_as_at_date is
'When the file was last changed at the source (Last-Modified)';
comment on column lake.data.senate.financial_disclosures.pages.dd_sourced_at is
'Start of the scrape that landed this version';

call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.financial_disclosures', table_name => 'pages'
);
alter table lake.data.senate.financial_disclosures.reports set sorted by (report_id);
alter table lake.data.senate.financial_disclosures.extension_notices set sorted by (report_id);
alter table lake.data.senate.financial_disclosures.report_files set sorted by (report_id, file_no);
alter table lake.data.senate.financial_disclosures.report_texts set sorted by (report_id);
alter table lake.data.senate.financial_disclosures.search_filters set sorted by (facet, code);
alter table lake.data.senate.financial_disclosures.documents set sorted by (document_id);
alter table lake.data.senate.financial_disclosures.pages set sorted by (document_id, page_no);
