-- The House's reports of official foreign travel, read out of the tables of the Congressional Record. dd_clean.house.foreign_travel
-- builds them from raw.house.foreign_travel, replaced together; documents and pages are the foundation's (dd_clean._documents).

create schema lake.data.house.foreign_travel;

create table lake.data.house.foreign_travel.quarters (
    year integer not null,
    quarter integer not null,
    quarter_name varchar not null,
    days_listed integer not null,
    message varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.quarters is
'Every year and quarter the Clerk''s search form offers, and what it lists

One row per year and quarter in which reports were printed, not travelled in.
Of the last crawl: an older answer is in raw';
comment on column lake.data.house.foreign_travel.quarters.year is
'Year the reports were printed in';
comment on column lake.data.house.foreign_travel.quarters.quarter is
'1 to 4, of that year';
comment on column lake.data.house.foreign_travel.quarters.quarter_name is
'The quarter as the form names it';
comment on column lake.data.house.foreign_travel.quarters.days_listed is
'Rows of clerk_listings for it: days, not reports';
comment on column lake.data.house.foreign_travel.quarters.message is
'What the page says in place of a list';

create table lake.data.house.foreign_travel.clerk_listings (
    year integer not null,
    quarter integer not null,
    row_no integer not null,
    printed_date date not null,
    report_date varchar not null,
    pdf_href varchar,
    txt_href varchar,
    document_id varchar,
    text_filename varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.clerk_listings is
'The days of reports the Clerk offers, and their files

One row per day on which the Congressional Record printed such reports, by the
Clerk''s count. Days are missing, and three are dated otherwise than the Record:
reports has them all.
Of the last crawl';
comment on column lake.data.house.foreign_travel.clerk_listings.year is
'Year searched; joins quarters';
comment on column lake.data.house.foreign_travel.clerk_listings.quarter is
'Quarter searched; joins quarters';
comment on column lake.data.house.foreign_travel.clerk_listings.row_no is
'Place in the list, from 1';
comment on column lake.data.house.foreign_travel.clerk_listings.printed_date is
'report_date as a day of year';
comment on column lake.data.house.foreign_travel.clerk_listings.report_date is
'The day as the page prints it, such as February 10';
comment on column lake.data.house.foreign_travel.clerk_listings.pdf_href is
'Link to the PDF as sent, relative to https://disclosures-clerk.house.gov/; '' leads nowhere';
comment on column lake.data.house.foreign_travel.clerk_listings.txt_href is
'Link to the text as sent, likewise';
comment on column lake.data.house.foreign_travel.clerk_listings.document_id is
'The PDF; joins documents and pages once it has landed';
comment on column lake.data.house.foreign_travel.clerk_listings.text_filename is
'The text; joins text_files and printings once it has landed';

create table lake.data.house.foreign_travel.record_sections (
    section_id varchar not null,
    edition varchar not null,
    year integer not null,
    title varchar not null,
    proceedings_date date,
    issue_date date not null,
    package_id varchar not null,
    granule_id varchar,
    collection_code varchar not null,
    citation varchar not null,
    issue varchar not null,
    url varchar not null,
    pdf_file varchar,
    pdf_size varchar,
    html_file varchar,
    html_size varchar,
    document_id varchar,
    text_filename varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.record_sections is
'Sections of the Congressional Record that may hold House travel reports

One row per section a search of govinfo.gov found. edition daily are the texts
reports come from; bound are the scanned volumes of 1959 to 1995, where only the
sections titled House of Representatives: <day> are fetched.
Of the last crawl';
comment on column lake.data.house.foreign_travel.record_sections.section_id is
'granule_id, or package_id where a whole volume was found';
comment on column lake.data.house.foreign_travel.record_sections.edition is
'daily, from 1994, or bound, 1959 to 1995';
comment on column lake.data.house.foreign_travel.record_sections.year is
'Year searched';
comment on column lake.data.house.foreign_travel.record_sections.title is
'Title of the section, as sent';
comment on column lake.data.house.foreign_travel.record_sections.proceedings_date is
'Day the House sat, as title or issue has it';
comment on column lake.data.house.foreign_travel.record_sections.issue_date is
'Day of the issue; of a bound volume the last day in it';
comment on column lake.data.house.foreign_travel.record_sections.package_id is
'GPO''s id of the issue or volume';
comment on column lake.data.house.foreign_travel.record_sections.granule_id is
'GPO''s id of the section in it';
comment on column lake.data.house.foreign_travel.record_sections.collection_code is
'GPO''s collection: CREC, or GPO;CRECB for the bound edition';
comment on column lake.data.house.foreign_travel.record_sections.citation is
'Citation and title, as sent: 161 Cong. Rec. H4342 - ...';
comment on column lake.data.house.foreign_travel.record_sections.issue is
'Name of the issue, as sent, with its day and for some a speaker';
comment on column lake.data.house.foreign_travel.record_sections.url is
'Address of the section at www.govinfo.gov';
comment on column lake.data.house.foreign_travel.record_sections.pdf_file is
'Path of the PDF in the package, as sent';
comment on column lake.data.house.foreign_travel.record_sections.pdf_size is
'Its size in words, such as 225.5 KB, as sent';
comment on column lake.data.house.foreign_travel.record_sections.html_file is
'Path of the text in the package, as sent';
comment on column lake.data.house.foreign_travel.record_sections.html_size is
'Its size in words';
comment on column lake.data.house.foreign_travel.record_sections.document_id is
'The PDF; joins documents and pages where it was fetched';
comment on column lake.data.house.foreign_travel.record_sections.text_filename is
'The text; joins text_files';

create table lake.data.house.foreign_travel.text_files (
    text_filename varchar not null,
    publisher varchar not null,
    printed_date date not null,
    url varchar not null,
    media_type varchar not null,
    encoding varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    record_issue varchar,
    record_pages varchar,
    line_ending varchar not null,
    line_count integer not null,
    report_count integer not null,
    unread_headings integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.text_files is
'The text files the reports are read from, the Record''s and the Clerk''s

One row per file. The lines of text_lines, put together with line_ending between
them and encoded in encoding, are the file byte for byte: sha256 is of that';
comment on column lake.data.house.foreign_travel.text_files.text_filename is
'CREC-... is the Record''s own, 2022q1jan12.txt the Clerk''s copy';
comment on column lake.data.house.foreign_travel.text_files.publisher is
'record or clerk';
comment on column lake.data.house.foreign_travel.text_files.printed_date is
'Day the file''s publisher gives it; three of the Clerk''s hold the section of another day, which reports.printed_date has';
comment on column lake.data.house.foreign_travel.text_files.url is
'Address it was fetched from';
comment on column lake.data.house.foreign_travel.text_files.media_type is
'text/html, the Record''s, or text/plain';
comment on column lake.data.house.foreign_travel.text_files.encoding is
'Encoding of the bytes: utf-8, or cp1252 for Windows-1252';
comment on column lake.data.house.foreign_travel.text_files.bytes is
'Size of the file';
comment on column lake.data.house.foreign_travel.text_files.sha256 is
'Of the file''s bytes, in hexadecimal';
comment on column lake.data.house.foreign_travel.text_files.record_issue is
'Volume, number and day of the Record, from the top of the text';
comment on column lake.data.house.foreign_travel.text_files.record_pages is
'Its pages, such as H6043-H6045';
comment on column lake.data.house.foreign_travel.text_files.line_ending is
'crlf, the Clerk''s, or lf';
comment on column lake.data.house.foreign_travel.text_files.line_count is
'Rows of text_lines';
comment on column lake.data.house.foreign_travel.text_files.report_count is
'Rows of printings: reports found in it';
comment on column lake.data.house.foreign_travel.text_files.unread_headings is
'Lines that head a report but no table that was found';

create table lake.data.house.foreign_travel.text_lines (
    text_filename varchar not null,
    line_no integer not null,
    kind varchar not null,
    report_id varchar,
    line_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.text_lines is
'Every line of every text file, as served

Join reports on text_filename and line_no between first_line and last_line for
the page a report was read from. The Record''s are HTML: &amp; is an ampersand';
comment on column lake.data.house.foreign_travel.text_lines.text_filename is
'Joins text_files';
comment on column lake.data.house.foreign_travel.text_lines.line_no is
'From 1';
comment on column lake.data.house.foreign_travel.text_lines.kind is
'heading, column_names, row, rule, note, signature, or other for all else';
comment on column lake.data.house.foreign_travel.text_lines.report_id is
'The report this is a printing of, kept or a copy; see printings';
comment on column lake.data.house.foreign_travel.text_lines.line_text is
'The line without its end, blanks and marks included';

create table lake.data.house.foreign_travel.printings (
    text_filename varchar not null,
    printing_no integer not null,
    first_line integer not null,
    last_line integer not null,
    heading varchar not null,
    report_id varchar not null,
    agreement varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.printings is
'Where each report is printed: every copy in every text file

One row per report in a file. agreement = ''kept'' is the one reports and
travel_lines are read from, the Record''s where it has one. A report printed again
on a later day is a report of its own: see reports.earlier_report_id';
comment on column lake.data.house.foreign_travel.printings.text_filename is
'Joins text_files';
comment on column lake.data.house.foreign_travel.printings.printing_no is
'Place among the reports of the file, from 1';
comment on column lake.data.house.foreign_travel.printings.first_line is
'Its heading; joins text_lines.line_no';
comment on column lake.data.house.foreign_travel.printings.last_line is
'The end of its notes and signature';
comment on column lake.data.house.foreign_travel.printings.heading is
'Its heading in this file';
comment on column lake.data.house.foreign_travel.printings.report_id is
'Joins reports';
comment on column lake.data.house.foreign_travel.printings.agreement is
'kept; same as it; heading_differs, or is cut off, the rows the same; rows_differ, the heading the same';

create table lake.data.house.foreign_travel.reports (
    report_id varchar not null,
    printed_date date not null,
    report_no integer not null,
    heading varchar not null,
    body varchar,
    body_kind varchar not null,
    committee_code varchar,
    period_printed varchar,
    period_start date,
    period_end date,
    is_period_corrected boolean not null,
    is_amended boolean not null,
    earlier_report_id varchar,
    earlier_relation varchar,
    replaced_by_report_id varchar,
    is_current boolean not null,
    signer_name varchar,
    signer_title varchar,
    signer_bioguide_id varchar,
    signed_date date,
    signature varchar,
    parse_status varchar not null,
    parse_problems varchar,
    totals_status varchar not null,
    line_count integer not null,
    traveler_count integer not null,
    per_diem_usd double not null,
    transportation_usd double not null,
    other_purposes_usd double not null,
    spent_usd double not null,
    printed_total_usd double,
    spent_difference_usd double,
    text_filename varchar not null,
    first_line integer not null,
    last_line integer not null,
    text_url varchar not null,
    document_id varchar,
    pdf_url varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.reports is
'House reports of official foreign travel, 1994 on: one row per report

A report is what a committee, a delegation or one traveler''s table says of a
period, on the day the Congressional Record printed it. Later ones amend, repeat
or add to earlier ones: read where is_current for the last word.
Sums are of its travel_lines; printed_total_usd is what the report says itself,
and totals_status whether the two agree';
comment on column lake.data.house.foreign_travel.reports.report_id is
'printed_date and report_no: 2022-01-12-01; joins every other table';
comment on column lake.data.house.foreign_travel.reports.printed_date is
'Day of the Congressional Record, months after the travel';
comment on column lake.data.house.foreign_travel.reports.report_no is
'Place among the reports of the day, from 1';
comment on column lake.data.house.foreign_travel.reports.heading is
'The heading in full, as printed, its lines joined';
comment on column lake.data.house.foreign_travel.reports.body is
'Whose travel: the committee, delegation or person the heading names';
comment on column lake.data.house.foreign_travel.reports.body_kind is
'committee, delegation, or other: mostly one person';
comment on column lake.data.house.foreign_travel.reports.committee_code is
'Clerk''s code of the committee of today: FA00 for International Relations too';
comment on column lake.data.house.foreign_travel.reports.period_printed is
'The period in the heading''s words';
comment on column lake.data.house.foreign_travel.reports.period_start is
'First day of it, a misprinted year put right; a committee''s is a quarter';
comment on column lake.data.house.foreign_travel.reports.period_end is
'Last day of it, likewise; June 31 is read as June 30';
comment on column lake.data.house.foreign_travel.reports.is_period_corrected is
'Whether the year in period_printed is a misprint, put right in the two days before this';
comment on column lake.data.house.foreign_travel.reports.is_amended is
'Whether the heading says amended, corrected or addendum';
comment on column lake.data.house.foreign_travel.reports.earlier_report_id is
'The report before it that it replaces or adds to';
comment on column lake.data.house.foreign_travel.reports.earlier_relation is
'replaces: has half of that one''s visits or amounts, or more; adds_to: same body and period, fewer';
comment on column lake.data.house.foreign_travel.reports.replaced_by_report_id is
'The later report that replaces this one';
comment on column lake.data.house.foreign_travel.reports.is_current is
'false where a later report replaces this one';
comment on column lake.data.house.foreign_travel.reports.signer_name is
'Who signed, as printed: the chair, mostly';
comment on column lake.data.house.foreign_travel.reports.signer_title is
'Chairman and the like';
comment on column lake.data.house.foreign_travel.reports.signer_bioguide_id is
'Member who signed, or Senator for a joint committee; joins house.members; null for staff';
comment on column lake.data.house.foreign_travel.reports.signed_date is
'Day beside the signature';
comment on column lake.data.house.foreign_travel.reports.signature is
'The signature as printed, its lines joined';
comment on column lake.data.house.foreign_travel.reports.parse_status is
'parsed; parsed_with_gaps; checks_failed: a total differs; nothing_spent: the form''s box; no_lines';
comment on column lake.data.house.foreign_travel.reports.parse_problems is
'The cells that hold no one amount, by line, and the totals that differ, one to a line of text';
comment on column lake.data.house.foreign_travel.reports.totals_status is
'Of its report_totals, line by line as printed: agrees, grand_total_agrees, differs, none_printed';
comment on column lake.data.house.foreign_travel.reports.line_count is
'Rows of travel_lines';
comment on column lake.data.house.foreign_travel.reports.traveler_count is
'Different names among them';
comment on column lake.data.house.foreign_travel.reports.per_diem_usd is
'US dollars of per diem, lodging and meals, in its lines as printed, misprints with them';
comment on column lake.data.house.foreign_travel.reports.transportation_usd is
'US dollars of transportation, likewise; military flights have no price';
comment on column lake.data.house.foreign_travel.reports.other_purposes_usd is
'US dollars of other purposes, likewise';
comment on column lake.data.house.foreign_travel.reports.spent_usd is
'US dollars in all: the sum of travel_lines.spent_usd';
comment on column lake.data.house.foreign_travel.reports.printed_total_usd is
'The total the report prints for itself, in US dollars: its last, with those of its other tables';
comment on column lake.data.house.foreign_travel.reports.spent_difference_usd is
'spent_usd less printed_total_usd: by how much the lines and the report''s own total disagree';
comment on column lake.data.house.foreign_travel.reports.text_filename is
'The file it is read from; joins text_files and text_lines';
comment on column lake.data.house.foreign_travel.reports.first_line is
'Its heading there';
comment on column lake.data.house.foreign_travel.reports.last_line is
'The end of its notes and signature there';
comment on column lake.data.house.foreign_travel.reports.text_url is
'Address of that file';
comment on column lake.data.house.foreign_travel.reports.document_id is
'The PDF that holds it: its pages, the day''s whole issue or the scan of its day; joins documents and pages';
comment on column lake.data.house.foreign_travel.reports.pdf_url is
'Address of the PDF';

create table lake.data.house.foreign_travel.travel_lines (
    report_id varchar not null,
    line_no integer not null,
    kind varchar not null,
    printed_date date not null,
    body varchar,
    committee_code varchar,
    visit varchar,
    traveler varchar,
    traveler_name varchar,
    is_honorable boolean not null,
    bioguide_id varchar,
    cost_item varchar,
    arrival_printed varchar,
    departure_printed varchar,
    arrival_date date,
    departure_date date,
    country varchar,
    per_diem_foreign double,
    per_diem_usd double,
    transportation_foreign double,
    transportation_usd double,
    other_purposes_foreign double,
    other_purposes_usd double,
    total_foreign double,
    total_usd double,
    spent_usd double,
    spent_basis varchar not null,
    foreign_currency varchar,
    remark varchar,
    unread_amounts varchar,
    is_military_transport boolean not null,
    note_marks varchar[] not null,
    notes varchar[] not null,
    is_current boolean not null,
    is_counted boolean not null,
    also_in_report_id varchar,
    also_in_usd double,
    first_line integer not null,
    last_line integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.travel_lines is
'Who of the House travelled where, when and at what cost: one row per printed line

A visit is a traveler in a country; a cost is a line without one: an airfare, or
the expenses of a delegation. Add up both by spent_usd, where is_counted:
total_usd is at times the total of the whole trip, printed on its last line.
Military flights are named, never priced. The Permanent Select Committee on
Intelligence may leave countries out';
comment on column lake.data.house.foreign_travel.travel_lines.report_id is
'Joins reports';
comment on column lake.data.house.foreign_travel.travel_lines.line_no is
'Place among the lines of the report, from 1';
comment on column lake.data.house.foreign_travel.travel_lines.kind is
'visit: a traveler in a country; cost: a line that names a cost or no country';
comment on column lake.data.house.foreign_travel.travel_lines.printed_date is
'As in reports';
comment on column lake.data.house.foreign_travel.travel_lines.body is
'As in reports: the committee, delegation or person';
comment on column lake.data.house.foreign_travel.travel_lines.committee_code is
'As in reports';
comment on column lake.data.house.foreign_travel.travel_lines.visit is
'The heading over the line: Visit to ..., CODEL ..., a staff';
comment on column lake.data.house.foreign_travel.travel_lines.traveler is
'The name as printed, with title and remarks';
comment on column lake.data.house.foreign_travel.travel_lines.traveler_name is
'The name without title, office and remarks; spelling varies between reports';
comment on column lake.data.house.foreign_travel.travel_lines.is_honorable is
'Whether the name has Hon.: Members, mostly';
comment on column lake.data.house.foreign_travel.travel_lines.bioguide_id is
'Member who travelled, where is_honorable; joins house.members; null if not one person''s name';
comment on column lake.data.house.foreign_travel.travel_lines.cost_item is
'What the cost is, as printed: Commercial airfare';
comment on column lake.data.house.foreign_travel.travel_lines.arrival_printed is
'The arrival cell: month/day, or words such as Canceled';
comment on column lake.data.house.foreign_travel.travel_lines.departure_printed is
'The departure cell';
comment on column lake.data.house.foreign_travel.travel_lines.arrival_date is
'The day of arrival; the year is not printed but the nearest to the period';
comment on column lake.data.house.foreign_travel.travel_lines.departure_date is
'The day of departure, in the year nearest to the arrival; misprints stay';
comment on column lake.data.house.foreign_travel.travel_lines.country is
'The country as printed: also cities, regions and lists; spelling varies';
comment on column lake.data.house.foreign_travel.travel_lines.per_diem_foreign is
'Per diem in foreign_currency';
comment on column lake.data.house.foreign_travel.travel_lines.per_diem_usd is
'Per diem, lodging and meals, in US dollars; refunds negative where so printed';
comment on column lake.data.house.foreign_travel.travel_lines.transportation_foreign is
'Transportation in foreign_currency';
comment on column lake.data.house.foreign_travel.travel_lines.transportation_usd is
'Transportation in US dollars';
comment on column lake.data.house.foreign_travel.travel_lines.other_purposes_foreign is
'Other purposes in foreign_currency';
comment on column lake.data.house.foreign_travel.travel_lines.other_purposes_usd is
'Other purposes in US dollars';
comment on column lake.data.house.foreign_travel.travel_lines.total_foreign is
'The line''s total in foreign_currency';
comment on column lake.data.house.foreign_travel.travel_lines.total_usd is
'The line''s total in US dollars as printed; at times of the whole trip';
comment on column lake.data.house.foreign_travel.travel_lines.spent_usd is
'US dollars of the line: its three costs added up, or what spent_basis says where they are not printed, misprinted or set as foreign';
comment on column lake.data.house.foreign_travel.travel_lines.spent_basis is
'What spent_usd is: costs, costs_some_set_as_foreign, costs_less_a_shared_one, total, total_not_costs, nothing';
comment on column lake.data.house.foreign_travel.travel_lines.foreign_currency is
'The currency in the words of the cells: Euro, FF, Zloty';
comment on column lake.data.house.foreign_travel.travel_lines.remark is
'Other words in the money cells or under the line: (Lodging), N/A';
comment on column lake.data.house.foreign_travel.travel_lines.unread_amounts is
'Column and text of cells with figures that are no one amount: 1,484/00';
comment on column lake.data.house.foreign_travel.travel_lines.is_military_transport is
'Whether a footnote, cell or cost says that the military flew them';
comment on column lake.data.house.foreign_travel.travel_lines.note_marks is
'Marks of the footnotes that qualify the line, in order; [] without';
comment on column lake.data.house.foreign_travel.travel_lines.notes is
'Their words, in the same order; '''' for a mark without a footnote';
comment on column lake.data.house.foreign_travel.travel_lines.is_current is
'false where a later report prints the line again or replaces its report; is_counted is the one filter to add up by';
comment on column lake.data.house.foreign_travel.travel_lines.is_counted is
'Whether to add the line up: current, and no other report has the same visit or cost with as much or more';
comment on column lake.data.house.foreign_travel.travel_lines.also_in_report_id is
'Another current report with the same visit or cost; is_counted is true in one of the two';
comment on column lake.data.house.foreign_travel.travel_lines.also_in_usd is
'US dollars that report has for the visit, or for the cost';
comment on column lake.data.house.foreign_travel.travel_lines.first_line is
'The line it begins on; joins text_lines on reports.text_filename';
comment on column lake.data.house.foreign_travel.travel_lines.last_line is
'The line it ends on';

create table lake.data.house.foreign_travel.report_totals (
    report_id varchar not null,
    total_no integer not null,
    label varchar not null,
    covers varchar not null,
    first_travel_line integer,
    last_travel_line integer,
    status varchar not null,
    printed_per_diem_foreign double,
    printed_per_diem_usd double,
    printed_transportation_foreign double,
    printed_transportation_usd double,
    printed_other_purposes_foreign double,
    printed_other_purposes_usd double,
    printed_total_foreign double,
    printed_total_usd double,
    summed_per_diem_usd double not null,
    summed_transportation_usd double not null,
    summed_other_purposes_usd double not null,
    summed_total_usd double not null,
    unread_amounts varchar,
    source_line integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.report_totals is
'The totals the reports print, beside what their lines add up to

One row per printed total. status differs is the publisher''s sum against the
lines as printed: both are kept as they stand';
comment on column lake.data.house.foreign_travel.report_totals.report_id is
'Joins reports';
comment on column lake.data.house.foreign_travel.report_totals.total_no is
'Place among the totals of the report, from 1';
comment on column lake.data.house.foreign_travel.report_totals.label is
'As printed: Committee total; '''' for a row that adds up the lines above it without saying so';
comment on column lake.data.house.foreign_travel.report_totals.covers is
'report: all lines above it; section: some of them, or the total of one of two tables';
comment on column lake.data.house.foreign_travel.report_totals.first_travel_line is
'First travel_lines.line_no it is compared with';
comment on column lake.data.house.foreign_travel.report_totals.last_travel_line is
'Last of them';
comment on column lake.data.house.foreign_travel.report_totals.status is
'agrees: every printed dollar figure, to a dollar; grand_total_agrees: that one alone; differs; blank';
comment on column lake.data.house.foreign_travel.report_totals.printed_per_diem_foreign is
'Per diem, in foreign currency; a few hold dollars set a column too far left';
comment on column lake.data.house.foreign_travel.report_totals.printed_per_diem_usd is
'Per diem, in US dollars, as printed';
comment on column lake.data.house.foreign_travel.report_totals.printed_transportation_foreign is
'Transportation, in foreign currency; a few hold dollars set a column too far left';
comment on column lake.data.house.foreign_travel.report_totals.printed_transportation_usd is
'Transportation, in US dollars, as printed';
comment on column lake.data.house.foreign_travel.report_totals.printed_other_purposes_foreign is
'Other purposes, in foreign currency; a few hold dollars set a column too far left';
comment on column lake.data.house.foreign_travel.report_totals.printed_other_purposes_usd is
'Other purposes, in US dollars, as printed';
comment on column lake.data.house.foreign_travel.report_totals.printed_total_foreign is
'Total, in foreign currency; a few hold dollars set a column too far left';
comment on column lake.data.house.foreign_travel.report_totals.printed_total_usd is
'Total, in US dollars, as printed';
comment on column lake.data.house.foreign_travel.report_totals.summed_per_diem_usd is
'Sum of per_diem_usd of the lines it covers';
comment on column lake.data.house.foreign_travel.report_totals.summed_transportation_usd is
'Sum of transportation_usd';
comment on column lake.data.house.foreign_travel.report_totals.summed_other_purposes_usd is
'Sum of other_purposes_usd';
comment on column lake.data.house.foreign_travel.report_totals.summed_total_usd is
'Sum of total_usd, as printed line by line';
comment on column lake.data.house.foreign_travel.report_totals.unread_amounts is
'Column and text of cells with figures that are no one amount';
comment on column lake.data.house.foreign_travel.report_totals.source_line is
'The line it is on; joins text_lines on reports.text_filename';

create table lake.data.house.foreign_travel.report_notes (
    report_id varchar not null,
    note_no integer not null,
    mark varchar,
    note_text varchar not null,
    travel_lines_marked integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.report_notes is
'The footnotes and remarks under the tables

Marks 1 and 2 are those of the form: what per diem is, and that dollars are given
beside foreign currency. travel_lines.notes has the others beside their lines';
comment on column lake.data.house.foreign_travel.report_notes.report_id is
'Joins reports';
comment on column lake.data.house.foreign_travel.report_notes.note_no is
'Place under the table, from 1';
comment on column lake.data.house.foreign_travel.report_notes.mark is
'The mark it explains: 3, or an abbreviation in the table';
comment on column lake.data.house.foreign_travel.report_notes.note_text is
'Its words, lines joined';
comment on column lake.data.house.foreign_travel.report_notes.travel_lines_marked is
'Lines of the report that have the mark';

create table lake.data.house.foreign_travel.scanned_reports (
    document_id varchar not null,
    page_no integer not null,
    heading_no integer not null,
    printed_date date not null,
    heading varchar not null,
    body varchar,
    body_kind varchar not null,
    committee_code varchar,
    period_printed varchar,
    period_start date,
    period_end date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.foreign_travel.scanned_reports is
'Headings of reports of 1959 to 1995 in the scanned bound Record

An index into documents and pages: the text of a scan is too poor to read its
tables, so what was spent is on the page and nowhere else. Headings misread by
the scan are missing or garbled, and those of 1994 and 1995 repeat reports';
comment on column lake.data.house.foreign_travel.scanned_reports.document_id is
'The day of the House; joins documents and pages';
comment on column lake.data.house.foreign_travel.scanned_reports.page_no is
'Page of that PDF the heading is on';
comment on column lake.data.house.foreign_travel.scanned_reports.heading_no is
'Place among the headings of the page, from 1';
comment on column lake.data.house.foreign_travel.scanned_reports.printed_date is
'Day of the Record';
comment on column lake.data.house.foreign_travel.scanned_reports.heading is
'As the scan''s text has it, its lines joined; ends in Continued where the table goes on from the page before';
comment on column lake.data.house.foreign_travel.scanned_reports.body is
'Whose travel, as far as it was read';
comment on column lake.data.house.foreign_travel.scanned_reports.body_kind is
'committee, delegation or other, as in reports';
comment on column lake.data.house.foreign_travel.scanned_reports.committee_code is
'Clerk''s code of the committee of today, as in reports';
comment on column lake.data.house.foreign_travel.scanned_reports.period_printed is
'The period in the heading''s words';
comment on column lake.data.house.foreign_travel.scanned_reports.period_start is
'First day of it';
comment on column lake.data.house.foreign_travel.scanned_reports.period_end is
'Last day of it';

-- The documents and the text of their pages.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.foreign_travel');
create table lake.data.house.foreign_travel.documents (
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
create table lake.data.house.foreign_travel.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.foreign_travel', table_name => 'pages'
);
alter table lake.data.house.foreign_travel.documents set sorted by (document_id);
alter table lake.data.house.foreign_travel.pages set sorted by (document_id, page_no);

comment on table lake.data.house.foreign_travel.documents is
'The PDFs of the foreign travel reports: what each is, and whether it has text

One row per document: the Clerk''s 2022q1jan12.pdf, the Record''s CREC-... and, for
1959 to 1995, a whole day of the House scanned from the bound Record, GPO-CRECB-....
The bytes are in lake.raw.house.foreign_travel.documents';
comment on table lake.data.house.foreign_travel.pages is
'The text of each page of those PDFs, as pypdf reads it

The reports of 1994 on are better read in text_lines. That of the scans is the
publisher''s own reading of the image: words are searchable, tables are not';

comment on column lake.data.house.foreign_travel.documents.document_id is
'File name at the publisher; joins reports, scanned_reports, clerk_listings and record_sections';
comment on column lake.data.house.foreign_travel.documents.url is
'Address it was fetched from';
comment on column lake.data.house.foreign_travel.documents.media_type is
'application/pdf';
comment on column lake.data.house.foreign_travel.documents.bytes is
'Size of the file';
comment on column lake.data.house.foreign_travel.documents.sha256 is
'Of its bytes, in hexadecimal; the same for the same file';
comment on column lake.data.house.foreign_travel.documents.page_count is
'Pages; null where the file could not be read';
comment on column lake.data.house.foreign_travel.documents.text_page_count is
'Pages that have text; null likewise';
comment on column lake.data.house.foreign_travel.documents.text_status is
'text: every page has some; partial; none; unreadable; not_pdf';

comment on column lake.data.house.foreign_travel.pages.document_id is
'Joins documents';
comment on column lake.data.house.foreign_travel.pages.page_no is
'From 1, in the file: not the page of the Record';
comment on column lake.data.house.foreign_travel.pages.page_text is
'Its text; '' where it has none';

alter table lake.data.house.foreign_travel.quarters set sorted by (year, quarter);
alter table lake.data.house.foreign_travel.clerk_listings set sorted by (year, quarter, row_no);
alter table lake.data.house.foreign_travel.record_sections set sorted by (section_id);
alter table lake.data.house.foreign_travel.text_files set sorted by (text_filename);
alter table lake.data.house.foreign_travel.text_lines set sorted by (text_filename, line_no);
alter table lake.data.house.foreign_travel.printings set sorted by (text_filename, printing_no);
alter table lake.data.house.foreign_travel.reports set sorted by (report_id);
alter table lake.data.house.foreign_travel.travel_lines set sorted by (report_id, line_no);
alter table lake.data.house.foreign_travel.report_totals set sorted by (report_id, total_no);
alter table lake.data.house.foreign_travel.report_notes set sorted by (report_id, note_no);
alter table lake.data.house.foreign_travel.scanned_reports set sorted by (document_id, page_no, heading_no);
