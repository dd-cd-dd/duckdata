-- Where `dd-scrape bls fetch` lands the BLS time.series files: one table per file
-- (oe.series -> bls.raw.oe_series), each created or replaced whole by every sink, so no table
-- is declared here. `raw` is a DuckLake schema nested in `bls`, so the parent comes first.
create schema if not exists lake.bls;
create schema if not exists lake.bls.raw;
