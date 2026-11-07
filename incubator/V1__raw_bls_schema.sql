-- Where `dd-scrape bls fetch` lands the BLS time.series files: one table per file
-- (oe.series -> raw_bls.oe_series), each created or replaced whole by every sink, so no table
-- is declared here.
create schema if not exists lake.raw_bls;
