-- Who the Members of Congress are, by Bioguide ID: the Clerk's current lists, GPO's Congressional Directory since 1997,
-- the rosters of the House's roll calls since 1990, and the Members GPO's records of bills, of hearings and of the
-- Congressional Record name (docs/sourcing/house/MEM_member_lists.md). Every value is the source's text. '' is an
-- element sent empty; null, one not sent. `row_no` is the row's place in its file, from 1.
create schema lake.raw.house.members;

-- One row per file of Members the Clerk serves: MemberData.xml, the current Congress, and the unofficial lists of
-- Members-elect. It heads a landing: a table below without rows of the same `dd_sourced_at` is one the file left empty.
create table lake.raw.house.members.member_files (
    filename varchar not null,
    publish_date varchar not null,
    congress_num varchar not null,
    congress_text varchar not null,
    session varchar not null,
    majority varchar not null,
    minority varchar not null,
    clerk varchar not null,
    weburl varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A seat of the House in one file: 435 and the six of Delegates and the Resident Commissioner. A vacant seat has its
-- office and predecessor, and '' for a name. The `predecessor_` columns are null but where a seat changed hands.
create table lake.raw.house.members.members (
    filename varchar not null,
    row_no bigint not null,
    statedistrict varchar not null,
    namelist varchar not null,
    bioguide_id varchar not null,
    lastname varchar not null,
    firstname varchar not null,
    middlename varchar not null,
    sort_name varchar not null,
    suffix varchar not null,
    courtesy varchar not null,
    prior_congress varchar not null,
    official_name varchar not null,
    formal_name varchar not null,
    party varchar not null,
    caucus varchar not null,
    state_postal_code varchar not null,
    state_fullname varchar not null,
    district varchar not null,
    townname varchar not null,
    office_building varchar not null,
    office_room varchar not null,
    office_zip varchar not null,
    office_zip_suffix varchar not null,
    phone varchar not null,
    elected_date varchar not null,
    elected_date_text varchar not null,
    sworn_date varchar not null,
    sworn_date_text varchar not null,
    footnote_ref varchar,
    footnote varchar,
    predecessor_cause varchar,
    predecessor_lastname varchar,
    predecessor_firstname varchar,
    predecessor_middlename varchar,
    predecessor_official_name varchar,
    predecessor_formal_name varchar,
    predecessor_title varchar,
    predecessor_memindex varchar,
    predecessor_sort_name varchar,
    predecessor_party varchar,
    predecessor_vacate_date varchar,
    predecessor_vacate_date_text varchar,
    predecessor_footnote_ref varchar,
    predecessor_footnote varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A Member's place on a committee or a subcommittee (`kind`). A Member without any has one row, its code null.
create table lake.raw.house.members.committee_assignments (
    filename varchar not null,
    row_no bigint not null,
    statedistrict varchar not null,
    bioguide_id varchar not null,
    kind varchar not null,
    code varchar,
    rank varchar not null,
    leadership varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The committees, and the Joint ones, of a file.
create table lake.raw.house.members.committees (
    filename varchar not null,
    row_no bigint not null,
    comcode varchar not null,
    type varchar not null,
    fullname varchar not null,
    header_text varchar,
    room varchar not null,
    zip varchar not null,
    zip_suffix varchar not null,
    building_code varchar not null,
    phone varchar not null,
    ratio_majority varchar not null,
    ratio_minority varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Their subcommittees.
create table lake.raw.house.members.subcommittees (
    filename varchar not null,
    row_no bigint not null,
    comcode varchar not null,
    subcomcode varchar not null,
    fullname varchar not null,
    room varchar not null,
    zip varchar not null,
    zip_suffix varchar not null,
    building_code varchar not null,
    phone varchar not null,
    ratio_majority varchar not null,
    ratio_minority varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The Clerk's Committee Data.xlsx, one row per committee and subcommittee: the one list with their websites.
create table lake.raw.house.members.committee_sheet (
    filename varchar not null,
    row_no bigint not null,
    committee_name varchar not null,
    committee_code varchar not null,
    committee_type varchar not null,
    parent_committee varchar not null,
    address varchar not null,
    city varchar not null,
    state varchar not null,
    zip_code varchar not null,
    telephone varchar not null,
    website varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An edition of the Congressional Directory, both chambers, from GPO's MODS record of it. Those of 1997 to 2022 list
-- their Members in the two tables below; the others are records of a PDF.
create table lake.raw.house.members.directory_editions (
    package_id varchar not null,
    title varchar not null,
    congress varchar not null,
    congress_years varchar not null,
    session varchar,
    edition varchar,
    date_issued varchar not null,
    close_date varchar not null,
    is_digitized varchar not null,
    is_interim varchar not null,
    is_current_edition varchar not null,
    publisher varchar not null,
    digital_origin varchar not null,
    extent varchar not null,
    sudocs varchar not null,
    ils_system_id varchar not null,
    isbn varchar,
    former_package_id varchar not null,
    preferred_citation varchar not null,
    wais_database_name varchar,
    date_ingested varchar not null,
    record_creation_date varchar not null,
    record_change_date varchar not null,
    cong_doc_type varchar,
    cong_doc_congress varchar,
    cong_doc_number varchar,
    cong_comm_print_chamber varchar,
    cong_comm_print_congress varchar,
    cong_comm_print_number varchar,
    pdf_url varchar not null,
    text_url varchar,
    sitemap_lastmod varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A section of an edition that GPO describes on its own: a Member, a committee, an office, a table.
create table lake.raw.house.members.directory_granules (
    package_id varchar not null,
    row_no bigint not null,
    granule_id varchar not null,
    title varchar not null,
    part_name varchar,
    granule_class varchar not null,
    sub_granule_class varchar,
    state varchar,
    state_type varchar,
    state_population varchar,
    state_name varchar,
    territory_name varchar,
    graphics_in_pdf varchar,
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

-- A Senator, Representative, Delegate or Resident Commissioner in an edition, by Bioguide ID. `names_other` is a JSON
-- array of texts, `online` one of {href, text}. A handful have no Bioguide ID in GPO's record.
create table lake.raw.house.members.directory_members (
    package_id varchar not null,
    row_no bigint not null,
    granule_id varchar not null,
    bioguide_id varchar,
    authority_id varchar,
    chamber varchar not null,
    congress varchar not null,
    party varchar,
    state varchar not null,
    member_type varchar not null,
    display_name varchar not null,
    affiliation varchar not null,
    name_parsed varchar not null,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar not null,
    online varchar not null,
    biography varchar,
    district varchar,
    zipcodes varchar,
    constituents varchar,
    constituents_year varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A roll call read for its roster: the first of each month and the last of each year since 1990. The totals are null
-- where the House voted for a person, as for its Speaker. `chamber` or `committee` says how it sat.
create table lake.raw.house.members.roll_calls (
    filename varchar not null,
    majority varchar not null,
    congress varchar not null,
    session varchar not null,
    chamber varchar,
    committee varchar,
    rollcall_num varchar not null,
    legis_num varchar,
    vote_question varchar not null,
    amendment_num varchar,
    amendment_author varchar,
    vote_type varchar not null,
    vote_result varchar not null,
    action_date varchar not null,
    action_time varchar not null,
    time_etz varchar not null,
    vote_desc varchar not null,
    yea_total varchar,
    nay_total varchar,
    present_total varchar,
    not_voting_total varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Every Member entitled to vote in it. `name_id` is the Bioguide ID, sent since 2003.
create table lake.raw.house.members.roll_call_members (
    filename varchar not null,
    row_no bigint not null,
    name_id varchar,
    sort_field varchar,
    unaccented_name varchar,
    party varchar not null,
    state varchar not null,
    role varchar not null,
    name varchar not null,
    vote varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- GPO's record of a committee hearing (collection CHRG) to 1994, of a day's Congressional Record (CREC): one a month
-- since 1994 and each Congress's opening day, or of a year's History of Bills (HOB) since 1983. `extension` is a JSON
-- array of the record's own elements as {tag, its attributes, text or children}: dates held, committees, bills,
-- agencies, nominees.
create table lake.raw.house.members.gpo_records (
    package_id varchar not null,
    collection varchar not null,
    title varchar not null,
    part_number varchar,
    date_issued varchar not null,
    doc_class varchar,
    chamber varchar,
    congress varchar,
    session varchar,
    pages varchar,
    pdf_url varchar,
    extension varchar not null,
    sitemap_lastmod varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A Member it names: `role` COMMMEMBER on the committee of a hearing; SPEAKING or how they voted in the Record; SPONSOR
-- or COSPONSOR of a bill. Rows are distinct within a record, `mentions` the times it says the same. `names_other` is a
-- JSON array of texts, `ids_other` an object of whatever else tells the Member: GPO's IDs, the House's. Who GPO did not
-- match has a parsed name and no Bioguide ID.
create table lake.raw.house.members.gpo_record_members (
    package_id varchar not null,
    row_no bigint not null,
    bioguide_id varchar,
    chamber varchar,
    congress varchar,
    party varchar,
    state varchar,
    role varchar,
    name_parsed varchar,
    name_first_last varchar,
    name_last_first varchar,
    names_other varchar not null,
    ids_other varchar not null,
    mentions bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Files kept as served: the Clerk's PDFs (by state, by telephone, of similar names, of terms of service, of committees)
-- and pages (vacancies, oaths), every volume of the Congressional Directory, as GPO's text of it or else its PDF, and
-- the printed Biographical Directory of 1774 to 2005.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.members');
create table lake.raw.house.members.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.members', table_name => 'documents'
);
-- 0.65 GB of documents, 0.45 GB of it text: that takes 113 MB at this level against 147 MB at the default.
call lake.set_option(
    'parquet_compression_level', '12', schema => 'raw.house.members', table_name => 'documents'
);
