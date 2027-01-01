-- The mail tables at the end of the Report of the Secretary of the Senate. Written by
-- `dd-clean senate build disbursements`. See docs/knowledge-base/senate/disbursements/clean_tables.md.
create table lake.data.senate.disbursements.mail_allocations (
    document_id varchar not null,
    line_no integer not null,
    page_no integer not null,
    period_start date not null,
    period_end date not null,
    office_name varchar not null,
    bioguide_id varchar,
    allocation_usd decimal(18, 2),
    pieces integer not null,
    pieces_per_capita decimal(18, 6),
    cost_usd decimal(18, 2) not null,
    cost_per_capita_usd decimal(18, 6),
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.mail_allocations is
'What each Senator could spend on official mail, and the mass mail sent

One row per office and quarter since April 2011: document_id, line_no.
allocation_usd is of the fiscal year and is there again in each quarter, so
never add quarters. The Senate prints no mass mail near elections.';
comment on column lake.data.senate.disbursements.mail_allocations.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.mail_allocations.line_no is
'Place in the PDF among the lines of mail, from 1';
comment on column lake.data.senate.disbursements.mail_allocations.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.mail_allocations.period_start is
'First day of the quarter';
comment on column lake.data.senate.disbursements.mail_allocations.period_end is
'Last day of the quarter';
comment on column lake.data.senate.disbursements.mail_allocations.office_name is
'Senator, committee or officer, as printed';
comment on column lake.data.senate.disbursements.mail_allocations.bioguide_id is
'Bioguide ID of the Senator, by surname; null for others, or if not one fits';
comment on column lake.data.senate.disbursements.mail_allocations.allocation_usd is
'Allocation of the whole fiscal year, in dollars; null if not a Senator';
comment on column lake.data.senate.disbursements.mail_allocations.pieces is
'Pieces of mass mail sent in the quarter';
comment on column lake.data.senate.disbursements.mail_allocations.pieces_per_capita is
'Pieces by inhabitant of the state; null if not a Senator';
comment on column lake.data.senate.disbursements.mail_allocations.cost_usd is
'Cost of the mass mail of the quarter, in dollars';
comment on column lake.data.senate.disbursements.mail_allocations.cost_per_capita_usd is
'Cost by inhabitant of the state, in dollars; null if not a Senator';
comment on column lake.data.senate.disbursements.mail_allocations.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.mail_allocations.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.mail_allocations.dd_sourced_at is
'When we read GPO''s record of the file';

alter table lake.data.senate.disbursements.mail_allocations set sorted by (document_id asc, line_no asc);
