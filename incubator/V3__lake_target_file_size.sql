-- Aim for ~20 MB parquet files: DuckLake rolls to a new file once a write passes this size.
-- Applies to every table in the lake, so it is set once here, before anything is written.
call lake.set_option('target_file_size', '20MB');
