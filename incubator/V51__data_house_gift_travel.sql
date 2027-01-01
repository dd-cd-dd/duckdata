-- Trips of House Members and staff that private sponsors paid for, by filing and by destination, from the Clerk's two
-- lists of them; the PDFs' own contents are in pages alone. dd-clean house build gift_travel makes filings, destinations
-- and index_entries anew, from every landing of raw.house.gift_travel, since the Clerk drops a filing after six years,
-- and reads the PDFs that have landed since its last run.
create schema lake.data.house.gift_travel;

create table lake.data.house.gift_travel.filings (
    document_id varchar not null,
    filing_year bigint,
    is_amendment boolean not null,
    filer_name varchar,
    filer_role_code varchar,
    filer_role varchar,
    member_name varchar not null,
    member_last_name varchar not null,
    member_first_name varchar not null,
    member_bioguide_id varchar,
    state_code varchar,
    state_name varchar,
    district bigint,
    state_district varchar,
    departure_date date,
    return_date date,
    destinations varchar[] not null,
    sponsor varchar,
    sponsor_lines varchar[] not null,
    trip_filing_no bigint,
    trip_filing_count bigint,
    pdf_url varchar,
    pdf_held boolean not null,
    in_index boolean not null,
    in_search boolean not null,
    is_withdrawn boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.filings is
'Trips of House Members and staff that private sponsors paid for

One row per filing, a PDF: who went, for which Member, where, who paid
To count trips take trip_filing_no = 1: amendments are filings too
Costs, purpose and relatives are in the PDF alone: join pages
Filings the Clerk has since dropped (six years on) stay: in_search';
comment on column lake.data.house.gift_travel.filings.document_id is
'Key: the Clerk''s DocID; joins documents, pages and destinations';
comment on column lake.data.house.gift_travel.filings.filing_year is
'Year of filing, not always that of the trip; null if withdrawn and unknown';
comment on column lake.data.house.gift_travel.filings.is_amendment is
'Listed as an amendment; of which filing is not said: see trip_filing_no';
comment on column lake.data.house.gift_travel.filings.filer_name is
'Who travelled, first name first, spelt in several ways; null: withdrawn';
comment on column lake.data.house.gift_travel.filings.filer_role_code is
'Folder of the PDF, MT or ST; null if the search never listed it';
comment on column lake.data.house.gift_travel.filings.filer_role is
'member (MT) or employee (ST), by the folder: wrong for about 1 in 150';
comment on column lake.data.house.gift_travel.filings.member_name is
'Member the filer is or works for, Last, First; a few head an office';
comment on column lake.data.house.gift_travel.filings.member_last_name is
'member_name before the comma; with state_district finds the Member''s id';
comment on column lake.data.house.gift_travel.filings.member_first_name is
'member_name after the comma; often the formal name, not the one used';
comment on column lake.data.house.gift_travel.filings.member_bioguide_id is
'Of that Member, by name, State and day; null if not just one fits';
comment on column lake.data.house.gift_travel.filings.state_code is
'State of the Member''s seat, AQ for American Samoa; null if not given';
comment on column lake.data.house.gift_travel.filings.state_name is
'state_code in words';
comment on column lake.data.house.gift_travel.filings.district is
'The Member''s latest, on filings of any year; 0 is at large';
comment on column lake.data.house.gift_travel.filings.state_district is
'CA12, AK00; joins statedistrict of the Clerk''s list of Members';
comment on column lake.data.house.gift_travel.filings.departure_date is
'First day the sponsor paid for; as the Clerk typed it, a few are wrong';
comment on column lake.data.house.gift_travel.filings.return_date is
'Last day the sponsor paid for, likewise';
comment on column lake.data.house.gift_travel.filings.destinations is
'As listed, one place each; destinations reads their state and country';
comment on column lake.data.house.gift_travel.filings.sponsor is
'Who paid, on one line; several sponsors are not reliably parted';
comment on column lake.data.house.gift_travel.filings.sponsor_lines is
'sponsor in its lines as typed: one a sponsor, or one name broken in two';
comment on column lake.data.house.gift_travel.filings.trip_filing_no is
'1 is the first of a trip: same filer_name and dates; null if withdrawn';
comment on column lake.data.house.gift_travel.filings.trip_filing_count is
'Filings of that trip; above 1: amended, or filed again as an original';
comment on column lake.data.house.gift_travel.filings.pdf_url is
'Address of the PDF; null if the search never listed the filing';
comment on column lake.data.house.gift_travel.filings.pdf_held is
'Whether the lake has the PDF: a row in documents';
comment on column lake.data.house.gift_travel.filings.in_index is
'In the Clerk''s yearly files as last read; see index_entries';
comment on column lake.data.house.gift_travel.filings.in_search is
'In the Clerk''s search as last read, so still online';
comment on column lake.data.house.gift_travel.filings.is_withdrawn is
'Its row in the yearly files is blank and it has no PDF: taken back, it seems';
comment on column lake.data.house.gift_travel.filings.dd_effective_date is
'Day it was due, 15 after return_date; if withdrawn, that of the file';
comment on column lake.data.house.gift_travel.filings.dd_as_at_date is
'When the last list that names it was made or answered';
comment on column lake.data.house.gift_travel.filings.dd_sourced_at is
'Start of the last scrape that landed a list naming it';

create table lake.data.house.gift_travel.destinations (
    document_id varchar not null,
    destination_no bigint not null,
    destination varchar not null,
    country varchar,
    us_state_code varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.destinations is
'Where each sponsored trip went

One row per filing and place, in the Clerk''s order, not that of the trip
Count filings, not rows, and trips by trip_filing_no = 1 of filings
A place is free text, misspelt at times; country and state are read from it';
comment on column lake.data.house.gift_travel.destinations.document_id is
'The filing; joins filings, documents and pages';
comment on column lake.data.house.gift_travel.destinations.destination_no is
'From 1, in the order of the search; key with document_id';
comment on column lake.data.house.gift_travel.destinations.destination is
'As typed: Cambridge, MD, or for a place abroad often the country alone';
comment on column lake.data.house.gift_travel.destinations.country is
'Country the text names, one spelling each; null if none or several';
comment on column lake.data.house.gift_travel.destinations.us_state_code is
'State, DC or territory the text names; null abroad and where it names none';
comment on column lake.data.house.gift_travel.destinations.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.destinations.dd_as_at_date is
'When the last list that names the filing was made or answered';
comment on column lake.data.house.gift_travel.destinations.dd_sourced_at is
'Start of the last scrape that landed a list naming the filing';

create table lake.data.house.gift_travel.index_entries (
    index_file varchar not null,
    document_id varchar not null,
    first_row_no bigint not null,
    row_count bigint not null,
    filing_year bigint not null,
    filing_type varchar not null,
    filer_name varchar,
    member_name varchar not null,
    state_code varchar,
    district_code varchar,
    departure_date date,
    return_date date,
    destination varchar,
    sponsor varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.index_entries is
'What each yearly file of the Clerk says of each filing, word for word

One row per file and filing: 95 are in two files, and may differ there
To see where a value of filings comes from; for anything else use filings
Only the files as last read: older landings are in raw';
comment on column lake.data.house.gift_travel.index_entries.index_file is
'Such as 2020Travel.zip; those of 2018 and 2019 go by year of travel';
comment on column lake.data.house.gift_travel.index_entries.document_id is
'The filing, DocID; joins filings; key with index_file';
comment on column lake.data.house.gift_travel.index_entries.first_row_no is
'Its row in the file, from 1; the first where it has several';
comment on column lake.data.house.gift_travel.index_entries.row_count is
'Rows it has there: one per destination in 2018 and 2019, else 1';
comment on column lake.data.house.gift_travel.index_entries.filing_year is
'Year; for a withdrawn filing the file''s own, whenever it was filed';
comment on column lake.data.house.gift_travel.index_entries.filing_type is
'Original or Amendment; a withdrawn filing always has Original';
comment on column lake.data.house.gift_travel.index_entries.filer_name is
'FilerName; null on a withdrawn filing''s blank row';
comment on column lake.data.house.gift_travel.index_entries.member_name is
'MemberName, Last, First; with middle initials in 2018 and 2019';
comment on column lake.data.house.gift_travel.index_entries.state_code is
'State; null where the file gives none, mostly for former Members';
comment on column lake.data.house.gift_travel.index_entries.district_code is
'District, 03, but 3 in 2018 and 2019; null where state_code is';
comment on column lake.data.house.gift_travel.index_entries.departure_date is
'DepartureDate; null on a blank row';
comment on column lake.data.house.gift_travel.index_entries.return_date is
'ReturnDate; null on a blank row';
comment on column lake.data.house.gift_travel.index_entries.destination is
'All in one text with commas between; null on a blank row';
comment on column lake.data.house.gift_travel.index_entries.sponsor is
'TravelSponsor with its spaces and line breaks; null on a blank row';
comment on column lake.data.house.gift_travel.index_entries.dd_effective_date is
'Day the filing was due, 15 after return_date; that of the file on a blank row';
comment on column lake.data.house.gift_travel.index_entries.dd_as_at_date is
'When the Clerk made the file (Last-Modified)';
comment on column lake.data.house.gift_travel.index_entries.dd_sourced_at is
'Start of the scrape that landed the file';

-- The rest is dd_clean._documents.DDL, with comments.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.gift_travel');
create table lake.data.house.gift_travel.documents (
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
create table lake.data.house.gift_travel.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.documents is
'The PDF of each gift travel filing: size, hash, pages, any text

One row per PDF the lake has, its last version; joins filings on document_id
Many are scans in part or whole: text_status. Nobody has run OCR on them
The bytes are in raw.house.gift_travel.documents, in parts';
comment on column lake.data.house.gift_travel.documents.document_id is
'Key: the Clerk''s DocID; joins filings and pages';
comment on column lake.data.house.gift_travel.documents.url is
'Address it was read from';
comment on column lake.data.house.gift_travel.documents.media_type is
'As the Clerk served it: application/pdf';
comment on column lake.data.house.gift_travel.documents.bytes is
'Size of the file';
comment on column lake.data.house.gift_travel.documents.sha256 is
'Of the file as served';
comment on column lake.data.house.gift_travel.documents.page_count is
'Counted in the file; null where it cannot be read';
comment on column lake.data.house.gift_travel.documents.text_page_count is
'Pages with any text; null where page_count is';
comment on column lake.data.house.gift_travel.documents.text_status is
'text, partial or none, by its pages (none: a scan); unreadable; not_pdf';
comment on column lake.data.house.gift_travel.documents.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.documents.dd_as_at_date is
'Last-Modified: the nearest thing to a day of filing or posting';
comment on column lake.data.house.gift_travel.documents.dd_sourced_at is
'Start of the scrape that landed this version';

comment on table lake.data.house.gift_travel.pages is
'The text of each filing''s PDF, page by page

One row per page of each PDF in documents; page_text is empty for a scan
Costs, purpose, relatives and agenda are here or, where scanned, nowhere yet
An amended form can carry the old figures as its text: look at the PDF';
comment on column lake.data.house.gift_travel.pages.document_id is
'The PDF; joins filings and documents';
comment on column lake.data.house.gift_travel.pages.page_no is
'From 1; key with document_id';
comment on column lake.data.house.gift_travel.pages.page_text is
'Text the file itself holds; empty for a page without, as in a scan';
comment on column lake.data.house.gift_travel.pages.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.pages.dd_as_at_date is
'When the Clerk last changed the file (Last-Modified)';
comment on column lake.data.house.gift_travel.pages.dd_sourced_at is
'Start of the scrape that landed this version';

call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.gift_travel', table_name => 'pages'
);
alter table lake.data.house.gift_travel.filings set sorted by (document_id);
alter table lake.data.house.gift_travel.destinations set sorted by (document_id, destination_no);
alter table lake.data.house.gift_travel.index_entries set sorted by (index_file, document_id);
alter table lake.data.house.gift_travel.documents set sorted by (document_id);
alter table lake.data.house.gift_travel.pages set sorted by (document_id, page_no);
