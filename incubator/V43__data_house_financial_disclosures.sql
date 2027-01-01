-- The filings of raw.house.financial_disclosures, one row each, whichever of the Clerk's three lists names them, and
-- the text of their PDFs. dd-clean house build financial_disclosures reads the PDFs landed since the last build and
-- replaces filings and asset_types together (docs/knowledge-base/house/financial_disclosures/clean_tables.md).
create schema lake.data.house.financial_disclosures;

create table lake.data.house.financial_disclosures.filings (
    document_id varchar not null,
    doc_id varchar not null,
    folder_year bigint not null,
    report_kind varchar not null,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    is_amendment boolean,
    filing_date date,
    filer_name varchar not null,
    name_prefix varchar,
    first_name varchar,
    last_name varchar not null,
    name_suffix varchar,
    bioguide_id varchar,
    filer_role varchar,
    state_code varchar,
    state_name varchar,
    district bigint,
    state_district varchar,
    filing_year_start bigint,
    filing_year_end bigint,
    election_year bigint,
    search_name varchar,
    search_office varchar,
    index_rows bigint not null,
    member_search_rows bigint not null,
    candidate_search_rows bigint not null,
    pdf_url varchar not null,
    pdf_status varchar not null,
    pdf_missing_status bigint,
    pdf_missing_at timestamptz,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.filings is
'Every financial disclosure filing the Clerk of the House lists, 2008 onward

One row per filing and its one PDF: document_id joins documents and pages
Members, former Members and candidates; staff reports are not online
Unites the yearly index and the two searches, as none of them lists all
PTRs (type P) amend others without saying so here since 2014: read the PDF';
comment on column lake.data.house.financial_disclosures.filings.document_id is
'Key: folder, year and number of the PDF''s address, ptr-pdfs/2024/20024612';
comment on column lake.data.house.financial_disclosures.filings.doc_id is
'The Clerk''s DocID; not unique: 9110829 is in six years. 7 digits: a scan';
comment on column lake.data.house.financial_disclosures.filings.folder_year is
'Year the Clerk files it under: of filing, or from 2014 the year covered';
comment on column lake.data.house.financial_disclosures.filings.report_kind is
'ptr, annual, candidate, amendment, extension, ...; the Senate''s words';
comment on column lake.data.house.financial_disclosures.filings.filing_type_code is
'The index''s letter: P trades, O annual, A amendment, C candidate, X extension';
comment on column lake.data.house.financial_disclosures.filings.filing_type_name is
'The search''s label for the letter, such as PTR Original';
comment on column lake.data.house.financial_disclosures.filings.is_amendment is
'Listed as an amendment; null for PTRs from 2014, where only the PDF says';
comment on column lake.data.house.financial_disclosures.filings.filing_date is
'As the index has it, one mistyped 3013; null if it has none or no such row';
comment on column lake.data.house.financial_disclosures.filings.filer_name is
'First name, last name and suffix; the Clerk gives no id of a person';
comment on column lake.data.house.financial_disclosures.filings.name_prefix is
'As typed: Hon. and HONORABLE for Members, Mr., Dr.; null if none';
comment on column lake.data.house.financial_disclosures.filings.first_name is
'With middle names; in capitals on most before 2014. Null: none was told apart';
comment on column lake.data.house.financial_disclosures.filings.last_name is
'In capitals on most filings before 2014: compare with ilike';
comment on column lake.data.house.financial_disclosures.filings.name_suffix is
'As typed: Jr., JR. or Jr, II, III; null if none';
comment on column lake.data.house.financial_disclosures.filings.bioguide_id is
'Of a Member or former Member, by name, State and day; null if not just one fits';
comment on column lake.data.house.financial_disclosures.filings.filer_role is
'member, former_member or candidate, by the search; null if in neither';
comment on column lake.data.house.financial_disclosures.filings.state_code is
'Postal code of the seat, but AQ is American Samoa too, and CE unexplained';
comment on column lake.data.house.financial_disclosures.filings.state_name is
'state_code in words, one name for AS and AQ; null for CE';
comment on column lake.data.house.financial_disclosures.filings.district is
'As listed, some mistyped; 0 is at large, a delegate or not known';
comment on column lake.data.house.financial_disclosures.filings.state_district is
'CA12; joins statedistrict of the Clerk''s list of Members, not a person';
comment on column lake.data.house.financial_disclosures.filings.filing_year_start is
'Filing Year of the member search, often the year reported on to 2013';
comment on column lake.data.house.financial_disclosures.filings.filing_year_end is
'Its second year where it shows two, 2012 - 2013; else the same year';
comment on column lake.data.house.financial_disclosures.filings.election_year is
'Of the candidate search, a few mistyped; null where that shows 0';
comment on column lake.data.house.financial_disclosures.filings.search_name is
'Name as the search shows it: Rouda, Hon.. Harley E. Jr.; null if in neither';
comment on column lake.data.house.financial_disclosures.filings.search_office is
'Office as the search shows it: Former Member (CA48); null if in neither';
comment on column lake.data.house.financial_disclosures.filings.index_rows is
'Rows of the yearly index that list it: 0 if none, over 1 if it repeats';
comment on column lake.data.house.financial_disclosures.filings.member_search_rows is
'Rows of the search for Members that list it';
comment on column lake.data.house.financial_disclosures.filings.candidate_search_rows is
'Rows of the search for candidates that list it';
comment on column lake.data.house.financial_disclosures.filings.pdf_url is
'Address of the PDF at the Clerk';
comment on column lake.data.house.financial_disclosures.filings.pdf_status is
'held: in documents. missing: the Clerk has none. not_fetched: not yet asked';
comment on column lake.data.house.financial_disclosures.filings.pdf_missing_status is
'404 or 410, if the Clerk ever had no such PDF, even if held since';
comment on column lake.data.house.financial_disclosures.filings.pdf_missing_at is
'When the Clerk gave that answer';
comment on column lake.data.house.financial_disclosures.filings.dd_effective_date is
'filing_date; if none or to come, an upper bound from folder_year and the PDF';
comment on column lake.data.house.financial_disclosures.filings.dd_as_at_date is
'When the last list that names it was made or answered';
comment on column lake.data.house.financial_disclosures.filings.dd_sourced_at is
'Start of the last scrape that landed a list naming it';

create table lake.data.house.financial_disclosures.asset_types (
    asset_type_code varchar not null,
    asset_type_name varchar not null,
    asset_type varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.asset_types is
'What the asset codes in PDFs of filings made online stand for

One row per code: a PDF prints it in brackets after an asset, as [ST]';
comment on column lake.data.house.financial_disclosures.asset_types.asset_type_code is
'Key: two letters or digits, such as ST';
comment on column lake.data.house.financial_disclosures.asset_types.asset_type_name is
'The House''s words for it: Stocks (including ADRs)';
comment on column lake.data.house.financial_disclosures.asset_types.asset_type is
'The word of both chambers for it: stock, mutual_fund; null if new';
comment on column lake.data.house.financial_disclosures.asset_types.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.house.financial_disclosures.asset_types.dd_as_at_date is
'When the House''s e-filing site served the list';
comment on column lake.data.house.financial_disclosures.asset_types.dd_sourced_at is
'Start of the scrape that landed the list';

-- The rest is dd_clean._documents.DDL, with comments.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.financial_disclosures');
create table lake.data.house.financial_disclosures.documents (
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
create table lake.data.house.financial_disclosures.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.documents is
'The PDF of each filing: its size, hash, pages and whether it has text

One row per PDF landed, its last version; document_id joins filings and pages
About a third are scans, text_status none: nobody has run OCR on them
The bytes are in raw.house.financial_disclosures.documents, in parts';
comment on column lake.data.house.financial_disclosures.documents.document_id is
'Key: folder, year and number of the PDF''s address; joins filings';
comment on column lake.data.house.financial_disclosures.documents.url is
'Address it was read from';
comment on column lake.data.house.financial_disclosures.documents.media_type is
'As the Clerk served it: application/pdf';
comment on column lake.data.house.financial_disclosures.documents.bytes is
'Size of the file';
comment on column lake.data.house.financial_disclosures.documents.sha256 is
'Of the file as served; the same in two rows where one PDF serves two filings';
comment on column lake.data.house.financial_disclosures.documents.page_count is
'Null where the file cannot be read';
comment on column lake.data.house.financial_disclosures.documents.text_page_count is
'Pages with any text; null where page_count is';
comment on column lake.data.house.financial_disclosures.documents.text_status is
'text, partial or none, by its pages (none: a scan); unreadable; not_pdf';
comment on column lake.data.house.financial_disclosures.documents.dd_effective_date is
'As in filings';
comment on column lake.data.house.financial_disclosures.documents.dd_as_at_date is
'When the Clerk last changed the file (Last-Modified)';
comment on column lake.data.house.financial_disclosures.documents.dd_sourced_at is
'Start of the scrape that landed this version';

comment on table lake.data.house.financial_disclosures.pages is
'The text of each filing''s PDF, page by page

One row per page of each PDF in documents, blank and scanned pages too
Small capitals are lost: a heading such as Filing ID reads F I';
comment on column lake.data.house.financial_disclosures.pages.document_id is
'The PDF; joins filings and documents';
comment on column lake.data.house.financial_disclosures.pages.page_no is
'From 1; key with document_id';
comment on column lake.data.house.financial_disclosures.pages.page_text is
'Text in the order the file draws it; empty for a page without, as in a scan';
comment on column lake.data.house.financial_disclosures.pages.dd_effective_date is
'As in filings';
comment on column lake.data.house.financial_disclosures.pages.dd_as_at_date is
'When the Clerk last changed the file (Last-Modified)';
comment on column lake.data.house.financial_disclosures.pages.dd_sourced_at is
'Start of the scrape that landed this version';

call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.financial_disclosures', table_name => 'pages'
);
alter table lake.data.house.financial_disclosures.filings set sorted by (document_id);
alter table lake.data.house.financial_disclosures.asset_types set sorted by (asset_type_code);
alter table lake.data.house.financial_disclosures.documents set sorted by (document_id);
alter table lake.data.house.financial_disclosures.pages set sorted by (document_id, page_no);
