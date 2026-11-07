-- Hatches the duckdata lake. `incubate init` runs this on the storage connection before the lake
-- exists and never records it; everything is IF NOT EXISTS so it is safe to re-run. duckdata/
-- exists by now because incubate creates it for duckdata/incubator.duckdb. Never change the
-- DATA_PATH string: DuckLake refuses to re-attach with a different one.
install ducklake;
install sqlite;
load ducklake;
load sqlite;
attach if not exists 'ducklake:sqlite:duckdata/catalog.sqlite' as lake (data_path 'duckdata/');
