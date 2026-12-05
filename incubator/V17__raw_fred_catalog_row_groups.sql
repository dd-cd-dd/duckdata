-- V11's 15 MB target keeps a file under the Pages limit of 25 MiB only while one row group is
-- small: DuckLake rolls to a new file once a write has passed the target, so a file overshoots it
-- by up to one row group. FRED's `notes` make a default row group (122,880 rows) of
-- `category_series` up to 16.6 MB, and one file landed at 29.3 MiB, which `dd-flock build`
-- refuses. At 20,000 rows the largest row group is 3.2 MB and the largest file 16.3 MiB.
-- It applies to new writes only: land the catalog again (`dd-scrape fred catalog fetch --resume`
-- requests nothing a run already holds) to rewrite files written before it.
call lake.set_option('parquet_row_group_size', 20000, schema => 'raw.fred.catalog');
