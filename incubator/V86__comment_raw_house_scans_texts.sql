-- Say on the scanned House volumes' documents which page texts a landing can lack: a scrape no longer waits for GPO to
-- zip them (docs/sourcing/house/SDS_disbursement_scans.md).
comment on table lake.raw.house.disbursement_scans.documents is
'The PDF of each scanned report and GPO''s text of each page, as served

document_id is the file''s name, as in files.file_name.
A PDF holds the page images and their text; a text/xml is one page''s text in
ALTO, each word with its place and how sure the recognition was of it.
A package''s page texts land together, often after its PDF. Those in files
and not here by document_id and sha256 are still to come.
One row per part of 4 MiB: join the content of a document_id by part_no.
bytes and sha256 are of the whole file, and are those GPO states.
It lands once, and again only if GPO replaces it.
Read the last dd_sourced_at of each document_id';
comment on table lake.raw.house.printed_financial_disclosures.documents is
'The PDF of each scanned volume and GPO''s text of each page, as served

document_id is the file''s name, as in files.file_name.
A PDF holds the page images and their text; a text/xml is one page''s text in
ALTO, each word with its place and how sure the recognition was of it.
A package''s page texts land together, often after its PDF. Those in files
and not here by document_id and sha256 are still to come.
One row per part of 4 MiB: join the content of a document_id by part_no.
bytes and sha256 are of the whole file, and are those GPO states.
It lands once, and again only if GPO replaces it.
Read the last dd_sourced_at of each document_id';
