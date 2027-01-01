-- The trips as the forms in the filings' PDFs tell them: both post-travel forms, what the sponsor paid, the letter of
-- approval, and all that is filled in. dd-clean house build gift_travel reads the PDFs landed since its last run
-- (dd_clean.house._trips); a scan is not read, and trip_documents says so of each.
create table lake.data.house.gift_travel.trip_documents (
    document_id varchar not null,
    parse_status varchar not null,
    traveler_form_status varchar,
    traveler_form_page_no integer,
    sponsor_form_status varchar,
    sponsor_form_page_no integer,
    approval_status varchar,
    approval_page_no integer,
    official_purpose varchar,
    official_purpose_page_no integer,
    sha256 varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.trip_documents is
'Which forms each filing''s PDF has, and how far they could be read

One row per PDF in documents; start here to see what is covered
Use the pages it names: a PDF can hold a form twice, or an older one
Most forms before 2022 are scans: their answers are only in the PDF';
comment on column lake.data.house.gift_travel.trip_documents.document_id is
'Key: the filing; joins filings, documents and pages';
comment on column lake.data.house.gift_travel.trip_documents.parse_status is
'parsed (both forms in full), parsed_with_gaps, unparsed_scan, ...: see the docs';
comment on column lake.data.house.gift_travel.trip_documents.traveler_form_status is
'Of the traveler''s form, as in traveler_forms; null: none seen in the text';
comment on column lake.data.house.gift_travel.trip_documents.traveler_form_page_no is
'The page to use in traveler_forms: the amended one if there is one';
comment on column lake.data.house.gift_travel.trip_documents.sponsor_form_status is
'Of the sponsor''s form, as in sponsor_forms; null: none seen in the text';
comment on column lake.data.house.gift_travel.trip_documents.sponsor_form_page_no is
'The page to use in sponsor_forms and trip_expenses, likewise';
comment on column lake.data.house.gift_travel.trip_documents.approval_status is
'Of the Committee''s letter, as in trip_approvals; null: none seen';
comment on column lake.data.house.gift_travel.trip_documents.approval_page_no is
'The page to use in trip_approvals';
comment on column lake.data.house.gift_travel.trip_documents.official_purpose is
'Why the trip is official business, from the request; null if not in fields';
comment on column lake.data.house.gift_travel.trip_documents.official_purpose_page_no is
'The page official_purpose is on: question 8 of the Traveler Form';
comment on column lake.data.house.gift_travel.trip_documents.sha256 is
'Of the PDF that was read, as in documents';
comment on column lake.data.house.gift_travel.trip_documents.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.trip_documents.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.trip_documents.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.gift_travel.traveler_forms (
    document_id varchar not null,
    page_no integer not null,
    form varchar not null,
    form_version varchar,
    parse_status varchar not null,
    unread_answers varchar[] not null,
    is_amendment boolean,
    traveler_name varchar,
    has_relative boolean,
    relative_name varchar,
    relative_relation varchar,
    departure_date date,
    return_date date,
    personal_dates varchar,
    departure_city varchar,
    destination varchar,
    return_city varchar,
    sponsors varchar,
    meetings_attended varchar,
    attended_all boolean,
    not_attended_reason varchar,
    signed_date date,
    supervisor_name varchar,
    supervisor_signed_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.traveler_forms is
'What the traveler said of the trip after it: who, when, where, why

One row per Post-Travel Disclosure Form found in a PDF, of staff or Member
Take the page trip_documents names; filings has the Clerk''s own list
An answer is null where it is empty or unreadable: see unread_answers';
comment on column lake.data.house.gift_travel.traveler_forms.document_id is
'The filing; joins trip_documents, filings and pages';
comment on column lake.data.house.gift_travel.traveler_forms.page_no is
'Page of the PDF; key with document_id';
comment on column lake.data.house.gift_travel.traveler_forms.form is
'employee, or member: the form of Members and officers';
comment on column lake.data.house.gift_travel.traveler_forms.form_version is
'Month the Committee dates the form: 12/2018, 3/2021, 7/2023; null if unknown';
comment on column lake.data.house.gift_travel.traveler_forms.parse_status is
'parsed, parsed_with_gaps, unparsed_scan, _layout or _blank: see the docs';
comment on column lake.data.house.gift_travel.traveler_forms.unread_answers is
'Of name, dates, destination, sponsors, signed_date, those that are null';
comment on column lake.data.house.gift_travel.traveler_forms.is_amendment is
'Box ticked: Amendment or Original; null if neither or both';
comment on column lake.data.house.gift_travel.traveler_forms.traveler_name is
'Question 1, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.has_relative is
'Whether one came along: named, or a box ticked; null if nothing is said';
comment on column lake.data.house.gift_travel.traveler_forms.relative_name is
'Question 2a; None and N/A are null';
comment on column lake.data.house.gift_travel.traveler_forms.relative_relation is
'spouse, child, or as typed; other if only that box is ticked';
comment on column lake.data.house.gift_travel.traveler_forms.departure_date is
'Question 3a; null where it gives no year';
comment on column lake.data.house.gift_travel.traveler_forms.return_date is
'Question 3a, likewise';
comment on column lake.data.house.gift_travel.traveler_forms.personal_dates is
'Question 3b: days the traveler paid for, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.departure_city is
'Question 4, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.destination is
'Question 4, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.return_city is
'Question 4, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.sponsors is
'Question 5: who paid, as typed';
comment on column lake.data.house.gift_travel.traveler_forms.meetings_attended is
'Question 6: what was done there; often see attached';
comment on column lake.data.house.gift_travel.traveler_forms.attended_all is
'Box ticked: took part in every activity of the agenda';
comment on column lake.data.house.gift_travel.traveler_forms.not_attended_reason is
'If not, why';
comment on column lake.data.house.gift_travel.traveler_forms.signed_date is
'As typed beside the signature; null where written by hand';
comment on column lake.data.house.gift_travel.traveler_forms.supervisor_name is
'Member who authorised it; not asked on a Member''s form';
comment on column lake.data.house.gift_travel.traveler_forms.supervisor_signed_date is
'As typed beside that signature';
comment on column lake.data.house.gift_travel.traveler_forms.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.traveler_forms.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.traveler_forms.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.gift_travel.sponsor_forms (
    document_id varchar not null,
    page_no integer not null,
    form_version varchar,
    parse_status varchar not null,
    unread_answers varchar[] not null,
    is_amendment boolean,
    sponsors varchar,
    destination varchar,
    departure_date date,
    return_date date,
    travelers varchar,
    is_actual_cost boolean,
    signer_name varchar,
    signer_title varchar,
    signer_organization varchar,
    signed_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.sponsor_forms is
'What the sponsor said of the trip after it, but for what it cost

One row per Sponsor Post-Travel Disclosure Form found in a PDF
Take the page trip_documents names; trip_expenses has the amounts
One form can be attached to the filings of several travelers';
comment on column lake.data.house.gift_travel.sponsor_forms.document_id is
'The filing; joins trip_documents, filings and pages';
comment on column lake.data.house.gift_travel.sponsor_forms.page_no is
'Page of the PDF; key with document_id; joins trip_expenses';
comment on column lake.data.house.gift_travel.sponsor_forms.form_version is
'Month the Committee dates the form: 12/2018, 3/2021, 7/2023; null if unknown';
comment on column lake.data.house.gift_travel.sponsor_forms.parse_status is
'parsed, parsed_with_gaps, unparsed_scan, _layout or _blank: see the docs';
comment on column lake.data.house.gift_travel.sponsor_forms.unread_answers is
'Of the answers asked for, expenses among them, those not read';
comment on column lake.data.house.gift_travel.sponsor_forms.is_amendment is
'Box ticked: Amendment or Original; null if neither or both';
comment on column lake.data.house.gift_travel.sponsor_forms.sponsors is
'Question 1, as typed';
comment on column lake.data.house.gift_travel.sponsor_forms.destination is
'Question 2, as typed';
comment on column lake.data.house.gift_travel.sponsor_forms.departure_date is
'Question 3; null where it gives no year';
comment on column lake.data.house.gift_travel.sponsor_forms.return_date is
'Question 3, likewise';
comment on column lake.data.house.gift_travel.sponsor_forms.travelers is
'Question 4: one name, several, or see attached list';
comment on column lake.data.house.gift_travel.sponsor_forms.is_actual_cost is
'Question 6, box ticked: costs incurred, not a per diem or lump sum';
comment on column lake.data.house.gift_travel.sponsor_forms.signer_name is
'Who signed for the sponsor';
comment on column lake.data.house.gift_travel.sponsor_forms.signer_title is
'Their post';
comment on column lake.data.house.gift_travel.sponsor_forms.signer_organization is
'Their organisation: one sponsor signs for all';
comment on column lake.data.house.gift_travel.sponsor_forms.signed_date is
'As typed beside the signature; null where written by hand';
comment on column lake.data.house.gift_travel.sponsor_forms.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.sponsor_forms.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.sponsor_forms.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.gift_travel.trip_expenses (
    document_id varchar not null,
    page_no integer not null,
    person varchar not null,
    expense_type varchar not null,
    item_no integer not null,
    amount_status varchar not null,
    amount_usd double,
    description varchar,
    cell_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.trip_expenses is
'What a sponsor paid for a trip, by traveler or relative and by kind

One row per amount in question 5 of a form in sponsor_forms, in dollars
Sum amount_usd over the page trip_documents names; totals are left out
Amounts are for each person named: one form can name several travelers
Check amount_status: a sum over unread rows is too low';
comment on column lake.data.house.gift_travel.trip_expenses.document_id is
'The filing; joins trip_documents and filings';
comment on column lake.data.house.gift_travel.trip_expenses.page_no is
'Page of the PDF; joins sponsor_forms';
comment on column lake.data.house.gift_travel.trip_expenses.person is
'traveler, or relative: the accompanying family member';
comment on column lake.data.house.gift_travel.trip_expenses.expense_type is
'transportation, lodging, meals or other';
comment on column lake.data.house.gift_travel.trip_expenses.item_no is
'From 1, where a cell lists several amounts; key with the four before';
comment on column lake.data.house.gift_travel.trip_expenses.amount_status is
'stated; none: N/A or the like; unread: words or a sum that does not add up';
comment on column lake.data.house.gift_travel.trip_expenses.amount_usd is
'Dollars; null unless stated';
comment on column lake.data.house.gift_travel.trip_expenses.description is
'What the cell says it was for, if anything';
comment on column lake.data.house.gift_travel.trip_expenses.cell_text is
'The whole cell as typed, on each of its rows';
comment on column lake.data.house.gift_travel.trip_expenses.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.trip_expenses.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.trip_expenses.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.gift_travel.trip_approvals (
    document_id varchar not null,
    page_no integer not null,
    parse_status varchar not null,
    unread_answers varchar[] not null,
    letter_date date,
    addressee varchar,
    is_relative_approved boolean,
    relative_relation varchar,
    destination varchar,
    departure_date date,
    return_date date,
    sponsors varchar,
    is_late_request boolean,
    is_retroactive boolean,
    conditions varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.trip_approvals is
'The Committee on Ethics'' letters that approve the trips beforehand

One row per letter found in a PDF, to the traveler, with the planned trip
A filing without one here can have it as a scan: see approval_status
Dates can differ from filings: the trip as approved, not as made';
comment on column lake.data.house.gift_travel.trip_approvals.document_id is
'The filing; joins trip_documents, filings and pages';
comment on column lake.data.house.gift_travel.trip_approvals.page_no is
'Page of the PDF; key with document_id';
comment on column lake.data.house.gift_travel.trip_approvals.parse_status is
'parsed, parsed_with_gaps or unparsed_scan: its text is a scanner''s';
comment on column lake.data.house.gift_travel.trip_approvals.unread_answers is
'Of letter_date, destination, dates and sponsors, those not read';
comment on column lake.data.house.gift_travel.trip_approvals.letter_date is
'Day of the approval';
comment on column lake.data.house.gift_travel.trip_approvals.addressee is
'Who may travel, with Mr., Ms. or The Honorable';
comment on column lake.data.house.gift_travel.trip_approvals.is_relative_approved is
'Whether a relative may come along';
comment on column lake.data.house.gift_travel.trip_approvals.relative_relation is
'spouse, child, mother ...; null if none';
comment on column lake.data.house.gift_travel.trip_approvals.destination is
'As the letter names it: Cambridge, Maryland';
comment on column lake.data.house.gift_travel.trip_approvals.departure_date is
'First day approved';
comment on column lake.data.house.gift_travel.trip_approvals.return_date is
'Last day approved';
comment on column lake.data.house.gift_travel.trip_approvals.sponsors is
'Who pays, by the letter';
comment on column lake.data.house.gift_travel.trip_approvals.is_late_request is
'The letter says the request missed the deadline';
comment on column lake.data.house.gift_travel.trip_approvals.is_retroactive is
'Approved after the trip';
comment on column lake.data.house.gift_travel.trip_approvals.conditions is
'What the letter notes, such as a day at the traveler''s own expense';
comment on column lake.data.house.gift_travel.trip_approvals.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.trip_approvals.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.trip_approvals.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.gift_travel.form_entries (
    document_id varchar not null,
    page_no integer not null,
    entry_no integer not null,
    entry_kind varchar not null,
    field_name varchar,
    question varchar,
    entry_text varchar not null,
    left_pt double not null,
    bottom_pt double not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.gift_travel.form_entries is
'Everything filled in on the pages of the filings'' PDFs, as it stands

One row per field, ticked box, note, or answer typed on a post-travel form
Most of it is not in pages: fields and notes are no text of a page
Has the forms that ask for approval too; those of scans are not here';
comment on column lake.data.house.gift_travel.form_entries.document_id is
'The filing; joins trip_documents, filings and pages';
comment on column lake.data.house.gift_travel.form_entries.page_no is
'Page of the PDF';
comment on column lake.data.house.gift_travel.form_entries.entry_no is
'From 1 on each page; key with document_id and page_no';
comment on column lake.data.house.gift_travel.form_entries.entry_kind is
'field, checkbox (ticked), signature, note, or typed: among the page''s text';
comment on column lake.data.house.gift_travel.form_entries.field_name is
'The field''s name in the PDF; null for a note or typed text';
comment on column lake.data.house.gift_travel.form_entries.question is
'Column or box of the form it answers; null on any other page';
comment on column lake.data.house.gift_travel.form_entries.entry_text is
'As filled in; for a box the name of its ticked state';
comment on column lake.data.house.gift_travel.form_entries.left_pt is
'Points from the left of the page';
comment on column lake.data.house.gift_travel.form_entries.bottom_pt is
'Points from its foot';
comment on column lake.data.house.gift_travel.form_entries.dd_effective_date is
'Day the filing was due';
comment on column lake.data.house.gift_travel.form_entries.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.gift_travel.form_entries.dd_sourced_at is
'Start of the scrape that landed the PDF';

alter table lake.data.house.gift_travel.trip_documents set sorted by (document_id);
alter table lake.data.house.gift_travel.traveler_forms set sorted by (document_id, page_no);
alter table lake.data.house.gift_travel.sponsor_forms set sorted by (document_id, page_no);
alter table lake.data.house.gift_travel.trip_expenses set sorted by (document_id, page_no, person, expense_type, item_no);
alter table lake.data.house.gift_travel.trip_approvals set sorted by (document_id, page_no);
alter table lake.data.house.gift_travel.form_entries set sorted by (document_id, page_no, entry_no);

comment on table lake.data.house.gift_travel.filings is
'Trips of House Members and staff that private sponsors paid for

One row per filing, a PDF: who went, for which Member, where, who paid
To count trips take trip_filing_no = 1: amendments are filings too
Costs and relatives are in the PDFs alone: start at trip_documents
Filings the Clerk has since dropped (six years on) stay: in_search';
comment on table lake.data.house.gift_travel.pages is
'The text of each filing''s PDF, page by page

One row per page of each PDF in documents; page_text is empty for a scan
Agendas and lists are here; what a form was filled in with mostly is not:
see form_entries, or the tables of trip_documents for it in columns
An amended form can carry the old figures as its text: look at the PDF';
