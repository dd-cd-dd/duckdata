-- How the Clerk's copies of the foreign travel reports differ from the Record's, now that all are read.
comment on column lake.data.house.foreign_travel.text_files.printed_date is
'Day the file''s publisher gives it; three of the Clerk''s hold the section of another day, which reports.printed_date has';
comment on column lake.data.house.foreign_travel.text_files.encoding is
'Encoding of the bytes: utf-8, or cp1252 for Windows-1252';
comment on column lake.data.house.foreign_travel.printings.agreement is
'kept; same as it; heading differs, or is cut off, with the same rows; rows differ, with the same heading';
