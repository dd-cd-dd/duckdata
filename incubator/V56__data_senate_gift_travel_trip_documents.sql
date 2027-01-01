-- How far the forms in the Senate's gift travel PDFs can be read for what the index leaves out. dd-clean senate build
-- gift_travel makes it anew from documents and pages: so far every form is a scan, and there is no OCR.
create table lake.data.senate.gift_travel.trip_documents (
    document_id varchar not null,
    parse_status varchar not null,
    form_page_nos integer[] not null,
    text_page_nos integer[] not null,
    sha256 varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.gift_travel.trip_documents is
'Whether sponsor, place, purpose and cost of a trip could be read from its PDF

One row per PDF in documents; none could so far: the forms are scans
No other table has those facts; look at the PDF at filings.pdf_url
unparsed_form or unparsed_text is news: a PDF with text to read';
comment on column lake.data.senate.gift_travel.trip_documents.document_id is
'Key: the filing; joins filings, documents and pages';
comment on column lake.data.senate.gift_travel.trip_documents.parse_status is
'unparsed_scan; _form: one has text; _text: page 1 has, unknown; _file: broken';
comment on column lake.data.senate.gift_travel.trip_documents.form_page_nos is
'Pages whose text has the title of a form; empty if none';
comment on column lake.data.senate.gift_travel.trip_documents.text_page_nos is
'Pages with any text, such as an invitation; empty if none';
comment on column lake.data.senate.gift_travel.trip_documents.sha256 is
'Of the PDF that was looked at, as in documents';
comment on column lake.data.senate.gift_travel.trip_documents.dd_effective_date is
'date_received of the filing';
comment on column lake.data.senate.gift_travel.trip_documents.dd_as_at_date is
'When the Senate last changed the file (Last-Modified)';
comment on column lake.data.senate.gift_travel.trip_documents.dd_sourced_at is
'Start of the scrape that landed this version';

alter table lake.data.senate.gift_travel.trip_documents set sorted by (document_id);
