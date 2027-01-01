-- Files of 17 MB, not V11's 15 MB, for the tables of whole documents: the published lake has room for 20,000 files,
-- and these tables fill most of it. 17 MB takes 8 to 17 % fewer files than 15 MB (docs/dev/lake-patterns.md, Storage).
-- No more than that: a file ends at the first row group past the target, and a row group here is up to 8.2 MB, as it
-- closes past 4 MB between parts of 4 MiB. So the largest file is at most 25.2 MB, 24.0 MiB, of the 25 MiB that
-- Cloudflare Pages takes, and 18 MB would leave nothing for the file's own metadata.
-- It holds for what is written from now on: files already written stay as they are.
-- One line a table that lands more than a file or two, or is to.
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.disbursement_scans', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.disbursements', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.financial_disclosures', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.foreign_travel', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.gift_travel', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.house.members', table_name => 'documents');
call lake.set_option(
    'target_file_size', '17MB', schema => 'raw.house.printed_financial_disclosures', table_name => 'documents'
);
call lake.set_option('target_file_size', '17MB', schema => 'raw.senate.disbursements', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.senate.financial_disclosures', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.senate.gift_travel', table_name => 'documents');
call lake.set_option('target_file_size', '17MB', schema => 'raw.senate.lobbying_disclosures', table_name => 'documents');
