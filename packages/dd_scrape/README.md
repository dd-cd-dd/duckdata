# dd-scrape

Scrapes public data into the lake's raw layer, `lake.raw.<source>.<dataset>`, and downloads lake files already
published. Run it from the repo root, on a migrated lake.

**`pull`** downloads the published files of a layer that this machine lacks, for a source or one of its datasets:

```sh
just pull raw bls ces
```

A few raw tables [are not published](../../docs/dev/ARCHITECTURE.md#publishing); `pull` names them and brings the rest.

**`scrape --from-scratch`** asks the source for all of a dataset, or the subset named, and lands it. It needs none of
the lake's files on this machine:

```sh
just scrape --from-scratch bls qcew 2024
```

**`scrape --if-changed`** leaves out what the lake holds already, as well as the source lets it tell. It needs the
dataset's raw files on this machine:

```sh
just scrape --if-changed bls ces
```

Not every dataset takes both modes, or a subset. `dd-scrape scrape --help` lists what each takes and costs, and
`dd-scrape discover SOURCE` the files a source publishes. A scrape that fails prints the command for what is left.

A landing is added beside what the lake holds and commits whole or not at all; `duckdata.current` picks the one to
read. A scrape does not build the clean tables: [`dd-clean`](../dd_clean/README.md) does.

## Where the rest is

- [docs/sourcing](../../docs/sourcing/): what each source publishes, how it is asked and how fast.
- [Scrape and build runbook](../../docs/dev/scrape-and-build-runbook.md): the keys to set, what a run costs, what to do
  when one fails.
- [Architecture](../../docs/dev/ARCHITECTURE.md): units, landings and change detection.
- [Extraction patterns](../../docs/dev/extraction-patterns.md): the techniques tried, and which are used.
- `src/dd_scrape/cli.py`: `DATASETS`, the list a new dataset joins; `src/dd_scrape/_run.py`: what it provides.
