-- Who the Senators are, by Bioguide ID, and the committees they sit on: the Senate's current XML lists, landed together
-- as one snapshot, and its historical lists as files (docs/sourcing/senate/MEM_member_lists.md). Every value is the
-- source's text. '' is an element sent empty; null, one not sent. `row_no` is the row's place in its list, from 1.
create schema lake.raw.senate.members;

-- senators_cfm.xml, how to reach each Senator, with the class of the seat.
create table lake.raw.senate.members.senators (
    row_no bigint not null,
    member_full varchar not null,
    last_name varchar not null,
    first_name varchar not null,
    party varchar not null,
    state varchar not null,
    address varchar not null,
    phone varchar not null,
    email varchar not null,
    website varchar not null,
    class varchar not null,
    bioguide_id varchar not null,
    leadership_position varchar,
    last_updated varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- cvc_member_data.xml, the same Senators by the ID of the Senate's own Legislative Information System.
create table lake.raw.senate.members.senators_lis (
    row_no bigint not null,
    lis_member_id varchar not null,
    bioguide_id varchar not null,
    prefix varchar not null,
    first varchar not null,
    last varchar not null,
    suffix varchar not null,
    party varchar not null,
    state varchar not null,
    home_town varchar not null,
    state_rank varchar not null,
    office varchar not null,
    leadership_position varchar,
    last_update_date varchar not null,
    last_update_time varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The committees that cvc_member_data.xml names under a Senator.
create table lake.raw.senate.members.senators_lis_committees (
    row_no bigint not null,
    lis_member_id varchar not null,
    bioguide_id varchar not null,
    code varchar not null,
    position varchar,
    name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A committee, or a subcommittee of it, from the committee_memberships files, one a committee.
create table lake.raw.senate.members.committees (
    row_no bigint not null,
    committee_code varchar not null,
    committee_name varchar not null,
    majority_party varchar not null,
    subcommittee_code varchar,
    subcommittee_name varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Who sits on them. The source names a Senator by name, state and party alone.
create table lake.raw.senate.members.committee_members (
    row_no bigint not null,
    committee_code varchar not null,
    subcommittee_code varchar,
    first varchar not null,
    last varchar not null,
    state varchar not null,
    party varchar not null,
    position varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The Senate's historical lists as served: every Senator since 1789 by date of service, those appointed, those who died
-- in office, former Senators, changes of party, and the booklets of committee assignments since the 109th Congress.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.members');
create table lake.raw.senate.members.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.senate.members', table_name => 'documents'
);
