-- Where `dd-scrape bls fetch --db ce` lands CES: one table per `ce.*` file
-- (ce.series -> lake.raw.bls.ces.series),
-- each created or replaced whole by every sink, so none is declared here. The sink sets the three
-- lineage columns `not null` after each replace. The parent `lake.raw.bls` is V1's.
create schema lake.raw.bls.ces;
