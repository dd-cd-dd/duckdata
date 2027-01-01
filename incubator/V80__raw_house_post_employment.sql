-- Who left the House and may not lobby it for a year, as its Clerk publishes them: one ZIP of every year, with one list
-- written as tab-delimited text and as XML (docs/sourcing/house/PEN_post_employment_notifications.md).
create schema lake.raw.house.post_employment;
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.post_employment');

-- Text as sent, untrimmed. `row_no` is a row's place in its file, from 1. Both land whole, together.
create table lake.raw.house.post_employment.notifications_txt (
    row_no bigint not null,
    employee_name varchar not null,
    office_name varchar not null,
    termination_date varchar not null,
    lobbying_eligibility_date varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.house.post_employment.notifications_xml (
    row_no bigint not null,
    employee_name varchar not null,
    office_name varchar not null,
    termination_date varchar not null,
    lobbying_eligibility_date varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.house.post_employment.notifications_txt is
'The House''s post-employment notifications since November 2007, from PostEmployment.txt

One row per person and office left, as the source lists them; a landing is the whole list
employee_name is LAST,FIRST, M and a Member''s LAST,The Honorable FIRST
Dates are MM/DD/YYYY text, a few without the leading zero
dd_effective_date is termination_date; dd_as_at_date is the ZIP''s Last-Modified';

comment on table lake.raw.house.post_employment.notifications_xml is
'The House''s post-employment notifications since November 2007, from PostEmployment.xml

The same rows in the same order as notifications_txt, landed with it: do not add them up
Only employee_name differs, by a space after the surname''s comma: LAST, FIRST, M';
