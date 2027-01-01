-- Who left the Senate and may not lobby it for a year or two, as its Secretary publishes them: a report for each year,
-- an XML file with a page of the same rows (docs/sourcing/senate/PEN_post_employment_reports.md).
create schema lake.raw.senate.post_employment;
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.post_employment');

-- Every report the Senate's pages link, in the order they are met, those that lead nowhere too: a landing is the list
-- of one run. The four columns without `not null` are null where, and only where, `served` is false.
create table lake.raw.senate.post_employment.reports (
    row_no bigint not null,
    filename varchar not null,
    label varchar not null,
    linked_from varchar not null,
    served boolean not null,
    last_modified timestamptz,
    bytes bigint,
    sha256 varchar,
    people bigint,
    note varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The people in them, text as sent and untrimmed: a unit is a file. `middle` is null where the XML has no such element.
create table lake.raw.senate.post_employment.separations (
    filename varchar not null,
    row_no bigint not null,
    first varchar not null,
    middle varchar,
    last varchar not null,
    office_name varchar not null,
    begin_date varchar not null,
    end_date varchar not null,
    mark varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The HTML of the front page and of the reports' pages, as sent: a unit is a page. Each download of one differs by a token
-- of the gateway's, so a report's page lands only with its people, and the front page with the list.
create table lake.raw.senate.post_employment.pages (
    filename varchar not null,
    url varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    content varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.senate.post_employment.reports is
'The yearly reports of people who left the Senate that its pages link, as one run found them

One row per link; filename is the XML''s path under /legislative/termination_disclosure/
A report has an archive, 2023/report2023.xml, and until then a copy: report2023.xml
served is false where the link leads to the site''s not-found page; people is 0 for an empty report
note is the page''s footnote to the marks in separations, empty where it has none
sha256 is of the XML: it joins a run''s list to what stood in each file at that time';

comment on table lake.raw.senate.post_employment.separations is
'The people who left the Senate and the period in which they may not lobby it

One row per person, office and report; a landing is a whole file, when its rows change
Reports overlap: report2025.xml repeats 2025/report2025.xml, with the next January added
mark is the * that the page, not the XML, prints after a name: see reports.note
Dates are MM/DD/YYYY text; dd_effective_date is begin_date
dd_as_at_date is the file''s Last-Modified';

comment on table lake.raw.senate.post_employment.pages is
'The pages of the Senate''s post-employment reports, as sent: HTML in UTF-8

One row per page; filename is that of the report, .htm for .xml, or post-employment.htm, which links them
reports.label, linked_from and note and separations.mark are read from these pages
bytes and sha256 are of the page as served, which content gives back exactly
dd_as_at_date is the response''s Date, as the pages have no Last-Modified; dd_effective_date its day';
