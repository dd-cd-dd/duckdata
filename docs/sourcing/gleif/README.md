# GLEIF: Global Legal Entity Identifier Foundation

GLEIF (<https://www.gleif.org/en>) is the not-for-profit organisation behind the Legal Entity Identifier (LEI), a 20-character code for a legal entity. It publishes every LEI with a record of who the entity is and who owns it. `just scrape --from-scratch gleif golden_copy` downloads the latest publish of its Golden Copy and lands it in `duckdata.raw.gleif.golden_copy`; `just build gleif` turns it into the nine tables of `duckdata.data.gleif.golden_copy`.

Access, observed 2026-12-30: no account or key. The files and the API that lists them, on `goldencopy.gleif.org`, returned 200 to curl; that host's `robots.txt` returned 403.

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables |
|---|---|---|---|
| Golden Copy, LEI Level 1 and Level 2 | [GOLDEN_COPY_lei_level_1_and_2.md](GOLDEN_COPY_lei_level_1_and_2.md) | [golden_copy](../../knowledge-base/gleif/golden_copy/README.md) | `duckdata.raw.gleif.golden_copy.lei2`, `duckdata.raw.gleif.golden_copy.rr`, `duckdata.raw.gleif.golden_copy.repex` ([Raw tables](GOLDEN_COPY_lei_level_1_and_2.md#raw-tables)); built from them into `duckdata.data.gleif.golden_copy`: nine tables ([clean data dictionary](../../knowledge-base/gleif/golden_copy/golden_copy_clean_data_dictionary.md)) |

What the files contain and how to query the tables: [GLEIF knowledge-base README](../../knowledge-base/gleif/README.md).

Scraper: `packages/dd_scrape/src/dd_scrape/gleif/golden_copy.py` (`uv run dd-scrape discover gleif golden_copy`, `just scrape <--from-scratch|--if-changed> gleif golden_copy`). Clean tables: `packages/dd_clean/src/dd_clean/gleif/` (`just build gleif`). Migrations: `incubator/V36__raw_gleif_golden_copy.sql`, `incubator/V37__data_gleif_golden_copy.sql`.

## Discovering more

| Link | Use |
|---|---|
| [Golden Copy download page](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy) | The latest publishes, by hand |
| [Golden Copy API](https://goldencopy.gleif.org/api/v2/golden-copies/publishes) | Every publish since 2018-02-09, as JSON, newest first |
| Formats: [LEI-CDF 3.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format), [RR-CDF 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format), [Reporting Exceptions 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format) | Schemas and field definitions of the three files |
| [GLEIF-IT/lei-rdf](https://github.com/GLEIF-IT/lei-rdf) | GLEIF's RDF ontology of LEI data, and its converters. The clean tables can be [queried through it](../../knowledge-base/gleif/golden_copy/rdf.md) |
| [Legal form codes](https://www.gleif.org/en/lei-data/code-lists/iso-20275-entity-legal-forms-code-list) | Names behind the ISO 20275 codes of `EntityLegalFormCode`; not collected |
| [Registration authorities](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list) | Business registers behind the `RA...` codes; not collected |
| [All code lists](https://www.gleif.org/en/lei-data/code-lists) | The two above, the accepted legal jurisdictions and the ISO 5009 official organisational roles |
| [LEI mapping files](https://www.gleif.org/en/lei-data/lei-mapping) | LEI to [BIC](https://www.gleif.org/en/lei-data/lei-mapping/download-bic-to-lei-relationship-files), [ISIN](https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files) and other identifiers; not collected |
| [LEI REST API](https://api.gleif.org/docs) | Looking up single records, their change history and their mapped identifiers |
