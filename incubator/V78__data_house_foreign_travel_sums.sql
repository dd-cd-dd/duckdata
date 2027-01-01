-- What the sums of the foreign travel reports are taken from, where a report prints them wrong or twice.
comment on column lake.data.house.foreign_travel.reports.per_diem_usd is
'US dollars of per diem, lodging and meals, in its lines as printed, misprints with them';
comment on column lake.data.house.foreign_travel.reports.transportation_usd is
'US dollars of transportation, likewise; military flights have no price';
comment on column lake.data.house.foreign_travel.reports.other_purposes_usd is
'US dollars of other purposes, likewise';
comment on column lake.data.house.foreign_travel.reports.printed_total_usd is
'The total the report prints for itself, in US dollars: its last, with those of its other tables';
comment on column lake.data.house.foreign_travel.travel_lines.spent_usd is
'US dollars of the line: its three costs added up; or total_usd, where no cost is printed, or where it shows a cost with a digit too many or its point lost: 1,600,000 for 1,600.00';
comment on column lake.data.house.foreign_travel.report_totals.label is
'As printed: Committee total; '''' for a row that adds up the lines above it without saying so';
comment on column lake.data.house.foreign_travel.report_totals.covers is
'report: all lines above it; section: some of them, or the total of one of two tables';
comment on column lake.data.house.foreign_travel.report_totals.first_travel_line is
'First travel_lines.line_no it is compared with';
comment on column lake.data.house.foreign_travel.scanned_reports.heading is
'As the scan''s text has it, its lines joined; ends in Continued where the table goes on from the page before';
