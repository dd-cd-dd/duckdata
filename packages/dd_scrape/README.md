# dd-scrape

Scrapes public data into the lake's raw layer, `lake.raw.<source>.<dataset>`, and downloads lake files already
published. Run it from the repo root, on a migrated lake.

**`pull`** downloads the published files of a layer that this machine lacks, for a source or one of its datasets:

```sh
just pull raw bls ces
```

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

Not every dataset takes both modes, or a subset: `dd-scrape SOURCE DATASET --help` says what it takes and costs. A
scrape that fails prints the command for what is left.

## Commands

The recipes above call `dd-scrape SOURCE [DATASET] COMMAND`: each source is a child app, each of its datasets a child
app of that. What one command prints, the next takes:

| Command | Takes | Prints |
| --- | --- | --- |
| `discover` | Nothing | The files the source publishes. Not for a crawl |
| `fresh` | A dataset. Of the source `bls` only: `dd-scrape bls fresh ces` | The files `scrape --if-changed` would land |
| `download` | A mode and a subset, as `scrape` | The path of each file it downloaded, or a crawl's run directory |
| `land` | The path of one downloaded file. Not for a crawl | The rows landed |
| `scrape` | A mode and a subset | The rows landed: `download`, then `land` of each file |
| `pull` | `raw` or `clean` | Nothing |

```sh
uv run dd-scrape bls sae download --from-scratch sm.footnote
uv run dd-scrape bls sae land .cache/raw/bls/sae/20261226T100000Z/sm.footnote_20261014T123000Z.gz
```

A downloaded crawl is landed by `scrape --resume`, which first asks for whatever is missing. A source by itself takes
`scrape`, `pull` and, unless it is all crawls, `discover`.

A landing is added beside what the lake holds and commits whole or not at all; `duckdata.current` picks the one to
read. A scrape does not build the clean tables: [`dd-clean`](../dd_clean/README.md) does.

## Where the rest is

- [docs/sourcing](../../docs/sourcing/): what each source publishes, how it is asked and how fast.
- [Scrape and build runbook](../../docs/dev/scrape-and-build-runbook.md): the keys to set, what a run costs, what to do
  when one fails.
- [Architecture](../../docs/dev/ARCHITECTURE.md): units, landings and change detection.
- [Extraction patterns](../../docs/dev/extraction-patterns.md): the techniques tried, and which are used.
- `src/dd_scrape/_dataset.py`: `DucklakeCommand[D, R]`, a function from what a command requires to what it gives;
  `Dataset`, the commands of one dataset; and the app made of them. A dataset of files has `download: Run -> RawFile`
  and `land: RawFile -> Landed`, a crawl `download: Run -> Run`, and the `scrape` of both is `then(download, land)`.
- `src/dd_scrape/_run.py`: the four types the commands pass on: `Run`, `RawFile`, `Listed` and `Landed`.
- A dataset joins the `SOURCE` of its source's package, and a new source joins `app` in `src/dd_scrape/cli.py`.
