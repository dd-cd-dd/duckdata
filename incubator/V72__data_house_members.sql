-- The clean tables of who sits and sat in Congress, beside the raw ones of V70: one table per thing a
-- source publishes, and three made of all of them.
--   who a person is: persons, terms (in which Congress and chamber), name_keys (to find one by name)
--   the Clerk today: member_lists, current_members, members_elect, committees, committee_assignments,
--                    service_tenures
--   the Directory:   directory_editions, directory_sections, directory_members
--   the book:        biographies, biography_service
--   seen at work:    roll_calls, roll_call_votes, hearings and its three, record_issues, record_members,
--                    bill_histories, bill_history_members
--   the files:       documents, pages (of PDFs), passages (of the others)
-- The Senate's own lists are in V73. Rows come from dd-clean, not from here.
create schema lake.data.house.members;
-- zstd, as V70 set it for the raw schema: names repeat down every table. Before the creates.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.members');

create table lake.data.house.members.member_lists (
    filename varchar not null,
    congress smallint not null,
    congress_text varchar not null,
    session tinyint not null,
    is_members_elect boolean not null,
    published_date date not null,
    majority_party varchar not null,
    minority_party varchar not null,
    clerk_name varchar not null,
    website_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.member_lists.filename is
'Key: MemberData.xml is today''s list';
comment on column lake.data.house.members.member_lists.congress is
'Congress the list is of';
comment on column lake.data.house.members.member_lists.congress_text is
'The same in the Clerk''s words';
comment on column lake.data.house.members.member_lists.session is
'Session of that Congress, 1 or 2';
comment on column lake.data.house.members.member_lists.is_members_elect is
'Whether it lists who was elected, not who sits';
comment on column lake.data.house.members.member_lists.published_date is
'Day the Clerk dates the file';
comment on column lake.data.house.members.member_lists.majority_party is
'Party of the majority: R or D';
comment on column lake.data.house.members.member_lists.minority_party is
'Party of the minority';
comment on column lake.data.house.members.member_lists.clerk_name is
'The Clerk of the House who signs it';
comment on column lake.data.house.members.member_lists.website_url is
'The Clerk''s website';
comment on column lake.data.house.members.member_lists.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.member_lists.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.member_lists.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.member_lists is
'The Clerk''s files of Members: today''s list and the unofficial ones of Members-elect

One row per file; joins current_members and members_elect by filename';

create table lake.data.house.members.current_members (
    filename varchar not null,
    congress smallint not null,
    seat varchar not null,
    state varchar not null,
    state_name varchar not null,
    district smallint not null,
    district_name varchar not null,
    is_vacant boolean not null,
    bioguide_id varchar,
    last_name varchar,
    first_name varchar,
    middle_name varchar,
    suffix varchar,
    nickname varchar,
    courtesy varchar,
    official_name varchar,
    formal_name varchar,
    list_name varchar,
    sort_name varchar,
    party varchar,
    caucus varchar,
    prior_congress smallint,
    home_town varchar,
    office_building varchar,
    office_room varchar,
    office_zip varchar,
    office_zip4 varchar,
    phone varchar,
    elected_date date,
    sworn_date date,
    footnote varchar,
    predecessor_cause varchar,
    predecessor_bioguide_id varchar,
    predecessor_last_name varchar,
    predecessor_first_name varchar,
    predecessor_middle_name varchar,
    predecessor_official_name varchar,
    predecessor_formal_name varchar,
    predecessor_title varchar,
    predecessor_sort_name varchar,
    predecessor_party varchar,
    predecessor_vacate_date date,
    predecessor_footnote varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.current_members.filename is
'The Clerk''s file, MemberData.xml';
comment on column lake.data.house.members.current_members.congress is
'Congress of the list';
comment on column lake.data.house.members.current_members.seat is
'Key: State and district, such as AZ07; 00 is at large';
comment on column lake.data.house.members.current_members.state is
'Postal code, AS, DC, GU, MP, PR and VI among them';
comment on column lake.data.house.members.current_members.state_name is
'State or territory in words';
comment on column lake.data.house.members.current_members.district is
'Number of the district; 0 is at large, a Delegate or the Resident Commissioner';
comment on column lake.data.house.members.current_members.district_name is
'As the Clerk says it: 7th, At Large, Delegate, Resident Commissioner';
comment on column lake.data.house.members.current_members.is_vacant is
'Whether nobody holds the seat on the day of the list';
comment on column lake.data.house.members.current_members.bioguide_id is
'Bioguide ID of the Member; null while the seat is vacant';
comment on column lake.data.house.members.current_members.last_name is
'Surname, with its capitals and accents; null while vacant';
comment on column lake.data.house.members.current_members.first_name is
'First name; null while vacant';
comment on column lake.data.house.members.current_members.middle_name is
'Middle names or initials, less a nickname; null for none';
comment on column lake.data.house.members.current_members.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.house.members.current_members.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.house.members.current_members.courtesy is
'Mr., Mrs., Ms., Miss; null while vacant';
comment on column lake.data.house.members.current_members.official_name is
'The whole name as the House writes it; null while vacant';
comment on column lake.data.house.members.current_members.formal_name is
'How a Member is called on the floor: Mr. Johnson of Georgia; null while vacant';
comment on column lake.data.house.members.current_members.list_name is
'Surname, first name; null while vacant';
comment on column lake.data.house.members.current_members.sort_name is
'The same in capitals without accents; null while vacant';
comment on column lake.data.house.members.current_members.party is
'D, R or I; null while vacant';
comment on column lake.data.house.members.current_members.caucus is
'Party the Member caucuses with: D or R; null while vacant';
comment on column lake.data.house.members.current_members.prior_congress is
'Congress before this one in which the Member sat; null for none the Clerk gives';
comment on column lake.data.house.members.current_members.home_town is
'Town of residence; null while vacant';
comment on column lake.data.house.members.current_members.office_building is
'CHOB Cannon, LHOB Longworth, RHOB Rayburn; null where none is given';
comment on column lake.data.house.members.current_members.office_room is
'Room number; null where none is given';
comment on column lake.data.house.members.current_members.office_zip is
'ZIP code of the office; null where none is given';
comment on column lake.data.house.members.current_members.office_zip4 is
'Its last four digits; null where none is given';
comment on column lake.data.house.members.current_members.phone is
'Telephone of the office in Washington; null where none is given';
comment on column lake.data.house.members.current_members.elected_date is
'Day of the election the Member holds the seat by; null while vacant';
comment on column lake.data.house.members.current_members.sworn_date is
'Day the Member took the oath; null for a Member-elect';
comment on column lake.data.house.members.current_members.footnote is
'The Clerk''s note on a seat that changed hands; null for none';
comment on column lake.data.house.members.current_members.predecessor_cause is
'Why the last holder left in this Congress: D death, R resignation; null if none left';
comment on column lake.data.house.members.current_members.predecessor_bioguide_id is
'Bioguide ID of who left; joins persons; null if none left';
comment on column lake.data.house.members.current_members.predecessor_last_name is
'Surname of who left; null if none left';
comment on column lake.data.house.members.current_members.predecessor_first_name is
'First name of who left; null if none left';
comment on column lake.data.house.members.current_members.predecessor_middle_name is
'Middle name of who left; null for none';
comment on column lake.data.house.members.current_members.predecessor_official_name is
'Whole name of who left; null if none left';
comment on column lake.data.house.members.current_members.predecessor_formal_name is
'How the House called who left; null if none left';
comment on column lake.data.house.members.current_members.predecessor_title is
'Title of who left; the Clerk has left it empty so far';
comment on column lake.data.house.members.current_members.predecessor_sort_name is
'Name of who left in capitals; null if none left';
comment on column lake.data.house.members.current_members.predecessor_party is
'Party of who left; null if none left';
comment on column lake.data.house.members.current_members.predecessor_vacate_date is
'Day the seat became vacant; null if none left';
comment on column lake.data.house.members.current_members.predecessor_footnote is
'The Clerk''s note on that; null for none';
comment on column lake.data.house.members.current_members.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.current_members.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.current_members.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.current_members is
'Who sits in the House today: one row per seat, a vacant one too

435 seats of Representatives and six of Delegates and the Resident Commissioner
bioguide_id is null where is_vacant; the predecessor_ columns tell who left the seat in this Congress';

create table lake.data.house.members.members_elect (
    filename varchar not null,
    congress smallint not null,
    seat varchar not null,
    state varchar not null,
    state_name varchar not null,
    district smallint not null,
    district_name varchar not null,
    is_vacant boolean not null,
    bioguide_id varchar,
    last_name varchar,
    first_name varchar,
    middle_name varchar,
    suffix varchar,
    nickname varchar,
    courtesy varchar,
    official_name varchar,
    formal_name varchar,
    list_name varchar,
    sort_name varchar,
    party varchar,
    caucus varchar,
    prior_congress smallint,
    home_town varchar,
    office_building varchar,
    office_room varchar,
    office_zip varchar,
    office_zip4 varchar,
    phone varchar,
    elected_date date,
    sworn_date date,
    footnote varchar,
    predecessor_cause varchar,
    predecessor_bioguide_id varchar,
    predecessor_last_name varchar,
    predecessor_first_name varchar,
    predecessor_middle_name varchar,
    predecessor_official_name varchar,
    predecessor_formal_name varchar,
    predecessor_title varchar,
    predecessor_sort_name varchar,
    predecessor_party varchar,
    predecessor_vacate_date date,
    predecessor_footnote varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.members_elect.filename is
'Key with seat: the list';
comment on column lake.data.house.members.members_elect.congress is
'Congress of the list';
comment on column lake.data.house.members.members_elect.seat is
'Key with filename: State and district, such as AZ07; 00 is at large';
comment on column lake.data.house.members.members_elect.state is
'Postal code, AS, DC, GU, MP, PR and VI among them';
comment on column lake.data.house.members.members_elect.state_name is
'State or territory in words';
comment on column lake.data.house.members.members_elect.district is
'Number of the district; 0 is at large, a Delegate or the Resident Commissioner';
comment on column lake.data.house.members.members_elect.district_name is
'As the Clerk says it: 7th, At Large, Delegate, Resident Commissioner';
comment on column lake.data.house.members.members_elect.is_vacant is
'Whether nobody holds the seat on the day of the list';
comment on column lake.data.house.members.members_elect.bioguide_id is
'Bioguide ID, which a new Member has before the oath; null where not yet given';
comment on column lake.data.house.members.members_elect.last_name is
'Surname, with its capitals and accents; null while vacant';
comment on column lake.data.house.members.members_elect.first_name is
'First name; null while vacant';
comment on column lake.data.house.members.members_elect.middle_name is
'Middle names or initials, less a nickname; null for none';
comment on column lake.data.house.members.members_elect.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.house.members.members_elect.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.house.members.members_elect.courtesy is
'Mr., Mrs., Ms., Miss; null while vacant';
comment on column lake.data.house.members.members_elect.official_name is
'The whole name as the House writes it; null while vacant';
comment on column lake.data.house.members.members_elect.formal_name is
'How a Member is called on the floor: Mr. Johnson of Georgia; null while vacant';
comment on column lake.data.house.members.members_elect.list_name is
'Surname, first name; null while vacant';
comment on column lake.data.house.members.members_elect.sort_name is
'The same in capitals without accents; null while vacant';
comment on column lake.data.house.members.members_elect.party is
'D, R or I; null while vacant';
comment on column lake.data.house.members.members_elect.caucus is
'Party the Member caucuses with: D or R; null while vacant';
comment on column lake.data.house.members.members_elect.prior_congress is
'Congress before this one in which the Member sat; null for none the Clerk gives';
comment on column lake.data.house.members.members_elect.home_town is
'Town of residence; null while vacant';
comment on column lake.data.house.members.members_elect.office_building is
'CHOB Cannon, LHOB Longworth, RHOB Rayburn; null where none is given';
comment on column lake.data.house.members.members_elect.office_room is
'Room number; null where none is given';
comment on column lake.data.house.members.members_elect.office_zip is
'ZIP code of the office; null where none is given';
comment on column lake.data.house.members.members_elect.office_zip4 is
'Its last four digits; null where none is given';
comment on column lake.data.house.members.members_elect.phone is
'Telephone of the office in Washington; null where none is given';
comment on column lake.data.house.members.members_elect.elected_date is
'Day of the election the Member holds the seat by; null while vacant';
comment on column lake.data.house.members.members_elect.sworn_date is
'Empty: nobody on these lists has been sworn by them';
comment on column lake.data.house.members.members_elect.footnote is
'The Clerk''s note on a seat that changed hands; null for none';
comment on column lake.data.house.members.members_elect.predecessor_cause is
'Why the last holder left in this Congress: D death, R resignation; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_bioguide_id is
'Bioguide ID of who left; joins persons; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_last_name is
'Surname of who left; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_first_name is
'First name of who left; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_middle_name is
'Middle name of who left; null for none';
comment on column lake.data.house.members.members_elect.predecessor_official_name is
'Whole name of who left; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_formal_name is
'How the House called who left; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_title is
'Title of who left; the Clerk has left it empty so far';
comment on column lake.data.house.members.members_elect.predecessor_sort_name is
'Name of who left in capitals; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_party is
'Party of who left; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_vacate_date is
'Day the seat became vacant; null if none left';
comment on column lake.data.house.members.members_elect.predecessor_footnote is
'The Clerk''s note on that; null for none';
comment on column lake.data.house.members.members_elect.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.members_elect.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.members_elect.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.members_elect is
'Who was elected to a House before it met, from the Clerk''s unofficial lists

One row per list and seat; the columns are those of current_members
Nobody here has sat by it: for who did, use current_members and terms';

create table lake.data.house.members.committees (
    committee_code varchar not null,
    kind varchar not null,
    committee_name varchar not null,
    parent_committee_code varchar not null,
    parent_committee_name varchar not null,
    committee_type varchar,
    in_list boolean not null,
    in_sheet boolean not null,
    header_text varchar,
    majority_seats smallint,
    minority_seats smallint,
    room varchar,
    building varchar,
    zip varchar,
    zip4 varchar,
    phone varchar,
    sheet_name varchar,
    sheet_type varchar,
    sheet_address varchar,
    sheet_city varchar,
    sheet_state varchar,
    sheet_zip varchar,
    sheet_phone varchar,
    website_url varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.committees.committee_code is
'Key: AG00 is a committee, AG14 a subcommittee of it';
comment on column lake.data.house.members.committees.kind is
'committee or subcommittee';
comment on column lake.data.house.members.committees.committee_name is
'Name';
comment on column lake.data.house.members.committees.parent_committee_code is
'The committee it belongs to; its own code for a committee';
comment on column lake.data.house.members.committees.parent_committee_name is
'Name of that committee';
comment on column lake.data.house.members.committees.committee_type is
'standing, select or joint, of the parent; null for a subcommittee of the sheet alone';
comment on column lake.data.house.members.committees.in_list is
'Whether the Clerk''s list of Members, MemberData.xml, has it';
comment on column lake.data.house.members.committees.in_sheet is
'Whether the Clerk''s Committee Data.xlsx has it';
comment on column lake.data.house.members.committees.header_text is
'The Clerk''s remark on who sits ex officio; null for none';
comment on column lake.data.house.members.committees.majority_seats is
'Seats of the majority; null where in_list is false';
comment on column lake.data.house.members.committees.minority_seats is
'Seats of the minority; null where in_list is false';
comment on column lake.data.house.members.committees.room is
'Room number; null where in_list is false';
comment on column lake.data.house.members.committees.building is
'RHOB, LHOB, CHOB, FHOB Ford, C the Capitol; null where in_list is false';
comment on column lake.data.house.members.committees.zip is
'ZIP code; null where in_list is false';
comment on column lake.data.house.members.committees.zip4 is
'Its last four digits; null where the Clerk gives none';
comment on column lake.data.house.members.committees.phone is
'Telephone without the area code; null where in_list is false';
comment on column lake.data.house.members.committees.sheet_name is
'Name in the Clerk''s Committee Data.xlsx; null where in_sheet is false, as each of the next five';
comment on column lake.data.house.members.committees.sheet_type is
'Kind in that sheet';
comment on column lake.data.house.members.committees.sheet_address is
'Room and building in words, from that sheet';
comment on column lake.data.house.members.committees.sheet_city is
'City, from that sheet';
comment on column lake.data.house.members.committees.sheet_state is
'State, from that sheet';
comment on column lake.data.house.members.committees.sheet_zip is
'ZIP code, from that sheet';
comment on column lake.data.house.members.committees.sheet_phone is
'Telephone with the area code, from that sheet';
comment on column lake.data.house.members.committees.website_url is
'Website, from that sheet; null for a subcommittee, which has none';
comment on column lake.data.house.members.committees.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.committees.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.committees.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.committees is
'The House''s and the joint committees with their subcommittees, as the Clerk lists them today

One row per committee or subcommittee in his list, in his sheet of addresses or in both; who sits is in committee_assignments
In the first weeks of a Congress the list has none and the rows are of the sheet';

create table lake.data.house.members.committee_assignments (
    committee_code varchar not null,
    kind varchar not null,
    committee_name varchar not null,
    parent_committee_code varchar not null,
    parent_committee_name varchar not null,
    bioguide_id varchar not null,
    seat varchar not null,
    member_name varchar not null,
    state varchar not null,
    district smallint not null,
    party varchar not null,
    caucus varchar not null,
    party_rank smallint not null,
    leadership_position varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.committee_assignments.committee_code is
'Key with bioguide_id; joins committees';
comment on column lake.data.house.members.committee_assignments.kind is
'committee or subcommittee';
comment on column lake.data.house.members.committee_assignments.committee_name is
'Name of it';
comment on column lake.data.house.members.committee_assignments.parent_committee_code is
'The committee it belongs to; its own code for a committee';
comment on column lake.data.house.members.committee_assignments.parent_committee_name is
'Name of that committee';
comment on column lake.data.house.members.committee_assignments.bioguide_id is
'Key with committee_code: the Member';
comment on column lake.data.house.members.committee_assignments.seat is
'The Member''s seat; joins current_members';
comment on column lake.data.house.members.committee_assignments.member_name is
'The Member''s whole name';
comment on column lake.data.house.members.committee_assignments.state is
'State of the seat';
comment on column lake.data.house.members.committee_assignments.district is
'District of the seat; 0 is at large';
comment on column lake.data.house.members.committee_assignments.party is
'Party of the Member';
comment on column lake.data.house.members.committee_assignments.caucus is
'Party the Member sits with, whose ranks party_rank counts';
comment on column lake.data.house.members.committee_assignments.party_rank is
'Place among the Members of that side, 1 the first';
comment on column lake.data.house.members.committee_assignments.leadership_position is
'Chairman, Ranking Member and so on; null for none';
comment on column lake.data.house.members.committee_assignments.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.committee_assignments.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.committee_assignments.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.committee_assignments is
'Who sits on which House committee and subcommittee today

One row per Member and committee; a Member without any has no row
Empty in the first weeks of a Congress, until the House has named its committees';

create table lake.data.house.members.directory_editions (
    package_id varchar not null,
    title varchar not null,
    congress smallint not null,
    congress_years varchar not null,
    session tinyint,
    edition varchar,
    issued_date date not null,
    closed_date date not null,
    is_digitized boolean not null,
    is_interim boolean not null,
    is_current_edition boolean not null,
    listed_members integer not null,
    publisher varchar not null,
    digital_origin varchar not null,
    extent varchar not null,
    sudocs varchar not null,
    ils_system_id varchar not null,
    isbn varchar,
    former_package_id varchar not null,
    preferred_citation varchar not null,
    wais_database_name varchar,
    ingested_date date not null,
    record_created_date date not null,
    record_changed_date date not null,
    cong_doc_type varchar,
    cong_doc_congress smallint,
    cong_doc_number varchar,
    cong_comm_print_chamber varchar,
    cong_comm_print_congress smallint,
    cong_comm_print_number varchar,
    pdf_url varchar not null,
    text_url varchar,
    sitemap_changed_at timestamptz not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.directory_editions.package_id is
'Key: GPO''s ID, with the day of the edition';
comment on column lake.data.house.members.directory_editions.title is
'GPO''s title';
comment on column lake.data.house.members.directory_editions.congress is
'Congress it was printed for';
comment on column lake.data.house.members.directory_editions.congress_years is
'Its years';
comment on column lake.data.house.members.directory_editions.session is
'Session it was printed for; null where GPO gives none';
comment on column lake.data.house.members.directory_editions.edition is
'First Edition and so on; null for none';
comment on column lake.data.house.members.directory_editions.issued_date is
'Day of the edition';
comment on column lake.data.house.members.directory_editions.closed_date is
'Day its content was closed';
comment on column lake.data.house.members.directory_editions.is_digitized is
'Whether GPO scanned a printed book';
comment on column lake.data.house.members.directory_editions.is_interim is
'Whether it is an interim edition';
comment on column lake.data.house.members.directory_editions.is_current_edition is
'Whether GPO marks it as today''s';
comment on column lake.data.house.members.directory_editions.listed_members is
'Rows it has in directory_members';
comment on column lake.data.house.members.directory_editions.publisher is
'Who published it';
comment on column lake.data.house.members.directory_editions.digital_origin is
'born digital or reformatted digital';
comment on column lake.data.house.members.directory_editions.extent is
'Number of pages in words';
comment on column lake.data.house.members.directory_editions.sudocs is
'Superintendent of Documents number';
comment on column lake.data.house.members.directory_editions.ils_system_id is
'ID in GPO''s library catalogue';
comment on column lake.data.house.members.directory_editions.isbn is
'ISBN; null for none';
comment on column lake.data.house.members.directory_editions.former_package_id is
'GPO''s earlier ID';
comment on column lake.data.house.members.directory_editions.preferred_citation is
'How to cite it';
comment on column lake.data.house.members.directory_editions.wais_database_name is
'Name of GPO''s former database; null for none';
comment on column lake.data.house.members.directory_editions.ingested_date is
'Day GPO took it in';
comment on column lake.data.house.members.directory_editions.record_created_date is
'Day GPO made its record';
comment on column lake.data.house.members.directory_editions.record_changed_date is
'Day GPO last changed it';
comment on column lake.data.house.members.directory_editions.cong_doc_type is
'H or S where it is a document of that chamber too; null where not';
comment on column lake.data.house.members.directory_editions.cong_doc_congress is
'Congress of that document; null where none';
comment on column lake.data.house.members.directory_editions.cong_doc_number is
'Number of that document; null where none';
comment on column lake.data.house.members.directory_editions.cong_comm_print_chamber is
'Chamber of the committee print it is too; null where none';
comment on column lake.data.house.members.directory_editions.cong_comm_print_congress is
'Congress of that print; null where none';
comment on column lake.data.house.members.directory_editions.cong_comm_print_number is
'Number of that print; null where none';
comment on column lake.data.house.members.directory_editions.pdf_url is
'Its PDF';
comment on column lake.data.house.members.directory_editions.text_url is
'GPO''s text of it; null where there is none';
comment on column lake.data.house.members.directory_editions.sitemap_changed_at is
'Last change by GPO''s sitemap';
comment on column lake.data.house.members.directory_editions.document_id is
'The file held; joins documents, and passages where it is text, pages where a PDF';
comment on column lake.data.house.members.directory_editions.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.directory_editions.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.directory_editions.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.directory_editions is
'The editions of the Congressional Directory that GPO has, 1869 to today

One row per edition; the 22 since 1997 in parts list their Members in directory_members
The text of every other is in passages or, of those without one, pages';

create table lake.data.house.members.directory_sections (
    package_id varchar not null,
    granule_id varchar not null,
    section_no integer not null,
    title varchar not null,
    part_name varchar,
    granule_class varchar not null,
    sub_granule_class varchar,
    state varchar,
    state_type varchar,
    state_population bigint,
    state_name varchar,
    territory_name varchar,
    graphics_in_pdf boolean,
    search_title varchar not null,
    former_granule_id varchar not null,
    preferred_citation varchar not null,
    details_url varchar not null,
    pdf_url varchar not null,
    html_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.directory_sections.package_id is
'Key with granule_id; joins directory_editions';
comment on column lake.data.house.members.directory_sections.granule_id is
'Key with package_id: GPO''s ID of the section';
comment on column lake.data.house.members.directory_sections.section_no is
'Its place in the edition, from 1';
comment on column lake.data.house.members.directory_sections.title is
'GPO''s title';
comment on column lake.data.house.members.directory_sections.part_name is
'Part of the book; null for none';
comment on column lake.data.house.members.directory_sections.granule_class is
'Kind: CONGRESSMEMBERSTATE, HOUSECOMMITTEES, TERMSOFSERVICE and so on';
comment on column lake.data.house.members.directory_sections.sub_granule_class is
'REPRESENTATIVE, SENATOR, DELEGATE, STATEDELEGATION; null outside the delegations';
comment on column lake.data.house.members.directory_sections.state is
'State of a section of a delegation; null for others';
comment on column lake.data.house.members.directory_sections.state_type is
'STATE, TERRITORY or DISTRICT; null outside the delegations';
comment on column lake.data.house.members.directory_sections.state_population is
'Persons living in the State, as the edition prints it; null outside the delegations';
comment on column lake.data.house.members.directory_sections.state_name is
'Name of the State; null outside the delegations';
comment on column lake.data.house.members.directory_sections.territory_name is
'Name of the territory; null for States';
comment on column lake.data.house.members.directory_sections.graphics_in_pdf is
'Whether GPO says that it has pictures; null where it does not say';
comment on column lake.data.house.members.directory_sections.search_title is
'GPO''s title for searching';
comment on column lake.data.house.members.directory_sections.former_granule_id is
'GPO''s earlier ID';
comment on column lake.data.house.members.directory_sections.preferred_citation is
'How to cite it';
comment on column lake.data.house.members.directory_sections.details_url is
'GPO''s page of it';
comment on column lake.data.house.members.directory_sections.pdf_url is
'Its PDF';
comment on column lake.data.house.members.directory_sections.html_url is
'Its text';
comment on column lake.data.house.members.directory_sections.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.directory_sections.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.directory_sections.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.directory_sections is
'The sections of an edition that GPO describes on their own: a Member, a committee, an office

One row per section; the Member of a section is in directory_members';

create table lake.data.house.members.directory_members (
    package_id varchar not null,
    granule_id varchar not null,
    issued_date date not null,
    bioguide_id varchar,
    display_name varchar,
    name_parsed varchar,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar[] not null,
    chamber varchar not null,
    member_type varchar not null,
    affiliation varchar not null,
    congress smallint not null,
    party varchar,
    state varchar not null,
    district smallint,
    biography varchar,
    born_date date,
    zip_codes varchar[],
    constituents bigint,
    constituents_text varchar,
    constituents_year smallint,
    online_urls varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.directory_members.package_id is
'Key with granule_id; joins directory_editions';
comment on column lake.data.house.members.directory_members.granule_id is
'Key with package_id: the Member''s section; joins directory_sections';
comment on column lake.data.house.members.directory_members.issued_date is
'Day of the edition';
comment on column lake.data.house.members.directory_members.bioguide_id is
'Bioguide ID by GPO; null for a vacant seat and in a few other rows';
comment on column lake.data.house.members.directory_members.display_name is
'The name GPO shows; null for some vacant seats';
comment on column lake.data.house.members.directory_members.name_parsed is
'The name as printed, the surname in capitals; null for some vacant seats';
comment on column lake.data.house.members.directory_members.name_first_last is
'GPO''s standard name, first name first; null where GPO did not match the row';
comment on column lake.data.house.members.directory_members.name_last_first is
'GPO''s standard name, surname first; null where GPO did not match the row';
comment on column lake.data.house.members.directory_members.names_other is
'Other names GPO knows';
comment on column lake.data.house.members.directory_members.chamber is
'house or senate';
comment on column lake.data.house.members.directory_members.member_type is
'SENATOR, REPRESENTATIVE, DELEGATE or RESIDENTCOMMISSIONER';
comment on column lake.data.house.members.directory_members.affiliation is
'The chamber in words';
comment on column lake.data.house.members.directory_members.congress is
'Congress the Member is listed in';
comment on column lake.data.house.members.directory_members.party is
'D, R, I, ID or L as GPO codes it; null in one row';
comment on column lake.data.house.members.directory_members.state is
'Postal code of the State or territory';
comment on column lake.data.house.members.directory_members.district is
'Number of the district; 0 is at large; null for a Senator';
comment on column lake.data.house.members.directory_members.biography is
'The Directory''s biography, with its line breaks; null where there is none';
comment on column lake.data.house.members.directory_members.born_date is
'Day of birth that biography gives; null where it gives no whole date';
comment on column lake.data.house.members.directory_members.zip_codes is
'ZIP codes of the district; null for a Senator and where not printed';
comment on column lake.data.house.members.directory_members.constituents is
'Persons living in the district; null for a Senator and where not printed';
comment on column lake.data.house.members.directory_members.constituents_text is
'What the edition prints there where it is not a whole number, or one too short to be a count; null otherwise';
comment on column lake.data.house.members.directory_members.constituents_year is
'Year of that count; null for a Senator and where not printed';
comment on column lake.data.house.members.directory_members.online_urls is
'Websites and mail addresses';
comment on column lake.data.house.members.directory_members.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.directory_members.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.directory_members.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.directory_members is
'Each Senator, Representative, Delegate and Resident Commissioner in the editions of 1997 to 2022

One row per edition and Member, with the biography printed there
15 rows have no bioguide_id: vacant seats and those GPO did not match';

create table lake.data.house.members.roll_calls (
    roll_call_id varchar not null,
    congress smallint not null,
    session tinyint not null,
    roll_call_no smallint not null,
    voted_at timestamptz not null,
    voted_date date not null,
    majority_party varchar not null,
    sitting_as varchar not null,
    in_committee boolean not null,
    measure varchar,
    vote_question varchar,
    vote_type varchar not null,
    vote_result varchar not null,
    description varchar,
    amendment_no integer,
    amendment_author varchar,
    yeas smallint,
    nays smallint,
    present smallint,
    not_voting smallint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.roll_calls.roll_call_id is
'Key: the Clerk''s file, with year and number';
comment on column lake.data.house.members.roll_calls.congress is
'Number of the Congress: the 119th sat from 2025-01-03';
comment on column lake.data.house.members.roll_calls.session is
'Session of the Congress';
comment on column lake.data.house.members.roll_calls.roll_call_no is
'Number in its year';
comment on column lake.data.house.members.roll_calls.voted_at is
'When the vote was, from the House''s time in Washington';
comment on column lake.data.house.members.roll_calls.voted_date is
'Day of it in Washington';
comment on column lake.data.house.members.roll_calls.majority_party is
'Party of the majority';
comment on column lake.data.house.members.roll_calls.sitting_as is
'The House, or the Committee of the Whole that voted';
comment on column lake.data.house.members.roll_calls.in_committee is
'Whether it was the Committee of the Whole';
comment on column lake.data.house.members.roll_calls.measure is
'Bill or resolution, such as H R 5110; null for none';
comment on column lake.data.house.members.roll_calls.vote_question is
'What was asked: On Passage; null in one';
comment on column lake.data.house.members.roll_calls.vote_type is
'YEA-AND-NAY, RECORDED VOTE, 2/3 YEA-AND-NAY, QUORUM';
comment on column lake.data.house.members.roll_calls.vote_result is
'Passed, Agreed to, Failed';
comment on column lake.data.house.members.roll_calls.description is
'Title of the measure or what the vote was on; null where the Clerk gives none';
comment on column lake.data.house.members.roll_calls.amendment_no is
'Number of the amendment; null where none was voted on';
comment on column lake.data.house.members.roll_calls.amendment_author is
'Who offered it; null where none was voted on';
comment on column lake.data.house.members.roll_calls.yeas is
'Yea and Aye votes, by the Clerk; null where a person was voted for';
comment on column lake.data.house.members.roll_calls.nays is
'Nay and No votes; null likewise';
comment on column lake.data.house.members.roll_calls.present is
'Members who voted Present; null likewise';
comment on column lake.data.house.members.roll_calls.not_voting is
'Members who did not vote; null likewise';
comment on column lake.data.house.members.roll_calls.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.roll_calls.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.roll_calls.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.roll_calls is
'The House''s roll calls read for their rosters: the first of each month and the last of each year since 1990

One row per roll call; the votes are in roll_call_votes
A sample to know who sat when, not every vote of the House';

create table lake.data.house.members.biographies (
    biography_no integer not null,
    bioguide_id varchar,
    name_as_printed varchar not null,
    last_name varchar not null,
    first_names varchar not null,
    suffix varchar,
    other_names varchar,
    relatives varchar,
    offices varchar not null,
    see_also varchar,
    states varchar[] not null,
    born_date date,
    born varchar,
    died_date date,
    died varchar,
    biography varchar not null,
    bibliography varchar,
    document_id varchar not null,
    first_page_no integer not null,
    last_page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.biographies.biography_no is
'Key: place in the book';
comment on column lake.data.house.members.biographies.bioguide_id is
'Bioguide ID found by surname, State and time (clean_tables.md); null where no source tells it';
comment on column lake.data.house.members.biographies.name_as_printed is
'The heading, relatives included';
comment on column lake.data.house.members.biographies.last_name is
'Surname in the book''s capitals';
comment on column lake.data.house.members.biographies.first_names is
'First and middle names';
comment on column lake.data.house.members.biographies.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.house.members.biographies.other_names is
'Nicknames, or what tells two apart: of Ohio; null for none';
comment on column lake.data.house.members.biographies.relatives is
'Kin in Congress, in the book''s words; null for none';
comment on column lake.data.house.members.biographies.offices is
'What the person was: a Representative and a Senator from Ohio';
comment on column lake.data.house.members.biographies.see_also is
'The name its biography stands under, of the 13 entries that only refer to it; null for every other';
comment on column lake.data.house.members.biographies.states is
'States in that, in words';
comment on column lake.data.house.members.biographies.born_date is
'Day of birth; null where the book gives no whole date';
comment on column lake.data.house.members.biographies.born is
'Where and when born, in the book''s words; null where it does not say';
comment on column lake.data.house.members.biographies.died_date is
'Day of death; null where alive in 2005 or not given whole';
comment on column lake.data.house.members.biographies.died is
'Where and when died, in the book''s words; null where it does not say';
comment on column lake.data.house.members.biographies.biography is
'The whole text, its lines joined';
comment on column lake.data.house.members.biographies.bibliography is
'Books on the person; null for none';
comment on column lake.data.house.members.biographies.document_id is
'The book; joins documents and, with the page numbers, pages';
comment on column lake.data.house.members.biographies.first_page_no is
'Page of the PDF it starts on';
comment on column lake.data.house.members.biographies.last_page_no is
'Page of the PDF it ends on';
comment on column lake.data.house.members.biographies.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.biographies.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.biographies.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.biographies is
'Every biography of the printed Biographical Directory of the United States Congress, 1774 to 2005

One row per person, in the book''s order, also those before Bioguide IDs are told: bioguide_id is null for 86 in 100
Cross references such as BAKER, Nancy Kassebaum are rows too';

create table lake.data.house.members.biography_service (
    biography_no integer not null,
    service_no integer not null,
    bioguide_id varchar,
    chamber varchar not null,
    parties varchar[] not null,
    start_date date,
    end_date date,
    is_open boolean not null,
    first_congress smallint,
    last_congress smallint,
    dates_as_printed varchar not null,
    passage varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.biography_service.biography_no is
'Key with service_no; joins biographies';
comment on column lake.data.house.members.biography_service.service_no is
'Key with biography_no: its place in the text';
comment on column lake.data.house.members.biography_service.bioguide_id is
'Bioguide ID of the person; null where no source tells it';
comment on column lake.data.house.members.biography_service.chamber is
'house, of Delegates too, or senate; continental for the Congress before 1789-03-04';
comment on column lake.data.house.members.biography_service.parties is
'Parties the biography names for the time, in turn and in the book''s words; empty for none, as before 1830 often';
comment on column lake.data.house.members.biography_service.start_date is
'First day; null where misprinted or where the book gives the last one alone';
comment on column lake.data.house.members.biography_service.end_date is
'Last day; null where misprinted, given without a day, or still serving when the book was printed';
comment on column lake.data.house.members.biography_service.is_open is
'Whether the book says present: serving when it was printed, in 2005';
comment on column lake.data.house.members.biography_service.first_congress is
'Congress of the first day; null without one and before 1789';
comment on column lake.data.house.members.biography_service.last_congress is
'Congress of the last day; null without one and before 1789';
comment on column lake.data.house.members.biography_service.dates_as_printed is
'The dates in the book''s words';
comment on column lake.data.house.members.biography_service.passage is
'The words before them, which say what of; null where the dates open the sentence';
comment on column lake.data.house.members.biography_service.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.biography_service.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.biography_service.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.biography_service is
'The spans of service in Congress a biography states with their days

One row per span; also of those without a Bioguide ID
Other offices are left out, as are the spans given in years alone: most of the Continental Congress';

create table lake.data.house.members.service_tenures (
    bioguide_id varchar,
    name_as_printed varchar not null,
    state varchar not null,
    party varchar not null,
    term_count smallint not null,
    congresses smallint[] not null,
    congresses_as_printed varchar not null,
    since_date date not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.service_tenures.bioguide_id is
'The Member, found by State and name in the Clerk''s lists or, for who has left, in GPO''s records; null where neither tells';
comment on column lake.data.house.members.service_tenures.name_as_printed is
'Key with state: surname, then first name, as printed';
comment on column lake.data.house.members.service_tenures.state is
'Key with name_as_printed: postal code of the State or territory';
comment on column lake.data.house.members.service_tenures.party is
'Republican, Democrat or Independent';
comment on column lake.data.house.members.service_tenures.term_count is
'Terms served, this one included';
comment on column lake.data.house.members.service_tenures.congresses is
'Congresses served in';
comment on column lake.data.house.members.service_tenures.congresses_as_printed is
'The same in the Clerk''s words: 105th to 115th; 117th to 119th';
comment on column lake.data.house.members.service_tenures.since_date is
'Day the present service began';
comment on column lake.data.house.members.service_tenures.document_id is
'The file it was read from; joins documents and pages or passages';
comment on column lake.data.house.members.service_tenures.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.service_tenures.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.service_tenures.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.service_tenures is
'How long each Member of the House has served, from the Clerk''s PDF

One row per Member it lists: those of its date, so that in the first weeks of a Congress it has some who left';

create table lake.data.house.members.terms (
    bioguide_id varchar not null,
    congress smallint not null,
    chamber varchar not null,
    state varchar,
    district smallint,
    party varchar,
    party_name varchar,
    parties varchar[],
    start_date date,
    start_date_from varchar,
    end_date date,
    end_date_from varchar,
    first_seen_date date,
    last_seen_date date,
    is_current boolean not null,
    congress_start_date date not null,
    congress_end_date date not null,
    told_by varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.terms.bioguide_id is
'Key with congress and chamber; joins persons';
comment on column lake.data.house.members.terms.congress is
'Key with bioguide_id and chamber';
comment on column lake.data.house.members.terms.chamber is
'Key with bioguide_id and congress: house or senate';
comment on column lake.data.house.members.terms.state is
'State represented; null in the few rows whose sources give none';
comment on column lake.data.house.members.terms.district is
'District last told; 0 is at large; null for Senators and where no source tells, as before 1997';
comment on column lake.data.house.members.terms.party is
'Party last told, by the Senate''s code: D, R, I, and older ones such as W for Whig (clean_tables.md); null where none is told, where sources of one day differ and where the party has no code, such as the Greenbackers';
comment on column lake.data.house.members.terms.party_name is
'The same in words, also of a party without a code; null where party is null for another reason';
comment on column lake.data.house.members.terms.parties is
'Every party told in that Congress, by code or else by name; more than one for who changed; null where untold';
comment on column lake.data.house.members.terms.start_date is
'First day of service in this Congress; null where no source states it';
comment on column lake.data.house.members.terms.start_date_from is
'Which source states it; null without the day';
comment on column lake.data.house.members.terms.end_date is
'Last day, or the day the next Congress begins; null where serving or not stated';
comment on column lake.data.house.members.terms.end_date_from is
'Which source states it; null without the day';
comment on column lake.data.house.members.terms.first_seen_date is
'First day a list, a roll call or the Record has the person; null for none';
comment on column lake.data.house.members.terms.last_seen_date is
'Last such day, after end_date where the Record still names who has left; null for none';
comment on column lake.data.house.members.terms.is_current is
'Whether the person sits today';
comment on column lake.data.house.members.terms.congress_start_date is
'Day the Congress began by law, not the person';
comment on column lake.data.house.members.terms.congress_end_date is
'Day the next one begins by law';
comment on column lake.data.house.members.terms.told_by is
'The sources: senate by state, senate chronology, biographical directory, clerk, directory, roll call, history of bills, record, hearing, senate, terms of service';
comment on column lake.data.house.members.terms.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.terms.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.terms.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.terms is
'Who sat in which chamber in which Congress

One row per person, Congress and chamber, out of every source that says so; told_by names them
Only who has a Bioguide ID: every Senator since 1789 but one, the House in full since 1983 and in part before (clean_tables.md)';

create table lake.data.house.members.persons (
    bioguide_id varchar not null,
    name varchar not null,
    last_name varchar not null,
    first_names varchar,
    suffix varchar,
    nickname varchar,
    full_first_names varchar,
    name_variants varchar[] not null,
    born_date date,
    born_date_from varchar,
    born varchar,
    died_date date,
    died_date_from varchar,
    died varchar,
    relatives varchar,
    in_house boolean not null,
    in_senate boolean not null,
    states varchar[] not null,
    first_congress smallint,
    last_congress smallint,
    is_current boolean not null,
    lis_member_id varchar,
    biography_no integer,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.persons.bioguide_id is
'Key: the ID Congress gives a person for good';
comment on column lake.data.house.members.persons.name is
'Surname, first names: as in the latest and best list';
comment on column lake.data.house.members.persons.last_name is
'Surname of that';
comment on column lake.data.house.members.persons.first_names is
'First and middle names of that; null for two known by surname alone';
comment on column lake.data.house.members.persons.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.house.members.persons.nickname is
'Name in quotation marks or brackets, such as Buddy; null for none';
comment on column lake.data.house.members.persons.full_first_names is
'First names in full and suffix by the Biographical Directory; null where not in it';
comment on column lake.data.house.members.persons.name_variants is
'Every way the sources write the name';
comment on column lake.data.house.members.persons.born_date is
'Day of birth; null where no source gives it whole';
comment on column lake.data.house.members.persons.born_date_from is
'biographical directory, which goes first, or directory; null without the day';
comment on column lake.data.house.members.persons.born is
'Where and when born, in the Biographical Directory''s words; null where not in it';
comment on column lake.data.house.members.persons.died_date is
'Day of death; null where none is told, which is not to say alive';
comment on column lake.data.house.members.persons.died_date_from is
'Which source tells it, the Senate''s lists first; null without the day';
comment on column lake.data.house.members.persons.died is
'Where and when died, in the Biographical Directory''s words; null where not in it';
comment on column lake.data.house.members.persons.relatives is
'Kin in Congress, in the Biographical Directory''s words; null for none';
comment on column lake.data.house.members.persons.in_house is
'Whether ever in the House, by terms';
comment on column lake.data.house.members.persons.in_senate is
'Whether ever in the Senate, by terms';
comment on column lake.data.house.members.persons.states is
'States represented; empty where no source gives one';
comment on column lake.data.house.members.persons.first_congress is
'First Congress in terms; null for who died before the oath, as Luke Letlow';
comment on column lake.data.house.members.persons.last_congress is
'Last Congress in terms; null for who died before the oath';
comment on column lake.data.house.members.persons.is_current is
'Whether the person sits today';
comment on column lake.data.house.members.persons.lis_member_id is
'ID in the Senate''s legislative system, such as S316; null but for Senators of today';
comment on column lake.data.house.members.persons.biography_no is
'Joins biographies; null where not in the book or not found';
comment on column lake.data.house.members.persons.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.persons.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.persons.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.persons is
'Everybody with a Bioguide ID that a source ties to a seat: who they are

One row per Bioguide ID, both chambers; when and where they sat is in terms
The first table to join a name or an ID to';

create table lake.data.house.members.name_keys (
    bioguide_id varchar not null,
    congress smallint not null,
    chamber varchar not null,
    last_name_key varchar not null,
    last_name_keys varchar[] not null,
    first_name_keys varchar[] not null,
    first_initials varchar[],
    last_name varchar not null,
    suffix varchar,
    nicknames varchar[],
    state varchar,
    district smallint,
    party varchar,
    valid_from date not null,
    valid_to date not null,
    is_stated boolean not null,
    same_name_in_state smallint not null,
    same_name_in_congress smallint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.name_keys.bioguide_id is
'Key with congress and chamber; joins persons';
comment on column lake.data.house.members.name_keys.congress is
'Key with bioguide_id and chamber';
comment on column lake.data.house.members.name_keys.chamber is
'Key with bioguide_id and congress: house or senate';
comment on column lake.data.house.members.name_keys.last_name_key is
'Surname in lower case, letters alone, no accents: oconnor, sanchez';
comment on column lake.data.house.members.name_keys.last_name_keys is
'That of every variant of the surname';
comment on column lake.data.house.members.name_keys.first_name_keys is
'Each first, middle and nickname of every variant, the same way; no initials';
comment on column lake.data.house.members.name_keys.first_initials is
'First letters the first names begin with; null for two known by surname alone';
comment on column lake.data.house.members.name_keys.last_name is
'Surname as persons has it';
comment on column lake.data.house.members.name_keys.suffix is
'Jr., Sr., II and so on; null for none';
comment on column lake.data.house.members.name_keys.nicknames is
'Nicknames the sources give; null for none';
comment on column lake.data.house.members.name_keys.state is
'State represented; null in the few rows whose sources give none';
comment on column lake.data.house.members.name_keys.district is
'District; 0 is at large; null for Senators and where untold';
comment on column lake.data.house.members.name_keys.party is
'Party last told, by code; null where untold or without a code';
comment on column lake.data.house.members.name_keys.valid_from is
'First day to match from: start_date, else the day the Congress began';
comment on column lake.data.house.members.name_keys.valid_to is
'Last day to match to: end_date, else the first day as a Senator of who left the House for the Senate, else the day the next Congress begins';
comment on column lake.data.house.members.name_keys.is_stated is
'Whether the sources state those days; false where the Congress''s stand in';
comment on column lake.data.house.members.name_keys.same_name_in_state is
'Others of this surname in the chamber for the State in that Congress; 0 is safe';
comment on column lake.data.house.members.name_keys.same_name_in_congress is
'Others of this surname in either chamber in that Congress';
comment on column lake.data.house.members.name_keys.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.name_keys.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.name_keys.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.name_keys is
'To find a person by name, State, chamber and day

One row per person, Congress and chamber: a row of terms with every key of the name
How to match, and how often two share a name: clean_tables.md';

create table lake.data.house.members.roll_call_votes (
    roll_call_id varchar not null,
    row_no smallint not null,
    congress smallint not null,
    bioguide_id varchar,
    bioguide_id_from varchar,
    name varchar not null,
    unaccented_name varchar,
    sort_name varchar,
    party varchar not null,
    state varchar,
    role varchar not null,
    vote varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.roll_call_votes.roll_call_id is
'Key with row_no; joins roll_calls';
comment on column lake.data.house.members.roll_call_votes.row_no is
'Key with roll_call_id: place in the Clerk''s list';
comment on column lake.data.house.members.roll_call_votes.congress is
'Number of the Congress: the 119th sat from 2025-01-03';
comment on column lake.data.house.members.roll_call_votes.bioguide_id is
'Bioguide ID: the Clerk''s since 2003, before that found by name; null where not found';
comment on column lake.data.house.members.roll_call_votes.bioguide_id_from is
'source or name; null where not found';
comment on column lake.data.house.members.roll_call_votes.name is
'Name in the list, such as Davis (VA)';
comment on column lake.data.house.members.roll_call_votes.unaccented_name is
'The same without accents; null before 2003';
comment on column lake.data.house.members.roll_call_votes.sort_name is
'The same for sorting; null before 2003';
comment on column lake.data.house.members.roll_call_votes.party is
'Party as the source codes it: D, R, I';
comment on column lake.data.house.members.roll_call_votes.state is
'Postal code; null for 26 votes of Delegates the Clerk gives as XX';
comment on column lake.data.house.members.roll_call_votes.role is
'legislator';
comment on column lake.data.house.members.roll_call_votes.vote is
'Yea, Nay, Aye, No, Present, Not Voting, or the person voted for';
comment on column lake.data.house.members.roll_call_votes.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.roll_call_votes.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.roll_call_votes.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.roll_call_votes is
'How each Member voted in the roll calls of roll_calls

One row per Member and roll call';

create table lake.data.house.members.hearings (
    package_id varchar not null,
    title varchar not null,
    doc_class varchar not null,
    chamber varchar not null,
    congress smallint not null,
    session tinyint,
    issued_date date not null,
    held_dates date[] not null,
    is_day_known boolean not null,
    hearing_type varchar,
    is_appropriation boolean,
    is_nomination boolean,
    is_errata boolean,
    fiscal_year varchar,
    heading varchar,
    part varchar,
    volume varchar,
    book varchar,
    document_no varchar,
    preferred_citation varchar,
    jacket_id varchar,
    sudocs varchar,
    serial_nos varchar[] not null,
    hasc_no varchar,
    other_hosts varchar[] not null,
    witnesses varchar[] not null,
    pages varchar,
    search_title varchar,
    granule_class varchar,
    submitted_metadata varchar,
    wais_database_name varchar,
    graphics_in_pdf boolean,
    text_in_pdf boolean,
    ingested_date date,
    pdf_url varchar,
    details_url varchar not null,
    sitemap_changed_at timestamptz not null,
    other_elements varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.hearings.package_id is
'Key: GPO''s ID';
comment on column lake.data.house.members.hearings.title is
'Title on the cover';
comment on column lake.data.house.members.hearings.doc_class is
'HHRG House, SHRG Senate, JHRG joint';
comment on column lake.data.house.members.hearings.chamber is
'house, senate or joint';
comment on column lake.data.house.members.hearings.congress is
'Congress of the hearing by GPO';
comment on column lake.data.house.members.hearings.session is
'Session of it; null where not given';
comment on column lake.data.house.members.hearings.issued_date is
'Day GPO files it under, mostly the first day held: a day made up where is_day_known is false';
comment on column lake.data.house.members.hearings.held_dates is
'Days it was held; empty where GPO gives none; repeats issued_date where is_day_known is false';
comment on column lake.data.house.members.hearings.is_day_known is
'Whether issued_date and held_dates are days of a hearing: false for December 31 and January 1, which stand for a year alone, and for a day outside the Congress';
comment on column lake.data.house.members.hearings.hearing_type is
'GPO''s letter: G general, AP appropriations, AU authorization, N nomination, O oversight, F field, T treaty; null where GPO does not say';
comment on column lake.data.house.members.hearings.is_appropriation is
'Whether GPO marks it as of appropriations; null where GPO does not say';
comment on column lake.data.house.members.hearings.is_nomination is
'Whether GPO marks it as of a nomination; null where GPO does not say';
comment on column lake.data.house.members.hearings.is_errata is
'Whether it corrects another volume; null where GPO does not say';
comment on column lake.data.house.members.hearings.fiscal_year is
'Fiscal year it is of; null for none';
comment on column lake.data.house.members.hearings.heading is
'Heading of a part; null for none';
comment on column lake.data.house.members.hearings.part is
'Number of the part; null for a whole';
comment on column lake.data.house.members.hearings.volume is
'Number of the volume; null for none';
comment on column lake.data.house.members.hearings.book is
'Number of the book; null for none';
comment on column lake.data.house.members.hearings.document_no is
'Number of a Senate hearing: 1084 of S. Hrg. 102-1084; null for others';
comment on column lake.data.house.members.hearings.preferred_citation is
'How to cite it; null for none';
comment on column lake.data.house.members.hearings.jacket_id is
'GPO''s printing job; null where GPO does not say';
comment on column lake.data.house.members.hearings.sudocs is
'Superintendent of Documents number; null for none';
comment on column lake.data.house.members.hearings.serial_nos is
'The committee''s serial numbers, as Congress-number';
comment on column lake.data.house.members.hearings.hasc_no is
'Number of the House Armed Services Committee, as Congress-number; null for none';
comment on column lake.data.house.members.hearings.other_hosts is
'Who else held it, in words';
comment on column lake.data.house.members.hearings.witnesses is
'Who testified, where GPO lists them: one volume so far';
comment on column lake.data.house.members.hearings.pages is
'Number of pages in words; null where not given';
comment on column lake.data.house.members.hearings.search_title is
'GPO''s title for searching; null where GPO does not say';
comment on column lake.data.house.members.hearings.granule_class is
'GPO''s kind of part; null where GPO does not say';
comment on column lake.data.house.members.hearings.submitted_metadata is
'historical where GPO scanned it; null for others';
comment on column lake.data.house.members.hearings.wais_database_name is
'Name of GPO''s former database; null for none';
comment on column lake.data.house.members.hearings.graphics_in_pdf is
'Whether GPO says that it has pictures; null where it does not say';
comment on column lake.data.house.members.hearings.text_in_pdf is
'Whether GPO says that the PDF has text; null where it does not say';
comment on column lake.data.house.members.hearings.ingested_date is
'Day GPO took it in; null where GPO does not say';
comment on column lake.data.house.members.hearings.pdf_url is
'Its PDF, not held here; null for none';
comment on column lake.data.house.members.hearings.details_url is
'GPO''s page of it';
comment on column lake.data.house.members.hearings.sitemap_changed_at is
'Last change by GPO''s sitemap';
comment on column lake.data.house.members.hearings.other_elements is
'JSON of what else GPO''s record says; null for nothing';
comment on column lake.data.house.members.hearings.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.hearings.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.hearings.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.hearings is
'GPO''s records of committee hearings of both chambers to 1994

One row per volume; who sat on the committee is in hearing_members
Read for who was in Congress: hearings since 1994 are not here';

create table lake.data.house.members.hearing_committees (
    package_id varchar not null,
    committee_no smallint not null,
    gpo_authority_id varchar,
    chamber varchar not null,
    congress smallint not null,
    committee_type varchar,
    committee_name varchar not null,
    short_name varchar,
    subcommittees varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.hearing_committees.package_id is
'Key with committee_no; joins hearings';
comment on column lake.data.house.members.hearing_committees.committee_no is
'Key with package_id: place in GPO''s record';
comment on column lake.data.house.members.hearing_committees.gpo_authority_id is
'GPO''s code of the committee, such as hsii00; null where not matched';
comment on column lake.data.house.members.hearing_committees.chamber is
'house, senate or joint';
comment on column lake.data.house.members.hearing_committees.congress is
'Congress GPO gives the committee';
comment on column lake.data.house.members.hearing_committees.committee_type is
'GPO''s letter: S standing, O other and so on; null where not matched';
comment on column lake.data.house.members.hearing_committees.committee_name is
'Standard name, or the printed one where not matched';
comment on column lake.data.house.members.hearing_committees.short_name is
'Short name; null where not matched';
comment on column lake.data.house.members.hearing_committees.subcommittees is
'Subcommittees named with it';
comment on column lake.data.house.members.hearing_committees.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.hearing_committees.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.hearing_committees.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.hearing_committees is
'Which committees held a hearing

One row per hearing and committee';

create table lake.data.house.members.hearing_references (
    package_id varchar not null,
    reference_no smallint not null,
    element varchar not null,
    document_type varchar,
    congress smallint,
    number varchar,
    context varchar,
    chamber varchar,
    state varchar,
    name varchar,
    position varchar,
    places varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.hearing_references.package_id is
'Key with reference_no; joins hearings';
comment on column lake.data.house.members.hearing_references.reference_no is
'Key with package_id: place in GPO''s record';
comment on column lake.data.house.members.hearing_references.element is
'bill, law, agency, nominee, USCode, statuteAtLarge, congDoc, cfr or congCommPrint';
comment on column lake.data.house.members.hearing_references.document_type is
'Of a bill HR, S, HRES and so on, of a law PUBLIC or PRIVATE; null for others';
comment on column lake.data.house.members.hearing_references.congress is
'Congress of the bill, law, document or print; null for others';
comment on column lake.data.house.members.hearing_references.number is
'Number of it, or the title or volume of a code; null for a name';
comment on column lake.data.house.members.hearing_references.context is
'Where a bill is named: COVER or BODY; null for others';
comment on column lake.data.house.members.hearing_references.chamber is
'Letter of the chamber of a committee print; null for others';
comment on column lake.data.house.members.hearing_references.state is
'State a nominee is of; null where not given';
comment on column lake.data.house.members.hearing_references.name is
'Name of the agency or nominee; null for others';
comment on column lake.data.house.members.hearing_references.position is
'What the nominee was named for; null for others';
comment on column lake.data.house.members.hearing_references.places is
'Chapter, section, part or pages of it, such as section 1395; empty for none';
comment on column lake.data.house.members.hearing_references.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.hearing_references.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.hearing_references.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.hearing_references is
'What a hearing was on: bills, laws, agencies, nominees, sections of law

One row per thing GPO''s record names';

create table lake.data.house.members.hearing_members (
    package_id varchar not null,
    row_no integer not null,
    issued_date date not null,
    bioguide_id varchar,
    name_parsed varchar,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar[] not null,
    chamber varchar not null,
    congress smallint not null,
    congress_as_sent smallint not null,
    party varchar,
    state varchar,
    role varchar not null,
    gpo_authority_id varchar,
    gpo_id varchar,
    ids_other varchar,
    mentions integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.hearing_members.package_id is
'Key with row_no; joins hearings';
comment on column lake.data.house.members.hearing_members.row_no is
'Key with package_id: place in GPO''s record';
comment on column lake.data.house.members.hearing_members.issued_date is
'Day GPO files the hearing under (hearings)';
comment on column lake.data.house.members.hearing_members.bioguide_id is
'Bioguide ID by GPO; null where not matched';
comment on column lake.data.house.members.hearing_members.name_parsed is
'Name as printed; null where GPO matched it';
comment on column lake.data.house.members.hearing_members.name_first_last is
'GPO''s standard name; null where not matched';
comment on column lake.data.house.members.hearing_members.name_last_first is
'The same, surname first; null where not matched';
comment on column lake.data.house.members.hearing_members.names_other is
'Other names GPO knows';
comment on column lake.data.house.members.hearing_members.chamber is
'house or senate as GPO says, which it has wrong for some of 1979 and 1980';
comment on column lake.data.house.members.hearing_members.congress is
'Congress of the hearing';
comment on column lake.data.house.members.hearing_members.congress_as_sent is
'Congress beside the name, which can be another by mistake';
comment on column lake.data.house.members.hearing_members.party is
'D, R, I as GPO codes it; null where not given';
comment on column lake.data.house.members.hearing_members.state is
'Postal code; null where not given';
comment on column lake.data.house.members.hearing_members.role is
'COMMMEMBER';
comment on column lake.data.house.members.hearing_members.gpo_authority_id is
'GPO''s number of the person; null for none';
comment on column lake.data.house.members.hearing_members.gpo_id is
'GPO''s other number; null for none';
comment on column lake.data.house.members.hearing_members.ids_other is
'JSON of every ID GPO gives; null for none';
comment on column lake.data.house.members.hearing_members.mentions is
'Times the record says the same';
comment on column lake.data.house.members.hearing_members.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.hearing_members.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.hearing_members.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.hearing_members is
'The Members GPO names as on the committee of a hearing

One row per name in a record
Chamber and party can be those of a later career: join terms for who sat where';

create table lake.data.house.members.record_issues (
    package_id varchar not null,
    issued_date date not null,
    title varchar not null,
    part_number varchar,
    volume smallint not null,
    issue smallint not null,
    congress smallint not null,
    session tinyint,
    book_count smallint not null,
    append_id varchar,
    pages varchar,
    wais_database_name varchar not null,
    ingested_date date not null,
    pdf_url varchar,
    sitemap_changed_at timestamptz not null,
    other_elements varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.record_issues.package_id is
'Key: GPO''s ID, with the day';
comment on column lake.data.house.members.record_issues.issued_date is
'Day of the issue';
comment on column lake.data.house.members.record_issues.title is
'GPO''s title';
comment on column lake.data.house.members.record_issues.part_number is
'Volume and number in words; null where not given';
comment on column lake.data.house.members.record_issues.volume is
'Volume';
comment on column lake.data.house.members.record_issues.issue is
'Number in the volume';
comment on column lake.data.house.members.record_issues.congress is
'Number of the Congress: the 119th sat from 2025-01-03';
comment on column lake.data.house.members.record_issues.session is
'Session of the Congress; null where not given';
comment on column lake.data.house.members.record_issues.book_count is
'Books it was bound in';
comment on column lake.data.house.members.record_issues.append_id is
'GPO''s mark of a second issue of a day; null for none';
comment on column lake.data.house.members.record_issues.pages is
'Number of pages in words; null where not given';
comment on column lake.data.house.members.record_issues.wais_database_name is
'Name of GPO''s former database';
comment on column lake.data.house.members.record_issues.ingested_date is
'Day GPO took it in';
comment on column lake.data.house.members.record_issues.pdf_url is
'Its PDF, not held here; null for none';
comment on column lake.data.house.members.record_issues.sitemap_changed_at is
'Last change by GPO''s sitemap';
comment on column lake.data.house.members.record_issues.other_elements is
'JSON of what else GPO''s record says; null for nothing';
comment on column lake.data.house.members.record_issues.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.record_issues.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.record_issues.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.record_issues is
'The days of the Congressional Record read for who spoke and voted: one a month since 1994

One row per issue, and each Congress''s opening day; who is in record_members';

create table lake.data.house.members.record_members (
    package_id varchar not null,
    row_no integer not null,
    issued_date date not null,
    bioguide_id varchar,
    name_parsed varchar not null,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar[] not null,
    chamber varchar,
    congress smallint not null,
    congress_as_sent smallint not null,
    party varchar,
    state varchar,
    role varchar,
    gpo_authority_id varchar,
    gpo_id varchar,
    ids_other varchar,
    mentions integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.record_members.package_id is
'Key with row_no; joins record_issues';
comment on column lake.data.house.members.record_members.row_no is
'Key with package_id: place in GPO''s record';
comment on column lake.data.house.members.record_members.issued_date is
'Day of the issue';
comment on column lake.data.house.members.record_members.bioguide_id is
'Bioguide ID by GPO; null where not matched';
comment on column lake.data.house.members.record_members.name_parsed is
'Name as printed';
comment on column lake.data.house.members.record_members.name_first_last is
'GPO''s standard name; null where not matched';
comment on column lake.data.house.members.record_members.name_last_first is
'The same, surname first; null where not matched';
comment on column lake.data.house.members.record_members.names_other is
'Other names GPO knows';
comment on column lake.data.house.members.record_members.chamber is
'house or senate; null where not matched';
comment on column lake.data.house.members.record_members.congress is
'Congress of the issue';
comment on column lake.data.house.members.record_members.congress_as_sent is
'Congress beside the name, which can be another by mistake';
comment on column lake.data.house.members.record_members.party is
'D, R, I, ID or L as GPO codes it; null where not given';
comment on column lake.data.house.members.record_members.state is
'Postal code; null where not given';
comment on column lake.data.house.members.record_members.role is
'SPEAKING, VOTED YES, VOTED NO, VOTED PRESENT, NOT VOTING - NV; null in two rows';
comment on column lake.data.house.members.record_members.gpo_authority_id is
'GPO''s number of the person; null for none';
comment on column lake.data.house.members.record_members.gpo_id is
'GPO''s other number; null for none';
comment on column lake.data.house.members.record_members.ids_other is
'JSON of every ID GPO gives; null for none';
comment on column lake.data.house.members.record_members.mentions is
'Times the record says the same';
comment on column lake.data.house.members.record_members.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.record_members.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.record_members.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.record_members is
'The Members an issue of the Congressional Record names, and what they did there

One row per name and role in an issue';

create table lake.data.house.members.bill_histories (
    package_id varchar not null,
    year smallint not null,
    title varchar not null,
    volume smallint not null,
    congress smallint not null,
    session tinyint,
    pages varchar,
    wais_database_name varchar not null,
    ingested_date date not null,
    pdf_url varchar,
    sitemap_changed_at timestamptz not null,
    other_elements varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.bill_histories.package_id is
'Key: GPO''s ID, with the year';
comment on column lake.data.house.members.bill_histories.year is
'Year of the bills';
comment on column lake.data.house.members.bill_histories.title is
'GPO''s title';
comment on column lake.data.house.members.bill_histories.volume is
'Volume of the Congressional Record it indexes';
comment on column lake.data.house.members.bill_histories.congress is
'Number of the Congress: the 119th sat from 2025-01-03';
comment on column lake.data.house.members.bill_histories.session is
'Session of the Congress; null where not given';
comment on column lake.data.house.members.bill_histories.pages is
'Number of pages in words; null where not given';
comment on column lake.data.house.members.bill_histories.wais_database_name is
'Name of GPO''s former database';
comment on column lake.data.house.members.bill_histories.ingested_date is
'Day GPO took it in';
comment on column lake.data.house.members.bill_histories.pdf_url is
'Its PDF, not held here; null for none';
comment on column lake.data.house.members.bill_histories.sitemap_changed_at is
'Last change by GPO''s sitemap';
comment on column lake.data.house.members.bill_histories.other_elements is
'JSON of what else GPO''s record says; null for nothing';
comment on column lake.data.house.members.bill_histories.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.bill_histories.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.bill_histories.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.bill_histories is
'GPO''s yearly History of Bills since 1983, read for who sponsored or cosponsored one

One row per year; who is in bill_history_members';

create table lake.data.house.members.bill_history_members (
    package_id varchar not null,
    row_no integer not null,
    issued_date date not null,
    bioguide_id varchar,
    name_parsed varchar not null,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar[] not null,
    chamber varchar,
    congress smallint not null,
    congress_as_sent smallint not null,
    party varchar,
    state varchar,
    role varchar,
    gpo_authority_id varchar,
    gpo_id varchar,
    ids_other varchar,
    mentions integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.house.members.bill_history_members.package_id is
'Key with row_no; joins bill_histories';
comment on column lake.data.house.members.bill_history_members.row_no is
'Key with package_id: place in GPO''s record';
comment on column lake.data.house.members.bill_history_members.issued_date is
'Day GPO files the year under';
comment on column lake.data.house.members.bill_history_members.bioguide_id is
'Bioguide ID by GPO; null where not matched';
comment on column lake.data.house.members.bill_history_members.name_parsed is
'Name as printed';
comment on column lake.data.house.members.bill_history_members.name_first_last is
'GPO''s standard name; null where not matched';
comment on column lake.data.house.members.bill_history_members.name_last_first is
'The same, surname first; null where not matched';
comment on column lake.data.house.members.bill_history_members.names_other is
'Other names GPO knows';
comment on column lake.data.house.members.bill_history_members.chamber is
'house or senate; null where not matched';
comment on column lake.data.house.members.bill_history_members.congress is
'Congress of the bills';
comment on column lake.data.house.members.bill_history_members.congress_as_sent is
'Congress beside the name, which can be another by mistake';
comment on column lake.data.house.members.bill_history_members.party is
'D, R, I, ID or L as GPO codes it; null where not given';
comment on column lake.data.house.members.bill_history_members.state is
'Postal code; null where not given';
comment on column lake.data.house.members.bill_history_members.role is
'SPONSOR or COSPONSOR';
comment on column lake.data.house.members.bill_history_members.gpo_authority_id is
'GPO''s number of the person; null for none';
comment on column lake.data.house.members.bill_history_members.gpo_id is
'GPO''s other number; null for none';
comment on column lake.data.house.members.bill_history_members.ids_other is
'JSON of every ID GPO gives; null for none';
comment on column lake.data.house.members.bill_history_members.mentions is
'Times the record says the same';
comment on column lake.data.house.members.bill_history_members.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.bill_history_members.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.bill_history_members.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.bill_history_members is
'The Members a year''s History of Bills names, nearly everybody who sat

One row per name and role in a year; mentions counts the bills';

create table lake.data.house.members.documents (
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
comment on column lake.data.house.members.documents.document_id is
'Key: path of the file at its source';
comment on column lake.data.house.members.documents.url is
'Where it was fetched';
comment on column lake.data.house.members.documents.media_type is
'application/pdf, text/html or text/plain';
comment on column lake.data.house.members.documents.bytes is
'Size';
comment on column lake.data.house.members.documents.sha256 is
'SHA-256 of the bytes, which are in the raw table documents';
comment on column lake.data.house.members.documents.page_count is
'Pages of a PDF; null for others';
comment on column lake.data.house.members.documents.text_page_count is
'Pages that have text; null for others';
comment on column lake.data.house.members.documents.text_status is
'text, partial, none, unreadable, or not_pdf for what passages has';
comment on column lake.data.house.members.documents.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.documents.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.documents.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.documents is
'The files kept as served, without their bytes

One row per file; text of a PDF in pages, of a web page or a text in passages';

create table lake.data.house.members.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.members', table_name => 'pages'
);
comment on column lake.data.house.members.pages.document_id is
'Key with page_no; joins documents';
comment on column lake.data.house.members.pages.page_no is
'Key with document_id: page of the PDF, from 1, not the printed number';
comment on column lake.data.house.members.pages.page_text is
'Text of the page';
comment on column lake.data.house.members.pages.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.pages.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.pages.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.pages is
'The text of every page of the PDFs, read without OCR

One row per page; '''' for a page without text';

create table lake.data.house.members.passages (
    document_id varchar not null,
    passage_no integer not null,
    passage_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.members', table_name => 'passages'
);
comment on column lake.data.house.members.passages.document_id is
'Key with passage_no; joins documents';
comment on column lake.data.house.members.passages.passage_no is
'Key with document_id: its place, from 1';
comment on column lake.data.house.members.passages.passage_text is
'The lines; of a web page a line is a paragraph or a row of a table, its cells parted by |';
comment on column lake.data.house.members.passages.dd_effective_date is
'Day the source gives the rows it is made of; the latest where several';
comment on column lake.data.house.members.passages.dd_as_at_date is
'When the source last changed them, by its own clock; the latest where several';
comment on column lake.data.house.members.passages.dd_sourced_at is
'Start of the scrape that landed them; the latest where several';
comment on table lake.data.house.members.passages is
'The text of the files that are no PDF: web pages and GPO''s texts

One row per 50 lines, so that a search reads little';

-- Last, as the linter cannot read these.
alter table lake.data.house.members.member_lists set sorted by (filename);
alter table lake.data.house.members.current_members set sorted by (seat);
alter table lake.data.house.members.members_elect set sorted by (filename, seat);
alter table lake.data.house.members.committees set sorted by (committee_code);
alter table lake.data.house.members.committee_assignments set sorted by (committee_code, bioguide_id);
alter table lake.data.house.members.directory_editions set sorted by (package_id);
alter table lake.data.house.members.directory_sections set sorted by (package_id, granule_id);
alter table lake.data.house.members.directory_members set sorted by (bioguide_id, package_id);
alter table lake.data.house.members.roll_calls set sorted by (roll_call_id);
alter table lake.data.house.members.biographies set sorted by (biography_no);
alter table lake.data.house.members.biography_service set sorted by (biography_no, service_no);
alter table lake.data.house.members.service_tenures set sorted by (state, name_as_printed);
alter table lake.data.house.members.terms set sorted by (bioguide_id, congress);
alter table lake.data.house.members.persons set sorted by (bioguide_id);
alter table lake.data.house.members.name_keys set sorted by (last_name_key, congress);
alter table lake.data.house.members.roll_call_votes set sorted by (bioguide_id, roll_call_id);
alter table lake.data.house.members.hearings set sorted by (package_id);
alter table lake.data.house.members.hearing_committees set sorted by (package_id, committee_no);
alter table lake.data.house.members.hearing_references set sorted by (package_id, reference_no);
alter table lake.data.house.members.hearing_members set sorted by (bioguide_id, package_id);
alter table lake.data.house.members.record_issues set sorted by (package_id);
alter table lake.data.house.members.record_members set sorted by (bioguide_id, package_id);
alter table lake.data.house.members.bill_histories set sorted by (package_id);
alter table lake.data.house.members.bill_history_members set sorted by (bioguide_id, package_id);
alter table lake.data.house.members.documents set sorted by (document_id);
alter table lake.data.house.members.pages set sorted by (document_id, page_no);
alter table lake.data.house.members.passages set sorted by (document_id, passage_no);
