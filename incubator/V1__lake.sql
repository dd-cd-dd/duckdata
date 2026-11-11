-- The skeleton of the lake: `lake.<layer>.<source>.<dataset>.<table>`, DuckLake schemas nested
-- three deep. This file makes the layers (`raw`: each source file as published; `data`: the
-- friendly tables built from raw), then the sources under them; a nested schema needs its parent
-- first. Each dataset's schema, and its tables where they are declared, comes in its own file
-- (V2 on). No `if not exists` anywhere: the lake is always built from an empty state.
-- Aim for ~20 MB parquet files: DuckLake rolls to a new file once a write passes this size.
-- Applies to every table in the lake, so it is set once here, before any table exists.
call lake.set_option('target_file_size', '20MB');
create schema lake.raw;
create schema lake.data;
create schema lake.raw.bls;
create schema lake.raw.ffiec;
create schema lake.data.bls;
