# docs/

Three areas, split by question answered. Put new material in the area that matches, never at the top level.

```
docs/
  dev/                                  # this project: architecture and an index of patterns
    ARCHITECTURE.md
    <stage>-patterns.md                 # patterns investigated, used and unused
    <procedure>-runbook.md              # how to carry out a recurring operation
  sourcing/                             # how to EXTRACT the data
    <producer>/
      README.md                         # producer overview
      <DATASET>_<long_name>.md          # one file per collected dataset
  knowledge-base/                       # what the data MEANS
    <producer>/
      README.md                         # producer overview; per dataset a summary, key details, sample queries
      <dataset>/
        README.md
        <dataset>_data_dictionary.md
        clean_tables.md                 # how the dataset's duckdata.data tables are derived
        <topic>.md                      # details files
```

`<producer>` is the publishing organisation (`bls`, `ffiec`) and `<dataset>` one thing it publishes (`oews`, `hmda`):
the `<source>` and `<dataset>` of the lake path `duckdata.<layer>.<source>.<dataset>.<table>`, so HMDA is `ffiec/hmda` here
and `duckdata.raw.ffiec.hmda` in the lake.

## dev/

General information about how this project is built: nothing here is specific to one dataset, and nothing is a
point-in-time plan.

- `ARCHITECTURE.md`: the source -> [cache, `duckdata.raw.<source>.<dataset>`] -> `duckdata.data.<source>.<dataset>` overview
  and the lineage model (the three `dd_*` columns every table ends with). It defines unit, landing, crawl, current and
  the two modes of a scrape, once: link to it instead of defining them again. It lists the other files.
- `<stage>-patterns.md` (`extraction-patterns.md`, `lake-patterns.md`, `clean-table-patterns.md`,
  `notebook-patterns.md`): an index of the patterns investigated for one stage. One table row per pattern: what it
  is, whether it is used, rejected or not done, and why, with the measurement that decided it. Record a rejected
  pattern too: it is what stops it being tried again. Keep rows current with the code.
- `<procedure>-runbook.md` (`scrape-and-build-runbook.md`): the steps of an operation that is run again and again,
  written to be followed next time, not as the record of one run. Preconditions, order and what may run in parallel,
  expected wall times and output, failure handling and the checks that prove it worked. It may name datasets where the
  operation treats them differently; their facts stay in sourcing and the knowledge base, linked. Date its
  measurements, and update it when a run contradicts it.
- A plan may be committed while its work is in progress. Once carried out, remove it: general findings become
  pattern rows, dataset findings go to the knowledge base or the sourcing file, and the code and git history are
  the record of the rest.

## sourcing/

- `<producer>/README.md`: what we currently source from the producer (a table linking each dataset's sourcing file,
  knowledge-base entry and lake tables), access rules shared by all its datasets, and links to its indexes and
  catalogs for discovering more.
- `<producer>/<DATASET>_<long_name>.md` (e.g. `QCEW_quarterly_census_of_employment_and_wages.md`): a single file with
  everything needed to extract the dataset. In order:
  1. a link to the search page or index where the dataset is found
  2. the schema and/or tables holding the raw data
  3. a short summary
  4. detail sections: exact source URLs and files, source format, quirks across years/files/links, rate limits and
     account requirements
  5. final section: a markdown table of the update frequency and whether entries get revised

## knowledge-base/

One `README.md` per producer (`knowledge-base/<producer>/README.md`), the entry point that answers "what am I looking
at" and "how do I query it": 100-200 words on the organisation and the kind of data it produces, a table of contents,
then one section per dataset with a short summary of each clean table (linked to its clean data dictionary), key
details (modeled or counted, lag, missing data, update frequency) and 2-3 sample queries. It summarises and links to
the dataset directories; it does not repeat them.

One directory per dataset:

- `README.md`: brief overview of what the dataset contains and the quirks that are not apparent without external
  documentation. Explains what is concise inline, otherwise indexes the details files or external documents. Ends with
  a references table of public documentation.
- `<dataset>_data_dictionary.md`: markdown tables only, no narrative. One row per field: semantics, and whether it is
  always present or drops in/out along time or geography. Field names are in backticks so `grep` finds them. A dataset
  with distinct table groups may have several (`oews_data_dictionary.md` and `oews_clean_data_dictionary.md`).
- Details files (`lowercase_snake_case.md`): topics that outgrow the README (identifiers, coverage, suppression,
  comparability over time, relationships to other datasets). Backed by links to external sources.
- `clean_tables.md`: for a dataset with `duckdata.data` tables, why they have their shape, the rules that derive them
  from raw, how to query them safely, what was deliberately left out and the figures a correct build reproduces.
  Measurements of the raw files that those rules rest on may have a details file of their own.
- `<source>.ttl`: an R2RML mapping of the clean tables to RDF, where a dataset has one. The site serves it as it is.

## Conventions

- Extraction details go in sourcing, semantics in the knowledge base; link between them rather than duplicating.
- Anything specific to one dataset belongs in sourcing or the knowledge base, never in `dev/`.
- The source code and `incubator/*.sql` are authoritative for table names, column names and types.
- Back claims about external data with a link to a public source; mark what could not be confirmed as "unverified".
- Use relative links between docs.
- Every doc writes tables as `duckdata.<layer>.<source>.<dataset>.<table>`, the name after the documented
  `attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)`. A local `duckdata.open_lake()`
  connection attaches the same catalog as `lake`, so locally either attach it `as duckdata` or swap the prefix.
- A sample query of a raw table reads its [current landings](dev/ARCHITECTURE.md#landings) only.
- Adding a dataset means: its name in `duckdata.registry`, a sourcing file, a row in the producer's sourcing README, a
  section in the producer's knowledge-base README, and a knowledge-base directory with a README and a data dictionary.
  Adding a producer means a new directory in both `sourcing/` and `knowledge-base/`, each with its README.
