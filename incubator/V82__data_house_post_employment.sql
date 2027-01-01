-- Who left the House and until when they may not lobby it: the list of V80 with its names, offices and days read.
-- The Senate's table of the same shape is in V83. Rows come from dd-clean, not from here.
create schema lake.data.house.post_employment;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.post_employment');

create table lake.data.house.post_employment.notifications (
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
comment on column lake.data.house.post_employment.notifications.notification_id is
'Key: made of the name, office and day, so a corrected one gets another';
comment on column lake.data.house.post_employment.notifications.chamber is
'house; the Senate''s table has the same columns';
comment on column lake.data.house.post_employment.notifications.person_name is
'First, middle and last name and suffix, in the source''s capitals';
comment on column lake.data.house.post_employment.notifications.name_as_published is
'As the text file has it: LAST,FIRST, M or Last,The Honorable First M.';
comment on column lake.data.house.post_employment.notifications.first_name is
'Given names, less a nickname and initials after the first; null where no comma tells them from the last';
comment on column lake.data.house.post_employment.notifications.middle_name is
'Initials after the first name; null for none';
comment on column lake.data.house.post_employment.notifications.last_name is
'Surname without its suffix; the whole name where first_name is null';
comment on column lake.data.house.post_employment.notifications.name_suffix is
'Jr., Sr., II, III or IV, as published; null for none';
comment on column lake.data.house.post_employment.notifications.nickname is
'Name in quotation marks, such as Bud; null for none';
comment on column lake.data.house.post_employment.notifications.first_name_key is
'First word of first_name in lower case, letters alone, no accents; null where that is';
comment on column lake.data.house.post_employment.notifications.last_name_key is
'last_name the same way; joins house.members.name_keys.last_name_keys';
comment on column lake.data.house.post_employment.notifications.person_kind is
'member, officer or employee, or test: one row the Clerk typed to try';
comment on column lake.data.house.post_employment.notifications.member_known_by is
'title (The Honorable) or own office (of the same name); null for others';
comment on column lake.data.house.post_employment.notifications.bioguide_id is
'Of the person, if a Member; null for staff, or if not just one fits';
comment on column lake.data.house.post_employment.notifications.office_name is
'Office left, as published but for spare spaces; often cut at 30 characters';
comment on column lake.data.house.post_employment.notifications.office_kind is
'member, committee, leadership, administration, member organization or test';
comment on column lake.data.house.post_employment.notifications.committee_code is
'Code today, such as AP00; joins house.members.committees; null if none';
comment on column lake.data.house.post_employment.notifications.committee_name is
'Committee in full under its name today; null for other offices';
comment on column lake.data.house.post_employment.notifications.leadership_office is
'One name for a leader''s office however spelt, such as Majority Leader';
comment on column lake.data.house.post_employment.notifications.office_party is
'D or R where the office''s name says it; null on most';
comment on column lake.data.house.post_employment.notifications.office_member_last_name is
'Member whose office it is; null for others and where a district stands';
comment on column lake.data.house.post_employment.notifications.office_member_first_name is
'First names of that Member; null where not given';
comment on column lake.data.house.post_employment.notifications.office_member_last_name_key is
'office_member_last_name as last_name_key';
comment on column lake.data.house.post_employment.notifications.office_member_first_name_key is
'First of those names that is no initial, as first_name_key; else initials';
comment on column lake.data.house.post_employment.notifications.office_member_bioguide_id is
'Of the Member whose office it was; null if it names none, or not just one fits';
comment on column lake.data.house.post_employment.notifications.office_state is
'State, where the office is named by its district; null on most';
comment on column lake.data.house.post_employment.notifications.office_district is
'Number of that district, 0 at large; null on most';
comment on column lake.data.house.post_employment.notifications.termination_date is
'Last day in the job; the Senate''s is the day after: compare by restriction_start_date';
comment on column lake.data.house.post_employment.notifications.termination_year is
'Year of termination_date';
comment on column lake.data.house.post_employment.notifications.restriction_start_date is
'First day of the restriction: the day after termination_date';
comment on column lake.data.house.post_employment.notifications.restriction_end_date is
'Last day of the restriction: the day before eligibility_date';
comment on column lake.data.house.post_employment.notifications.eligibility_date is
'First day the person may lobby the former office again, as published';
comment on column lake.data.house.post_employment.notifications.restriction_days is
'From termination_date to eligibility_date: 365 or 366';
comment on column lake.data.house.post_employment.notifications.is_in_force is
'Whether it ran on the day of dd_sourced_at; for today use eligibility_date';
comment on column lake.data.house.post_employment.notifications.repeats_notification_id is
'The row that lists the same Member, office and day again; null on all but 2';
comment on column lake.data.house.post_employment.notifications.termination_date_as_published is
'TerminationDate as sent';
comment on column lake.data.house.post_employment.notifications.end_date_as_published is
'LobbyingEligibilityDate as sent';
comment on column lake.data.house.post_employment.notifications.source_filename is
'PostEmployment.txt';
comment on column lake.data.house.post_employment.notifications.source_row_no is
'Its place in the list, from 1; joins raw notifications_txt.row_no';
comment on column lake.data.house.post_employment.notifications.dd_effective_date is
'termination_date';
comment on column lake.data.house.post_employment.notifications.dd_as_at_date is
'When the Clerk last wrote the file';
comment on column lake.data.house.post_employment.notifications.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.house.post_employment.notifications is
'Who left the House since November 2007, and when they may lobby it again

One row per person and office left: staff shared by several offices have a row for each
The list last landed; what it said before is in the landings of raw notifications_txt
person_kind tells Members from staff; the source has no other word for what a person did';

alter table lake.data.house.post_employment.notifications set sorted by (termination_date, last_name_key);
