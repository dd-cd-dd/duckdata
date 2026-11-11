# docs/

Three areas, split by question answered. Put new material in the area that matches, never at the top level.

```
docs/
  dev/                                  # this project: architecture, plans, design notes
    ARCHITECTURE.md
    <topic>-plan.md, ...
  sourcing/                             # how to EXTRACT the data
    <producer>/
      README.md                         # producer overview
      <DATASET>_<long_name>.md          # one file per collected dataset
  knowledge-base/                       # what the data MEANS
    <producer>/
      <dataset>/
        README.md
        <dataset>_data_dictionary.md
        <topic>.md                      # details files
```

`<producer>` is the publishing organisation (`bls`, `ffiec`) and `<dataset>` one thing it publishes (`oews`, `hmda`):
the `<source>` and `<dataset>` of the lake path `lake.<layer>.<source>.<dataset>.<table>`, so HMDA is `ffiec/hmda` here
and `lake.raw.ffiec.hmda` in the lake.

## dev/

Plans and technical documentation specific to this project. `ARCHITECTURE.md` holds the
source -> [cache, `lake.raw.<source>.<dataset>`] -> `lake.data.<source>.<dataset>` overview and the lineage model (the three `dd_*`
columns every table ends with), and lists the other files.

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

One directory per dataset:

- `README.md`: brief overview of what the dataset contains and the quirks that are not apparent without external
  documentation. Explains what is concise inline, otherwise indexes the details files or external documents. Ends with
  a references table of public documentation.
- `<dataset>_data_dictionary.md`: markdown tables only, no narrative. One row per field: semantics, and whether it is
  always present or drops in/out along time or geography. Field names are in backticks so `grep` finds them. A dataset
  with distinct table groups may have several (`oews_data_dictionary.md` and `oews_clean_data_dictionary.md`).
- Details files (`lowercase_snake_case.md`): topics that outgrow the README (identifiers, coverage, suppression,
  comparability over time, relationships to other datasets). Backed by links to external sources.

## Conventions

- Extraction details go in sourcing, semantics in the knowledge base; link between them rather than duplicating.
- The source code and `incubator/*.sql` are authoritative for table names, column names and types.
- Back claims about external data with a link to a public source; mark what could not be confirmed as "unverified".
- Use relative links between docs.
- Adding a dataset means: a sourcing file, a row in the producer README, and a knowledge-base directory with a README
  and a data dictionary. Adding a producer means a new directory in both `sourcing/` and `knowledge-base/`.
