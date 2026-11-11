-- Where `dd-scrape bls fetch --db sm` lands SAE: one table per `sm.*` file
-- (sm.series -> lake.raw.bls.sae.series),
-- each created or replaced whole by every sink, so none is declared here. The sink sets the three
-- lineage columns `not null` after each replace. The parent `lake.raw.bls` is V1's.
create schema lake.raw.bls.sae;
