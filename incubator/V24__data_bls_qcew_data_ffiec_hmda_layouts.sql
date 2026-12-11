-- File layouts of the clean QCEW and HMDA tables, so a typical query prunes more files and row groups
-- and fetches fewer bytes from the published lake (docs/dev/lake-patterns.md, Storage). Each build
-- replaces a period with delete + insert and never recreates a table, so all of it applies to every
-- later write. Rows already written move only when rewritten: once per period from the previous
-- snapshot, as raw.ffiec.hmda.lar was after V11.

-- zstd, sorted as below: 0.81x the bytes of today's snappy on a QCEW county year, 0.45x on an HMDA
-- loans year. Every reader of the published lake reads it (duckdb-wasm 1.33 in the console and
-- dd-chart, duckdb-python 2.0.1 in the notebooks). Level left at DuckDB's default: level 9 saved 5%
-- more for +15% write time.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.bls.qcew');
call lake.set_option('parquet_compression', 'zstd', schema => 'data.ffiec.hmda');
-- Parquet V2 delta-encodes loan_id, a plain-encoded int64 under V1: 0.35x against 0.45x on loans.
-- It gave QCEW nothing (0.815x against 0.808x), so HMDA only.
call lake.set_option('parquet_version', '2', schema => 'data.ffiec.hmda');
-- 20 MB, not V11's 15 MB: zstd row groups are smaller, so the overshoot of one row group still keeps
-- files under the Pages limit of 25 MiB (largest measured 21.5 MiB) and the file count drops.
call lake.set_option('target_file_size', '20MB', schema => 'data.bls.qcew');
call lake.set_option('target_file_size', '20MB', schema => 'data.ffiec.hmda');
-- County rows sort level-first, so half-size row groups let an area or a level within a period
-- skip more: a county's total series fetched 1.5 MB against 5.5 MB at the default, for 4% bytes.
call lake.set_option(
    'parquet_row_group_size', 61440, schema => 'data.bls.qcew', table_name => 'county_quarterly'
);
call lake.set_option(
    'parquet_row_group_size', 61440, schema => 'data.bls.qcew', table_name => 'county_annual'
);
-- The small tables become one merged file each (below), so row groups are what prunes there.
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'national_quarterly'
);
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'national_annual'
);
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'csa_quarterly'
);
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'csa_annual'
);
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'microsa_quarterly'
);
call lake.set_option(
    'parquet_row_group_size', 20000, schema => 'data.bls.qcew', table_name => 'microsa_annual'
);

-- Each insert is sorted as a whole, so a period's files hold disjoint key ranges. Every key holds
-- the table's unique key but the period an insert writes: a rebuild of unchanged rows writes
-- byte-identical files, which wrangler's content-hash dedup then skips. Queries fix
-- aggregation_level (clean_tables.md), so it leads where it is not the partition.
alter table lake.data.bls.qcew.county_quarterly set sorted by (
    aggregation_level, area_code, ownership_code, industry_code
);
alter table lake.data.bls.qcew.county_annual set sorted by (
    aggregation_level, area_code, ownership_code, industry_code
);
-- state and msa are partitioned by level (below) and merged after each build, which re-sorts
-- across periods: an industry or an area series is then a few row groups of one file.
alter table lake.data.bls.qcew.state_quarterly set sorted by (
    industry_code, area_code, ownership_code, year, quarter
);
alter table lake.data.bls.qcew.msa_quarterly set sorted by (
    industry_code, area_code, ownership_code, year, quarter
);
alter table lake.data.bls.qcew.state_annual set sorted by (
    industry_code, area_code, ownership_code, year
);
alter table lake.data.bls.qcew.msa_annual set sorted by (
    industry_code, area_code, ownership_code, year
);
-- One merged file each: level-first for national, period-first for the area-total tables.
alter table lake.data.bls.qcew.national_quarterly set sorted by (
    aggregation_level, industry_code, ownership_code, year, quarter
);
alter table lake.data.bls.qcew.national_annual set sorted by (
    aggregation_level, industry_code, ownership_code, year
);
alter table lake.data.bls.qcew.csa_quarterly set sorted by (year, quarter, area_code);
alter table lake.data.bls.qcew.microsa_quarterly set sorted by (year, quarter, area_code);
alter table lake.data.bls.qcew.csa_annual set sorted by (year, area_code);
alter table lake.data.bls.qcew.microsa_annual set sorted by (year, area_code);
-- HMDA: action_taken and applicant_role are filtered on almost every query; loan_id after them keeps
-- each group's files ascending in loan_id, so a join from loans still prunes.
alter table lake.data.ffiec.hmda.loans set sorted by (action_taken, loan_id);
alter table lake.data.ffiec.hmda.applicants set sorted by (applicant_role, loan_id);
-- Buckets of 2^20 loan_ids keep loan_id locality; denial status and DTI cluster inside each.
alter table lake.data.ffiec.hmda.underwriting set sorted by (
    loan_id >> 20, denial_reasons_status, debt_to_income_band, loan_id
);
-- 1:1 satellites of loans, reached through (activity_year, loan_id): one loan in one file.
alter table lake.data.ffiec.hmda.repayment_terms set sorted by (loan_id);
alter table lake.data.ffiec.hmda.origination_fees set sorted by (loan_id);
alter table lake.data.ffiec.hmda.subject_properties set sorted by (
    state_code, county_code, census_tract, loan_id
);
alter table lake.data.ffiec.hmda.census_tracts set sorted by (activity_year, census_tract);
-- filers is merged into one file after each build: a lender's history in one row group.
alter table lake.data.ffiec.hmda.filers set sorted by (lei, activity_year);

-- A file per level, merged across periods after each build (dd_clean compact): a level-fixed query
-- reads only its level's files. A period's level is at most 1 MB, so every file is merged and the
-- interleaved runs a 16-thread partitioned insert leaves are re-sorted away. Not county: its naics6
-- files are about 10 MB a period, too big to merge. Last, as sqlfluff stops at set partitioned by.
alter table lake.data.bls.qcew.state_quarterly set partitioned by (aggregation_level);
alter table lake.data.bls.qcew.state_annual set partitioned by (aggregation_level);
alter table lake.data.bls.qcew.msa_quarterly set partitioned by (aggregation_level);
alter table lake.data.bls.qcew.msa_annual set partitioned by (aggregation_level);
