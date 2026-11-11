-- Where `dd-scrape bls fetch --db oe` lands OEWS: one table per `oe.*` file
-- (oe.series -> lake.raw.bls.oews.series, oe.oesm25all -> lake.raw.bls.oews.oesm25all),
-- each created or replaced whole by every sink, so none is declared here. The sink sets the three
-- lineage columns `not null` after each replace. The parent `lake.raw.bls` is V1's.
create schema lake.raw.bls.oews;
