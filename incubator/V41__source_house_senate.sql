-- The US House and the US Senate are new sources, each of several datasets. Their four schemas are made here, once: a
-- dataset's own files create only `lake.<layer>.<source>.<dataset>`, whichever of them comes first.
create schema lake.raw.house;
create schema lake.raw.senate;
create schema lake.data.house;
create schema lake.data.senate;
