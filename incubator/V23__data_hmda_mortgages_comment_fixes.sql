-- Four V22 column comments the data dictionary's verification found inexact, restated. V22 is applied,
-- so the correction is a migration of its own: comment on column replaces the comment in place.

comment on column lake.data.hmda.mortgages.filers.respondent_name is
'Filer-typed name for this year; 26 are not a name at all; group filers by lei';
comment on column lake.data.hmda.mortgages.filers.dd_as_at_date is
'Last-Modified of the snapshot TS file, within 10 seconds of the LAR file''s';
comment on column lake.data.hmda.mortgages.repayment_terms.balloon_payment is
'Contract allows a balloon; long terms beside a balloon are common, read both';
comment on column lake.data.hmda.mortgages.origination_fees.dd_effective_date is
'March 1 after the activity year; the public file removes the action date';
