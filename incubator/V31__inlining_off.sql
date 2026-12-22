-- Every row in parquet, none in the catalog: DuckLake's default keeps an insert of up to 10 rows, and
-- small deletes, in the catalog's Postgres. dd_flock cannot rebuild inlined list, struct or blob columns, so
-- V19, V22, V27 and V28 each had to switch it off for their schema; from here a new schema need not.
-- Then what is already inlined (ten small BLS label tables) goes to parquet. A table made before this
-- keeps its inlined-data table in the catalog, empty.
call lake.set_option('data_inlining_row_limit', 0);
call ducklake_flush_inlined_data('lake');
