-- The clean tables of the Senate's lists of its Members, beside the raw ones of V71.
--   today:   senators, committees, committee_assignments
--   history: service_periods and state_senators since 1789, appointments, deaths_in_office,
--            former_senators, party_changes
--   the files: documents, pages (of PDFs), passages (of the web pages)
-- Who sat when in either chamber, by Bioguide ID, is in V72's terms. Rows come from dd-clean, not
-- from here.
create schema lake.data.senate.members;
-- zstd, as V71 set it for the raw schema: names repeat down every table. Before the creates.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.members');

create table lake.data.senate.members.senators (
    bioguide_id varchar not null,
    lis_member_id varchar,
    last_name varchar not null,
    first_names varchar not null,
    suffix varchar,
    courtesy varchar,
    lis_first_name varchar,
    lis_last_name varchar,
    listed_as varchar,
    party varchar not null,
    state varchar not null,
    senate_class tinyint,
    state_rank tinyint,
    leadership_position varchar,
    home_town varchar,
    address varchar,
    office varchar,
    phone varchar,
    contact_url varchar,
    website_url varchar,
    updated_at timestamptz,
    lis_updated_at timestamptz,
    in_contact_list boolean not null,
    in_lis_list boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.senators.bioguide_id is
'Key: Bioguide ID';
comment on column lake.data.senate.members.senators.lis_member_id is
'ID in the Senate''s legislative system, as its roll calls have it: S316; null where in_lis_list is false';
comment on column lake.data.senate.members.senators.last_name is
'Surname, with its accents';
comment on column lake.data.senate.members.senators.first_names is
'First name, and a middle one where the Senate gives it';
comment on column lake.data.senate.members.senators.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.senate.members.senators.courtesy is
'Mr., Mrs., Ms.; null where in_lis_list is false';
comment on column lake.data.senate.members.senators.lis_first_name is
'First name in the legislative system; null where it has none';
comment on column lake.data.senate.members.senators.lis_last_name is
'Surname there, without accents; null where it has none';
comment on column lake.data.senate.members.senators.listed_as is
'Name, party and State in one: Reed (D-RI); null where in_contact_list is false';
comment on column lake.data.senate.members.senators.party is
'Party as the source codes it: D, R, I';
comment on column lake.data.senate.members.senators.state is
'State represented';
comment on column lake.data.senate.members.senators.senate_class is
'Class of the seat, 1 to 3: when its six years end; null where in_contact_list is false';
comment on column lake.data.senate.members.senators.state_rank is
'1 the senior, 2 the junior Senator of the State; null where in_lis_list is false';
comment on column lake.data.senate.members.senators.leadership_position is
'Majority Leader and so on; null for none';
comment on column lake.data.senate.members.senators.home_town is
'Town of residence; null where not given';
comment on column lake.data.senate.members.senators.address is
'Office in Washington; null where not given';
comment on column lake.data.senate.members.senators.office is
'The same in short; null where not given';
comment on column lake.data.senate.members.senators.phone is
'Telephone in Washington; null where not given';
comment on column lake.data.senate.members.senators.contact_url is
'Page to write to the Senator; null where not given';
comment on column lake.data.senate.members.senators.website_url is
'The Senator''s website; null where not given';
comment on column lake.data.senate.members.senators.updated_at is
'When the Senate last changed the list; null where the Senator is not in it';
comment on column lake.data.senate.members.senators.lis_updated_at is
'When it last changed the one of the legislative system; null where the Senator is not in it';
comment on column lake.data.senate.members.senators.in_contact_list is
'Whether the Senate''s list of contact information has the Senator';
comment on column lake.data.senate.members.senators.in_lis_list is
'Whether the list of the legislative system has: the two are not changed on one day';
comment on column lake.data.senate.members.senators.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.senators.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.senators.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.senators is
'The Senators of today, from the Senate''s two lists of them

One row per Senator in either list; Senators of the past are in state_senators and service_periods';

create table lake.data.senate.members.committees (
    committee_code varchar not null,
    kind varchar not null,
    committee_name varchar not null,
    parent_committee_code varchar not null,
    parent_committee_name varchar not null,
    majority_party varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.committees.committee_code is
'Key: SSAF00 is a committee, SSAF13 a subcommittee of it';
comment on column lake.data.senate.members.committees.kind is
'committee or subcommittee';
comment on column lake.data.senate.members.committees.committee_name is
'Name';
comment on column lake.data.senate.members.committees.parent_committee_code is
'The committee it belongs to; its own code for a committee';
comment on column lake.data.senate.members.committees.parent_committee_name is
'Name of that committee';
comment on column lake.data.senate.members.committees.majority_party is
'Party of the majority: R or D';
comment on column lake.data.senate.members.committees.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.committees.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.committees.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.committees is
'The Senate''s and the joint committees with their subcommittees today

One row per committee or subcommittee; who sits is in committee_assignments';

create table lake.data.senate.members.committee_assignments (
    committee_code varchar not null,
    kind varchar not null,
    committee_name varchar not null,
    parent_committee_code varchar not null,
    bioguide_id varchar,
    last_name varchar not null,
    first_names varchar not null,
    state varchar not null,
    party varchar not null,
    position varchar,
    lis_position varchar,
    list_position smallint,
    in_committee_list boolean not null,
    in_senator_list boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.committee_assignments.committee_code is
'Key with state and last_name; joins committees';
comment on column lake.data.senate.members.committee_assignments.kind is
'committee or subcommittee';
comment on column lake.data.senate.members.committee_assignments.committee_name is
'Name of it';
comment on column lake.data.senate.members.committee_assignments.parent_committee_code is
'The committee it belongs to; its own code for a committee';
comment on column lake.data.senate.members.committee_assignments.bioguide_id is
'The Senator; null for one whom neither the lists of Senators nor the page of the State has yet';
comment on column lake.data.senate.members.committee_assignments.last_name is
'Surname';
comment on column lake.data.senate.members.committee_assignments.first_names is
'First names';
comment on column lake.data.senate.members.committee_assignments.state is
'State represented';
comment on column lake.data.senate.members.committee_assignments.party is
'D or R, the side the seat is counted to: D for an independent too; as in senators where in_committee_list is false';
comment on column lake.data.senate.members.committee_assignments.position is
'Chairman, Ranking, Vice Chairman, Cochairman, Ex Officio, Member; null where in_committee_list is false';
comment on column lake.data.senate.members.committee_assignments.lis_position is
'Position in the legislative system; null for none or a subcommittee';
comment on column lake.data.senate.members.committee_assignments.list_position is
'Place in the committee''s list: its majority first, by rank; null where in_committee_list is false';
comment on column lake.data.senate.members.committee_assignments.in_committee_list is
'Whether the committee''s own list has the seat';
comment on column lake.data.senate.members.committee_assignments.in_senator_list is
'Whether the legislative system has it, which has no subcommittees';
comment on column lake.data.senate.members.committee_assignments.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.committee_assignments.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.committee_assignments.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.committee_assignments is
'Which Senators sit on which committee and subcommittee today

One row per Senator and committee, in either of the Senate''s lists
The lists name Senators by surname and State: bioguide_id is found by those';

create table lake.data.senate.members.service_periods (
    service_no integer not null,
    bioguide_id varchar,
    name_as_printed varchar not null,
    last_name varchar not null,
    first_names varchar not null,
    suffix varchar,
    nickname varchar,
    party varchar not null,
    state varchar not null,
    start_date date,
    end_date date,
    is_serving boolean not null,
    start_as_printed varchar not null,
    end_as_printed varchar,
    other_service varchar,
    footnote varchar,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.service_periods.service_no is
'Key: place in the list';
comment on column lake.data.senate.members.service_periods.bioguide_id is
'Bioguide ID by the page of the State, found by surname and time; null for William Vare, whom the Senate never seated';
comment on column lake.data.senate.members.service_periods.name_as_printed is
'The name';
comment on column lake.data.senate.members.service_periods.last_name is
'Surname';
comment on column lake.data.senate.members.service_periods.first_names is
'First and middle names';
comment on column lake.data.senate.members.service_periods.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.senate.members.service_periods.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.senate.members.service_periods.party is
'Codes as printed, several in turn: D, R, F, DR, W, Anti-Admin/Pro-Admin';
comment on column lake.data.senate.members.service_periods.state is
'State represented';
comment on column lake.data.senate.members.service_periods.start_date is
'First day; null where unknown';
comment on column lake.data.senate.members.service_periods.end_date is
'Last day; null while serving and where printed without a day';
comment on column lake.data.senate.members.service_periods.is_serving is
'Whether the list gives no end';
comment on column lake.data.senate.members.service_periods.start_as_printed is
'First day in the list''s words';
comment on column lake.data.senate.members.service_periods.end_as_printed is
'Last day in the list''s words, such as October 1797; null while serving';
comment on column lake.data.senate.members.service_periods.other_service is
'Other periods of the Senator: Served again 1857; null for none';
comment on column lake.data.senate.members.service_periods.footnote is
'The source''s note to the row, in its words; null for none';
comment on column lake.data.senate.members.service_periods.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.senate.members.service_periods.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.service_periods.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.service_periods.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.service_periods is
'Every period of service of every Senator since 1789, from the Historical Office''s list

One row per period, in the order Senators came; state_senators has the class of the seat and why each left';

create table lake.data.senate.members.state_senators (
    state varchar not null,
    row_no smallint not null,
    senate_class tinyint not null,
    bioguide_id varchar not null,
    senator_name varchar,
    party varchar,
    start_date date,
    end_date date,
    is_serving boolean not null,
    first_congress smallint not null,
    last_congress smallint,
    comments varchar,
    footnotes varchar,
    congresses_as_printed varchar not null,
    start_as_printed varchar not null,
    end_as_printed varchar not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.state_senators.state is
'Key with row_no: postal code';
comment on column lake.data.senate.members.state_senators.row_no is
'Key with state: place on its page';
comment on column lake.data.senate.members.state_senators.senate_class is
'Class of the seat, 1 to 3: when its six years end';
comment on column lake.data.senate.members.state_senators.bioguide_id is
'Bioguide ID by the page''s link';
comment on column lake.data.senate.members.state_senators.senator_name is
'Name, first name first; null for the two rows of William Purtell, which the page leaves blank';
comment on column lake.data.senate.members.state_senators.party is
'Codes as printed, several in turn: D, R, DR, W, J, AJ; null where the page leaves it blank';
comment on column lake.data.senate.members.state_senators.start_date is
'First day; null where a year alone is given';
comment on column lake.data.senate.members.state_senators.end_date is
'Last day; null while serving and where printed without a day';
comment on column lake.data.senate.members.state_senators.is_serving is
'Whether the page says Present';
comment on column lake.data.senate.members.state_senators.first_congress is
'Congress of the first day, counted from it';
comment on column lake.data.senate.members.state_senators.last_congress is
'Congress of the last day, counted from it or else as printed; null while serving';
comment on column lake.data.senate.members.state_senators.comments is
'How the Senator came and left: Appointed, then elected; Died; Resigned; Expelled; null for nothing';
comment on column lake.data.senate.members.state_senators.footnotes is
'The page''s notes to the row, such as a vacancy before it; null for none';
comment on column lake.data.senate.members.state_senators.congresses_as_printed is
'The Congresses on the page, which the days contradict in more than a hundred rows';
comment on column lake.data.senate.members.state_senators.start_as_printed is
'First day in the page''s words';
comment on column lake.data.senate.members.state_senators.end_as_printed is
'Last day in the page''s words, or Present';
comment on column lake.data.senate.members.state_senators.document_id is
'The file it was read from; joins documents and passages';
comment on column lake.data.senate.members.state_senators.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.state_senators.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.state_senators.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.state_senators is
'Every Senator of each State since 1789 by class of seat, from the Senate''s page of the State

One row per period in one seat: who held which seat, when, and how the Senator came and left
The one list of the Senate that has a Bioguide ID for everybody before 1900';

create table lake.data.senate.members.appointments (
    bioguide_id varchar not null,
    senator_name varchar not null,
    last_name varchar not null,
    party varchar not null,
    state varchar not null,
    appointed_date date not null,
    oath_date date,
    elected varchar not null,
    footnote varchar,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.appointments.bioguide_id is
'Key with appointed_date: the Senator';
comment on column lake.data.senate.members.appointments.senator_name is
'Name, first name first';
comment on column lake.data.senate.members.appointments.last_name is
'Surname';
comment on column lake.data.senate.members.appointments.party is
'Party, by code';
comment on column lake.data.senate.members.appointments.state is
'State represented';
comment on column lake.data.senate.members.appointments.appointed_date is
'Key with bioguide_id: day the appointment took effect, by the page';
comment on column lake.data.senate.members.appointments.oath_date is
'Day of the oath; null where none was taken in the Senate';
comment on column lake.data.senate.members.appointments.elected is
'Whether the Senator then won the seat, in the page''s words';
comment on column lake.data.senate.members.appointments.footnote is
'The source''s note to the row, in its words; null for none';
comment on column lake.data.senate.members.appointments.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.senate.members.appointments.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.appointments.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.appointments.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.appointments is
'Who was appointed to a vacant seat in the Senate since 1913, when the people began to elect it

One row per appointment
Filled from service_periods: who was appointed on 1952-08-29, William Purtell, and the State of Arthur Vandenberg';

create table lake.data.senate.members.deaths_in_office (
    bioguide_id varchar,
    senator_name varchar not null,
    last_name varchar not null,
    first_names varchar not null,
    suffix varchar,
    nickname varchar,
    state varchar not null,
    congress smallint not null,
    session tinyint not null,
    died_date date not null,
    after_adjournment boolean not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.deaths_in_office.bioguide_id is
'Bioguide ID by the page''s link or, without one, by name; null where neither tells';
comment on column lake.data.senate.members.deaths_in_office.senator_name is
'Key with died_date: name, surname first';
comment on column lake.data.senate.members.deaths_in_office.last_name is
'Surname';
comment on column lake.data.senate.members.deaths_in_office.first_names is
'First and middle names';
comment on column lake.data.senate.members.deaths_in_office.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.senate.members.deaths_in_office.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.senate.members.deaths_in_office.state is
'State represented';
comment on column lake.data.senate.members.deaths_in_office.congress is
'Congress of the day';
comment on column lake.data.senate.members.deaths_in_office.session is
'Session of it, the last one where it had ended';
comment on column lake.data.senate.members.deaths_in_office.died_date is
'Key with senator_name: day of death';
comment on column lake.data.senate.members.deaths_in_office.after_adjournment is
'Whether the page marks the death as after the Congress had adjourned for good';
comment on column lake.data.senate.members.deaths_in_office.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.senate.members.deaths_in_office.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.deaths_in_office.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.deaths_in_office.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.deaths_in_office is
'The Senators who died in office since 1790

One row per death';

create table lake.data.senate.members.former_senators (
    bioguide_id varchar not null,
    senator_name varchar not null,
    last_name varchar not null,
    first_names varchar not null,
    suffix varchar,
    nickname varchar,
    party varchar not null,
    state varchar not null,
    is_living boolean not null,
    died_date date,
    service_as_printed varchar[],
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.former_senators.bioguide_id is
'Key: Bioguide ID by the page''s link';
comment on column lake.data.senate.members.former_senators.senator_name is
'Name, surname first';
comment on column lake.data.senate.members.former_senators.last_name is
'Surname';
comment on column lake.data.senate.members.former_senators.first_names is
'First and middle names';
comment on column lake.data.senate.members.former_senators.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.senate.members.former_senators.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.senate.members.former_senators.party is
'Party, IPM the Independence Party of Minnesota among them';
comment on column lake.data.senate.members.former_senators.state is
'State represented';
comment on column lake.data.senate.members.former_senators.is_living is
'Whether on the page of the living';
comment on column lake.data.senate.members.former_senators.died_date is
'Day of death; null for the living';
comment on column lake.data.senate.members.former_senators.service_as_printed is
'Periods served, month/day/year; null for the living: join service_periods';
comment on column lake.data.senate.members.former_senators.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.senate.members.former_senators.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.former_senators.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.former_senators.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.former_senators is
'The former Senators alive, and those who died since 2000

One row per former Senator';

create table lake.data.senate.members.party_changes (
    senator_name varchar not null,
    state varchar not null,
    bioguide_id varchar,
    spell_no integer not null,
    party varchar,
    start_year integer,
    end_year integer,
    as_printed varchar not null,
    account varchar not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.senate.members.party_changes.senator_name is
'Key with spell_no: name, first name first';
comment on column lake.data.senate.members.party_changes.state is
'State represented';
comment on column lake.data.senate.members.party_changes.bioguide_id is
'Bioguide ID by name; null where no source tells it';
comment on column lake.data.senate.members.party_changes.spell_no is
'Key with senator_name: place in turn, from 1';
comment on column lake.data.senate.members.party_changes.party is
'Party in words; null in the one line that names none';
comment on column lake.data.senate.members.party_changes.start_year is
'Year it begins; null in that line';
comment on column lake.data.senate.members.party_changes.end_year is
'Year it ends; null for present';
comment on column lake.data.senate.members.party_changes.as_printed is
'The line of the page';
comment on column lake.data.senate.members.party_changes.account is
'The Historical Office''s account of the change, the same in each row of a Senator';
comment on column lake.data.senate.members.party_changes.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.senate.members.party_changes.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.party_changes.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.party_changes.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.party_changes is
'The Senators who changed party while in the Senate since 1890

One row per Senator and party, in turn';

create table lake.data.senate.members.documents (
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
comment on column lake.data.senate.members.documents.document_id is
'Key: path of the file at its source';
comment on column lake.data.senate.members.documents.url is
'Where it was fetched';
comment on column lake.data.senate.members.documents.media_type is
'application/pdf, text/html or text/plain';
comment on column lake.data.senate.members.documents.bytes is
'Size';
comment on column lake.data.senate.members.documents.sha256 is
'SHA-256 of the bytes, which are in the raw table documents';
comment on column lake.data.senate.members.documents.page_count is
'Pages of a PDF; null for others';
comment on column lake.data.senate.members.documents.text_page_count is
'Pages that have text; null for others';
comment on column lake.data.senate.members.documents.text_status is
'text, partial, none, unreadable, or not_pdf for what passages has';
comment on column lake.data.senate.members.documents.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.documents.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.documents.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.documents is
'The files kept as served, without their bytes

One row per file; text of a PDF in pages, of a web page or a text in passages';

create table lake.data.senate.members.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.members', table_name => 'pages'
);
comment on column lake.data.senate.members.pages.document_id is
'Key with page_no; joins documents';
comment on column lake.data.senate.members.pages.page_no is
'Key with document_id: page of the PDF, from 1, not the printed number';
comment on column lake.data.senate.members.pages.page_text is
'Text of the page';
comment on column lake.data.senate.members.pages.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.pages.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.pages.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.pages is
'The text of every page of the PDFs, read without OCR

One row per page; '''' for a page without text';

create table lake.data.senate.members.passages (
    document_id varchar not null,
    passage_no integer not null,
    passage_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.members', table_name => 'passages'
);
comment on column lake.data.senate.members.passages.document_id is
'Key with passage_no; joins documents';
comment on column lake.data.senate.members.passages.passage_no is
'Key with document_id: its place, from 1';
comment on column lake.data.senate.members.passages.passage_text is
'The lines; of a web page a line is a paragraph or a row of a table, its cells parted by |';
comment on column lake.data.senate.members.passages.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.senate.members.passages.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.senate.members.passages.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.senate.members.passages is
'The text of the files that are no PDF: web pages and GPO''s texts

One row per 50 lines, so that a search reads little';

-- Last, as the linter cannot read these.
alter table lake.data.senate.members.senators set sorted by (bioguide_id);
alter table lake.data.senate.members.committees set sorted by (committee_code);
alter table lake.data.senate.members.committee_assignments set sorted by (committee_code, bioguide_id);
alter table lake.data.senate.members.service_periods set sorted by (service_no);
alter table lake.data.senate.members.state_senators set sorted by (state, row_no);
alter table lake.data.senate.members.appointments set sorted by (bioguide_id, appointed_date);
alter table lake.data.senate.members.deaths_in_office set sorted by (senator_name, died_date);
alter table lake.data.senate.members.former_senators set sorted by (bioguide_id);
alter table lake.data.senate.members.party_changes set sorted by (senator_name, spell_no);
alter table lake.data.senate.members.documents set sorted by (document_id);
alter table lake.data.senate.members.pages set sorted by (document_id, page_no);
alter table lake.data.senate.members.passages set sorted by (document_id, passage_no);
