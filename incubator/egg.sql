-- Hatches the duckdata lake. `incubate init` runs this on the storage connection before the lake
-- exists and never records it; everything is IF NOT EXISTS so it is safe to re-run. duckdata/
-- exists by now because incubate creates it for duckdata/incubator.duckdb. Never change the
-- DATA_PATH string: DuckLake refuses to re-attach with a different one. The catalog is Postgres:
-- libpq reads its connection details from the service file PGSERVICEFILE of .env names.
install ducklake;
install postgres;
load ducklake;
load postgres;
attach if not exists 'ducklake:postgres:' as lake (data_path 'duckdata/');
