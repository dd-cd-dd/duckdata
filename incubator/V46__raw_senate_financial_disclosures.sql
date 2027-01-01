-- The Senate's electronic financial disclosures (eFD), https://efdsearch.senate.gov: the list of reports its search
-- gives, the page of each report as served, and the files those pages show: the page images of reports filed on paper
-- and the attachments of those filed online. Landed by `dd-scrape scrape --from-scratch senate financial_disclosures`.
create schema lake.raw.senate.financial_disclosures;

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.financial_disclosures');
create table lake.raw.senate.financial_disclosures.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.senate.financial_disclosures', table_name => 'documents'
);

-- One row per search a run made: the whole list, then each value of each filter the search form offers.
create table lake.raw.senate.financial_disclosures.searches (
    facet varchar not null,
    code varchar not null,
    label varchar not null,
    records_total bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per report listed. The first seven columns are what a row of the list says, the last three which of the
-- searches by filter list it.
create table lake.raw.senate.financial_disclosures.reports (
    report_id varchar not null,
    path varchar not null,
    title varchar not null,
    first_name varchar not null,
    last_name varchar not null,
    office varchar not null,
    date_filed date not null,
    filer_type_code varchar not null,
    report_type_code varchar not null,
    state_code varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per report whose page has been opened, landed once.
create table lake.raw.senate.financial_disclosures.report_pages (
    report_id varchar not null,
    url varchar not null,
    html varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per report that is listed but whose page the site did not open, landed when first met.
create table lake.raw.senate.financial_disclosures.reports_not_opened (
    report_id varchar not null,
    url varchar not null,
    answer varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.senate.financial_disclosures.documents is
'Files a report''s page shows, in parts: paper/<report_id>/<page>, an image; attachment/<report_id>/<file>';
comment on table lake.raw.senate.financial_disclosures.searches is
'Searches of a run (facet: all, filer_type, report_type or state) and the reports the site says each has';
comment on table lake.raw.senate.financial_disclosures.reports is
'One row per report the eFD search lists, the whole list per landing';
comment on column lake.raw.senate.financial_disclosures.reports.path is
'The address of the report''s page on efdsearch.senate.gov; its part after /search/view/ is the kind of page';
comment on column lake.raw.senate.financial_disclosures.reports.title is
'The link text, its HTML entities and spaces as sent; so are the names and the office';
comment on column lake.raw.senate.financial_disclosures.reports.date_filed is
'The day a report was filed online, or received on paper';
comment on column lake.raw.senate.financial_disclosures.reports.state_code is
'The state whose filter lists the report; null where no state''s does';
comment on table lake.raw.senate.financial_disclosures.report_pages is
'The web page of each report as served, a landing per report; a signed link to an attachment in it lasted an hour';
comment on table lake.raw.senate.financial_disclosures.reports_not_opened is
'Reports the search lists whose page the site does not open, and its answer: the status and where it sent us';
