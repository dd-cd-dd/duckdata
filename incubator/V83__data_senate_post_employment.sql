-- Who left the Senate and until when they may not lobby it: the reports of V81 as one list, in the shape of the House's
-- of V82, and beside it each line of each report, the reports and their pages. Rows come from dd-clean, not from here.
create schema lake.data.senate.post_employment;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.post_employment');

create table lake.data.senate.post_employment.notifications (
    notification_id varchar not null,
    chamber varchar not null,
    person_name varchar not null,
    name_as_published varchar not null,
    first_name varchar,
    middle_name varchar,
    last_name varchar not null,
    name_suffix varchar,
    nickname varchar,
    first_name_key varchar,
    last_name_key varchar not null,
    person_kind varchar not null,
    member_known_by varchar,
    bioguide_id varchar,
    office_name varchar not null,
    office_kind varchar not null,
    committee_code varchar,
    committee_name varchar,
    leadership_office varchar,
    office_party varchar,
    office_member_last_name varchar,
    office_member_first_name varchar,
    office_member_last_name_key varchar,
    office_member_first_name_key varchar,
    office_member_bioguide_id varchar,
    office_state varchar,
    office_district smallint,
    termination_date date not null,
    termination_year smallint not null,
    restriction_start_date date not null,
    restriction_end_date date,
    eligibility_date date,
    restriction_days integer,
    is_in_force boolean,
    repeats_notification_id varchar,
    termination_date_as_published varchar not null,
    end_date_as_published varchar not null,
    source_filename varchar not null,
    source_row_no bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.post_employment.notifications.notification_id is
'Key: made of the name, office and day, so a corrected one gets another';
comment on column lake.data.senate.post_employment.notifications.chamber is
'senate; the House''s table has the same columns';
comment on column lake.data.senate.post_employment.notifications.person_name is
'First, middle and last name and suffix, in the source''s capitals';
comment on column lake.data.senate.post_employment.notifications.name_as_published is
'Last, First Middle, as on the report''s page, less the mark';
comment on column lake.data.senate.post_employment.notifications.first_name is
'First name; some are two; null for none';
comment on column lake.data.senate.post_employment.notifications.middle_name is
'Middle name, mostly an initial; null for none';
comment on column lake.data.senate.post_employment.notifications.last_name is
'Surname without its suffix';
comment on column lake.data.senate.post_employment.notifications.name_suffix is
'Jr., Sr., II, III or IV, as published; null for none';
comment on column lake.data.senate.post_employment.notifications.nickname is
'Null: the Senate gives none';
comment on column lake.data.senate.post_employment.notifications.first_name_key is
'First word of first_name in lower case, letters alone, no accents; null where that is';
comment on column lake.data.senate.post_employment.notifications.last_name_key is
'last_name the same way; joins house.members.name_keys.last_name_keys';
comment on column lake.data.senate.post_employment.notifications.person_kind is
'member, vice president, or officer or employee';
comment on column lake.data.senate.post_employment.notifications.member_known_by is
'two years, which Senators alone get, or own office; null for others';
comment on column lake.data.senate.post_employment.notifications.bioguide_id is
'Of the person, if a Senator; null for staff, or if not just one fits';
comment on column lake.data.senate.post_employment.notifications.office_name is
'Office left, as published but for spare spaces; cut at 30 characters';
comment on column lake.data.senate.post_employment.notifications.office_kind is
'member, committee, leadership, administration, vice president or other';
comment on column lake.data.senate.post_employment.notifications.committee_code is
'Code today, such as SSAP00; joins senate.members.committees; null if none';
comment on column lake.data.senate.post_employment.notifications.committee_name is
'Committee in full, of a subcommittee its parent; null for other offices';
comment on column lake.data.senate.post_employment.notifications.leadership_office is
'One name for a leader''s office however spelt, with its consultants';
comment on column lake.data.senate.post_employment.notifications.office_party is
'D, R or N as published in the office''s name; the Senate does not explain N';
comment on column lake.data.senate.post_employment.notifications.office_member_last_name is
'Senator whose office it is, or whose staff of a committee; null for others';
comment on column lake.data.senate.post_employment.notifications.office_member_first_name is
'Initial, where the office''s name tells two Senators apart by it';
comment on column lake.data.senate.post_employment.notifications.office_member_last_name_key is
'office_member_last_name as last_name_key';
comment on column lake.data.senate.post_employment.notifications.office_member_first_name_key is
'First of those names that is no initial, as first_name_key; else initials';
comment on column lake.data.senate.post_employment.notifications.office_member_bioguide_id is
'Of the Senator whose office it was; null if it names none, or not just one fits';
comment on column lake.data.senate.post_employment.notifications.office_state is
'State, where the office''s name gives it; null on most';
comment on column lake.data.senate.post_employment.notifications.office_district is
'Null: Senators have none';
comment on column lake.data.senate.post_employment.notifications.termination_date is
'First day barred, for staff the day after the last; the House''s is the last';
comment on column lake.data.senate.post_employment.notifications.termination_year is
'Year of termination_date';
comment on column lake.data.senate.post_employment.notifications.restriction_start_date is
'First day of the restriction, as published: termination_date';
comment on column lake.data.senate.post_employment.notifications.restriction_end_date is
'Last day of the restriction, as published; null for one that is no day';
comment on column lake.data.senate.post_employment.notifications.eligibility_date is
'First day the person may lobby again: the day after restriction_end_date';
comment on column lake.data.senate.post_employment.notifications.restriction_days is
'From termination_date to eligibility_date: a year, two for Senators';
comment on column lake.data.senate.post_employment.notifications.is_in_force is
'Whether it ran on the day reports was read; for today use eligibility_date';
comment on column lake.data.senate.post_employment.notifications.repeats_notification_id is
'Null: reports that repeat a person are one row';
comment on column lake.data.senate.post_employment.notifications.termination_date_as_published is
'begin_date as sent';
comment on column lake.data.senate.post_employment.notifications.end_date_as_published is
'end_date as sent';
comment on column lake.data.senate.post_employment.notifications.source_filename is
'Report the row is from, the last changed that has it; joins reports';
comment on column lake.data.senate.post_employment.notifications.source_row_no is
'Its place in that report, from 1; joins report_entries.row_no';
comment on column lake.data.senate.post_employment.notifications.dd_effective_date is
'termination_date';
comment on column lake.data.senate.post_employment.notifications.dd_as_at_date is
'When the Senate last changed the report';
comment on column lake.data.senate.post_employment.notifications.dd_sourced_at is
'Start of the scrape that landed the report';
comment on table lake.data.senate.post_employment.notifications is
'Who left the Senate since November 2007, and when they may lobby it again

One row per person, office and day of leaving, however many reports list it: see report_entries
Of two reports that differ, the one changed last counts
person_kind tells Senators from staff; the source has no other word for what a person did';

create table lake.data.senate.post_employment.report_entries (
    notification_id varchar not null,
    filename varchar not null,
    row_no bigint not null,
    report_year smallint not null,
    report_kind varchar not null,
    is_source boolean not null,
    is_corrected boolean not null,
    first_name varchar not null,
    middle_name varchar,
    last_name varchar not null,
    office_name varchar not null,
    begin_date date not null,
    end_date date,
    begin_date_as_published varchar not null,
    end_date_as_published varchar not null,
    mark varchar,
    mark_note varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.post_employment.report_entries.notification_id is
'The notification it tells of; joins notifications';
comment on column lake.data.senate.post_employment.report_entries.filename is
'Key with row_no: the report; joins reports';
comment on column lake.data.senate.post_employment.report_entries.row_no is
'Place in the report, from 1';
comment on column lake.data.senate.post_employment.report_entries.report_year is
'Year of the report';
comment on column lake.data.senate.post_employment.report_entries.report_kind is
'running or archive, as in reports';
comment on column lake.data.senate.post_employment.report_entries.is_source is
'Whether notifications has its row from this line: one line of each';
comment on column lake.data.senate.post_employment.report_entries.is_corrected is
'Whether a report changed later gives the same departure other dates';
comment on column lake.data.senate.post_employment.report_entries.first_name is
'As sent';
comment on column lake.data.senate.post_employment.report_entries.middle_name is
'As sent; null where blank or missing';
comment on column lake.data.senate.post_employment.report_entries.last_name is
'As sent, with any suffix';
comment on column lake.data.senate.post_employment.report_entries.office_name is
'As sent, but for spare spaces';
comment on column lake.data.senate.post_employment.report_entries.begin_date is
'First day of the restriction by this report';
comment on column lake.data.senate.post_employment.report_entries.end_date is
'Last day by this report; null for one that is no day';
comment on column lake.data.senate.post_employment.report_entries.begin_date_as_published is
'begin_date as sent';
comment on column lake.data.senate.post_employment.report_entries.end_date_as_published is
'end_date as sent';
comment on column lake.data.senate.post_employment.report_entries.mark is
'* where the page prints one after the name; null for none';
comment on column lake.data.senate.post_employment.report_entries.mark_note is
'What the page says the mark means; null for none';
comment on column lake.data.senate.post_employment.report_entries.dd_effective_date is
'begin_date';
comment on column lake.data.senate.post_employment.report_entries.dd_as_at_date is
'When the Senate last changed the report';
comment on column lake.data.senate.post_employment.report_entries.dd_sourced_at is
'Start of the scrape that landed the report';
comment on table lake.data.senate.post_employment.report_entries is
'Every line of every report the Senate serves, as it reads there

One row per person and report: a running report and the archive of its year repeat each other
Count people in notifications, not here';

create table lake.data.senate.post_employment.reports (
    filename varchar not null,
    report_year smallint not null,
    report_kind varchar not null,
    label varchar not null,
    link_no bigint not null,
    linked_from_url varchar not null,
    is_served boolean not null,
    people bigint,
    note varchar,
    xml_url varchar not null,
    xml_modified_at timestamptz,
    xml_bytes bigint,
    xml_sha256 varchar,
    page_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.post_employment.reports.filename is
'Key: 2023/report2023.xml is an archive, report2023.xml a running report';
comment on column lake.data.senate.post_employment.reports.report_year is
'Year of the report';
comment on column lake.data.senate.post_employment.reports.report_kind is
'running: kept through the year, then left as it was; archive: made after it';
comment on column lake.data.senate.post_employment.reports.label is
'Words of the link to it';
comment on column lake.data.senate.post_employment.reports.link_no is
'Order in which the links were met, from 1';
comment on column lake.data.senate.post_employment.reports.linked_from_url is
'Page with the link; joins web_pages.page_url';
comment on column lake.data.senate.post_employment.reports.is_served is
'Whether the link opens; false for the running reports the Senate removed';
comment on column lake.data.senate.post_employment.reports.people is
'Lines in it, those of report_entries; null if not served';
comment on column lake.data.senate.post_employment.reports.note is
'Footnote of its page, with the mark it explains; null for none';
comment on column lake.data.senate.post_employment.reports.xml_url is
'Address of the XML file';
comment on column lake.data.senate.post_employment.reports.xml_modified_at is
'When the Senate last changed the XML; null if not served';
comment on column lake.data.senate.post_employment.reports.xml_bytes is
'Size of the XML; null if not served';
comment on column lake.data.senate.post_employment.reports.xml_sha256 is
'SHA-256 of the XML; null if not served';
comment on column lake.data.senate.post_employment.reports.page_url is
'Address of its page; joins web_pages';
comment on column lake.data.senate.post_employment.reports.dd_effective_date is
'Day of dd_as_at_date';
comment on column lake.data.senate.post_employment.reports.dd_as_at_date is
'When the front page was served';
comment on column lake.data.senate.post_employment.reports.dd_sourced_at is
'Start of the scrape that read the list';
comment on table lake.data.senate.post_employment.reports is
'The yearly reports that the Senate''s pages link, those gone too

One row per link, as the last run found them';

create table lake.data.senate.post_employment.web_pages (
    page_url varchar not null,
    page_kind varchar not null,
    title varchar not null,
    page_text varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.post_employment.web_pages.page_url is
'Key: address of the page; joins reports';
comment on column lake.data.senate.post_employment.web_pages.page_kind is
'front page, which links the reports, or report';
comment on column lake.data.senate.post_employment.web_pages.title is
'Title of the page';
comment on column lake.data.senate.post_employment.web_pages.page_text is
'Text the page shows, menus included, a line to a block or table row';
comment on column lake.data.senate.post_employment.web_pages.bytes is
'Size of the page as served';
comment on column lake.data.senate.post_employment.web_pages.sha256 is
'SHA-256 of it, another on each download; joins raw pages';
comment on column lake.data.senate.post_employment.web_pages.dd_effective_date is
'Day of dd_as_at_date';
comment on column lake.data.senate.post_employment.web_pages.dd_as_at_date is
'When the page was served';
comment on column lake.data.senate.post_employment.web_pages.dd_sourced_at is
'Start of the scrape that landed it';
comment on table lake.data.senate.post_employment.web_pages is
'The text of the Senate''s post-employment page and of the page of each report

One row per page; the HTML as served is in raw pages';

alter table lake.data.senate.post_employment.notifications set sorted by (termination_date, last_name_key);
alter table lake.data.senate.post_employment.report_entries set sorted by (filename, row_no);
